# How many power declines could have been missed? Detection rates and model-based upper limits from open data of four wind farms

**English** · [日本語](README.ja.md)

> **Status:** an individual, non-peer-reviewed analysis. The declines are injected into real records by calculation. **This is not a report of finding blade damage, it is no evidence that there was none, and it is not an estimate of how often blades erode.** We had no verified record of whether, when and how badly a blade was damaged.

## Abstract
Many methods have been proposed for finding a loss of power in the operating data (SCADA, 10-minute values) of wind turbines. Open data sets, however, rarely tell which turbine was damaged, when and how badly, so it is unclear what can be said when nothing is found. We follow the practice of gravitational-wave and exoplanet searches: inject declines into the real records, measure how often the monitoring procedure finds them, and turn the number of alarms that really occurred into an upper limit on the rate of such declines.

- **What can be seen.** The procedure compares each turbine with the power expected from the others. On four open data sets (101 turbines), {{100*window_alarm_min|.0f}}–{{100*window_alarm_max|.0f}} % of the six-month windows had an alarm when a sudden 3 % decline of one turbine was injected at the start of the window. (Here and below, "3 %" lowers every row below 97 % of rated power by 3 %.) When the decline starts on a random day, lasts 365 days and counts only if it adds an alarm, it was found in {{100*found_min|.0f}}–{{100*found_max|.0f}} % of the watched time.
- **What can be excluded, under a model.** There were {{watched/alarms_total|d}} alarms in {{watched/total|.0f}} turbine-years; whether any of them was a real decline is unknown. Counting all of them as real, the one-sided 95 % upper limit on the rate of *the injected kind of decline* — sudden, 3 % relative to the other turbines, one turbine at a time, starting within the watched period and ending after 365 days — is **{{main/onshore|.2f}} per turbine and year at the three onshore farms and {{main/all|.3f}} at all four farms**. These are the larger of two versions: a bound on the rate averaged with weights given by the time in which a decline would have been found ({{sizes/3%/limits/onshore/limit_same_rate|.2f}} and {{sizes/3%/limits/all/limit_same_rate|.3f}}; {{100*offshore_weight|.0f}} % of that time at all four farms comes from the one offshore farm), and a bound on the mean of rates that vary between turbines. The model takes the measured detection rates and the correction for simultaneous declines as exact, lets declines occur at a constant rate and independently (a Poisson process), assumes that whether a decline is detected does not depend on the other declines, and that each detected decline produces a separate alarm.
- **What cannot be seen.** A decline shared by all turbines is almost invisible to this procedure and is not covered by the limits. For slow declines only a reference value could be given (section 4.5).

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

*Example.* At Kelmarsh a decline of 365 days starts on 15 January 2022 and has ended on 15 January 2023. The windows that start in October 2021 and January 2022 contain its first day. For the windows that start in April, July and October 2022 and January 2023 its first day lies in the learning months, so the regression is trained on partly lowered data. If the windows of January and April 2022 now have an alarm and there was none before, that is one new merged alarm, and the decline is found. If the turbine already had an alarm in July 2022 without the decline, the three windows merge into one, the number stays at one, and the decline is not found. After its end the decline is still in the learning months of the windows that start from April 2023 to January 2024; it can then hide an alarm that was there before. For turbines that had an alarm, these windows are therefore calculated again too.

### 3.4 Blinded injections
In four copies of the records, each turbine received a 3 % decline with a probability of 1/4, on a random day. **These declines last to the end of the record.** The answers were sealed, the unchanged procedure was run, and only then were the two compared. A decline counts as found if the number of merged alarms of the turbine, over all its windows, is larger than in the same copy with only this turbine's decline removed. Because other turbines decline at the same time, the test also shows how many detections are lost when the "one turbine at a time" assumption fails. The pass criterion, fixed before the calculation, was a difference of at most 10 points from the expected share. What counts as found was changed after the results were known (section 7); the test passed under both definitions.

### 3.5 Upper limits
Every alarm is counted as **possibly real**, whatever its cause. For turbine *i* let *S<sub>i</sub>* be the time, in years, represented by the onset days from which the injected decline was found, multiplied by the factor *r* measured in section 3.4 (found together / found alone; at most 1). We call the sum *E* = Σ *S<sub>i</sub>* the *sensitive turbine-years*. Let declines occur at each turbine as a Poisson process with a constant rate of λ per year. Then the number of alarms they cause is Poisson distributed with mean λ*E*. With *k* alarms observed, the upper limit is the λ for which

