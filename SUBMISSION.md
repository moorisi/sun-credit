# SunCredit

**Category** · Intelligent Contracts

SunCredit allocates the coverage provided by a collection of sites in daylight. The reusable output is an exact Shapley allocation with a timeline of overlap and a view for testing any subset of site outages. Every credit unit can be traced to an active interval.

The leader and validators independently fetch the U.S. Naval Observatory's sunrise and sunset predictions for each fixed site. They verify the returned position, date, time offset, and both event times. Each validator recomputes the coverage intervals, exact allocations and exclusive coverage, and requires the complete normalized result to match. The proof tool independently enumerates joining orders to verify the same allocations.

On June 21, 2024, Helsinki, Lisbon, and New York together cover 1,417 minutes. Removing New York loses 266 minutes. Removing Helsinki and Lisbon together loses 511 minutes. [Source, API and derivation](README.md) · [Contract](contracts/sun_credit.py)
