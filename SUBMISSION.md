# SunCredit

**Category** · Intelligent Contracts

SunCredit allocates the coverage provided by a collection of sites in daylight. The reusable output is an exact Shapley allocation with a timeline of overlap and a view for testing any subset of site outages. Every credit unit can be traced to an active interval.

The leader and validators independently fetch the U.S. Naval Observatory's sunrise and sunset predictions for each fixed site. They verify the returned position, date, time offset, and both event times. Each validator recomputes the coverage intervals, exact allocations and exclusive coverage, and requires the complete normalized result to match. The proof tool independently enumerates joining orders to verify the same allocations.

The finalized StudioNet record uses Helsinki, Lisbon, and New York on June 21, 2024. The three sites cover 1,417 minutes. Contract reads show that removing New York loses 266 minutes and removing Helsinki and Lisbon together loses 511 minutes. [StudioNet contract](https://explorer-studio.genlayer.com/address/0x6029Bf1eaC391e7Ea5D9fE95C74fBa4DD085Fd0a) · [Finalized coverage transaction](https://explorer-studio.genlayer.com/tx/0x84f66085007c1e481e4dfc1be4f130d0fdc86d10391e4e4b3268ed24d7667206) · [Proof journal](proofs/studionet.json) · [Source and derivation](README.md)
