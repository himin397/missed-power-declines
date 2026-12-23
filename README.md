# How many power declines could have been missed? Detection rates and model-based upper limits from open data of four wind farms

**English** · [日本語](README.ja.md)

> **Status:** an individual, non-peer-reviewed analysis. The declines are injected into real records by calculation. **This is not a report of finding blade damage, it is no evidence that there was none, and it is not an estimate of how often blades erode.** We had no verified record of whether, when and how badly a blade was damaged.
>
> **Archived version:** the version of 2026-12-23 is archived on Zenodo, https://doi.org/10.5281/zenodo.25566201. To cite all versions, use https://doi.org/10.5281/zenodo.25566200.

## Abstract
Many methods have been proposed for finding a loss of power in the operating data (SCADA, 10-minute values) of wind turbines. Open data sets, however, rarely tell which turbine was damaged, when and how badly, so it is unclear what can be said when nothing is found. We follow the practice of gravitational-wave and exoplanet searches: inject declines into the real records, measure how often the monitoring procedure finds them, and turn the number of alarms that really occurred into an upper limit on the rate of such declines.

- **What can be seen.** The procedure compares each turbine with the power expected from the others. On four open data sets (101 turbines), 65–90 % of the six-month windows had an alarm when a sudden 3 % decline of one turbine was injected at the start of the window. (Here and below, "3 %" lowers every row below 97 % of rated power by 3 %.) When the decline starts on a random day, lasts 365 days and counts only if it adds an alarm, it was found in 58–70 % of the watched time.
- **What can be excluded, under a model.** There were 9 alarms in 336 turbine-years; whether any of them was a real decline is unknown. Counting all of them as real, the one-sided 95 % upper limit on the rate of *the injected kind of decline* — sudden, 3 % relative to the other turbines, one turbine at a time, starting within the watched period and ending after 365 days — is **0.23 per turbine and year at the three onshore farms and 0.075 at all four farms**. These are the larger of two versions: a bound on the rate averaged with weights given by the time in which a decline would have been found (0.21 and 0.072; 68 % of that time at all four farms comes from the one offshore farm), and a bound on the mean of an exponential distribution from which each turbine's rate is drawn independently. The model takes the measured detection rates and the correction for simultaneous declines as exact, lets declines occur at a constant rate and independently (a Poisson process), assumes that, given the turbine and the onset day, whether a decline is detected does not depend on whether other declines are detected, and that each detected decline produces a separate alarm.
- **Other lengths and sizes.** Across four lengths (91 days to the end of the record) and four sizes (2–10 %) of the decline, the onshore limits of the model ranged from 0.18 to 0.88 per turbine and year. **8 of the 16 onshore combinations, including the main case of 3 % for 365 days, failed a check with synthetic records that was fixed beforehand.** The limits may be too tight when alarms merge or disappear. A check added later gave indicative rates for the main case of 0.26 onshore and 0.10 at all four farms (0.08 after matching the offshore noise to the records). These indicative rates have no 95 % guarantee (section 4.4).
- **What cannot be seen.** A decline shared by all turbines is almost invisible to this procedure and is not covered by the limits. For slow declines only a reference value could be given (section 4.5).
- **Added later (section 4.8).** We applied a different, shorter procedure once to four additional wind farms. With a 5 % decline injected into one turbine, alarms occurred in 71 % of turbine–window pairs on average across farms (25–100 %, farms weighted equally), including pairs that already had an alarm. Without injection, the alarm rate was 6.5 %, exceeding the prespecified ceiling of 5 %. A separate recomputation failed the agreement criterion for China but left both decisions unchanged. In a separate wake-steering experiment at a fifth farm, the ratio of measured to expected power at one deliberately misaligned turbine was 3.0 % lower with the control on. At a sixth farm, where vortex generators had been added to the blades of one turbine, the primary test did not detect a gain, and in prespecified supplementary comparisons the answer depended on the prediction method and the period. These analyses do not validate the upper limits above.

## 1. Introduction
Roughened leading edges reduce power, but the loss has rarely been confirmed in operating data. A 2025 study with about nine years of one-second records from 16 offshore turbines also states that its erosion detection does not yield definitive conclusions [33]. A report of the IEA Wind task on blade erosion [1] states that the community still lacks a data set that relates erosion levels to the loss of power well enough for validation. The comparison of repaired and unrepaired turbines in the same report consists of two pairs; they disagreed (+2 % and −2 %), and the outcome was an estimate that ten pairs would be needed to find a 3 % change with more than 90 % probability [1, 2].

Other fields without a ground truth first measure what they could have seen and then report a null result as a limit. Gravitational-wave searches published upper limits on the rate of mergers from a period without detections [3]. Exoplanet searches inject artificial signals to measure their completeness [4]. Within wind energy, the number of bird and bat fatalities is bounded from the detection probability when no carcass is found [5]. We apply the same idea to the power of the turbines themselves. The idea is not new.

**What this paper adds.** Injecting artificial losses into the operating data of wind turbines to measure how well they are detected is established practice. Cambron et al. [26] injected losses into resampled records of one turbine and reported the mean time to an alarm (234 days on average for a loss of 1 % per year). Mittelmeier et al. [27] lowered two years of power data from one offshore farm by 8 % and reported how many 10-minute values were needed to tell the difference. Aziz et al. [28] injected faults into power series rebuilt with measured scatter and compared methods by their detection rate at 10 % false alarms. An open tool scores detection methods on public data with injected faults [29] (by the same author as [10], cited in section 5). Deriving an upper limit on a rate from few events is also established, for structural failures of wind turbines: a Dutch handbook [30] used a Poisson distribution to derive 95 % limits for the failure of towers and nacelles from zero failures in about 47,000 turbine-years (it judged that at most 10–20 % of the incidents were missing from a separate accident list, and covered them by using high values). This paper connects the two: it measures detection with randomly drawn onset days and combines it with the number of alarms that were actually raised, which gives an upper limit on the rate of declines. In a search on 23 December 2026 we found no earlier example of this for power declines; the search was not exhaustive.

**What the limits refer to.** Leading-edge erosion usually progresses slowly and on many turbines. **The limits of this paper do not apply to such declines** (sections 4.5 and 4.6). They apply to declines that start suddenly at one turbine and last for a while. A shift of the yaw or pitch settings or sudden damage to part of a blade are conceivable examples, but how much power each of them costs was not examined here. As an indication of size, one turbine in the control test of section 4.8, whose median direction with the control on differed by about 8 degrees from that with it off, produced 3.0 % less relative to the expected power.

## 2. Data
| Wind farm | Location | Turbines | Learning starts | Watched for sudden declines | Source |
|---|---|---|---|---|---|
| Hill of Towie | onshore, UK | 21 × 2.3 MW | 2016-01 | 2019-01 to 2021-06 | [6] |
| Penmanshiel | onshore, UK | 14 × 2.05 MW | 2018-07 | 2021-07 to 2023-12 | [7] |
| Kelmarsh | onshore, UK | 6 × 2.05 MW | 2018-01 | 2021-01 to 2024-12 | [8] |
| Princess Amalia | offshore, NL | 60 × 2.0 MW | 2009-01 | 2012-01 to 2015-09 | [9, 14] |

All are 10-minute values published under CC BY 4.0. The data themselves are not in this repository; [DATA.md](DATA.md) lists the publishers, versions and changes. The publications contain alarm logs and the dates of some upgrades, but in this work we did not obtain a record of blade damage against which a finding could be checked.

