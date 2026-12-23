"""The table of dated real events (section 4.9). The rows are written here once; results/real_events.csv and the tables of README.md and README.ja.md are made from them.
Usage: python -I make/events.py          (writes results/real_events.csv)
       python -I make/events.py icing <raw results folder>   (writes results/icing_events.csv, the 31 events of row 11)
       python -I make/events.py check    (only tells whether the CSV is up to date and whether every script named is in code/)
Times are UTC unless noted. date_role tells what start and end refer to; evaluation_periods lists the periods that were compared. Values are per cent; the text of sections 4.7 and 4.8 describes how they were calculated.
"""
import csv
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, ICE = os.path.join(HERE, "results", "real_events.csv"), os.path.join(HERE, "results", "icing_events.csv")
HOT, HOT26, PEN, AMA = "https://doi.org/10.5281/zenodo.20204946", "https://doi.org/10.5281/zenodo.25017004", "https://doi.org/10.5281/zenodo.16807304", "https://doi.org/10.82135/tno-1036183"
SMV, PAIR = "https://doi.org/10.5281/zenodo.7342466", "https://doi.org/10.5281/zenodo.5516556"
RES = "https://github.com/resgroup/hill-of-towie-open-source-analysis/blob/8ae7b29/README.md"
HEAD = ["id", "farm", "data", "event", "turbines", "compared_with", "start", "end", "date_role", "evaluation_periods", "source_of_dates", "published_change", "published_in", "comparison", "value", "interval", "interval_level", "p_one_sided", "answer", "fixed_before_results", "scripts", "caution"]

