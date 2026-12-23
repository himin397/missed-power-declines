"""Link the numbers of sections 4.6-4.8 and 5 to the outputs they come from.
Usage: python -I make/later.py export <raw results folder>   (writes results/later_sections.csv)
       python -I make/later.py check                         (needs no raw data)
One row of the table is one number of the text: the section, what it is, the unrounded value, the way it is printed in README.md, and the scripts in code/ that calculate it.
Both modes stop if a printed number is not the rounded value, or if it does not occur in its section of README.md.
Only results per farm or per test are written. The per-turbine values of the added farms are not republished, because the terms of their publishers differ (see DATA.md).
"""
import csv
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "results", "later_sections.csv")
HEAD = ["section", "quantity", "value", "unit", "printed", "scripts"]


def table(raw):
    J = lambda *p: json.load(open(os.path.join(raw, *p), encoding="utf-8"))
    out = []

    def add(section, scripts, rows):
        for name, value, unit, printed in rows:
            out.append([section, name, value, unit, printed, scripts])

    # ---- 4.6
    d = J("段階58", "まとめ.json")["発電所"]
    v = [d[s]["同じずれになる、定格より下の低下%（風車ごとの中央値・10〜90 点）"]["+1%"][0] for s in ("HillOfTowie", "Penmanshiel", "Kelmarsh")]
    add("4.6", "162", [("loss of below-rated power that looks like a wind-speed reading 1 % too high, smallest of three farms", min(v), "%", "2.3"), ("the same, largest of three farms", max(v), "%", "2.6")])

    # ---- 4.7
    d = J("段階69", "まとめ.json")
    up, down, bare = d["側ごと"]["助けられる側"], d["側ごと"]["ずらす側"], d["補助（先に決めた）"]["見込みを使わない（実際の出力だけ）"]["助けられる側"]
    gone = sorted(v["片側 p"] for v in d["1 基抜き"]["ずらす側"].values())
    add("4.7", "200, 201", [
        ("wake steering: days", up["日"], "days", "61"), ("helped turbines, gain", up["D %"], "%", "+9.6"), ("helped turbines, 95 % interval, lower end", up["95% の幅 %（日の引き直し）"][0], "%", "+7.3"), ("helped turbines, 95 % interval, upper end", up["95% の幅 %（日の引き直し）"][1], "%", "+11.9"),
        ("helped turbines, measured power only", bare["D %"], "%", "+2.1"), ("misaligned turbines, change", down["D %"], "%", "−2.3"), ("misaligned turbines, 95 % interval, lower end", down["95% の幅 %（日の引き直し）"][0], "%", "−4.4"), ("misaligned turbines, 95 % interval, upper end", down["95% の幅 %（日の引き直し）"][1], "%", "−0.1"),
        ("misaligned turbines whose removal raises p above 0.05", sum(p > .05 for p in gone), "turbines", "two")])
    d = J("段階68", "まとめ.json")
    r = d["本番"]
    add("4.7", "193, 194", [("blade retrofit: D, winter with only the first group finished", r["2022-10"]["D %"], "%", "+1.8"), ("blade retrofit: D, a year later", r["2023-10"]["D %"], "%", "+0.7"), ("blade retrofit: p of the decrease", r["窓 1 − 窓 2"]["片側 p"], "", "0.095"),
                              ("turbines whose removal makes the first winter's result not significant", len(d["判定"]["_1 基抜きで答えが変わる風車（1・2）"][0]), "turbines", "two")])
    d = J("段階15", "事後の確かめ.json")["主"]
    add("4.7", "63, 64, 71", [("pitch settings: difference in the summer of 2024", d["A"]["推定%"], "%", "+1.2"), ("pitch settings: difference in the summer of 2025", d["B"]["推定%"], "%", "−1.3")])

    # ---- 4.8, shorter procedure
    d, e, f = J("段階77", "判定.json")["手順"], J("段階77", "事後.json"), J("段階77", "数え直しの違い.json")
    each, mean = d["発電所ごと［窓×風車・警報・2・3・5%］"], d["平均［警報・2・3・5%］"]
    rows = []
    for s, n, p in (("China", "SDWPF, China", ("5.8", "23", "62")), ("Denmark", "Nørrekær Enge II, Denmark", ("8.8", "59", "96")), ("BrazilS", "Pedra do Sal, Brazil", ("5.0", "10", "25")), ("BrazilB", "Beberibe, Brazil", ("6.3", "88", "100"))):
        rows += [(f"{n}: alarms without an injected decline", 100 * each[s][1], "%", p[0]), (f"{n}: alarm with 3 %", 100 * each[s][3], "%", p[1]), (f"{n}: alarm with 5 %", 100 * each[s][4], "%", p[2])]
    rows += [("mean of the farms: alarms without an injected decline", 100 * mean[0], "%", "6.5"), ("mean of the farms: alarm with 3 %", 100 * mean[2], "%", "44.7"), ("mean of the farms: alarm with 5 %", 100 * mean[3], "%", "70.9"),
             ("mean with 3 %, centre and spread fixed before the injection", 100 * J("段階77", "判定.json")["m・s を下げる前のままにした時（段階 76 の数え方）"]["平均［警報・2・3・5%］"][2], "%", "45.7"),
             ("mean with 5 %, pairs without a prior alarm", 100 * e["3. 低下を入れる前に警報の出ていない組だけで、見つける割合［3%・5%］"]["4 か所の平均"][1], "%", "69"),
             ("separate threshold per farm: mean alarms", 100 * e["1. 警報を 2% 以下に抑える線［警報の件数・組・割合・3%・5%］"]["4 か所の平均［警報・3%・5%］"][0], "%", "0.8"), ("separate threshold per farm: alarm with 5 %", 100 * e["1. 警報を 2% 以下に抑える線［警報の件数・組・割合・3%・5%］"]["4 か所の平均［警報・3%・5%］"][2], "%", "36"),
             ("recount, China: pairs with another deviation", f["2. 数え直しのまま"]["China"]["1e-9 より違う"], "pairs", "490"), ("recount, China: pairs", f["2. 数え直しのまま"]["China"]["風車×窓"], "pairs", "670"), ("recount, China: largest difference", f["2. 数え直しのまま"]["China"]["違いの最大（ポイント）"], "percentage points", "0.25"),
             ("recount: mean with 5 %", 100 * f["3. 数え直しの値で出した割合"]["平均［警報・2・3・5%］"][3], "%", "71.0")]
    add("4.8", "232, 234, 236, 237, 240, 241", rows)

    # ---- 4.8, control test in France
    d, e = J("段階75", "判定.json"), J("段階75", "事後.json")
    a, b, bare, wide, kept = d["側ごと"]["ずらす側"], d["側ごと"]["助けられる側"], d["補助（先に決めた）"]["見込みを使わない（実際の出力だけ）"]["ずらす側"], d["補助（先に決めた）"]["助けられる側を 220 度で切らない"]["助けられる側"], d["補助（先に決めた）"]["抑制の印や出力 0 以下でも落とさない"]["助けられる側"]
    add("4.8", "228, 229, 235", [
        ("SMV6: change", a["D %"], "%", "−3.0"), ("SMV6: 95 % interval, lower end", a["95% の幅 %（日の引き直し）"][0], "%", "−4.6"), ("SMV6: 95 % interval, upper end", a["95% の幅 %（日の引き直し）"][1], "%", "−1.7"), ("SMV6: p", a["p"], "", "0.0006"), ("SMV6: days", a["日"], "days", "34"),
        ("SMV6: measured power only", bare["D %"], "%", "−2.3"), ("SMV6: measured power only, p", bare["p"], "", "0.30"), ("SMV6: two-hour blocks", a["2 時間の組"], "blocks", "156"), ("SMV6: blocks with rows in both hours", e["ずらす側"]["組の内訳"]["そろう"], "blocks", "90"),
        ("SMV6: these blocks only", e["ずらす側"]["そろう組だけ"]["D %"], "%", "−2.8"), ("SMV6: these blocks only, p", e["ずらす側"]["そろう組だけ"]["p"], "", "0.003"),
        ("SMV5: change", b["D %"], "%", "+12.1"), ("SMV5: 95 % interval, lower end", b["95% の幅 %（日の引き直し）"][0], "%", "+5.2"), ("SMV5: 95 % interval, upper end", b["95% の幅 %（日の引き直し）"][1], "%", "+18.2"), ("SMV5: without the limit on wind direction", wide["D %"], "%", "+5.7"),
        ("SMV5: with possibly curtailed rows", kept["D %"], "%", "+10.1"), ("SMV5: with possibly curtailed rows, p", kept["p"], "", "0.057"),
        ("SMV5: rows excluded, control on", 100 * e["助けられる側"]["落とした行 ÷ 全部［入・切］（主判定の範囲）"][0][0] / e["助けられる側"]["落とした行 ÷ 全部［入・切］（主判定の範囲）"][0][1], "%", "11.7"), ("SMV5: rows excluded, control off", 100 * e["助けられる側"]["落とした行 ÷ 全部［入・切］（主判定の範囲）"][1][0] / e["助けられる側"]["落とした行 ÷ 全部［入・切］（主判定の範囲）"][1][1], "%", "8.7")])

    # ---- 4.8, retrofit of one turbine
    d, e = J("段階79", "判定.json"), J("段階79", "見分けられる大きさ.json")
    rows = [("records before the retrofit", d["前の行"], "rows", "40,114"), ("records after the retrofit", d["後の行"], "rows", "5,000"), ("primary: 90 % interval, lower end", 100 * d["判定"]["90% の幅"][0], "%", "−1.7"), ("primary: 90 % interval, upper end", 100 * d["判定"]["90% の幅"][1], "%", "+1.0")]
    for way, n, p in (("対照と風向き", "unmodified turbine and wind direction", ("−0.4", "0.69", "−0.3", "0.68")), ("対照と気象塔", "the same and the other met-mast values", ("+0.5", "0.08", "+0.9", "0.03")), ("気象塔だけ", "met-mast values only", ("+1.3", "0.06", "+2.1", "0.03"))):
        for span, m, q in (("全部", "full period", p[:2]), ("はじめの 35 日", "first 35 days", p[2:])):
            rows += [(f"{n}, {m}: change", 100 * d[f"{way}・{span}"]["D"], "%", q[0]), (f"{n}, {m}: p", d[f"{way}・{span}"]["7 日"]["p"], "", q[1])]
    c = d["対照の 1 基・気象塔だけ"]
    rows += [("unmodified turbine from met-mast values: change", 100 * c["D"], "%", "+0.9"), ("unmodified turbine from met-mast values: p", c["7 日"]["p"], "", "0.11")]
    add("4.8", "243, 244, 246, 247, 248", rows)

    # ---- 5
    d = J("段階70", "まとめ.json")["発電所ごと"]
    h, k = d["Hill"]["8 基・くじ"]["24 か月"], d["Pen"]["7 基・くじ"]["24 か月"]
    first = [v for s in (h, k) for v in s["一斉"]["始まりごとの k80 %"].values()]
    calm = [w["上がりごとの「言える」割合"][0] for s in (h, k) for w in s.values()]
    near = [d[s][n]["24 か月"]["一斉"]["上がりごとの「言える」割合"][0] for s, n in (("Hill", "8 基・近い所から"), ("Pen", "7 基・近い所から"))]
    add("5", "206, 207", [("gain detected in 80 % of the assignments, Hill of Towie", h["一斉"]["k80 %"], "%", "1.47"), ("the same, Penmanshiel", k["一斉"]["k80 %"], "%", "1.06"), ("the same, single starting times, smallest", min(first), "%", "0.77"), ("the same, single starting times, largest", max(first), "%", "2.50"),
                            ("no gain, counted as detected, smallest of the designs", 100 * min(calm), "%", "1.7"), ("no gain, counted as detected, largest of the designs", 100 * max(calm), "%", "4.2"), ("neighbouring turbines, no gain, counted as detected, smaller farm value", 100 * min(near), "%", "14"), ("neighbouring turbines, no gain, counted as detected, larger farm value", 100 * max(near), "%", "16")])
    return out