The Kelmarsh files of 2023 and 2024 repeat each year many times over, with measured values in only one of the repetitions of a timestamp [13]. For every timestamp we use the row with values (in all years 98–100 % of the 10-minute intervals from 2019 on have a power value); keeping the last repetition would discard nearly all of them.

**Rows used.** A 10-minute row of a turbine is used only if the turbine was running for the whole interval, no curtailment was recorded or inferred, its values were not an exact repeat of the row before (frozen record), and, at the three onshore farms, no turbine of the farm reported icing on that day. Curtailment is judged from the power reference (Hill of Towie), from the status log and a set-point that stays constant below rated for an hour or more (Penmanshiel, Kelmarsh), and from a pitch angle well above normal while power is below 85 % of rated (Princess Amalia, where rows with any alarm are dropped as well).

## 3. Methods
### 3.1 Expected power and alarms
For each turbine, a regression (gradient-boosted trees) learns its power from the power of all other turbines and the wind direction over the preceding 12 months. The wind direction is the median of the nacelle directions of the running turbines. A row is used when at least half of the other turbines have a usable value; the missing ones are left empty, which the regression accepts. The deviation is (actual energy / expected energy − 1) over the following six months. The test is repeated every three months, so neighbouring windows overlap by three months.

An alarm is raised when the deviation falls below the threshold of that turbine. The thresholds are made from the two years before the watched period: seven overlapping six-month windows per turbine. The spread of each turbine is drawn towards the spread of the farm (with the weight of ten windows), and the 1st percentile of the scaled deviations of all turbines sets the level.

### 3.2 Injected declines
From a given day on, every row below 97 % of rated power is lowered by 1, 2, 3, 5 or 10 % (1 % only in section 4.1, 10 % only in the second half of section 4.4). The 97 % is a computational boundary. Leaving the rows above it unchanged expresses the assumption that a slightly damaged turbine still reaches rated power in strong wind. "3 %" therefore means **3 % of the power produced below 97 % of rated**. The corresponding percentage loss of annual energy is usually smaller. In the six-month windows of the four farms, the rows below 97 % of rated produced a median of 85 % (Hill of Towie), 83 % (Penmanshiel), 85 % (Kelmarsh) and 56 % (Princess Amalia) of the energy in the rows used ([`results/window_deviations.csv`](results/window_deviations.csv)). If the decline lasts throughout the six-month window, a 3 % decline therefore corresponds to a median loss of about 2.5–2.6 % of the energy in the rows used onshore and about 1.7 % offshore. If it affects only part of the window, the loss depends on the energy produced during that part. The shares cover only the rows used, so they are not shares of annual energy. Keep this difference in mind when comparing with erosion losses stated as annual energy.

### 3.3 Any onset day
For each turbine and each month of the watched period (each quarter offshore) one day is drawn, the decline starts on that day, and the whole procedure is run. The decline **ends after 365 days**; the limits for a decline that lasts to the end of the record are given next to it. The second half of section 4.4 adds declines that end after 91 and 182 days. No other durations were calculated. Where the decline falls into the learning months, the regression is trained again on the lowered data. This includes, for a decline that lasts to the end of the record, the windows in which both the learning months and the judged months are lowered: because rows near rated power are left unchanged, their deviation is not exactly the same as before.

Alarms of one turbine in windows that follow each other at three-month steps are merged and counted once. A decline counts as found **only if it increases the number of merged alarms**, because the limit is calculated from the number of merged alarms.

*Example.* At Kelmarsh a decline of 365 days starts on 15 January 2022 and has ended on 15 January 2023. The windows that start in October 2021 and January 2022 contain its first day. For the windows that start in April, July and October 2022 and January 2023 its first day lies in the learning months, so the regression is trained on partly lowered data. If the windows of January and April 2022 now have an alarm and there was none before, that is one new merged alarm, and the decline is found. If the turbine already had an alarm in July 2022 without the decline, the three windows merge into one, the number stays at one, and the decline is not found. After its end the decline is still in the learning months of the windows that start from April 2023 to January 2024; it can then hide an alarm that was there before. For turbines that had an alarm, these windows are therefore calculated again too. At turbines without an alarm, the windows after the end are calculated when the decline has not been found by then; once it has been found, adding windows cannot undo that, so they are left out.

### 3.4 Blinded injections
In four copies of the records, each turbine received a 3 % decline with a probability of 1/4, on a random day. **These declines last to the end of the record.** The answers were sealed, the unchanged procedure was run, and only then were the two compared. A decline counts as found if the number of merged alarms of the turbine, over all its windows, is larger than in the same copy with only this turbine's decline removed. Because other turbines decline at the same time, the test also shows how many detections are lost when the "one turbine at a time" assumption fails. The pass criterion, fixed before the calculation, was a difference of at most 10 points from the expected share. What counts as found was changed after the results were known (section 7); the test passed under both definitions.

### 3.5 Upper limits
Every alarm is counted as **possibly real**, whatever its cause. For turbine *i* let *S<sub>i</sub>* be the time, in years, represented by the onset days from which the injected decline was found, multiplied by the factor *r* measured in section 3.4 (found together / found alone; at most 1). We call the sum *E* = Σ *S<sub>i</sub>* the *sensitive turbine-years*. Let declines occur at each turbine as a Poisson process with a constant rate of λ per year. Then the number of alarms they cause is Poisson distributed with mean λ*E*. With *k* alarms observed, the upper limit is the λ for which

P( Poisson(λ*E*) ≤ *k* ) = 0.05,

that is, the rate above which so few alarms would occur with a probability of less than 5 %. In a second version each turbine has its own constant rate, drawn independently for each turbine from a common exponential distribution with mean λ; the limit then applies to that mean. The number of found declines of turbine *i* is then geometric, P(*n*) = (1 − *u<sub>i</sub>*) *u<sub>i</sub>*<sup>*n*</sup> with *u<sub>i</sub>* = λ*S<sub>i</sub>* / (1 + λ*S<sub>i</sub>*), and the limit is the λ for which their sum is at most *k* with probability 0.05.

The first version also bounds the rate averaged over the turbines with *S<sub>i</sub>* as weights, Σ λ<sub>i</sub>*S<sub>i</sub>* / Σ *S<sub>i</sub>*, if every turbine has its own fixed rate λ<sub>i</sub>; the second bounds the mean of the exponential distribution, not the average of the 101 turbines. **We report the larger of the two**, which is therefore also a conservative bound on the weighted average.

**The 95 % holds within these conditions:** the detection rates and the factor *r* are exactly as measured; *r*, which was measured for declines that last to the end of the record, also applies to declines of 365 days; declines occur at a constant rate and independently, within a turbine and between turbines; given the turbine and the onset day, whether a decline is detected does not depend on whether other declines are detected, and simultaneous declines act only through the constant factor *r* (the blinded test of section 3.4 checks the average factor, not this independence); and each detected decline produces a separate alarm. Section 4.4 also gives values with some of these conditions relaxed.

## 4. Results
### 4.1 Windows with an alarm, by size of the decline
![Windows with an alarm by size](figures/fig1_detection_by_size.png)

| Decline injected at the start of the window | Hill of Towie | Penmanshiel | Kelmarsh | Princess Amalia |
|---|---|---|---|---|
| none | 3/189 | 3/126 | 2/90 | 1/840 |
| 1 % | 19 | 28 | 22 | 17 |
| 2 % | 72 | 77 | 57 | 296 |
| 3 % | 122 | 113 | 80 | 641 |
| 5 % | 170 | 124 | 89 | 772 |