# one dictionary per comparison; the keys en and ja hold the cells of the two README tables: event, comparison, value, answer, published, caution
ROWS = [
 dict(id=1, farm="Hill of Towie", data=HOT26, event="wake-steering control toggled every 50 minutes; turbines downstream (expected gain)",
      turbines="T04 T05 T07 T11 T12 T14 T19", compared_with="T01 T06 T09 T13 T17 T18 T20 (not under the control)", start="2026-02-04 00:00", end="2026-05-01 00:00",
      date_role="evaluation period chosen within the campaign, end excluded", evaluation_periods="the same, 86 calendar days, with rows that met the conditions on 61 of them; 10-minute timestamps mark the end of the interval",
      source_of_dates="toggle calculated from the UTC time as in the publisher's code; publisher's settings file HOT_dynamic_yaw.yaml (campaign from 2026-01-07 13:00)",
      published_change="+1.32 (sigma 0.54), net of both turbines of a pair, from January on", published_in=RES,
      comparison="on against off, 10-minute rows with a command of 5 degrees or more; expected power from a regression on 2025-01-01 to 2025-10-27; pairs, misaligned turbine > turbine downstream: T02>T05 T03>T04 T03>T07 T05>T04 T11>T12 T11>T14 T14>T11 T21>T19",
      value="+9.6", interval="+7.3 to +11.9", interval_level="95", p_one_sided="0.0002", answer="yes",
      fixed_before_results="yes; the January part of the campaign (+9.8) had been seen before",
      scripts="198 199 200 201 202 203 204 205", caution="without the expected power +2.1 (p 0.23); an on/off test favours the method and does not show how monitoring performs",
      en=("Control test, on/off every 50 min: 7 turbines downstream (Hill of Towie, Feb–Apr 2026)", "On against off", "+9.6 % (95 %: +7.3 to +11.9)", "**Yes**", "+1.32 % net of both turbines of a pair [31]", "+2.1 % without the expected power"),
      ja=("制御の試験・50 分ごとの入り切り：風下の 7 基（Hill of Towie・2026 年 2〜4 月）", "入と切の比べ", "+9.6%（95%：+7.3〜+11.9）", "**はい**", "組の 2 基を合わせた正味で +1.32% [31]", "見込みを使わないと +2.1%")),
 dict(id=2, farm="Hill of Towie", data=HOT26, event="the same test; turbines deliberately misaligned (expected loss)",
      turbines="T02 T03 T05 T11 T14 T21", compared_with="as in 1", start="2026-02-04 00:00", end="2026-05-01 00:00", date_role="as in 1", evaluation_periods="as in 1", source_of_dates="as in 1; steering table controller_config/wake-steering-lookup.csv",
      published_change="as in 1", published_in=RES, comparison="as in 1", value="-2.3", interval="-4.4 to -0.1", interval_level="95", p_one_sided="0.024", answer="yes, but weak",
      fixed_before_results="yes; as in 1", scripts="198 199 200 201 202 203 204 205",
      caution="p above 0.05 when T03 or T11 is left out, or with the publisher's three comparison turbines; the same count gave -1.8 (p 0.005) in 2021, when there was no test",
      en=("The same test: 6 turbines deliberately misaligned", "On against off", "−2.3 % (95 %: −4.4 to −0.1)", "Yes, but weak", "as above", "Not significant when T03 or T11 is left out; the same count gave −1.8 % (p = 0.005) in 2021, when there was no test"),
      ja=("同じ試験：わざと向きをずらした 6 基", "入と切の比べ", "−2.3%（95%：−4.4〜−0.1）", "はい、ただし弱い", "同上", "T03 か T11 を除くと有意でない。試験の無かった 2021 年にも −1.8%（p = 0.005）")),
 dict(id=3, farm="SMARTEOLE (France)", data=SMV, event="wake-steering control toggled every hour; turbine deliberately misaligned (expected loss)",
      turbines="SMV6", compared_with="SMV1 SMV2 SMV3 SMV7", start="2020-02-17 16:30", end="2020-05-24 23:59",
      date_role="period of the published records (time zone not stated; clock as in the files)", evaluation_periods="hours of that period in which the wind calls for a command of 5 degrees or more, on 34 days",
      source_of_dates="on in the odd hours counted from 2020-02-17 00:00; SMARTEOLE_WakeSteering_ControlLog_1minData.csv (time zone not stated by the publisher)",
      published_change="loss of up to about 5, depending on the wind direction", published_in="https://doi.org/10.5194/wes-6-1427-2021",
      comparison="on against off by the hour, winds for which the command is 5 degrees or more; expected power learned from the off hours of the same period",
      value="-3.0", interval="-4.6 to -1.7", interval_level="95", p_one_sided="0.0006", answer="yes",
      fixed_before_results="yes; the off hours had been used to choose the method", scripts="227 228 229 231 235",
      caution="p and interval leave out the uncertainty of the learned expectation; one turbine, one spring; without the expected power -2.3 (p 0.30)",
      en=("Control test, on/off every hour: 1 turbine deliberately misaligned (SMV6, France, Feb–May 2020)", "On against off", "−3.0 % (95 %: −4.6 to −1.7)", "**Yes**", "Loss of up to about 5 %, by wind direction [32]", "−2.3 % (p = 0.30) without the expected power"),
      ja=("制御の試験・1 時間ごとの入り切り：わざと向きをずらした 1 基（フランス SMV6・2020 年 2〜5 月）", "入と切の比べ", "−3.0%（95%：−4.6〜−1.7）", "**はい**", "損は風向きごとに最大で約 5% [32]", "見込みを使わないと −2.3%（p = 0.30）")),
 dict(id=4, farm="SMARTEOLE (France)", data=SMV, event="the same test; turbine downstream (expected gain)", turbines="SMV5", compared_with="as in 3", start="2020-02-17 16:30", end="2020-05-24 23:59",
      date_role="as in 3 (time zone not stated; clock as in the files)", evaluation_periods="as in 3, wind directions below 220 degrees only", source_of_dates="as in 3", published_change="wake loss of the two turbines together reduced by 5.6 (95 % interval -0.4 to 11.2)", published_in="https://doi.org/10.5194/wes-6-1427-2021",
      comparison="as in 3, and only wind directions below 220 degrees (chosen from the off hours)", value="+12.1", interval="+5.2 to +18.2", interval_level="95", p_one_sided="0.0002", answer="yes, but weak",
      fixed_before_results="yes; as in 3", scripts="227 228 229 231 235", caution="p 0.057 (+10.1) when possibly curtailed rows and rows with non-positive power are included; +5.7 without the limit on wind direction",
      en=("The same test: 1 turbine downstream (SMV5)", "On against off", "+12.1 % (95 %: +5.2 to +18.2)", "Yes, but weak", "Wake loss of both turbines together reduced by 5.6 % (−0.4 to 11.2) [32]", "Including possibly curtailed rows and rows with non-positive power: +10.1 % (p = 0.057)"),
      ja=("同じ試験：風下の 1 基（SMV5）", "入と切の比べ", "+12.1%（95%：+5.2〜+18.2）", "はい、ただし弱い", "2 基を合わせた後ろの風の損が 5.6% 減（−0.4〜11.2）[32]", "抑制の疑いのある行と出力が 0 以下の行も残すと、+10.1%（p = 0.057）")),
 dict(id=5, farm="Hill of Towie", data=HOT, event="blade retrofit (vortex generators, Gurney flaps, tip boosters)", turbines="T13", compared_with="the other 20 turbines", start="2021-09-23", end="2021-09-29", date_role="work on the turbine",
      evaluation_periods="learned on 2020-10-01 to 2021-09-22; evaluated on 2021-10-01 to 2022-03-31",
      source_of_dates="Hill_of_Towie_AeroUp_install_dates.csv (days only)", published_change="+4.3 of annual energy (90 % interval 3.3 to 5.3)", published_in=RES,
      comparison="6 months from October 2021, expected from the other 20 turbines, learned on October 2020 through September 2021 without 23 to 30 September 2021", value="+2.6", interval="+0.7 to +3.8 (as coded); +1.4 to +4.3 (as written beforehand)", interval_level="90", p_one_sided="",
      answer="beyond the threshold (1.9), not confirmed", fixed_before_results="yes; the publisher's value had been read before; the code and the written plan differed in how the interval is calculated, so both are given", scripts="57 58 59 60 61",
      caution="the same turbine showed +5.0 and +2.6 at times without a retrofit; a check after the other 20 turbines were finished gave -0.5",
      en=("Blade retrofit: the first turbine (T13, Hill of Towie, Sep 2021)", "6 months after, expected from the other turbines", "+2.6 % (threshold 1.9)", "Beyond the threshold, **not confirmed**", "+4.3 % of annual energy (90 %: 3.3 to 5.3) [31]", "+5.0 % and +2.6 % also occurred without a retrofit"),
      ja=("翼の改修：先に済んだ 1 基（Hill of Towie T13・2021 年 9 月）", "後の 6 か月を、ほかの風車から見込む", "+2.6%（閾値 1.9）", "閾値は越えたが、**裏づけは得られなかった**", "年間発電量 +4.3%（90%：3.3〜5.3）[31]", "改修の無い時期にも +5.0%・+2.6% があった")),
 dict(id=6, farm="Hill of Towie", data=HOT, event="blade retrofit", turbines="T01 T02 T03 T04 T05 T08 T09 T14 T17 T18 T19 T21", compared_with="all other turbines", start="2022-07-16", end="2022-10-03", date_role="work on the 12 turbines, first to last day",
      evaluation_periods="2021-10-01 to 2023-06-30",
      source_of_dates="Hill_of_Towie_AeroUp_install_dates.csv (days per turbine)", published_change="", published_in="", comparison="date of the largest step, found without using the dates; right if between 15 days before the start and 15 days after the end of the work; at least 9 of 12 and a chance probability below 1 % were required",
      value="dates right for 1 of 12", interval="", interval_level="", p_one_sided="", answer="not seen",
      fixed_before_results="yes, as a supplementary comparison; the primary comparison (the turbine's own anemometer) had 12 of 12 dates right, but as apparent losses, none above the threshold for size", scripts="99 100 103",
      caution="the comparison group included turbines that were retrofitted during the same period",
      en=("Blade retrofit: 12 turbines (Hill of Towie, Jul–Oct 2022)", "Does the date of the step fall within 15 days of the work? (expected from the other turbines)", "1 of 12 turbines (required: at least 9, and a chance probability below 1 %)", "**Not seen**", "none found", "The comparison group included turbines that were retrofitted during the same period"),
      ja=("翼の改修：12 基（Hill of Towie・2022 年 7〜10 月）", "段差の日が、作業の 15 日前〜15 日後に入るか（ほかの風車から見込む）", "1/12 基（合格の条件は、9 基以上で、偶然にそうなる確率が 1% 未満）", "**見えなかった**", "見つからない", "比べる相手に、同じ時期に改修を受けた風車も含まれる")),
 dict(id=7, farm="Hill of Towie", data=HOT, event="blade retrofit, finished group against unfinished group", turbines="T01 T02 T03 T04 T05 T08 T09 T14 T17 T18 T19 T21 (finished by 2022-10-03)", compared_with="T07 T10 T11 T12 T15 T20 (finished by 2023-05-26)", start="2022-07-14", end="2023-05-26", date_role="work on the turbines of both groups, first to last day",
      evaluation_periods="learned on 2021-07-01 to 2022-06-30; evaluated separately on 2022-10-01 to 2023-02-28 and on 2023-10-01 to 2024-02-29",
      source_of_dates="Hill_of_Towie_AeroUp_install_dates.csv", published_change="", published_in="", comparison="(mean deviation of the first twelve minus mean deviation of the other six) divided by 2, each turbine expected from the opposite group; both groups had completed the retrofit by the second winter",
      value="+1.8 points (first winter), +0.7 points (second winter), decrease 1.2 points", interval="", interval_level="", p_one_sided="0.020 (first winter); 0.095 (decrease)", answer="cannot be said to be seen",
      fixed_before_results="yes, but the question had been changed before (only two turbines could be measured as first planned), and the calculation too, after a trial had inflated the value of T13 to +6.5", scripts="193 194 195 196 197",
      caution="134 of the 151 days of the first winter fell within a period flagged by the publisher for frequent curtailment (https://github.com/resgroup/hill-of-towie-open-source-analysis/blob/8ae7b293cb/scripts/wfc_analysis_2026/wind_up_config/exclusion_periods/HOT_DY.yaml); leaving out T10 or T21 changes the first answer",
      en=("Blade retrofit: 12 finished against 6 unfinished turbines (Hill of Towie, winters 2022/23 and 2023/24)", "Half the difference between the mean deviations of the groups (both finished by the second winter)", "+1.8 points, then +0.7 points", "**Cannot be said to be seen** (decrease: p = 0.095)", "none found", "134 of the 151 days of the first winter fell within a period flagged by the publisher for frequent curtailment"),
      ja=("翼の改修：済んだ 12 基と途中の 6 基（Hill of Towie・2022/23 年と 2023/24 年の冬）", "2 つの群のずれの平均の差の半分（翌年の冬は両群とも改修済み）", "+1.8 ポイント、翌年 +0.7 ポイント", "**見えた、とは言えない**（縮み：p = 0.095）", "見つからない", "初めの冬の 151 日のうち 134 日が、公開元が抑制の多い期間とした範囲に重なる")),
 dict(id=8, farm="Hill of Towie", data=HOT, event="pitch settings adjusted", turbines="T02 T03 T06 T08 T09 T13 T16 T20 T21", compared_with="the other 12 turbines", start="2024-03-14 (T21: 2024-05-02)", end="2024-08-31", date_role="trial with nine turbines, as stated in the Zenodo record",
      evaluation_periods="2024: learned on 2023-06-01 to 2024-02-29, evaluated on 2024-04-01 to 2024-08-31 (T21 from 2024-05-03); 2025: learned on 2024-04-01 to 2024-08-31, evaluated on 2025-04-01 to 2025-08-31",
      source_of_dates="description of the Zenodo record (days only); the recorded pitch angles put the end of the trial in September 2024; the other 12 turbines followed in January or February 2025", published_change="+1.1 of annual energy (90 % interval 0.2 to 2.0)", published_in=RES,
      comparison="median deviation of the first nine minus median deviation of the other twelve, in that order in both years; in 2025 it is the twelve that had newly received the adjustment", value="+1.23 points (2024); -1.34 points (2025)", interval="-0.29 to +3.05 (2024); -2.33 to -0.26 (2025)", interval_level="90", p_one_sided="",
      answer="2024 undecided; 2025 beyond the threshold, but not when any one of T02, T03, T06, T13 is left out", fixed_before_results="yes", scripts="62 63 64 71 72",
      caution="the two summers share data and are not independent; 28 of the 153 days of the 2024 comparison (3 of 153 in 2025) fell within periods flagged by the publisher for frequent curtailment (https://github.com/resgroup/hill-of-towie-open-source-analysis/blob/8ae7b293cb/scripts/wfc_analysis_2026/wind_up_config/exclusion_periods/HOT_DY.yaml); we retained them",
      en=("Pitch adjustment: 9 turbines (Hill of Towie, from Mar 2024)", "Difference in median deviations between the nine and the twelve, Apr–Aug. In 2025 the twelve had also received the adjustment", "2024: +1.2 points (90 %: −0.3 to +3.1); 2025: −1.3 points (−2.3 to −0.3)", "**Undecided** in 2024. Beyond the threshold in 2025, but within it when any one of T02, T03, T06 or T13 is omitted", "+1.1 % of annual energy (90 %: 0.2 to 2.0) [31]", "28 of the 153 days in 2024 fell within periods flagged by the publisher for frequent curtailment; we retained them"),
      ja=("ピッチの調整：9 基（Hill of Towie・2024 年 3 月から）", "9 基と 12 基の、ずれの中央値の差・4〜8 月。2025 年に新しく調整したのは 12 基の側", "2024 年 +1.2 ポイント（90%：−0.3〜+3.1）・2025 年 −1.3 ポイント（−2.3〜−0.3）", "2024 年は**決められない**。2025 年は閾値の外だが、T02・T03・T06・T13 のどれか 1 基を除くと内側に入る", "年間発電量 +1.1%（90%：0.2〜2.0）[31]", "2024 年の 153 日のうち 28 日が、公開元が抑制の多い期間とした範囲に重なる。外していない")),
 dict(id=9, farm="Princess Amalia (offshore)", data=AMA, event="controller update of the whole farm", turbines="all 60", compared_with="the turbine's own anemometer (no comparison turbine is left)", start="2015-10-08", end="", date_role="day of the update", evaluation_periods="steps searched for in 2009-01 to 2017-12; 30 days before to 30 days after the update",
      source_of_dates="publisher's description of the data (day only)", published_change="described without a number (cut-in, power and thrust)", published_in=AMA, comparison="steps of at least 2 in the same direction within 30 days of the update, found without using the date; at least 30 of 60 turbines were required",
      value="2 of 60 turbines (both upward)", interval="", interval_level="", p_one_sided="", answer="not found", fixed_before_results="yes; the operating states used were widened before the results", scripts="108 109 110 112",
      caution="a step placed at the date afterwards had a median of 0.0 to +0.7, below the 2 that the tool looks for; the yardstick may have changed with the update",
      en=("Controller update of all 60 turbines (Princess Amalia, 8 Oct 2015)", "Steps of at least 2 % in the same direction within 30 days of the update (expected from the own anemometer)", "2 of 60 turbines, upward (30 required)", "**Not found**", "described without a number [9]", "With a step placed at the date afterwards, the median of the 60 turbines was 0.0 to +0.7 %"),
      ja=("60 基全部の制御の更新（Princess Amalia・2015-10-08）", "更新の前後 30 日に、同じ向きの 2% 以上の段差が出るか（自分の風速計から見込む）", "上がる向きに 2/60 基（合格の線は 30 基）", "**拾えなかった**", "数は無い [9]", "事後に、更新日に置いた段差の 60 基の中央値は 0.0〜+0.7%")),
 dict(id=10, farm="Penmanshiel", data=PEN, event="suspected high anemometer readings", turbines="T08", compared_with="the turbine's own anemometer; the other 13 turbines", start="2021-11-22", end="2022-03-20", date_role="period chosen by us from the difference between the turbine's two sensors; the exact first and last day of the fault are unknown",
      evaluation_periods="own anemometer: 12 months from 2021-04, 2021-07 and 2021-10, each against the 12 months one year before; other turbines: windows of 3 and 6 months that overlap the period",
      source_of_dates="our comparison of the two sensors (in some months sensor 2 read 12 to 17 % higher than sensor 1; the true wind speed is not known); operator's comments on the anemometer in the status log on 2022-02-10, 02-24, 03-07, 04-07 and 06-09 (the last: \"Recurrent fault, anemometer seems to be reading higher wind speeds than normal\", known \"since early 2022\"); 135 status lines \"Anemometer defect\" from 2022-01-09 to 2022-06-09",
      published_change="", published_in="", comparison="12 months against the 12 months a year before (own anemometer); 3 and 6 months (other turbines)", value="-12 to -14 (own anemometer); about -1 (other turbines)", interval="", interval_level="", p_one_sided="",
      answer="the own anemometer shows a large apparent loss; whether the power changed cannot be decided", fixed_before_results="yes; after seeing the results, we corrected the calculation of the fourth decision twice to follow the written plan; all four decisions were unchanged", scripts="144 (reads the output of 69 70 92 142)",
      caution="the two values use different windows and rows, so their difference is not the size of the sensor error; about -1 is an alarm in some windows and not in others",
      en=("Suspected high anemometer readings (Penmanshiel T08, winter 2021/22)", "Own anemometer / other turbines", "−12 to −14 % / about −1 %", "**Large apparent loss** by the own anemometer; the true change cannot be decided", "none", "We chose the period from the difference between two sensors; the exact days of the fault are unknown"),
      ja=("風速計の読みが高い疑い（Penmanshiel T08・2021/22 年の冬）", "自分の風速計から／ほかの風車から", "−12〜−14%／約 −1%", "自分の風速計では**見かけの大きな低下**。実際に変わったかは決められない", "無し", "期間は、2 つのセンサーの差からこちらで選んだ。不具合の始まりと終わりの日は分からない")),
 dict(id=11, farm="Hill of Towie", data=HOT, event="ice detection alarm (8230, \"Ice detection: Low torque\"), 31 events", turbines="18 turbines, listed per event in results/icing_events.csv", compared_with="turbines without an icing record from 24 hours before to 6 hours after", start="2019-01-27 17:55:47", end="2025-01-09 09:02:54", date_role="first and last time of the 31 events", evaluation_periods="per event, see results/icing_events.csv",
      source_of_dates="publisher's alarm log (tblAlarmLog)", published_change="", published_in="", comparison="deviation in the hour before the alarm, ranked among the alarm-free hours of the same turbine and winter; the 3 hours after the restart against those after ordinary stops and after hours chosen for being low; days 1 to 3 against the week before, recovered if within 2 points",
      value="-37.9 (hour before, median; in the lowest 5 % in 23 of 30 events with values); -6.0 points (after the restart, against hours chosen for being low, 29 events); -8.4 points (after the restart, against ordinary stops, 30 events); -2.7 points (days 1 to 3 against the week before, 26 events)", interval="-11.5 to -0.5 (after the restart, against hours chosen for being low); -13.5 to -3.3 (after the restart, against ordinary stops); -5.8 to +0.4 (days 1 to 3)", interval_level="90", p_one_sided="",
      answer="low at the alarm; a loss that went away again could not be shown", fixed_before_results="yes; the comparison was adapted on 2016 to 2018 before", scripts="210 214 216 217",
      caution="the alarm seems to ring at low torque, so low power just before it is partly expected; ice was not separated from other causes",
      en=("Ice detection alarms: 31 events (Hill of Towie, 2019–2025)", "Hour before; 3 hours after the restart, against hours chosen for being low; days 1–3 against the week before", "Median −37.9 % in the hour before (30 events); −6.0 points after the restart (29 events, 90 %: −11.5 to −0.5); −2.7 points on days 1–3 (26 events, −5.8 to +0.4; recovery required ±2)", "Low at the alarm; **a loss that went away could not be shown**", "none found", "The alarm seems to ring at low torque; the role of ice could not be established"),
      ja=("着氷の警報：31 件（Hill of Towie・2019〜2025 年）", "直前の 1 時間／動き出した後の 3 時間（低い時を選んだ後と比べる）／1〜3 日後（前の週と比べる）", "直前の中央値 −37.9%（30 件）・動き出した後 −6.0 ポイント（29 件・90%：−11.5〜−0.5）・1〜3 日後 −2.7 ポイント（26 件・−5.8〜+0.4。回復の条件は ±2 の中）", "警報の時は低い。**下がって元に戻ったとは示せなかった**", "見つからない", "低いトルクで鳴る警報と読める。氷が原因だったかは分からない")),
 dict(id=12, farm="anonymous inland farm (Turbine Upgrade Dataset)", data=PAIR, event="vortex generators added to the blades", turbines="1 (y_test)", compared_with="1 (y_ctrl)", start="2011-06-20", end="2011-08-15", date_role="published records after the change",
      evaluation_periods="learned on 2010-04-29 to 2011-06-18; evaluated on 2011-06-20 to 2011-08-15",
      source_of_dates="upgrade flag in the published file; records before the change from 2010-04-29 to 2011-06-18", published_change="+1.68, +1.13 and +1.32 (three papers, the same pair)", published_in="https://doi.org/10.1002/we.1755 https://doi.org/10.1214/17-AOAS1109 https://doi.org/10.1016/j.renene.2021.02.136",
      comparison="expected from the power of the other turbine and the wind direction at the met mast, learned before the change; blocks of 7 days", value="-0.37", interval="-1.7 to +1.0", interval_level="90", p_one_sided="0.69", answer="not seen by the primary test",
      fixed_before_results="yes; a small part of the output had been seen, and the published values were known", scripts="242 243 244 246 247 248",
      caution="the answer depends on how the expectation is built and on the period: +0.94 and +2.09 (both p about 0.027) in the first 35 days with the mast included",
      en=("Vortex generators on 1 turbine (inland, USA, Jun–Aug 2011)", "Expected from the power of 1 other turbine and the wind direction at the met mast", "−0.37 % (90 %: −1.7 to +1.0)", "**Not seen** by the primary test", "Same pair: +1.68 % [21], +1.13 % [22], +1.32 % [23]", "Other expectations and periods give other answers (section 4.8)"),
      ja=("渦発生器を付けた 1 基（米国の内陸・2011 年 6〜8 月）", "もう 1 基の出力と、気象塔の風向きから見込む", "−0.37%（90%：−1.7〜+1.0）", "主の判定では**見えなかった**", "同じ組で +1.68% [21]・+1.13% [22]・+1.32% [23]", "見込みと期間で答えが変わる（4.8 節）")),
]
TITLES = {"en": ["#", "Event", "Comparison", "Our value", "Answer", "Publisher or earlier papers", "Note"], "ja": ["#", "出来事", "比べ方", "こちらの値", "答え", "公開元・先行の値", "注意"]}