def number(text):
    words = {"two": 2}
    return words[text] if text in words else float(text.replace("−", "-").replace(",", "").replace("+", ""))


def check(rows):
    text = open(os.path.join(HERE, "README.md"), encoding="utf-8").read()
    part = {s: text[text.index(a):text.index(b)] for s, a, b in (("4.6", "### 4.6 ", "### 4.7 "), ("4.7", "### 4.7 ", "### 4.8 "), ("4.8", "### 4.8 ", "## 5. "), ("5", "## 5. ", "## 6. "))}
    bad = []
    for section, name, value, _, printed, _ in rows:
        digits = len(printed.split(".")[1]) if "." in printed else 0
        value = float(value)
        if not math.isfinite(value) or abs(value - number(printed)) > .5 * 10 ** -digits * (1 + 1e-9):
            bad.append(f"{section} {name}: {value} is not {printed}")
        if not re.search(r"(?<![\d.])" + re.escape(printed.lstrip("+") if printed.startswith("+") else printed) + r"(?![\d])", part[section]):
            bad.append(f"{section} {name}: {printed} is not in the text")
    if bad:
        raise SystemExit("stop:\n" + "\n".join(bad))
    print(f"later_sections: {len(rows)} numbers agree with the text")


def main():
    if sys.argv[1:] == ["check"]:
        with open(OUT, encoding="utf-8") as f:
            R = list(csv.reader(f))
        if R[0] != HEAD:
            raise SystemExit("stop: unknown table")
        check(R[1:])
        return
    if len(sys.argv) != 3 or sys.argv[1] != "export":
        raise SystemExit(__doc__)
    rows = table(sys.argv[2])
    check(rows)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEAD)
        w.writerows(rows)


if __name__ == "__main__":
    main()