P( Poisson(λ*E*) ≤ *k* ) = 0.05,

that is, the rate above which so few alarms would occur with a probability of less than 5 %. In a second version each turbine has its own constant rate, drawn from an exponential distribution with mean λ; the limit then applies to that mean. The number of found declines of turbine *i* is then geometric, P(*n*) = (1 − *u<sub>i</sub>*) *u<sub>i</sub>*<sup>*n*</sup> with *u<sub>i</sub>* = λ*S<sub>i</sub>* / (1 + λ*S<sub>i</sub>*), and the limit is the λ for which their sum is at most *k* with probability 0.05.

The first version also bounds the rate averaged over the turbines with *S<sub>i</sub>* as weights, Σ λ<sub>i</sub>*S<sub>i</sub>* / Σ *S<sub>i</sub>*, if every turbine has its own fixed rate λ<sub>i</sub>; the second bounds the mean of the exponential distribution, not the average of the 101 turbines. **We report the larger of the two**, which is therefore also a conservative bound on the weighted average.

**The 95 % holds within these conditions:** the detection rates and the factor *r* are exactly as measured; *r*, which was measured for declines that last to the end of the record, also applies to declines of 365 days; declines occur at a constant rate and independently, within a turbine and between turbines; given the turbine and the onset day, whether a decline is detected does not depend on whether other declines are detected, and simultaneous declines act only through the constant factor *r* (the blinded test of section 3.4 checks the average factor, not this independence); and each detected decline produces a separate alarm. Section 4.4 also gives values with some of these conditions relaxed.

## 4. Results
### 4.1 Windows with an alarm, by size of the decline
![Windows with an alarm by size](figures/fig1_detection_by_size.png)

| Decline injected at the start of the window | Hill of Towie | Penmanshiel | Kelmarsh | Princess Amalia |
|---|---|---|---|---|
| none | {{detection_from_window_start/Hill/alarms/0%}}/{{detection_from_window_start/Hill/judged}} | {{detection_from_window_start/Pen/alarms/0%}}/{{detection_from_window_start/Pen/judged}} | {{detection_from_window_start/Kel/alarms/0%}}/{{detection_from_window_start/Kel/judged}} | {{detection_from_window_start/Ama/alarms/0%}}/{{detection_from_window_start/Ama/judged}} |
| 1 % | {{detection_from_window_start/Hill/alarms/1%}} | {{detection_from_window_start/Pen/alarms/1%}} | {{detection_from_window_start/Kel/alarms/1%}} | {{detection_from_window_start/Ama/alarms/1%}} |
| 2 % | {{detection_from_window_start/Hill/alarms/2%}} | {{detection_from_window_start/Pen/alarms/2%}} | {{detection_from_window_start/Kel/alarms/2%}} | {{detection_from_window_start/Ama/alarms/2%}} |
| 3 % | {{detection_from_window_start/Hill/alarms/3%}} | {{detection_from_window_start/Pen/alarms/3%}} | {{detection_from_window_start/Kel/alarms/3%}} | {{detection_from_window_start/Ama/alarms/3%}} |
| 5 % | {{detection_from_window_start/Hill/alarms/5%}} | {{detection_from_window_start/Pen/alarms/5%}} | {{detection_from_window_start/Kel/alarms/5%}} | {{detection_from_window_start/Ama/alarms/5%}} |

Entries are windows with an alarm. **This is a different count from section 4.2:** here the decline starts with the window and every window with an alarm counts, also one that had an alarm anyway. The difference between the two sections is therefore not only an effect of the onset day. Neighbouring windows overlap, so the number of independent trials is smaller than the number of windows.

### 4.2 Any onset day
![Found by onset](figures/fig2_found_by_onset.png)