Entries are windows with an alarm. **This is a different count from section 4.2:** here the decline starts with the window and every window with an alarm counts, also one that had an alarm anyway. The difference between the two sections is therefore not only an effect of the onset day. Neighbouring windows overlap, so the number of independent trials is smaller than the number of windows.

### 4.2 Any onset day
![Found by onset](figures/fig2_found_by_onset.png)

A 3 % decline of 365 days is found in 58 % of the watched time at Hill of Towie, 70 % at Penmanshiel, 70 % at Kelmarsh and 67 % at Princess Amalia. Declines that start in the last six months of the watched period are found less often, because the decline is diluted until six months of data have accumulated. At the eight turbines that had an alarm anyway, an injected decline is also found less often: its alarm may merge with the existing one, or the existing one may disappear.

### 4.3 Blinded injections
Of the 404 turbine records in the four copies, 102 received a decline (3 %, lasting to the end of the record). 67 of them were found (66 %; 67 % expected from the detection rates of such declines), which is within the ±10 points allowed before the calculation. With the definition fixed before the calculation, 67 were found against 72.6 expected (−5.5 points), also a pass. With each decline injected alone, 69 were found: 67 in both cases, 2 only alone and 0 only together. Simultaneous declines of other turbines thus change the number found by a factor of 0.97. This factor rests on few cases. It was measured for 3 % declines at a quarter of the turbines, not for other sizes or frequencies, and not for declines that end after 365 days.

### 4.4 Upper limit for sudden declines
![Upper limits](figures/fig3_upper_limits.png)

| Sudden 3 % declines of 365 days | Alarms | Watched turbine-years | Found (before the factor) | Sensitive turbine-years (after the factor) | Alarms / sensitive years | Limit, fixed rates (weighted average) | Limit, varying rates (mean) | **One-sided 95 % upper limit of the model, the larger (per turbine and year)** |
|---|---|---|---|---|---|---|---|---|
| **Three onshore farms** | 8 | 111.5 | 64 % | 69.5 | 0.115 | 0.21 | 0.23 | **0.23** |
| **Four farms, weighted average** | 9 | 336.4 | 66 % | 216.9 | 0.041 | 0.072 | 0.075 | **0.075** |
| Hill of Towie | 3 | 52.4 | 58 % | 29.3 | 0.102 | 0.26 | 0.30 | 0.30 |
| Penmanshiel | 3 | 35.0 | 70 % | 24.0 | 0.125 | 0.32 | 0.39 | 0.39 |
| Kelmarsh | 2 | 24.0 | 70 % | 16.3 | 0.123 | 0.39 | 0.58 | 0.58 |
| Princess Amalia (offshore) | 1 | 224.9 | 67 % | 147.4 | 0.007 | 0.032 | 0.033 | 0.033 |

For example, 336.4 watched turbine-years × the share found × 0.971 gives 216.9 sensitive turbine-years, and with 9 alarms the larger of the two versions of section 3.5 gives 0.075.

**At all four farms, 68 % of the sensitive turbine-years come from the offshore farm.** Alarms per sensitive turbine-year are more than ten times higher onshore, which does not fit a model in which the number of alarms is proportional to the sensitive time. Whether this reflects different rates of real declines or different rates of false alarms cannot be told apart. Use the onshore figure when speaking about onshore turbines. At 9 of the 101 turbines (7 offshore, 2 onshore) a 3 % decline was not found from any of the days drawn; the limits say nothing about these turbines.

**Under other conditions**

| | Main | Decline lasts to the end of the record | Detection rates and factor resampled (sensitivity analysis) | However many declines a turbine has, only one alarm (\*) | Counting rule fixed before the calculation (not corrected) |
|---|---|---|---|---|---|
| Three onshore farms | 0.23 | 0.21 | 0.23 | 0.27 | 0.19 |
| Four farms | 0.075 | 0.074 | 0.076 | 0.077 | 0.071 |

- (\*) *Only one alarm*: the detection rate of each decline stays as measured, but all detected declines of a turbine merge into one alarm. The limit is then calculated from the number of turbines with an alarm, assuming a rate common to all turbines or rates drawn independently from an exponential distribution. Unlike the main limit, it does not bound the weighted average of arbitrary fixed rates: if declines concentrate on a few turbines, each of them still gives at most one alarm. The case in which overlapping declines change the detection rate itself was not calculated.
- The last column uses the original counting rule. It counted detections that merely extended an existing alarm, let the injected declines go on without an end, and, once they ended, would have overlooked that they can hide an existing alarm. All of this was corrected after the results were known; the first two corrections loosened the limit; the third and fourth left the limits, the factor and the pass of the blinded test unchanged.
- A real decline that was missed lowers the record into which we inject, which may make an injected decline easier to find for a while. If the 12 months after a missed decline are treated as not watched, an approximate formula first falls below 5 % at 0.25 (onshore) and 0.078 (four farms). The formula loses its meaning at rates of several declines per year, so these are indications, not limits.

**Other lengths and sizes of the decline** (added on 23 December 2026)

The monitoring procedure and the number of alarms are unchanged; only the injected decline varies, over four lengths and four sizes. The values are the one-sided 95 % upper limits of the model, per turbine and year.

Three onshore farms:

| Size of the decline | 91 days | 182 days | 365 days | End of record |
|---|---|---|---|---|
| 2 % | 0.88 | 0.43 | 0.33 | 0.31 |
| 3 % | 0.47 | 0.26 | 0.23 | 0.21 |
| 5 % | 0.25 | 0.20 | 0.19 | 0.19 |
| 10 % | 0.18 | 0.18 | 0.18 | 0.18 |

Weighted average of the four farms:

| Size of the decline | 91 days | 182 days | 365 days | End of record |
|---|---|---|---|---|
| 2 % | 0.752 | 0.212 | 0.150 | 0.144 |
| 3 % | 0.266 | 0.086 | 0.075 | 0.074 |
| 5 % | 0.084 | 0.062 | 0.060 | 0.059 |
| 10 % | 0.058 | 0.055 | 0.055 | 0.054 |

![Upper limits by length and size of the decline](figures/fig4_limits_by_length_and_size.png)

- The shorter and smaller the decline, the less can be said. Onshore, a 2 % decline that lasts only 91 days cannot be excluded below 0.88 per turbine and year.
- For 10 % declines the onshore limit hardly depends on the length (0.176 to 0.185).
- The weights of the four-farm average are the times in which such a decline would have been found, so they differ from cell to cell. The one offshore farm has 19 % of the weight (2 %, 91 days) to 71 %.
- Only these 16 points were calculated. Reading a cell as "at least this long and this large" assumes that longer or larger declines are not harder to find. We compared neighbouring cells at each of the four farms. Of 48 comparisons that differ only in length, 5 had a lower share found for the longer decline (by at most 4.2 points); of 48 that differ only in size, 0 did for the larger one. At a single turbine the larger decline can be harder to find as well: one at Penmanshiel had a 3 % decline of 365 days found from some of the days drawn and a 5 % decline from none (its alarm merged with the one that was there anyway).
- The factor *r* was measured once, for 3 % declines that last to the end of the record, and is assumed to hold in every cell. If it were 0.80, the limits would be 1.21 times those in the tables, and the onshore limit for 2 % and 91 days would be 1.07 (0.80 is an example to show the size of the effect).

