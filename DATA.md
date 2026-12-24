# Data sources, licences and tables

No raw data are stored here. The tables for sections 4.1–4.5 are based on the four data sets below, all published under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The tables for sections 4.6–4.9 and 5 (`later_sections.csv`, `real_events.csv`, `icing_events.csv`) also include results calculated from the additional data sets listed further down. For `icing_events.csv` we extracted times and turbine numbers from the Hill of Towie alarm log and added a field that tells whether each turbine could be used in the comparison. When you reuse a table, please credit the original data and check the terms of the relevant source.

| Data set (authors) | Published by | Version used | Reference |
|---|---|---|---|
| Hill of Towie wind farm open dataset (Clerc, A.; Lingkan, E.) | RES on behalf of TRIG | 2.0.0 (2026-05-18) | https://doi.org/10.5281/zenodo.20204946 |
| Penmanshiel wind farm data (Plumley, C.; Takeuchi, R.) | Cubico Sustainable Investments Ltd | v3 (2025-08-13) | https://doi.org/10.5281/zenodo.16807304 |
| Kelmarsh wind farm data (Plumley, C.; Takeuchi, R.) | Cubico Sustainable Investments Ltd | v4 (2025-08-12) | https://doi.org/10.5281/zenodo.16807551 |
| Ten years (2008-2017) of SCADA data from the Princess Amalia offshore wind farm | Eneco (owner); stored by TNO | 2026 | https://doi.org/10.82135/tno-1036183, described in Bos, R.; Kemp, R. (2026), https://doi.org/10.5194/wes-2026-193 |

Weather reanalysis (ERA5 through Open-Meteo, MERRA-2 through NASA POWER) is read only by an earlier step listed in `code/README.md` and does not enter the numbers of the paper; it is not stored here.

The publishers of the first three state that their data are provided as is. The original data come without warranties, and so do the tables here.

**Changes made to the data:** rows outside normal operation were dropped (stops, curtailment, icing days at the onshore farms, rows with an alarm at the offshore farm, frozen records, missing values, the empty repetitions of timestamps in the Kelmarsh files of 2023 and 2024); six- and twelve-month sums of actual and expected energy were formed; artificial declines were injected. Nothing in `results/` is a measurement published by the data owners, and none of them has endorsed this analysis.