A 3 % decline of 365 days is found in {{100*sizes/3%/found_share/Hill|.0f}} % of the watched time at Hill of Towie, {{100*sizes/3%/found_share/Pen|.0f}} % at Penmanshiel, {{100*sizes/3%/found_share/Kel|.0f}} % at Kelmarsh and {{100*sizes/3%/found_share/Ama|.0f}} % at Princess Amalia. Declines that start in the last six months of the watched period are found less often, because the decline is diluted until six months of data have accumulated. At the eight turbines that had an alarm anyway, an injected decline is also found less often: its alarm may merge with the existing one, or the existing one may disappear.

### 4.3 Blinded injections
Of the 404 turbine records in the four copies, {{blinded/declines|d}} received a decline (3 %, lasting to the end of the record). {{blinded/found|d}} of them were found ({{100*blinded/found_share|.0f}} %; {{100*blinded/expected_share|.0f}} % expected from the detection rates of such declines), which is within the ±10 points allowed before the calculation. With the definition fixed before the calculation, 67 were found against 72.6 expected (−5.5 points), also a pass. With each decline injected alone, {{blinded/found_if_alone|d}} were found: {{blinded/found_both_ways|d}} in both cases, {{blinded/lost_together|d}} only alone and {{blinded/gained_together|d}} only together. Simultaneous declines of other turbines thus change the number found by a factor of {{blinded/ratio|.2f}}. This factor rests on few cases. It was measured for 3 % declines at a quarter of the turbines, not for other sizes or frequencies, and not for declines that end after 365 days.

### 4.4 Upper limit for sudden declines
![Upper limits](figures/fig3_upper_limits.png)

| Sudden 3 % declines of 365 days | Alarms | Watched turbine-years | Found (before the factor) | Sensitive turbine-years (after the factor) | Alarms / sensitive years | Limit, fixed rates (weighted average) | Limit, varying rates (mean) | **One-sided 95 % upper limit of the model, the larger (per turbine and year)** |
|---|---|---|---|---|---|---|---|---|
| **Three onshore farms** | {{sizes/3%/limits/onshore/alarms|d}} | {{watched/total_onshore|.1f}} | {{100*sizes/3%/found_share_pooled/onshore|.0f}} % | {{sizes/3%/limits/onshore/sensitive_turbine_years|.1f}} | {{sizes/3%/limits/onshore/point_value|.3f}} | **{{sizes/3%/limits/onshore/limit|.2f}}** |
| **Four farms, weighted average** | {{sizes/3%/limits/all/alarms|d}} | {{watched/total|.1f}} | {{100*sizes/3%/found_share_pooled/all|.0f}} % | {{sizes/3%/limits/all/sensitive_turbine_years|.1f}} | {{sizes/3%/limits/all/point_value|.3f}} | **{{sizes/3%/limits/all/limit|.3f}}** |
| Hill of Towie | {{sizes/3%/limits/Hill/alarms|d}} | {{watched/turbine_years/Hill|.1f}} | {{100*sizes/3%/found_share/Hill|.0f}} % | {{sizes/3%/limits/Hill/sensitive_turbine_years|.1f}} | {{sizes/3%/limits/Hill/point_value|.3f}} | {{sizes/3%/limits/Hill/limit|.2f}} |
| Penmanshiel | {{sizes/3%/limits/Pen/alarms|d}} | {{watched/turbine_years/Pen|.1f}} | {{100*sizes/3%/found_share/Pen|.0f}} % | {{sizes/3%/limits/Pen/sensitive_turbine_years|.1f}} | {{sizes/3%/limits/Pen/point_value|.3f}} | {{sizes/3%/limits/Pen/limit|.2f}} |
| Kelmarsh | {{sizes/3%/limits/Kel/alarms|d}} | {{watched/turbine_years/Kel|.1f}} | {{100*sizes/3%/found_share/Kel|.0f}} % | {{sizes/3%/limits/Kel/sensitive_turbine_years|.1f}} | {{sizes/3%/limits/Kel/point_value|.3f}} | {{sizes/3%/limits/Kel/limit|.2f}} |
| Princess Amalia (offshore) | {{sizes/3%/limits/Ama/alarms|d}} | {{watched/turbine_years/Ama|.1f}} | {{100*sizes/3%/found_share/Ama|.0f}} % | {{sizes/3%/limits/Ama/sensitive_turbine_years|.1f}} | {{sizes/3%/limits/Ama/point_value|.3f}} | {{sizes/3%/limits/Ama/limit|.3f}} |