def table(lang):
    """The table of the README in one language"""
    lines = ["| " + " | ".join(TITLES[lang]) + " |", "|" + "---|" * len(TITLES[lang])]
    return "\n".join(lines + [f"| {r['id']} | " + " | ".join(r[lang]) + " |" for r in ROWS])


def text():
    f = io.StringIO()
    w = csv.DictWriter(f, HEAD, lineterminator="\n")
    w.writeheader()
    w.writerows({k: r[k] for k in HEAD} for r in ROWS)
    return f.getvalue()


def scripts():
    """Numbers of the scripts named in the table"""
    return sorted({int(n) for r in ROWS for n in re.findall(r"\d+", r["scripts"])})


def icing(raw):
    """The events of row 11: one row per event and turbine. usable = the turbine had the rows and the comparison turbines that the comparison needs"""
    J = json.load(open(os.path.join(raw, "段階71", "件数.json"), encoding="utf-8"))["発電所ごと"]["Hill"]["出来事の一覧"]
    out = [["event", "event_start_utc", "event_end_utc", "turbine", "first_alarm_utc", "usable"]]
    for n, v in enumerate([v for v in J if v["使える"] and v["始まり"] >= "2019"], 1):
        out += [[n, v["始まり"], v["終わり"], f"T{t['風車'] + 1:02d}", t["始まり"], int(t["使える"])] for t in v["風車"]]
    return out