**Are the limits wide enough?** The limits assume that each detected decline produces a separate alarm. When declines overlap and their alarms merge, there are fewer alarms and a limit can be too tight. We examined this with synthetic records for which the answer is known. The steps are given in the order in which they were done.

The true rate here is the rate we chose when generating declines in the synthetic records. In step 1 we calculate a new upper limit for each simulated record and count how often it reaches or exceeds the true rate (higher is better). In steps 2 and 3 we hold the observed alarm count fixed and ask how often the simulated count is that low or lower (lower is better). Step 2 uses the total alarm count. Step 3 uses the difference between the counts with and without injected declines in records with the same noise.

1. **The check fixed beforehand (shaped like the three onshore farms only).** We built ten worlds with 0.05 to 1 declines per turbine and year, half of them with the same rate for all turbines and half with rates from an exponential distribution. Each was run 1,000 times, and we counted how often the limit covered the true rate. The line for passing was at least 93 % in all ten. **8 of the 16 cells did not reach it.** They include 3 % and 365 days, with 76 % in the worse of the two worlds with a rate of one per year.
2. **A check added after seeing this result.** The question became whether the number of alarms that really occurred (8 onshore, 9 at all four farms) excludes rates at or above the limit. We took the share of repetitions with no more alarms than that, interpolated at the limit and at every higher rate tested (up to 10 per year). It was at most 5 % in all 16 cells, onshore and at all four farms (largest value 4.2 %). Rates between the grid points were not all checked. **This check does not make up for the coverage that was missing in the first one.**
3. **A check without the alarms that noise produces on its own.** Step 2 also counts alarms that come from noise alone, which can make it easier to pass. When the number of alarms that the same noise gives without any decline is subtracted, the share exceeded 5 % in 13 of 16 cells onshore and in 10 at all four farms. The table below lists, as an "indication", the first of the tested rates from which on all shares were at most 5 %.
4. **The synthetic noise compared with the records.** Without any decline, the synthetic worlds gave 3.5 alarms on average onshore (8 really occurred) and 7.3 offshore (1 really occurred). The offshore noise had been made too large. We matched its size to the records, drew new random numbers and repeated steps 2 and 3. For the four farms, the share of step 2 stayed at or below 5 % in all 16 cells (largest value 1.0 %), and 7 cells exceeded 5 % in step 3. Which farm to match was decided after seeing the result.

| 3 % declines of 365 days (per turbine and year) | Three onshore farms | Four farms |
|---|---|---|
| **One-sided 95 % upper limit of the model** | **0.23** | **0.075** |
| Indication of step 3 | 0.26 (6.9 %) | 0.10 (7.9 %) |
| Indication of step 3 with the offshore noise matched to the records (step 4) | — | 0.08 (5.1 %) |

In parentheses: the largest share of step 3 at the limit or any higher rate tested.

**The limits may not be wide enough once alarms can merge or disappear.** Give the indications next to the limits when you quote them. They show how far the limits could move; they are neither formal 95 % limits nor a range of estimates. They rest on assumptions of their own and on a grid of rates, and the shares of step 3 move by a few points when the random numbers are drawn again. All cells are in [`results/checks_by_length_and_size.csv`](results/checks_by_length_and_size.csv).

### 4.5 Slow declines (reference value)
**The value in this section does not carry the same weight as the limits above.** Twelve-month periods three years apart were compared once per turbine. Of 101 turbines, 4 had an alarm in the newest pair of periods and 7 in the oldest. 87 and 91 turbines would have had an alarm if they had lost a further 1 % per year.

A turbine with a real but missed decline can be among those 87 or 91, so dividing by them is not safe. We therefore use two steps of 2.5 % each. First, the turbines that have no real decline and would not have had an alarm even with a further 1 % per year are at most as many as the turbines counted as not reaching the alarm even with that further decline (14 and 10); this bounds from below the probability that such a decline shows. Second, the turbines that did decline and would show it are at most as many as those with an alarm; this bounds from above the probability that a turbine declined.

The model behind it: every turbine is an independent case with the same probability *q* of having declined and the same probability of showing it; the two do not depend on each other; *q* is at most 0.5 (the number of turbines that actually declined can still exceed half); a decline larger than 1 % per year is not harder to see; and every alarm is counted as real. Under this model the upper limit for the probability that a turbine lost 1 % per year or more relative to the others between the two periods is about 13 % (newest pair) and 17 % (oldest pair) at the four farms. **For the three onshore farms alone (41 turbines) no limit results.** This is not a statement about how many of the 101 turbines did decline. The 95 % refers to all cases, including those in which no limit can be given; it does not hold separately for the cases in which a number results.

It remains a reference value because the model does not hold: turbines of one farm are judged on the same pair of years, events at one turbine can trigger alarms at others, and turbines differ in how well they can be watched. Only two periods are compared, so nothing is said about whether a turbine declined steadily in between.

### 4.6 When all turbines decline together
*Sections 4.6 and 4.7 are background from earlier steps of the same project. The numbers of sections 4.6–4.8 and 5 are listed in [`results/later_sections.csv`](results/later_sections.csv) with their unrounded values and the scripts that calculated them. The intermediate outputs are not included.*

If all turbines lose the same share, the expected power falls with them and almost nothing is seen. The turbine's own anemometer can serve as the yardstick instead (power at a given measured wind speed, compared with that of one year earlier). A reading that is 1 % too high then looks the same as a 2.3–2.6 % loss of below-rated power (three onshore farms, all readings shifted by calculation). Each of the three onshore farms had one farm-wide change of the wind-speed signal in its records (at Penmanshiel before the period used here). A comparison across such a change cannot be made this way.

### 4.7 Dated real events
Three kinds of dated events that are not damage were examined at Hill of Towie, each with a different comparison.

- **A control test switched on and off within the same days** (61 days with rows that met the conditions, out of 86 from 4 February to 30 April 2026). The misalignment is computed by the controller also while it is switched off, so the 10-minute rows with a command of 5 degrees or more were compared, on against off. The value is the sum of actual over the sum of expected energy with the control on, divided by the same ratio with it off, minus 1, over all rows of the turbines together; the one-sided p comes from swapping the on/off labels of 100-minute blocks. The gain of the seven turbines that were helped was clear (+9.6 %, 95 % interval +7.3 to +11.9 %); without the expected power it was +2.1 % and not clear, and whether the choice of rows contributes to the difference was not determined. The loss of the six turbines that were deliberately misaligned was weak evidence (−2.3 %, −4.4 to −0.1 %; p rose above 0.05 when either of two of the six turbines was left out). An on/off test favours the yardstick; it does not show how monitoring performs.
- **A blade retrofit carried out in two groups** (12 turbines finished first, 6 later). The power of each turbine was expected from the turbines of the other group, and the index *D* is half the difference between the mean deviations of the two groups. *D* was +1.8 points in the winter in which only the first group was finished and +0.7 points a year later, when both were; a decrease could not be shown (p = 0.095), and the first winter's result was no longer significant when either of two turbines was left out. 134 of the 151 days of the first winter fell within a period that the publisher of the data leaves out because of frequent curtailment, and the comparison replaced the one first planned, for which only two turbines could be measured. It cannot be said that the retrofit was seen.
- **An adjustment of the pitch settings at nine turbines** (difference between the median deviations of the nine and of the other twelve turbines). It was +1.2 points in the summer of 2024 and −1.3 points in the summer of 2025. The line is a threshold made from years without such a change. The first value was undecided; the second was beyond the threshold, but not when any one of four turbines was left out. From April to August 2024 we compared the nine turbines adjusted first with the twelve awaiting adjustment. One of the nine, T21, was adjusted on 2 May and entered the evaluation on 3 May. By summer 2025 the other twelve had also received the adjustment. For the 2025 comparison we learned the expected power from April to August 2024. The two comparisons share data and are therefore dependent. Of the 153 days in 2024, 28 fell within periods flagged by the publisher of the data for frequent curtailment; we retained those periods.