**Section 4.7, the control test at Hill of Towie:** the files were downloaded from version 2.2.0 (2026-12-09, https://doi.org/10.5281/zenodo.25017004). Its measurement files have the same checksums as those of version 2.0.0. The turbine pairs, offsets and excluded periods were read from four configuration files of the owner's analysis code (BSD-3-Clause), identical to those in commit [8ae7b293cb](https://github.com/resgroup/hill-of-towie-open-source-analysis/tree/8ae7b293cb/scripts/wfc_analysis_2026) of 2026-12-16: `wind_up_config/HOT_dynamic_yaw.yaml`, `wind_up_config/exclusion_periods/HOT_DY.yaml`, `wind_up_config/northing_corrections/HOT_DY_Design_northing.yaml` and `controller_config/wake-steering-lookup.csv`.

**Section 4.8 (added later)** reports aggregate results for six additional wind farms. The original measurements are not distributed with this repository, nor are the full tables of turbine-level results for the four farms assessed with the shorter procedure.

| Data set | Licence stated by the publisher | Reference |
|---|---|---|
| SDWPF (Zhou, J.) | none stated on the data page; the accompanying article (Zhou, J. et al.) is CC BY 4.0 | https://doi.org/10.6084/m9.figshare.24798654.v2, https://doi.org/10.1038/s41597-024-03427-5 |
| Nørrekær Enge II (Hansen, K. S.; Vasiljevic, N.; Sørensen, S. A.) | CC BY 4.0 on the page, [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) inside the file | https://doi.org/10.11583/DTU.19076756.v1 |
| Pedra do Sal and Beberibe (Passos, J.; Sakagami, Y.; Santos, P.; Haas, R.; Taves, F.) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | https://doi.org/10.5281/zenodo.1475197 (version 1.0.0, 2017-07-01) |
| SMARTEOLE Wind Farm Control open dataset (Duc, T.; Simley, E.) | [Etalab 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/) | https://doi.org/10.5281/zenodo.7342466 (version 1.0, 2022-11-24) |
| Turbine Upgrade Dataset, vortex generator pair (Ding, Y.) | CC BY 4.0 | https://doi.org/10.5281/zenodo.5516556 (2021-09-19) |

For the Danish data we followed the more restrictive terms stated in the file. For SDWPF we could not establish a data licence from the distribution page; the licence of the article applies to the article. We report only aggregate results with attribution and do not redistribute the measurements. The CC BY 4.0 licence of this repository covers only material for which the author holds the rights.

## Tables in `results/`
| File | One row is | Used in |
|---|---|---|
| `window_deviations.csv` | one six-month window of one turbine, without any injected decline | alarms of section 4.4 |
| `onset_found.csv` | one injected decline (turbine, onset day, size) and whether it was found, once for a decline of 365 days and once for a decline that lasts to the end of the record | sections 4.2 and 4.4, figure 2 |
| `blinded_injections.csv` | one hidden decline of the blinded test, whether it was found, and whether it was found when injected alone | section 4.3 |
| `blinded_solutions.csv` | one window of the blinded test as the procedure saw it | section 4.3 |
| `slow_pairs.csv` | one comparison of two twelve-month periods several years apart | section 4.5 |
| `as_planned_onset_scan.csv` | one window examined for one injected decline, with the counting rule **as planned, before it was corrected** (`new_alarm`: an alarm in a window that had none) | only the `as_planned` values; do not use it for the results of the paper |
| `limits_by_length_and_size.csv` | one length and size of the decline at one farm or group of farms: alarms, share found, sensitive turbine-years (after the factor *r*), the limits, and `turbines_never_found`, the number of turbines at which the decline was not found from any of the drawn onset days | second half of section 4.4, figure 4 |
| `checks_by_length_and_size.csv` | one length and size, onshore or all four farms: the results of the three checks with synthetic records. `lowest_coverage` and `coverage_at_one_per_year` belong to the check fixed beforehand (onshore only), `count_check_…` to the check added later, `net_check_…` to the count without the alarms of noise; `…_noise_matched` are the values for the four farms calculated again after the noise of the synthetic offshore farm had been matched to the records | second half of section 4.4 |
| `later_sections.csv` | one number of sections 4.6–4.8 or 5: its unrounded value, how it is printed, and the scripts that calculated it | sections 4.6–4.8 and 5 |
| `real_events.csv` | one comparison of a dated real event (values in per cent unless marked as points, i.e. differences between percentages; times in UTC unless noted). `date_role` tells what `start` and `end` refer to: work on the turbine, the available records, or a period selected in this study. `evaluation_periods` lists the periods that were compared. For rows 3 and 4 the time zone could not be established; the clock is the one of the published files | section 4.9 |
| `icing_events.csv` | one turbine in one of the 31 icing events of row 11 of `real_events.csv`; `usable` is 1 for the turbines that entered the comparison. Compiled from the alarm log of the Hill of Towie data set (CC BY 4.0) | section 4.9 |
| `summary.json` | all numbers of sections 4.1–4.5 except those by length and size. The results of the paper are at the top level; the values from before the correction are under `as_planned` | text and figures |

`onset_found.csv` can be added up to the sensitive turbine-years: the sum of `years_represented` over the rows that were found, times `blinded/ratio` of `summary.json` (at most 1). `make/export.py` checks this when it writes the tables.

Farm names inside `summary.json` are shortened: `Hill`, `Pen`, `Kel`, `Ama`; `onshore` is the first three together and `all` all four.