For example, {{watched/total|.1f}} watched turbine-years × the share found × {{blinded/ratio|.3f}} gives {{sizes/3%/limits/all/sensitive_turbine_years|.1f}} sensitive turbine-years, and with {{watched/alarms_total|d}} alarms the larger of the two versions of section 3.5 gives {{sizes/3%/limits/all/limit|.3f}}.

**At all four farms, {{100*offshore_weight|.0f}} % of the sensitive turbine-years come from the offshore farm.** Alarms per sensitive turbine-year are more than ten times higher onshore, which does not fit a model in which the number of alarms is proportional to the sensitive time. Whether this reflects different rates of real declines or different rates of false alarms cannot be told apart. Use the onshore figure when speaking about onshore turbines. At {{never_found_total|d}} of the 101 turbines ({{sizes/3%/turbines_never_found/Ama|d}} offshore, {{never_found_onshore|d}} onshore) a 3 % decline was not found from any of the days drawn; the limits say nothing about these turbines.

**Under other conditions**

| | Main | Decline lasts to the end of the record | Detection rates and factor resampled (sensitivity analysis) | However many declines a turbine has, only one alarm | Counting rule fixed before the calculation (not corrected) |
|---|---|---|---|---|---|
| Three onshore farms | {{main/onshore|.2f}} | {{sizes/3%/lasting_to_end_of_record/limits/onshore/limit|.2f}} | {{sizes/3%/sensitivity/onshore/uncertain_detection|.2f}} | {{sizes/3%/sensitivity/onshore/one_alarm_per_turbine|.2f}} | {{as_planned/main/onshore|.2f}} |
| Four farms, weighted average | {{main/all|.3f}} | {{sizes/3%/lasting_to_end_of_record/limits/all/limit|.3f}} | {{sizes/3%/sensitivity/all/uncertain_detection|.3f}} | {{sizes/3%/sensitivity/all/one_alarm_per_turbine|.3f}} | {{as_planned/main/all|.3f}} |

- *Only one alarm*: the detection rate of each decline stays as measured, but all detected declines of a turbine merge into one alarm. The limit is then calculated from the number of turbines with an alarm. The case in which overlapping declines change the detection rate itself was not calculated.
- The last column uses the original counting rule. It counted detections that merely extended an existing alarm, let the injected declines go on without an end, and, once they ended, would have overlooked that they can hide an existing alarm. All of this was corrected after the results were known; the first two corrections loosened the limit, the later ones left it unchanged or changed it as shown in section 7.
- A real decline that was missed lowers the record into which we inject, which may make an injected decline easier to find for a while. If the 12 months after a missed decline are treated as not watched, an approximate formula first falls below 5 % at {{sizes/3%/sensitivity/onshore/missed_declines_approximation/first_below_5_percent|.2f}} (onshore) and {{sizes/3%/sensitivity/all/missed_declines_approximation/first_below_5_percent|.3f}} (four farms). The formula loses its meaning at rates of several declines per year, so these are indications, not limits.

| Size of the decline (365 days) | Limit, three onshore farms | Limit, weighted average of four farms |
|---|---|---|
| 2 % | {{sizes/2%/limits/onshore/limit|.2f}} | {{sizes/2%/limits/all/limit|.3f}} |
| 3 % | {{sizes/3%/limits/onshore/limit|.2f}} | {{sizes/3%/limits/all/limit|.3f}} |
| 5 % | {{sizes/5%/limits/onshore/limit|.2f}} | {{sizes/5%/limits/all/limit|.3f}} |

Reading a row as "at least this size" assumes that larger declines are not harder to find. At these three sizes the share found did not fall with size at any farm, but it can at a single turbine: one at Penmanshiel had a 3 % decline found from some of the days drawn and a 5 % decline from none (its alarm merged with the one that was there anyway). Sizes in between were not checked.

### 4.5 Slow declines (reference value)
**The value in this section does not carry the same weight as the limits above.** Twelve-month periods three years apart were compared once per turbine. Of 101 turbines, {{slow/newest_pair/turbines_with_alarm|d}} had an alarm in the newest pair of periods and {{slow/oldest_pair/turbines_with_alarm|d}} in the oldest. {{slow/newest_pair/rates/1%/watched|d}} and {{slow/oldest_pair/rates/1%/watched|d}} turbines would have had an alarm if they had lost a further 1 % per year.