### 4.8 Added later: six farms not used before
*Added after the first publication of 2026-12-21. The numbers of this section are in [`results/later_sections.csv`](results/later_sections.csv) and the scripts in `code/`. For the four farms assessed with the shorter procedure, we do not distribute the full tables of turbine-level results, because the terms of the publishers differ. This analysis does not test the 42-month procedure, does not validate the limits of section 4.4, and does not enter them.*

**A shorter procedure at four farms.** The procedure of section 3.1 needs 42 months of records, more than any of these farms offers. Preliminary checks of the new data covered file structure, missing data, quality flags and the fraction of wind-direction readings unchanged from the preceding row; we did not examine the magnitudes of the measurements. These checks also showed that a procedure without operating-status logs was needed. We selected the window lengths, the filtering rule and the alarm threshold using the four farms of section 2, and fixed the evaluation criteria before examining the detection and alarm rates at the new farms.

The expected power is learned over six months and compared over the next six. Wind speeds are grouped into bins, and rows with power below half the median power of their bin are left out. For each window, let *m* be the median of the turbine deviations *e*, and let *s* be 1.4826 times the median of |*e* − *m*|. An alarm is raised when (*m* − *e*) / *s* > 2.5112, a threshold that gave about 2 % alarms at the four farms of section 2. The procedure was applied once to farms in China [15, 16], Denmark [17] and Brazil [18]. We had no records of stops, faults or repairs for them. Declines were injected into one turbine at a time, below 97 % of a rated power that was estimated from the data. After lowering the power of a turbine, *m* and *s* were recomputed with that turbine included, while the selected rows and the expected power of the other turbines were kept fixed.

Each turbine in each six-month comparison window counts once; some windows overlap. Every alarm after the injection was counted, including those already present in the same turbine and window, unlike in section 4.4, where only an additional alarm counts.

| Farm | Turbines × windows | Alarms without an injected decline | Alarm with 3 % | Alarm with 5 % |
|---|---|---|---|---|
| SDWPF, China | 134 × 5 | 5.8 % | 23 % | 62 % |
| Nørrekær Enge II, Denmark | 40 × 2 | 8.8 % | 59 % | 96 % |
| Pedra do Sal, Brazil | 20 × 1 | 5.0 % | 10 % | 25 % |
| Beberibe, Brazil | 32 × 1 | 6.3 % | 88 % | 100 % |
| **Mean, farms weighted equally** | 9 windows | **6.5 %** | **44.7 %** | **70.9 %** |

The means were calculated from the unrounded percentages of the farms. The first criterion, an alarm for at least 50 % of the 5 % declines, was met. The second, at most 5 % alarms without an injected decline, was **not** met. **The shorter procedure found declines, but it also raised more alarms than intended.** Whether those alarms include real declines is unknown.

**The prespecified agreement check failed for China.** Separately written code gave different deviations in 490 of the 670 turbine–window pairs, by up to 0.25 percentage points. The mean for 5 % declines changed from 70.9 % to 71.0 %, the alarm rate stayed at 6.5 %, and the decisions on both criteria were unchanged. Denmark and Brazil agreed.

- The 3 % result is descriptive. The first plan was to require 45 % at 3 %; it was replaced before the rates were examined, because nine windows are too few to judge 3 %. The new criterion was also easier to meet. Under the counting rule used here the result was 44.7 %, just below the old criterion. Keeping *m* and *s* fixed at their values before the injection, as first planned, gave 45.7 %.
- In a post hoc analysis restricted to turbine–window pairs without a prior alarm, the figure for 5 % was 69 %.
- With a separate threshold for each farm, chosen after seeing the results so that no farm had more than 2 % alarms (0.8 % on average), 36 % of the 5 % declines raised an alarm.
- The Chinese records mix 15-minute and 10-minute values, which were weighted alike.

**A difference in power in a real control test.** In a wake-steering experiment in France (February to May 2020) [19], one turbine, SMV6, was deliberately turned out of the wind while the control was on. The controller alternated between off and on every hour. We used the power ratio defined in section 4.7 and selected conditions with an estimated yaw command of at least 5°, based on the wind speed and direction at reference turbines. We had no records from before the experiment, so the expected power was learned from the switched-off hours of the same period.

The adjusted difference at SMV6 was **−3.0 %** (95 % interval −4.6 to −1.7 %, one-sided p = 0.0006, 34 days). Comparing measured power alone on the same rows gave −2.3 % (p = 0.30). Of the 156 two-hour blocks, 90 retained rows in both hours; with these alone the difference was −2.8 % (p = 0.003, post hoc). The test assumes that on and off can be swapped within a block, although off always came first. Neither p nor the interval contains the uncertainty of learning the expected power, and other factors cannot be ruled out completely.

At the downstream turbine SMV5 the estimated gain was +12.1 % (95 % interval +5.2 to +18.2 %). The restriction to wind directions below 220° was chosen after examining the power with the control off and may inflate the estimate; removing only this restriction gave +5.7 %. In a separate check, keeping the restriction but including possibly curtailed rows and rows with non-positive power gave +10.1 % (p = 0.057). The main analysis excluded 11.7 % of the rows with the control on and 8.7 % with it off for these reasons. We regard this gain as weak evidence.

These results come from one experiment at one farm in one spring, with one deliberately misaligned turbine and one downstream turbine. As in section 4.7, a test switched on and off within the day favours the comparison. It shows neither how well monitoring works nor that blade damage can be seen.

**Before and after a retrofit on one turbine.** We used public data from two comparable turbines at an inland site in the United States [20]. From 20 June 2011 one of them carried vortex generators, small fins that guide the flow over the blade, near the blade roots; the other did not. The name of the farm is withheld. There are 40,114 ten-minute records before the retrofit (from 29 April 2010); after it, 5,000 records were available on 56 of the 57 calendar days up to 15 August 2011. For the primary analysis, we used records from before the retrofit to train a model that predicted the power of the retrofitted turbine from the power of the unmodified turbine and the wind direction at a met mast. The change is the ratio of total actual to total expected power after the retrofit, divided by the same ratio before it, minus one. We estimated uncertainty from seven-day blocks (eight over the full period after the retrofit and five in the first 35 days), using a t approximation. The intervals and p values do not account for variation from refitting the prediction model, correlation across blocks or bias from missing records.

The comparison and the criteria were fixed before the change after the retrofit was calculated. The values that earlier papers had obtained for the same two turbines were known to us at that time. Also before the plan was fixed, a software error displayed the power of both turbines in the last row after the retrofit and the four most frequent differences between consecutive power readings pooled across both periods; the direction or size of the change could not be determined from this information.

In the primary test, **no gain was detected** (−0.4 %, 90 % interval −1.7 to +1.0 %, one-sided p = 0.69). For the same two turbines, Lee et al. [21] estimated a gain of +1.68 % over two weeks after the retrofit, Shin et al. [22] estimated +1.13 % over five weeks, and Ding et al. [23] (section 4.1 of the arXiv version) estimated +1.32 % after subtracting the change at the control turbine. Because the way of predicting power, the periods and the selected rows differ, our result shows neither that those papers are wrong nor that the retrofit had no effect.

