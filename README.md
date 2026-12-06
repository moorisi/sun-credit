# SunCredit

**Allocate shared daylight coverage and quantify what a site outage removes.**

[![GenVM checks](https://github.com/moorisi/sun-credit/actions/workflows/checks.yml/badge.svg)](https://github.com/moorisi/sun-credit/actions/workflows/checks.yml)
[Contract](contracts/sun_credit.py) · [Direct tests](tests/direct) · [Submission](SUBMISSION.md)

[StudioNet contract](https://explorer-studio.genlayer.com/address/0x6029Bf1eaC391e7Ea5D9fE95C74fBa4DD085Fd0a) · [Proof journal](proofs/studionet.json) · [Hosted deployment](https://github.com/moorisi/sun-credit/actions/runs/47665455720)

A network of geographic sites can use the same source-backed daylight schedule to allocate coverage credit and inspect redundancy. SunCredit gives each site its exact average marginal contribution across all joining orders. Callers can then remove any subset and see how the same day's coverage and allocation change.

```mermaid
flowchart LR
    U[USNO rise and set times] --> L[Leader fetches and verifies every site]
    U --> V[Validators refetch and verify every site]
    L --> S[Compute coverage and exact Shapley credits]
    V --> E{Compare evidence, segments and credits}
    S --> E
    E --> R[Store immutable day record]
    R --> Q[Query any site outage]
```

## Source and consensus

The leader and each validator independently request the date, fixed coordinates and zero time offset from the U.S. Naval Observatory. Each node checks the geometry, date, time offset, and presence of exactly one sunrise and one sunset per site. Sunrise and sunset are minute-resolution astronomical predictions in UT1. They measure predicted light above the astronomical horizon. A set earlier than a rise produces two intervals split at midnight. Invalid or incomplete responses leave the record absent. [USNO API](https://aa.usno.navy.mil/data/api.html) · [USNO event definitions](https://aa.usno.navy.mil/faq/RST_defs)

Each validator recomputes the entire record and requires exact equality. This includes each site's event times, the ordered segments, coverage, exclusive minutes, longest contiguous gap inside the date, and all credit amounts. A change in overlap can affect allocation even when total coverage stays fixed. [GenLayer equivalence](https://docs.genlayer.com/developers/intelligent-contracts/equivalence-principle)

## Allocation and outage reads

An interval `m` minutes long with `k` active sites adds `m` to union coverage. Each active site receives `m × 840/k` credit units. This is the Shapley value for interval coverage because each of the `k` active sites is equally likely to be the first to cover it in a uniformly ordered coalition. Credit units sum to `840 × covered_minutes`. With up to eight sites, `840` accommodates every possible overlap count without rounding. Exclusive minutes count the intervals covered by one site alone.

| Method | Result |
| --- | --- |
| `record(day, sites)` | Create or read the immutable, consensus-verified comparison. |
| `get_record(day, sites)` | Read normalized solar events, segments, exact credits and the coverage summary. |
| `simulate_outage(day, sites, offline)` | Recompute coverage, credits and lost minutes with any requested subset removed. |

Choose 2–8 distinct site codes from the source catalog and a Gregorian date from 2000 through 2099. The record key uses sorted site codes. Intervals use start-inclusive, end-exclusive minutes in `[0, 1440]`. Outage reads reuse the same observations as the record.

## StudioNet demonstration

Helsinki, Lisbon, and New York on June 21, 2024 cover **1,417 minutes**. The only uncovered interval is 00:31–00:54. New York's sunset appears earlier than its sunrise on the shared UT1 clock.

| Site | Sunrise | Sunset | Credit units | Exclusive minutes |
| --- | --- | --- | --- | --- |
| Helsinki | 00:54 | 19:50 | 497,980 | 258 |
| Lisbon | 05:12 | 20:05 | 287,560 | 0 |
| New York | 09:25 | 00:31 | 404,740 | 266 |

Removing New York loses 266 minutes. Removing Helsinki and Lisbon together loses 511 minutes. The replay recomputes credit by enumerating the possible orders and checks the stored result and both outage reads.

| Finalized transaction | Agree votes |
| --- | --- |
| [Deploy](https://explorer-studio.genlayer.com/tx/0xaf12315b9ac398a2046a7016beac1c3b9578db61eeabe74da224e2b0abd86764) | 3 of 5 |
| [Record coverage](https://explorer-studio.genlayer.com/tx/0x84f66085007c1e481e4dfc1be4f130d0fdc86d10391e4e4b3268ed24d7667206) | 3 of 5 |

## Reproduce

```sh
python -m pip install -r requirements-dev.txt
genvm-lint download --version v0.2.16
genvm-lint check contracts/sun_credit.py
python -m pytest tests/direct -q
npm ci
npm run preflight
```

Run `npm run verify` to compare the deployed source and finalized receipts with independently fetched USNO data and replay both outage reads. [GenVM lint and ten tests](https://github.com/moorisi/sun-credit/actions/runs/47665239084)