A turbine with a real but missed decline can be among those {{slow/newest_pair/rates/1%/watched|d}} or {{slow/oldest_pair/rates/1%/watched|d}}, so dividing by them is not safe. We therefore use two steps of 2.5 % each. First, the turbines that have no real decline and would not have had an alarm even with a further 1 % per year are at most as many as the turbines counted as not reaching the alarm even with that further decline ({{slow/newest_pair/turbines_minus_watched|d}} and {{slow/oldest_pair/turbines_minus_watched|d}}); this bounds from below the probability that such a decline shows. Second, the turbines that did decline and would show it are at most as many as those with an alarm; this bounds from above the probability that a turbine declined.

The model behind it: every turbine is an independent case with the same probability *q* of having declined and the same probability of showing it; the two do not depend on each other; *q* is at most 0.5 (the number of turbines that actually declined can still exceed half); a decline larger than 1 % per year is not harder to see; and every alarm is counted as real. Under this model the upper limit for the probability that a turbine lost 1 % per year or more relative to the others between the two periods is about {{100*slow/newest_pair/rates/1%/two_step_limit/all|.0f}} % (newest pair) and {{100*slow/oldest_pair/rates/1%/two_step_limit/all|.0f}} % (oldest pair) at the four farms. **For the three onshore farms alone ({{slow/oldest_pair/turbines_onshore|d}} turbines) no limit results.** This is not a statement about how many of the 101 turbines did decline. The 95 % refers to all cases, including those in which no limit can be given; it does not hold separately for the cases in which a number results.

It remains a reference value because the model does not hold: turbines of one farm are judged on the same pair of years, events at one turbine can trigger alarms at others, and turbines differ in how well they can be watched. Only two periods are compared, so nothing is said about whether a turbine declined steadily in between.

### 4.6 When all turbines decline together
*Background from earlier steps of the same project. The tables behind sections 4.6, 4.7 and 5 are not in this repository, so these figures cannot be checked here.*

If all turbines lose the same share, the expected power falls with them and almost nothing is seen. The turbine's own anemometer can serve as the yardstick instead (power at a given measured wind speed, compared with that of one year earlier). A reading that is 1 % too high then looks the same as a 2.3–2.6 % loss of below-rated power (three onshore farms, all readings shifted by calculation). Each of the three onshore farms had one farm-wide change of the wind-speed signal in its records (at Penmanshiel before the period used here). A comparison across such a change cannot be made this way.

### 4.7 Dated real events
Three kinds of dated events that are not damage were examined at Hill of Towie, each with a different comparison.

- **A control test switched on and off within the same days** (61 days). The misalignment is computed by the controller also while it is switched off, so the 10-minute rows with a command of 5 degrees or more were compared, on against off. The value is the sum of actual over the sum of expected energy with the control on, divided by the same ratio with it off, minus 1, over all rows of the turbines together; the one-sided p comes from swapping the on/off labels of 100-minute blocks. The gain of the seven turbines that were helped was clear (+9.6 %, 95 % interval +7.3 to +11.9 %); without the expected power it was +2.1 % and not clear, and whether the choice of rows contributes to the difference was not determined. The loss of the six turbines that were deliberately misaligned was weak evidence (−2.3 %, −4.4 to −0.1 %; p rose above 0.05 when either of two of the six turbines was left out). An on/off test favours the yardstick; it does not show how monitoring performs.
- **A blade retrofit carried out in two groups** (12 turbines finished first, 6 later). The power of each turbine was expected from the turbines of the other group, and the index *D* is half the difference between the mean deviations of the two groups. *D* was +1.8 % in the winter in which only the first group was finished and +0.7 % a year later, when both were; a decrease could not be shown (p = 0.095), and the first winter's result was no longer significant when either of two turbines was left out. 135 of the 151 days of the first winter belong to a period that the publisher of the data leaves out because of frequent curtailment, and the comparison replaced the one first planned, for which only two turbines could be measured. It cannot be said that the retrofit was seen.
- **An adjustment of the pitch settings at nine turbines** (difference between the median deviations of the nine and of the other twelve turbines). It was +1.2 % in the summer of 2024 and −1.3 % in the summer of 2025. The line is a threshold made from years without such a change. The first value was undecided; the second was beyond the threshold, but not when any one of four turbines was left out.

