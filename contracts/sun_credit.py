# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

from datetime import date
import json
import re

from genlayer import *


SOURCE = "https://aa.usno.navy.mil/api/rstt/oneday"
DAY_MINUTES = 1_440
CREDIT_SCALE = 840  # Least common multiple of 1 through 8 sites.
SITES = {
    "ATH": ("37.98", "23.73"), "BER": ("52.52", "13.41"), "HEL": ("60.17", "24.94"),
    "LIS": ("38.72", "-9.14"), "LON": ("51.51", "-0.13"), "NYC": ("40.71", "-74.01"),
    "RIO": ("-22.91", "-43.17"), "TOK": ("35.68", "139.69"),
}


def _hundredths(value) -> int:
    raw = str(value)
    if re.fullmatch(r"-?[0-9]{1,3}(?:\.[0-9]{1,2}0*)?", raw) is None:
        raise ValueError("Invalid coordinate or UTC offset")
    whole, _, fraction = raw.lstrip("-").partition(".")
    magnitude = int(whole) * 100 + int(fraction[:2].ljust(2, "0"))
    return -magnitude if raw.startswith("-") else magnitude


def _minute(value: str) -> int:
    if re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value) is None:
        raise ValueError("Invalid solar event time")
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def _observe(day: str, site: str) -> dict:
    latitude, longitude = SITES[site]
    url = f"{SOURCE}?date={day}&coords={latitude},{longitude}&tz=0"
    response = gl.nondet.web.get(url)
    if response.status != 200 or len(response.body) > 16_384:
        raise gl.vm.UserError("USNO evidence unavailable")
    try:
        document = json.loads(response.body, parse_float=str)
        data = document["properties"]["data"]
        shape = document["geometry"]
        expected = [_hundredths(longitude), _hundredths(latitude)]
        if (document.get("error") or document["type"] != "Feature" or shape["type"] != "Point"
                or [_hundredths(value) for value in shape["coordinates"]] != expected
                or [data[k] for k in ("year", "month", "day")] != [int(part) for part in day.split("-")]
                or _hundredths(data["tz"]) != 0 or data["isdst"] is not False):
            raise ValueError("Wrong observation identity")
        events = {}
        for item in data["sundata"]:
            kind = item["phen"]
            if kind not in ("Rise", "Set"):
                continue
            if kind in events:
                raise ValueError("Duplicate solar event")
            events[kind] = _minute(item["time"])
        rise, setting = events["Rise"], events["Set"]
        if rise == setting:
            raise ValueError("Rise and set coincide")
        return {"site": site, "rise": rise, "set": setting}
    except (KeyError, TypeError, ValueError):
        raise gl.vm.UserError("Invalid or incomplete USNO solar evidence") from None


def _coverage(observations: list[dict]) -> dict:
    intervals = {}
    edges = {0, DAY_MINUTES}
    for item in observations:
        start, end = item["rise"], item["set"]
        intervals[item["site"]] = [(start, end)] if start < end else [(0, end), (start, DAY_MINUTES)]
        edges.update((start, end))

    minutes = 0
    gap = 0
    credits = {site: 0 for site in intervals}
    exclusive = credits.copy()
    segments = []
    boundaries = sorted(edges)
    for start, end in zip(boundaries, boundaries[1:]):
        active = [site for site, spans in intervals.items() if any(left <= start < right for left, right in spans)]
        width = end - start
        segments.append({"start": start, "end": end, "sites": active})
        if active:
            minutes += width
            per_site = width * (CREDIT_SCALE // len(active))
            for site in active:
                credits[site] += per_site
            if len(active) == 1:
                exclusive[active[0]] += width
        else:
            gap = max(gap, width)
    return {"covered_minutes": minutes, "longest_gap_minutes": gap, "credit_scale": CREDIT_SCALE,
            "credit_units": credits, "exclusive_minutes": exclusive, "segments": segments}


def _key(day: str, sites: list[str]) -> str | None:
    if (re.fullmatch(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}", day) is None
            or not 2 <= len(sites) <= len(SITES) or len(set(sites)) != len(sites)
            or any(site not in SITES for site in sites)):
        return None
    try:
        date.fromisoformat(day)
    except ValueError:
        return None
    return f"{day}/{'-'.join(sorted(sites))}"


class SunCredit(gl.Contract):
    records: TreeMap[str, str]

    def __init__(self):
        pass

    @gl.public.write
    def record(self, day: str, sites: list[str]) -> dict:
        key = _key(day, sites)
        if key is None:
            raise gl.vm.UserError("Invalid date or site collection")
        if key in self.records:
            return json.loads(self.records[key])
        ordered = sorted(sites)

        def evaluate() -> str:
            observations = [_observe(day, site) for site in ordered]
            result = {"day": day, "source": SOURCE, "observations": observations, **_coverage(observations)}
            return json.dumps(result, sort_keys=True, separators=(",", ":"))

        def validate(leader) -> bool:
            if not isinstance(leader, gl.vm.Return):
                return False
            try:
                return leader.calldata == evaluate()
            except gl.vm.UserError:
                return False

        result = gl.vm.run_nondet_unsafe(evaluate, validate)
        self.records[key] = result
        return json.loads(result)

    @gl.public.view
    def get_record(self, day: str, sites: list[str]) -> dict | None:
        key = _key(day, sites)
        return json.loads(self.records[key]) if key is not None and key in self.records else None

    @gl.public.view
    def simulate_outage(self, day: str, sites: list[str], offline: list[str]) -> dict | None:
        result = self.get_record(day, sites)
        if (result is None or len(offline) > len(sites) or len(set(offline)) != len(offline)
                or any(site not in sites for site in offline)):
            return None
        remaining = [item for item in result["observations"] if item["site"] not in offline]
        revised = _coverage(remaining)
        return {"offline": sorted(offline), "lost_minutes": result["covered_minutes"] - revised["covered_minutes"],
                **revised}