We placed hypothetical retrofit dates in the records from before the retrofit, added a fixed increment to each estimated percentage change and repeated the test with the standard errors held fixed. The smallest increment tested that gave detection for at least 80 % of the hypothetical dates was 2.5 percentage points when the prediction model was trained on data from both sides of each date and 3 percentage points when trained on earlier data alone.

The primary test used the first method in the table below over the full period after the retrofit. The other methods and shorter periods were prespecified supplementary analyses. We also examined the first 14 days but, as planned, did not interpret their p values because there were only two seven-day blocks. The answer depended on the prediction method and the period.

| Expected power predicted from | Full period after the retrofit (56 days with records) | First 35 days (34 days with records) |
|---|---|---|
| Unmodified turbine and wind direction (primary method) | −0.4 % (p = 0.69) | −0.3 % (p = 0.68) |
| The same and the other met-mast values | +0.5 % (p = 0.08) | +0.9 % (p = 0.03) |
| Met-mast values only | +1.3 % (p = 0.06) | +2.1 % (p = 0.03) |

The p values are one-sided and not corrected for multiple comparisons. With the met-mast values only, the unmodified turbine also showed an apparent gain of +0.9 % over the full period after the retrofit (p = 0.11). In preliminary checks with hypothetical retrofit dates in the records from before the retrofit, the second method in the table indicated a gain in 3 of 25 cases when trained on both sides of the hypothetical date and in 5 of 14 when trained on earlier data alone. The first method indicated none in either set. The periods overlap, and we also used these checks to select the primary method. The checks were designed for 56 days after each hypothetical date, with 4 to 8 usable seven-day blocks; the false-positive rate for 35 days is unknown. We had no records of stops or curtailment. The model was trained on more than a year of records, whereas the records after the retrofit cover only a summer; the effect of this seasonal difference was not separated.

**These data, from one pair of turbines and one summer, cannot settle whether the retrofit had an effect.** The retrofit was intended to increase power. This case tells us neither whether blade damage can be detected nor how well monitoring performs.

### 4.9 List of the dated real events
*Added on 23 December 2026.* We report all 12 comparisons of dated real events that we made, on five public data sets, including those in which nothing was seen. Some rows examine different turbines in the same experiment (1 and 2, 3 and 4), and one row combines 31 events (11). **None of them is a case of blade damage.**

| # | Event | Comparison | Our value | Answer | Publisher or earlier papers | Note |
|---|---|---|---|---|---|---|
| 1 | Control test, on/off every 50 min: 7 turbines downstream (Hill of Towie, Feb–Apr 2026) | On against off | +9.6 % (95 %: +7.3 to +11.9) | **Yes** | +1.32 % net of both turbines of a pair [31] | +2.1 % without the expected power |
| 2 | The same test: 6 turbines deliberately misaligned | On against off | −2.3 % (95 %: −4.4 to −0.1) | Yes, but weak | as above | Not significant when T03 or T11 is left out; the same count gave −1.8 % (p = 0.005) in 2021, when there was no test |
| 3 | Control test, on/off every hour: 1 turbine deliberately misaligned (SMV6, France, Feb–May 2020) | On against off | −3.0 % (95 %: −4.6 to −1.7) | **Yes** | Loss of up to about 5 %, by wind direction [32] | −2.3 % (p = 0.30) without the expected power |
| 4 | The same test: 1 turbine downstream (SMV5) | On against off | +12.1 % (95 %: +5.2 to +18.2) | Yes, but weak | Wake loss of both turbines together reduced by 5.6 % (−0.4 to 11.2) [32] | Including possibly curtailed rows and rows with non-positive power: +10.1 % (p = 0.057) |
| 5 | Blade retrofit: the first turbine (T13, Hill of Towie, Sep 2021) | 6 months after, expected from the other turbines | +2.6 % (threshold 1.9) | Beyond the threshold, **not confirmed** | +4.3 % of annual energy (90 %: 3.3 to 5.3) [31] | +5.0 % and +2.6 % also occurred without a retrofit |
| 6 | Blade retrofit: 12 turbines (Hill of Towie, Jul–Oct 2022) | Does the date of the step fall within 15 days of the work? (expected from the other turbines) | 1 of 12 turbines (required: at least 9, and a chance probability below 1 %) | **Not seen** | none found | The comparison group included turbines that were retrofitted during the same period |
| 7 | Blade retrofit: 12 finished against 6 unfinished turbines (Hill of Towie, winters 2022/23 and 2023/24) | Half the difference between the mean deviations of the groups (both finished by the second winter) | +1.8 points, then +0.7 points | **Cannot be said to be seen** (decrease: p = 0.095) | none found | 134 of the 151 days of the first winter fell within a period flagged by the publisher for frequent curtailment |
| 8 | Pitch adjustment: 9 turbines (Hill of Towie, from Mar 2024) | Difference in median deviations between the nine and the twelve, Apr–Aug. In 2025 the twelve had also received the adjustment | 2024: +1.2 points (90 %: −0.3 to +3.1); 2025: −1.3 points (−2.3 to −0.3) | **Undecided** in 2024. Beyond the threshold in 2025, but within it when any one of T02, T03, T06 or T13 is omitted | +1.1 % of annual energy (90 %: 0.2 to 2.0) [31] | 28 of the 153 days in 2024 fell within periods flagged by the publisher for frequent curtailment; we retained them |
| 9 | Controller update of all 60 turbines (Princess Amalia, 8 Oct 2015) | Steps of at least 2 % in the same direction within 30 days of the update (expected from the own anemometer) | 2 of 60 turbines, upward (30 required) | **Not found** | described without a number [9] | With a step placed at the date afterwards, the median of the 60 turbines was 0.0 to +0.7 % |
| 10 | Suspected high anemometer readings (Penmanshiel T08, winter 2021/22) | Own anemometer / other turbines | −12 to −14 % / about −1 % | **Large apparent loss** by the own anemometer; the true change cannot be decided | none | We chose the period from the difference between two sensors; the exact days of the fault are unknown |
| 11 | Ice detection alarms: 31 events (Hill of Towie, 2019–2025) | Hour before; 3 hours after the restart, against hours chosen for being low; days 1–3 against the week before | Median −37.9 % in the hour before (30 events); −6.0 points after the restart (29 events, 90 %: −11.5 to −0.5); −2.7 points on days 1–3 (26 events, −5.8 to +0.4; recovery required ±2) | Low at the alarm; **a loss that went away could not be shown** | none found | The alarm seems to ring at low torque; the role of ice could not be established |
| 12 | Vortex generators on 1 turbine (inland, USA, Jun–Aug 2011) | Expected from the power of 1 other turbine and the wind direction at the met mast | −0.37 % (90 %: −1.7 to +1.0) | **Not seen** by the primary test | Same pair: +1.68 % [21], +1.13 % [22], +1.32 % [23] | Other expectations and periods give other answers (section 4.8) |

The quantities differ between rows. Rows 1–4 report changes in the ratio of actual to expected power. Rows 7 and 8 compare deviations between groups. Percentages are marked with %, and differences between percentages are given in points. Counts, intervals, thresholds and p values are identified in the table.