def check_icing():
    with open(ICE, encoding="utf-8") as f:
        v = list(csv.DictReader(f))
    use = [r for r in v if r["usable"] == "1"]
    if len({r["event"] for r in v}) != 31 or len({r["event"] for r in use}) != 31 or len({r["turbine"] for r in use}) != 18:
        sys.exit("stop: results/icing_events.csv does not hold the 31 events and 18 turbines of row 11")


def main():
    if sys.argv[1:2] == ["icing"] and len(sys.argv) == 3:
        with open(ICE, "w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(icing(sys.argv[2]))
        return check_icing()
    if sys.argv[1:] not in ([], ["check"]):
        sys.exit(__doc__)
    if not sys.argv[1:]:
        open(OUT, "w", encoding="utf-8").write(text())
    if open(OUT, encoding="utf-8").read() != text():
        sys.exit("stop: results/real_events.csv is out of date")
    check_icing()
    here = {int(m[1]) for _, _, fs in os.walk(os.path.join(HERE, "code")) for f in fs for m in [re.match(r"(\d+)_", f)] if m}
    lost = [n for n in scripts() if n not in here]
    if lost:
        sys.exit(f"stop: not in code/: {lost}")
    print(len(ROWS), "rows;", len(scripts()), "scripts, all in code/")


if __name__ == "__main__":
    main()
