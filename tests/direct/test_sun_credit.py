import json
import re

import pytest


DAY = "2024-06-21"
SITES = ["HEL", "LIS", "NYC"]
SOURCE = "https://aa.usno.navy.mil/api/rstt/oneday"
COORDS = {"HEL": (60.17, 24.94), "LIS": (38.72, -9.14), "NYC": (40.71, -74.01)}


@pytest.fixture
def contract(direct_deploy):
    return direct_deploy("contracts/sun_credit.py", sdk_version="v0.2.16")


def provide(vm, site, rise, setting, edit=None):
    lat, lon = COORDS[site]
    url = f"{SOURCE}?date={DAY}&coords={lat:.2f},{lon:.2f}&tz=0"
    data = {"year": 2024, "month": 6, "day": 21, "isdst": False, "tz": 0.0,
            "sundata": [{"phen": "Set", "time": setting}, {"phen": "Rise", "time": rise}]}
    body = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {"data": data}}
    if edit:
        edit(body, data)
    vm.mock_web(re.escape(url), {"status": 200, "body": json.dumps(body).encode()})


def standard(vm, hel_sunset="04:00"):
    vm.clear_mocks()
    provide(vm, "HEL", "01:00", hel_sunset)
    provide(vm, "LIS", "02:00", "05:00")
    provide(vm, "NYC", "23:00", "00:30")


def test_credit_conservation_overlap_and_midnight(direct_vm, contract, direct_bob):
    standard(direct_vm)
    with direct_vm.prank(direct_bob):
        record = contract.record(DAY, SITES[::-1])
    assert direct_vm.run_validator() is True
    assert record["covered_minutes"] == 330
    assert record["longest_gap_minutes"] == 1080
    assert record["credit_units"] == {"HEL": 100800, "LIS": 100800, "NYC": 75600}
    assert record["exclusive_minutes"] == {"HEL": 60, "LIS": 60, "NYC": 90}
    assert sum(record["credit_units"].values()) == 330 * 840
    assert record["segments"][0] == {"start": 0, "end": 30, "sites": ["NYC"]}
    assert record["segments"][-1] == {"start": 1380, "end": 1440, "sites": ["NYC"]}
    assert contract.get_record(DAY, SITES) == record


def test_changed_overlap_rejects_validator_even_when_union_is_unchanged(direct_vm, contract):
    standard(direct_vm)
    record = contract.record(DAY, SITES)
    standard(direct_vm, "04:01")
    assert direct_vm.run_validator() is False
    direct_vm.clear_mocks()
    assert contract.record(DAY, SITES) == record


def test_outage_uses_stored_evidence_and_reallocates_overlap(direct_vm, contract):
    standard(direct_vm)
    contract.record(DAY, SITES)
    direct_vm.clear_mocks()
    outage = contract.simulate_outage(DAY, SITES, ["HEL"])
    assert outage["lost_minutes"] == 60
    assert outage["credit_units"] == {"LIS": 151200, "NYC": 75600}
    all_offline = contract.simulate_outage(DAY, SITES, SITES)
    assert all_offline["covered_minutes"] == 0 and all_offline["longest_gap_minutes"] == 1440
    assert contract.simulate_outage(DAY, SITES, ["BER"]) is None


@pytest.mark.parametrize("edit", [
    lambda body, data: data.update(day=20),
    lambda body, data: data.update(tz=1),
    lambda body, data: data.update(isdst=True),
    lambda body, data: body["geometry"].update(coordinates=[60.17, 24.94]),
    lambda body, data: data["sundata"].append({"phen": "Rise", "time": "01:30"}),
    lambda body, data: data["sundata"].pop(),
])
def test_invalid_evidence_leaves_no_record(direct_vm, contract, edit):
    provide(direct_vm, "HEL", "01:00", "04:00", edit=edit)
    with direct_vm.expect_revert("Invalid or incomplete USNO solar evidence"):
        contract.record(DAY, SITES)
    assert contract.get_record(DAY, SITES) is None


def test_invalid_cohorts_and_calendar_dates_revert(direct_vm, contract):
    for day, sites in [("2024-02-30", SITES), (DAY, ["HEL", "HEL"]), (DAY, ["HEL", "NOT"])]:
        with direct_vm.expect_revert("Invalid date or site collection"):
            contract.record(day, sites)