The main decision criteria for each row were set before we saw the results of those decisions. We had, however, already seen some values from the same test (1–4 and 12), knew published estimates (5 and 12), changed the question or the comparison after preliminary work (7 and 11), or widened the set of operating states used (9). In row 5 the code and the written plan differed in how the interval was calculated (the CSV gives both). In row 10 we corrected part of the counting twice after seeing the results, to bring it into line with the plan; its decisions were unchanged. Row 6 gives a prespecified supplementary comparison. In the primary one, with the turbine's own anemometer, all 12 dates fell within these windows, but the changes were apparent losses, opposite to what a retrofit should do, and none exceeded the threshold for size. Details are in `real_events.csv`.

- **The table does not show from what size on a change becomes visible.** Comparisons, periods and numbers of turbines differ. The two clear cases are both tests that switched on and off within the same period, which is a more favourable comparison than monitoring.
- The values of the publishers and of earlier papers refer to annual energy or to other periods and rows. The difference alone cannot tell us how much error there may be in either estimate.
- **To try your own method on the same events**, use [`results/real_events.csv`](results/real_events.csv) (turbines, comparison turbines, dates and what they refer to, periods compared, source of the dates, numbers of the scripts, cautions) and [`results/icing_events.csv`](results/icing_events.csv) (times of the 31 events of row 11). They contain no measurements; obtain those from the publishers ([DATA.md](DATA.md)).

## 5. What a conclusive test would need
If the order of repairs can be chosen, a planned comparison becomes possible. To estimate what it could show, gains were injected into records of two onshore farms, in periods without any repair: 7 or 8 **randomly chosen** turbines gain at the same time, the others serve as the comparison, 12 months before are compared with 12 months after, and the regression learns from the 12 months before that. A gain counts as detected if swapping the labels of repaired and waiting turbines (999 times) gives a one-sided p of 0.05 or less. Pooled over four starting times (120 random assignments in all), the gain detected in 80 % of the assignments was 1.47 % of below-rated power at Hill of Towie and 1.06 % at Penmanshiel; for single starting times it ranged from 0.77 to 2.50 %. Without any gain, 1.7–4.2 % of the assignments were counted as detected. The periods overlap, so there are only one or two independent periods per farm, and this is no guarantee for another period or farm. If neighbouring turbines were chosen instead of random ones, 14–16 % of the cases without any gain looked like one. Nothing of this has been tested on real repairs.

For a single turbine, an open tool gives an earlier example from the same Kelmarsh data [10]: with five comparison turbines and one year of records before the change, its description reports a +3 % gain found with 90 % power after about 9 weeks, +2 % with 80 % power after about 23 weeks, and +1 % out of reach, with a wide spread between turbines. The present section is about several turbines assigned at random.

## 6. Limitations
- **The detection rates used for the upper limits were measured with injected declines.** Artificial and real damage are not the same. In bearing diagnosis, training on artificial damage gave 75.0 % accuracy on real damage, against 98.3 % when training and testing both used real damage (the splits differ too, so not all of the gap is due to the kind of damage) [11]. In software testing, 73 % of 357 real faults were coupled to artificial ones [12].
- The limits only cover sudden declines of a single turbine, relative to the others, that start within the watched period and have one of the lengths in the tables of section 4.4. Shared declines, declines already present, other durations, and anything during stops or curtailment are not covered.
- The check fixed beforehand (onshore only) did not show that the limits are wide enough in 8 of 16 combinations. The other check was added after that result was known (section 4.4).
- The limits come from four farms, and two of them share owner and manufacturer. They are for these farms and periods, and within the model of section 3.5: for the three onshore farms together, for the weighted average of four, and for each farm alone with much wider limits. They do not apply to other farms.
- The procedure and its thresholds were chosen while looking at the results of the onshore farms, and the number of alarms was known before the limits were computed. What had not been seen was the detection rate for declines that start at any time. The counting rule was corrected after the results were known (section 7).
- Whether the alarms were real or false is unknown.
- Offshore, one of the filters depends on power being below 85 % of rated. Rows that meet this condition only because of the injected decline were left in; the filter was not applied again.
- The procedure of section 3.1 has not yet been applied, unchanged, to a farm outside the four of section 2 (section 4.8 used a different, shorter procedure). On 23 December 2026 we found one unused public data set, from five turbines in Canada, that may hold the 42 months of records it needs [24]. We have not downloaded the measurements and do not know whether their length and variables are sufficient. While checking dates in a related paper [25], we saw some of the changes in power reported after leading-edge protection was applied in 2016. We reserve this data set for testing a procedure that has been fixed beforehand.

## 7. Reproducing this
```
results/   tables behind the numbers (CSV and JSON), described in DATA.md
figures/   figures
code/      the scripts as they were run (file names and comments in Japanese), see code/README.md
make/      raw outputs -> tables -> figures -> text; the numbers of sections 4.1-4.5 and the table of section 4.9 are filled in here
```
`python -I make/figures.py` and `python -I make/build.py` rebuild the figures and the text. [code/README.md](code/README.md) describes how to repeat the analysis from the prepared arrays, including the blinded test with the same hidden declines, and lists the scripts that prepare those arrays from the published data. The whole chain has not been run on another machine.

The counting rules and the pass criterion were written down and fingerprinted (SHA-256) before the calculation. **After the calculation, several reviews and our own checks found errors in the counting rule, and the main result uses the corrected rule.** Corrected were: what counts as found (here and in the blinded test), the end of the declines, which windows have to be calculated again, and the bound for slow declines, whose first two versions fell short of 95 % in simulated cases. The original values are kept in section 4.4 and under `as_planned` in `results/summary.json`. The limits, the blinded test and the tables behind them were recounted with separately written code. Of the regressions trained on contaminated data, a random sample was repeated, not all of them. Such a recount shows that the rule was carried out as written, not that the rule is right; it had missed both errors about the windows. For a random sample the declines were therefore also put into the records themselves and all windows were calculated, without selecting any (272 of 272 cases gave the same answer). During the first calculation the run stopped once because of an error in the parallel processing; only that part was changed, before the answers were opened.

## 8. Licence
The program files (`*.py` in `code/` and `make/`) and the technical instructions in `code/README.md` are under the MIT licence ([LICENSE](LICENSE)). The text of the paper (`README.md`, `README.ja.md` and their templates in `make/`), `DATA.md`, the figures and the tables in `results/` (CSV and JSON) are under CC BY 4.0 ([LICENSE-CC-BY-4.0.md](LICENSE-CC-BY-4.0.md)), for the parts in which the author holds rights. The original data are attributed in [DATA.md](DATA.md); where their licence applies, follow its terms, and please cite the original data when you reuse the tables.

## 9. How this was made
The analysis, code and text were produced by an AI system (Claude Code, Anthropic) and reviewed by another (Codex, OpenAI). A person chose the question and decided on publication.

