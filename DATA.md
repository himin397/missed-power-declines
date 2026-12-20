# Data sources, licences and tables

No raw data are stored here. The tables in `results/` are derived from the four data sets below, all published under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). If you reuse the tables, please credit the original data.

| Data set (authors) | Published by | Version used | Reference |
|---|---|---|---|
| Hill of Towie wind farm open dataset (Clerc, A.; Lingkan, E.) | RES on behalf of TRIG | 2.0.0 (2026-05-18) | https://doi.org/10.5281/zenodo.20204946 |
| Penmanshiel wind farm data (Plumley, C.; Takeuchi, R.) | Cubico Sustainable Investments Ltd | v3 (2025-08-13) | https://doi.org/10.5281/zenodo.16807304 |
| Kelmarsh wind farm data (Plumley, C.; Takeuchi, R.) | Cubico Sustainable Investments Ltd | v4 (2025-08-12) | https://doi.org/10.5281/zenodo.16807551 |
| Ten years (2008-2017) of SCADA data from the Princess Amalia offshore wind farm | Eneco (owner); stored by TNO | 2026 | https://doi.org/10.82135/tno-1036183, described in Bos, R.; Kemp, R. (2026), https://doi.org/10.5194/wes-2026-193 |

Weather reanalysis (ERA5 through Open-Meteo, MERRA-2 through NASA POWER) is read only by an earlier step listed in `code/README.md` and does not enter the numbers of the paper; it is not stored here.

The publishers of the first three state that their data are provided as is. The original data come without warranties, and so do the tables here.

**Changes made to the data:** rows outside normal operation were dropped (stops, curtailment, icing days at the onshore farms, rows with an alarm at the offshore farm, frozen records, missing values, the empty repetitions of timestamps in the Kelmarsh files of 2023 and 2024); six- and twelve-month sums of actual and expected energy were formed; artificial declines were injected. Nothing in `results/` is a measurement published by the data owners, and none of them has endorsed this analysis.

## Tables in `results/`
| File | One row is | Used in |
|---|---|---|
| `window_deviations.csv` | one six-month window of one turbine, without any injected decline | alarms of section 4.4 |
| `onset_found.csv` | one injected decline (turbine, onset day, size) and whether it was found, once for a decline of 365 days and once for a decline that lasts to the end of the record | sections 4.2 and 4.4, figure 2 |
| `blinded_injections.csv` | one hidden decline of the blinded test, whether it was found, and whether it was found when injected alone | section 4.3 |
| `blinded_solutions.csv` | one window of the blinded test as the procedure saw it | section 4.3 |
| `slow_pairs.csv` | one comparison of two twelve-month periods several years apart | section 4.5 |
| `as_planned_onset_scan.csv` | one window examined for one injected decline, with the counting rule **as planned, before it was corrected** (`new_alarm`: an alarm in a window that had none) | only the `as_planned` values; do not use it for the results of the paper |
| `summary.json` | all numbers of sections 4.1–4.5. The results of the paper are at the top level; the values from before the correction are under `as_planned` | text and figures |

`onset_found.csv` can be added up to the sensitive turbine-years: the sum of `years_represented` over the rows that were found, times `blinded/ratio` of `summary.json` (at most 1). `make/export.py` checks this when it writes the tables.

Farm names inside `summary.json` are shortened: `Hill`, `Pen`, `Kel`, `Ama`; `onshore` is the first three together and `all` all four.