## 5. What a conclusive test would need
If the order of repairs can be chosen, a planned comparison becomes possible. To estimate what it could show, gains were injected into records of two onshore farms, in periods without any repair: 7 or 8 **randomly chosen** turbines gain at the same time, the others serve as the comparison, 12 months before are compared with 12 months after, and the regression learns from the 12 months before that. A gain counts as detected if swapping the labels of repaired and waiting turbines (999 times) gives a one-sided p of 0.05 or less. Pooled over four starting times (120 random assignments in all), the gain detected in 80 % of the assignments was 1.47 % of below-rated power at Hill of Towie and 1.06 % at Penmanshiel; for single starting times it ranged from 0.77 to 2.50 %. Without any gain, 1.7–4.2 % of the assignments were counted as detected. The periods overlap, so there are only one or two independent periods per farm, and this is no guarantee for another period or farm. If neighbouring turbines were chosen instead of random ones, 14–16 % of the cases without any gain looked like one. Nothing of this has been tested on real repairs.

For a single turbine, an open tool gives an earlier example from the same Kelmarsh data [10]: with five comparison turbines and one year of records before the change, its description reports a +3 % gain found with 90 % power after about 9 weeks, +2 % with 80 % power after about 23 weeks, and +1 % out of reach, with a wide spread between turbines. The present section is about several turbines assigned at random.

## 6. Limitations
- **The declines are injected.** Artificial and real damage are not the same. In bearing diagnosis, training on artificial damage gave 75.0 % accuracy on real damage, against 98.3 % when training and testing both used real damage (the splits differ too, so not all of the gap is due to the kind of damage) [11]. In software testing, 73 % of 357 real faults were coupled to artificial ones [12].
- The limits only cover sudden declines of a single turbine, relative to the others, that start within the watched period and last 365 days (or to the end of the record, in the second column of the table). Shared declines, declines already present, other durations, and anything during stops or curtailment are not covered.
- There are four farms, and two of them share owner and manufacturer. The limits are for these farms and periods, and within the model of section 3.5: for the three onshore farms together, for the weighted average of four, and for each farm alone with much wider limits. They do not apply to other farms.
- The procedure and its thresholds were chosen while looking at the results of the onshore farms, and the number of alarms was known before the limits were computed. What had not been seen was the detection rate for declines that start at any time. The counting rule was corrected after the results were known (section 7).
- Whether the alarms were real or false is unknown.
- Offshore, one of the filters depends on power being below 85 % of rated. Rows that meet this condition only because of the injected decline were left in; the filter was not applied again.

## 7. Reproducing this
```
results/   tables behind sections 4.1-4.5 (CSV and JSON), described in DATA.md
figures/   figures
code/      the scripts as they were run (file names and comments in Japanese), see code/README.md
make/      raw outputs -> tables -> figures -> text; the numbers of sections 4.1-4.5 are filled in from summary.json
```
`python -I make/figures.py` and `python -I make/build.py` rebuild the figures and the text. [code/README.md](code/README.md) describes how to repeat the analysis from the prepared arrays, including the blinded test with the same hidden declines, and lists the scripts that prepare those arrays from the published data. The whole chain has not been run on another machine.

The counting rules and the pass criterion were written down and fingerprinted (SHA-256) before the calculation. **After the calculation, three reviews and our own checks found errors in the counting rule, and the main result uses the corrected rule.** Corrected were: what counts as found (here and in the blinded test), the end of the declines, which windows have to be calculated again, and the bound for slow declines, whose first two versions fell short of 95 % in simulated cases. The original values are kept in section 4.4 and under `as_planned` in `results/summary.json`. The limits, the blinded test and the tables behind them were recounted with separately written code. Of the regressions trained on contaminated data, a random sample was repeated, not all of them. Such a recount shows that the rule was carried out as written, not that the rule is right; it had missed both errors about the windows. For a random sample the declines were therefore also put into the records themselves and all windows were calculated, without selecting any ({{brute_force/same|d}} of {{brute_force/cases|d}} cases gave the same answer). During the first calculation the run stopped once because of an error in the parallel processing; only that part was changed, before the answers were opened.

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
