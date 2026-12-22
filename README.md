# How many power declines could have been missed? Detection rates and model-based upper limits from open data of four wind farms

**English** · [日本語](README.ja.md)

> **Status:** an individual, non-peer-reviewed analysis. The declines are injected into real records by calculation. **This is not a report of finding blade damage, it is no evidence that there was none, and it is not an estimate of how often blades erode.** We had no verified record of whether, when and how badly a blade was damaged.

## Abstract
Many methods have been proposed for finding a loss of power in the operating data (SCADA, 10-minute values) of wind turbines. Open data sets, however, rarely tell which turbine was damaged, when and how badly, so it is unclear what can be said when nothing is found. We follow the practice of gravitational-wave and exoplanet searches: inject declines into the real records, measure how often the monitoring procedure finds them, and turn the number of alarms that really occurred into an upper limit on the rate of such declines.

- **What can be seen.** The procedure compares each turbine with the power expected from the others. On four open data sets (101 turbines), 65–90 % of the six-month windows had an alarm when a sudden 3 % decline of one turbine was injected at the start of the window. (Here and below, "3 %" lowers every row below 97 % of rated power by 3 %.) When the decline starts on a random day, lasts 365 days and counts only if it adds an alarm, it was found in 58–70 % of the watched time.
- **What can be excluded, under a model.** There were 9 alarms in 336 turbine-years; whether any of them was a real decline is unknown. Counting all of them as real, the one-sided 95 % upper limit on the rate of *the injected kind of decline* — sudden, 3 % relative to the other turbines, one turbine at a time, starting within the watched period and ending after 365 days — is **0.23 per turbine and year at the three onshore farms and 0.075 at all four farms**. These are the larger of two versions: a bound on the rate averaged with weights given by the time in which a decline would have been found (0.21 and 0.072; 68 % of that time at all four farms comes from the one offshore farm), and a bound on the mean of an exponential distribution from which each turbine's rate is drawn independently. The model takes the measured detection rates and the correction for simultaneous declines as exact, lets declines occur at a constant rate and independently (a Poisson process), assumes that, given the turbine and the onset day, whether a decline is detected does not depend on whether other declines are detected, and that each detected decline produces a separate alarm.
- **What cannot be seen.** A decline shared by all turbines is almost invisible to this procedure and is not covered by the limits. For slow declines only a reference value could be given (section 4.5).
- **Added later (section 4.8).** We applied a different, shorter procedure once to four additional wind farms. With a 5 % decline injected into one turbine, alarms occurred in 71 % of turbine–window pairs on average across farms (25–100 %, farms weighted equally), including pairs that already had an alarm. Without injection, the alarm rate was 6.5 %, exceeding the prespecified ceiling of 5 %. A separate recomputation failed the agreement criterion for China but left both decisions unchanged. In a separate wake-steering experiment at a fifth farm, the ratio of measured to expected power at one deliberately misaligned turbine was 3.0 % lower with the control on. At a sixth farm, where vortex generators had been added to the blades of one turbine, the primary test did not detect a gain, and in prespecified supplementary comparisons the answer depended on the prediction method and the period. These analyses do not validate the upper limits above.

## 1. Introduction
Roughened leading edges reduce power, but the loss has rarely been confirmed in operating data. A report of the IEA Wind task on blade erosion [1] states that the community still lacks a data set that relates erosion levels to the loss of power well enough for validation. The comparison of repaired and unrepaired turbines in the same report consists of two pairs; they disagreed (+2 % and −2 %), and the outcome was an estimate that ten pairs would be needed to find a 3 % change with more than 90 % probability [1, 2].

Other fields without a ground truth first measure what they could have seen and then report a null result as a limit. Gravitational-wave searches published upper limits on the rate of mergers from a period without detections [3]. Exoplanet searches inject artificial signals to measure their completeness [4]. Within wind energy, the number of bird and bat fatalities is bounded from the detection probability when no carcass is found [5]. We apply the same idea to the power of the turbines themselves. The idea is not new.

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
From a given day on, every row below 97 % of rated power is lowered by 1, 2, 3 or 5 % (1 % only in section 4.1). The 97 % is a computational boundary. Leaving the rows above it unchanged expresses the assumption that a slightly damaged turbine still reaches rated power in strong wind. "3 %" therefore means **3 % of the power produced below 97 % of rated**. The corresponding percentage loss of annual energy is usually smaller.

