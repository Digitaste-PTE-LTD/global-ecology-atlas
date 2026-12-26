# 方法 · Methods

## Units

847 land units are the RESOLVE Ecoregions 2017 plus rock and ice. 232 marine units are the Marine Ecoregions of the World, with land removed. Grid cells are assigned to a unit by their centre and weighted by area.

## Climate state

| Variable | Source | Years |
|---|---|---|
| Land temperature `t` | CRU TS 4.10; for 2026 GHCN_CAMS, corrected per unit and month by its mean difference from CRU TS over 2021 to 2025. T455, T560 and T632 have no CRU data and use GHCN_CAMS in every year | 1982 on |
| Precipitation `p` | GPCC full data 2025, then the GPCC first guess for the newest months | 1982 on |
| Sea surface temperature `sst` | NOAA OISST v2 to 2022, ERSST v5 from 2023, spliced | 1982 on |

`anom` is the difference from the unit's own mean for that season in 1991 to 2020. For precipitation it is given in percent of that mean. `z` is the difference in standard deviations, left empty where the seasonal rainfall normal is under 10 mm or the spread is too small to divide by. DJF of a year includes December of the year before. `ANN` is the calendar year.

## Microbial activity index `mica` (land, inferred)

A Q10 function of air temperature, limited by modelled soil moisture. It says how suitable conditions were for soil microbes. It does not count them. Against measured annual soil respiration (SRDB) the index correlates only weakly: r = 0.32 over single records and 0.40 over ecoregion means, no better than mean annual temperature alone. Read it as a description of conditions, not as a validated measure. In units that are wet all year, drier often means a higher index. Sequences with a long deviation that independent rainfall and temperature do not support are marked on the map as doubtful moisture input.

## Chlorophyll `chl` (sea, measured)

Monthly surface chlorophyll from ESA OC-CCI, averaged per marine unit on a log scale, 1998 on. Its base period is 1998 to 2020. `anom` is a difference of log10 values: 0.3 means about twice the normal, -0.3 about half. The map turns this into percent. It stands for phytoplankton, not for all marine microbes. The bloom month is withheld for turbid shelf units where the satellite signal peaks in winter.

## Soil fungi and soil respiration

Most ecoregions have no sampling site. There the value is the average of the same biome, marked `modelled`, with `n_sites` 0: 551 of 831 values for soil respiration, 578 of 796 for arbuscular and 477 of 847 for ectomycorrhizal fungal richness. The rest are averages of measured sites, often fewer than three.

## Monitor

The thresholds were written down before any monitor statistic was computed.

- Normal: |z| below 1. Watch: 1 to below 2. Alert: 2 and above.
- Persistent: two or more seasons running (DJF, MAM, JJA, SON) in the same direction with |z| of at least 1.
- Shares are taken over units with data that season. If fewer than half the units have data, none is reported.
- If deviations were normal and the climate unchanged, about 4.6% of units would sit beyond 2. Compare with that line, not with zero. Years outside the base period cross it more easily by construction.

`monitor_counts.csv` is a recount from the tables and equals the numbers on the map.

A check on known years, with the expected direction written beforehand, covered 10 unit-years. Seven agreed clearly (for example low chlorophyll off central Peru in the 1998 El Niño, low activity in the central United States in the 2012 drought), two agreed weakly, and one went the other way (Pontic steppe, summer 2010).

## Rules, cases and events

Rules were written from abstracts or full texts, one row per finding, with the direction the study reports. `trigger` is the state variable that can switch a rule on. `none` means the study does not translate into a weather deviation. Seven auditors who had not written the rows reopened the sources of 357 rows: 233 rules, 28 cases and 96 events, of which 324 are in this release. Teleconnections, fermentation microbes and the unit tables were sampled as well. Two more readers went through the direction of all 690 weather rules and of the cases. The direction of the 156 microbial rules was read by the auditor of that table. Rows found wrong were corrected or withdrawn before release. This was a sample, not a check of every number. No growing place in `places.csv` has been audited independently. Their coordinates were only checked against country borders and coastlines.

`key_window`, `coupling` and `why_ecology_matters_zh` in `commodities.csv` are the editors' judgement from general agronomy and have no source of their own.

## Known gaps

- Pasture share, tree cover, aridity index and net primary production are missing.
- Rules have no regional limits yet, so a rule from one climate may not hold in another.
- Freshwater ecoregions are not covered.
- Events depend on who reports them. Do not read counts as trends.
- Burned area per ecoregion is on the map up to 2016 but not in these tables, because its terms do not cover redistribution.
- 18 teleconnections refer to the Southern Annular Mode as `SAM`. The Marshall index of that name is left out for its licence. `AAO` in `modes.csv` is the NOAA index of the same mode.

## Running `pipeline/`

The scripts expect their working folder at `/opt/eco`, with the original downloads in `/opt/eco/raw` (about 7 GB) and the tables in `/opt/eco/store`. Order: `A_build_units.py`, `D_rasterize_units.py`, then `refresh.py`, which downloads the climate sources and recomputes the seasonal tables. You need to fetch the ecoregion layers yourself, and the marine one under TNC's terms. We run the same code from our own working copy. Nobody has yet run it from this repository on a clean machine.