## References
1. Maniaci, D. C., Olsen, A. S., Bak, C., Meyer Forsting, A. (2025). Accuracy of LEE performance loss model based on field observations. IEA Wind TCP Task 46 Technical Report. https://iea-wind.org/wp-content/uploads/2025/03/IEA_Wind_Task_46_WP3.5a_FieldObs-of-AEP-loss.pdf
2. Maniaci, D., Reyna, A., Davies, R., Paquette, J. (2023). Validating Impacts of Leading Edge Erosion Repairs on Wind Turbine Power Performance. SAND2023-11987C. https://www.osti.gov/servlets/purl/2432027
3. LIGO Scientific Collaboration and Virgo Collaboration (2012). Search for Gravitational Waves from Low Mass Compact Binary Coalescence in LIGO's Sixth Science Run and Virgo's Science Runs 2 and 3. arXiv:1111.7314
4. Christiansen, J. L. et al. (2020). Measuring Transit Signal Recovery in the Kepler Pipeline IV: Completeness of the DR25 Planet Candidate Catalog. arXiv:2010.04796
5. Huso, M. M. P., Dalthorp, D., Dail, D., Madsen, L. (2015). Estimating wind-turbine-caused bird and bat fatality when zero carcasses are observed. *Ecological Applications* 25(5), 1213–1225. https://doi.org/10.1890/14-0764.1
6. Clerc, A., Lingkan, E. (2026). Hill of Towie wind farm open dataset, version 2.0.0. https://doi.org/10.5281/zenodo.20204946
7. Plumley, C., Takeuchi, R. (2025). Penmanshiel wind farm data. https://doi.org/10.5281/zenodo.16807304
8. Plumley, C., Takeuchi, R. (2025). Kelmarsh wind farm data. https://doi.org/10.5281/zenodo.16807551
9. Eneco (2026). Ten years (2008-2017) of SCADA data from the Princess Amalia offshore wind farm. https://doi.org/10.82135/tno-1036183
10. Did the upgrade work? Causal verification of wind and PV interventions from SCADA data (res-uplift-verification, 2026), README of commit 5f17c73027 (2026-12-03), MIT licence. https://github.com/kwwaleszczynski-del/res-uplift-verification/blob/5f17c73027/README.md
11. Lessmeier, C., Kimotho, J. K., Zimmer, D., Sextro, W. (2016). Condition Monitoring of Bearing Damage in Electromechanical Drive Systems by Using Motor Current Signals of Electric Motors: A Benchmark Data Set for Data-Driven Classification. European Conference of the PHM Society. https://papers.phmsociety.org/index.php/phme/article/download/1577/542
12. Just, R., Jalali, D., Inozemtseva, L., Ernst, M. D., Holmes, R., Fraser, G. (2014). Are Mutants a Valid Substitute for Real Faults in Software Testing? FSE 2014. https://homes.cs.washington.edu/~mernst/pubs/mutation-effectiveness-fse2014.pdf
13. Park, A., Yin, L., Lee, C., Wong, A., Choi, Y. (2026). Kelmarsh wind farm SCADA data (v4): reconstructed 2023–2024 files, signal onset manifest and flag table. https://zenodo.org/records/23171808
14. Bos, R., Kemp, R. (2026). Ten years of SCADA data from the Princess Amalia offshore wind farm: dataset description and access. *Wind Energy Science Discussions* (preprint). https://doi.org/10.5194/wes-2026-193
15. Zhou, J., Lu, X., Xiao, Y. et al. (2024). SDWPF: A Dataset for Spatial Dynamic Wind Power Forecasting over a Large Turbine Array. *Scientific Data* 11, 649. https://doi.org/10.1038/s41597-024-03427-5
16. Zhou, J. (2024). SDWPF, version 2 (data). https://doi.org/10.6084/m9.figshare.24798654.v2
17. Hansen, K. S., Vasiljevic, N., Sørensen, S. A. (2022). SCADA data from Norre_m2 wind farm (Nørrekær Enge II). https://doi.org/10.11583/DTU.19076756.v1
18. Passos, J., Sakagami, Y., Santos, P., Haas, R., Taves, F. (2017). Costal operating wind farms: two datasets with concurrent SCADA, LiDAR and turbulent fluxes. https://doi.org/10.5281/zenodo.1475197
19. Duc, T., Simley, E. (2022). SMARTEOLE Wind Farm Control open dataset. https://doi.org/10.5281/zenodo.7342466
20. Ding, Y. (2021). Turbine Upgrade Dataset. https://doi.org/10.5281/zenodo.5516556
21. Lee, G., Ding, Y., Xie, L., Genton, M. G. (2015). A kernel plus method for quantifying wind turbine performance upgrades. *Wind Energy* 18(7), 1207–1219. https://doi.org/10.1002/we.1755
22. Shin, Y. E., Ding, Y., Huang, J. Z. (2018). Covariate matching methods for testing and quantifying wind turbine upgrades. *The Annals of Applied Statistics* 12(2), 1271–1292. https://doi.org/10.1214/17-AOAS1109
23. Ding, Y., Kumar, N., Prakash, A., Kio, A. E., Liu, X., Liu, L., Li, Q. (2021). A case study of space-time performance comparison of wind turbines on a wind farm. *Renewable Energy* 171, 735–746. https://doi.org/10.1016/j.renene.2021.02.136 (arXiv:2005.08652)
24. Ding, Y., Sheng, S., Rodgers, M., Wind Energy Institute of Canada (2024). Datasets used in the paper of "Analysis of leading edge protection application on wind turbine performance through energy and power decomposition approaches". https://doi.org/10.5281/zenodo.11174960
25. Latiffianti, E., Ding, Y., Sheng, S., Williams, L., Morshedizadeh, M., Rodgers, M. (2022). Analysis of leading edge protection application on wind turbine performance through energy and power decomposition approaches. *Wind Energy* 25(7), 1203–1221. https://doi.org/10.1002/we.2722
26. Cambron, P., Lepvrier, R., Masson, C., Tahan, A., Pelletier, F. (2016). Power curve monitoring using weighted moving average control charts. *Renewable Energy* 94, 126–135. https://doi.org/10.1016/j.renene.2016.03.031 (read in the version included in the first author's doctoral thesis)
27. Mittelmeier, N., Blodau, T., Kühn, M. (2017). Monitoring offshore wind farm power performance with SCADA data and an advanced wake model. *Wind Energy Science* 2(1), 175–187. https://doi.org/10.5194/wes-2-175-2017
28. Aziz, U., Charbonnier, S., Bérenguer, C., Lebranchu, A., Prevost, F. (2022). A multi-turbine approach for improving performance of wind turbine power-based fault detection methods. *Energies* 15(8), 2806. https://doi.org/10.3390/en15082806
29. Waleszczyński, K. (2026). scada-fault-bench: an open benchmark for fault detection in wind and PV SCADA data, v0.1.0. https://doi.org/10.5281/zenodo.24164282
30. Faasen, C. J., Franck, P. A. L., Taris, A. M. H. W. (2014). *Handboek Risicozonering Windturbines*, version 3.1, appendix A, pp. A-8 and A-12. DNV GL for Rijksdienst voor Ondernemend Nederland. https://www.rvo.nl/sites/default/files/2014/09/Handboek%20Risicozonering%20Windturbines%20versie%20september%202014.pdf
31. Renewable Energy Systems (2026). Hill of Towie open source analysis, README of commit 8ae7b29. https://github.com/resgroup/hill-of-towie-open-source-analysis/blob/8ae7b29/README.md
32. Simley, E., Fleming, P., Girard, N., Alloin, L., Godefroy, E., Duc, T. (2021). Results from a wake-steering experiment at a commercial wind plant: investigating the wind speed dependence of wake-steering performance. *Wind Energy Science* 6, 1427–1453. https://doi.org/10.5194/wes-6-1427-2021
33. Malik, T. H., Bak, C. (2025). Full-scale wind turbine performance assessment: a customised, sensor-augmented aeroelastic modelling approach. *Wind Energy Science* 10, 269–291. https://doi.org/10.5194/wes-10-269-2025 (read: abstract, section 3.2.4 and the conclusion)