### 3.3 Any onset day
For each turbine and each month of the watched period (each quarter offshore) one day is drawn, the decline starts on that day, and the whole procedure is run. The decline **ends after 365 days**; the limits for a decline that lasts to the end of the record are given next to it. Durations in between, and shorter ones, were not calculated. Where the decline falls into the learning months, the regression is trained again on the lowered data. This includes, for a decline that lasts to the end of the record, the windows in which both the learning months and the judged months are lowered: because rows near rated power are left unchanged, their deviation is not exactly the same as before.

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

| Size of the decline (365 days) | Limit, three onshore farms | Limit, weighted average of four farms |
|---|---|---|
| 2 % | 0.33 | 0.150 |
| 3 % | 0.23 | 0.075 |
| 5 % | 0.19 | 0.060 |

Reading a row as "at least this size" assumes that larger declines are not harder to find. At these three sizes the share found did not fall with size at any farm, but it can at a single turbine: one at Penmanshiel had a 3 % decline found from some of the days drawn and a 5 % decline from none (its alarm merged with the one that was there anyway). Sizes in between were not checked.

### 4.5 Slow declines (reference value)
**The value in this section does not carry the same weight as the limits above.** Twelve-month periods three years apart were compared once per turbine. Of 101 turbines, 4 had an alarm in the newest pair of periods and 7 in the oldest. 87 and 91 turbines would have had an alarm if they had lost a further 1 % per year.

A turbine with a real but missed decline can be among those 87 or 91, so dividing by them is not safe. We therefore use two steps of 2.5 % each. First, the turbines that have no real decline and would not have had an alarm even with a further 1 % per year are at most as many as the turbines counted as not reaching the alarm even with that further decline (14 and 10); this bounds from below the probability that such a decline shows. Second, the turbines that did decline and would show it are at most as many as those with an alarm; this bounds from above the probability that a turbine declined.

The model behind it: every turbine is an independent case with the same probability *q* of having declined and the same probability of showing it; the two do not depend on each other; *q* is at most 0.5 (the number of turbines that actually declined can still exceed half); a decline larger than 1 % per year is not harder to see; and every alarm is counted as real. Under this model the upper limit for the probability that a turbine lost 1 % per year or more relative to the others between the two periods is about 13 % (newest pair) and 17 % (oldest pair) at the four farms. **For the three onshore farms alone (41 turbines) no limit results.** This is not a statement about how many of the 101 turbines did decline. The 95 % refers to all cases, including those in which no limit can be given; it does not hold separately for the cases in which a number results.

It remains a reference value because the model does not hold: turbines of one farm are judged on the same pair of years, events at one turbine can trigger alarms at others, and turbines differ in how well they can be watched. Only two periods are compared, so nothing is said about whether a turbine declined steadily in between.

### 4.6 When all turbines decline together
*Sections 4.6 and 4.7 are background from earlier steps of the same project. The tables behind sections 4.6–4.8 and 5 are not in this repository, so their figures cannot be checked here.*

If all turbines lose the same share, the expected power falls with them and almost nothing is seen. The turbine's own anemometer can serve as the yardstick instead (power at a given measured wind speed, compared with that of one year earlier). A reading that is 1 % too high then looks the same as a 2.3–2.6 % loss of below-rated power (three onshore farms, all readings shifted by calculation). Each of the three onshore farms had one farm-wide change of the wind-speed signal in its records (at Penmanshiel before the period used here). A comparison across such a change cannot be made this way.

### 4.7 Dated real events
Three kinds of dated events that are not damage were examined at Hill of Towie, each with a different comparison.

- **A control test switched on and off within the same days** (61 days). The misalignment is computed by the controller also while it is switched off, so the 10-minute rows with a command of 5 degrees or more were compared, on against off. The value is the sum of actual over the sum of expected energy with the control on, divided by the same ratio with it off, minus 1, over all rows of the turbines together; the one-sided p comes from swapping the on/off labels of 100-minute blocks. The gain of the seven turbines that were helped was clear (+9.6 %, 95 % interval +7.3 to +11.9 %); without the expected power it was +2.1 % and not clear, and whether the choice of rows contributes to the difference was not determined. The loss of the six turbines that were deliberately misaligned was weak evidence (−2.3 %, −4.4 to −0.1 %; p rose above 0.05 when either of two of the six turbines was left out). An on/off test favours the yardstick; it does not show how monitoring performs.
- **A blade retrofit carried out in two groups** (12 turbines finished first, 6 later). The power of each turbine was expected from the turbines of the other group, and the index *D* is half the difference between the mean deviations of the two groups. *D* was +1.8 % in the winter in which only the first group was finished and +0.7 % a year later, when both were; a decrease could not be shown (p = 0.095), and the first winter's result was no longer significant when either of two turbines was left out. 135 of the 151 days of the first winter belong to a period that the publisher of the data leaves out because of frequent curtailment, and the comparison replaced the one first planned, for which only two turbines could be measured. It cannot be said that the retrofit was seen.
- **An adjustment of the pitch settings at nine turbines** (difference between the median deviations of the nine and of the other twelve turbines). It was +1.2 % in the summer of 2024 and −1.3 % in the summer of 2025. The line is a threshold made from years without such a change. The first value was undecided; the second was beyond the threshold, but not when any one of four turbines was left out.

### 4.8 Added later: six farms not used before
*Added after the first publication of 2026-12-21. The tables and the code behind this section are not in this repository. This analysis does not test the 42-month procedure, does not validate the limits of section 4.4, and does not enter them.*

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

## 5. What a conclusive test would need
If the order of repairs can be chosen, a planned comparison becomes possible. To estimate what it could show, gains were injected into records of two onshore farms, in periods without any repair: 7 or 8 **randomly chosen** turbines gain at the same time, the others serve as the comparison, 12 months before are compared with 12 months after, and the regression learns from the 12 months before that. A gain counts as detected if swapping the labels of repaired and waiting turbines (999 times) gives a one-sided p of 0.05 or less. Pooled over four starting times (120 random assignments in all), the gain detected in 80 % of the assignments was 1.47 % of below-rated power at Hill of Towie and 1.06 % at Penmanshiel; for single starting times it ranged from 0.77 to 2.50 %. Without any gain, 1.7–4.2 % of the assignments were counted as detected. The periods overlap, so there are only one or two independent periods per farm, and this is no guarantee for another period or farm. If neighbouring turbines were chosen instead of random ones, 14–16 % of the cases without any gain looked like one. Nothing of this has been tested on real repairs.

For a single turbine, an open tool gives an earlier example from the same Kelmarsh data [10]: with five comparison turbines and one year of records before the change, its description reports a +3 % gain found with 90 % power after about 9 weeks, +2 % with 80 % power after about 23 weeks, and +1 % out of reach, with a wide spread between turbines. The present section is about several turbines assigned at random.

## 6. Limitations
- **The detection rates used for the upper limits were measured with injected declines.** Artificial and real damage are not the same. In bearing diagnosis, training on artificial damage gave 75.0 % accuracy on real damage, against 98.3 % when training and testing both used real damage (the splits differ too, so not all of the gap is due to the kind of damage) [11]. In software testing, 73 % of 357 real faults were coupled to artificial ones [12].
- The limits only cover sudden declines of a single turbine, relative to the others, that start within the watched period and last 365 days (or to the end of the record, in the second column of the table). Shared declines, declines already present, other durations, and anything during stops or curtailment are not covered.
- The limits come from four farms, and two of them share owner and manufacturer. They are for these farms and periods, and within the model of section 3.5: for the three onshore farms together, for the weighted average of four, and for each farm alone with much wider limits. They do not apply to other farms.
- The procedure and its thresholds were chosen while looking at the results of the onshore farms, and the number of alarms was known before the limits were computed. What had not been seen was the detection rate for declines that start at any time. The counting rule was corrected after the results were known (section 7).
- Whether the alarms were real or false is unknown.
- Offshore, one of the filters depends on power being below 85 % of rated. Rows that meet this condition only because of the injected decline were left in; the filter was not applied again.
- The procedure of section 3.1 has not yet been applied, unchanged, to a farm outside the four of section 2 (section 4.8 used a different, shorter procedure). On 23 December 2026 we found one unused public data set, from five turbines in Canada, that may hold the 42 months of records it needs [24]. We have not downloaded the measurements and do not know whether their length and variables are sufficient. While checking dates in a related paper [25], we saw some of the changes in power reported after leading-edge protection was applied in 2016. We reserve this data set for testing a procedure that has been fixed beforehand.

## 7. Reproducing this
```
results/   tables behind sections 4.1-4.5 (CSV and JSON), described in DATA.md
figures/   figures
code/      the scripts as they were run (file names and comments in Japanese), see code/README.md
make/      raw outputs -> tables -> figures -> text; the numbers of sections 4.1-4.5 are filled in from summary.json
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
