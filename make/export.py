"""Turn the raw outputs of the analysis (Japanese column names) into the small English tables in results/.
Usage: python -I make/export.py <raw results folder> <blinded answers JSON> <blinded solutions CSV>
Covers the numbers of sections 4.1-4.5 (make/build.py fills them into the text). Nothing is estimated here: the script applies the counting rule of code/実験/222 to the stored
deviations, writes one row per decline, and adds the written rows up again. The new tables replace the old ones only if they agree with the summary.
In summary.json the values of the paper are at the top level; the values obtained with the counting rule as it was planned, before it was corrected, are under "as_planned".
"""
import csv
import importlib.util
import json
import math
import os
import shutil
import sys
import tempfile

import pandas as pd
from scipy.stats import beta, binom, poisson

sys.dont_write_bytecode = True                                           # compiled files would contain local paths

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(HERE, "results")
OUT = tempfile.mkdtemp(dir=HERE)                                         # written here first (same file system as results/), moved there at the end
NAMES = {"Hill": "Hill of Towie", "Pen": "Penmanshiel", "Kel": "Kelmarsh", "Ama": "Princess Amalia"}
T = {"Hill": [f"T{k:02d}" for k in range(1, 22)], "Pen": [f"T{k:02d}" for k in (1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15)], "Kel": [f"T{k:02d}" for k in range(1, 7)], "Ama": [f"G{k:03d}" for k in range(1, 61)]}
OLD = {"Hill": "Hill of Towie", "Pen": "Penmanshiel", "Kel": "Kelmarsh", "Ama": "Princess Amalia（洋上）"}
PLACES = {"4 か所": "all", "陸上 3 か所": "onshore"}
PAIRS = {"3 年離れ・いちばん新しい組": "newest_pair", "3 年離れ・いちばん古い組": "oldest_pair", "2 年離れ・いちばん新しい組": "two_years_newest_pair"}


def rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(name, head, body):
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(body)
    print(name, len(body))


def limit(v):
    return {"alarms": v["警報"], "sensitive_turbine_years": v["見張れた年数"], "point_value": v["点の値（警報 ÷ 見張れた年数）"], "limit_same_rate": v["①同じ率"], "limit_varying_rate": v["②ばらつく率"], "limit": v["上限（1 基 1 年あたり）"]}


def slow(v):
    out = {"turbines": v["風車"], "turbines_with_alarm": v["鳴った風車"], "names": v["鳴った風車の名前"], "rates": {}}
    for r, w in v["低下の速さごと"].items():
        out["rates"][r.replace("年 ", "")] = {"watched": w["見張れている風車"], "alarms": w["4 か所"]["鳴った"], "watched_total": w["4 か所"]["見張れている"], "limit": w["4 か所"]["上限（割合）"], "limit_by_farm": w["発電所ごとの上限（割合）"], "limit_without_farm": w["1 か所ずつ抜いた上限（割合）"]}
    return out


def agree(name, a, b):
    if not math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9):
        raise SystemExit(f"stop: {name} differs between the rows and the summary ({a} / {b})")


def main():
    try:
        run(*sys.argv[1:])
    finally:                                                            # nothing unchecked stays next to the published files
        shutil.rmtree(OUT, ignore_errors=True)


def run(raw, key, ans):
    top = os.path.join(raw, "段階74")
    rd = lambda f: pd.read_csv(f if os.path.sep in f else os.path.join(top, f), dtype={"x": str, "日": str})
    base, when = rows(os.path.join(top, "元.csv")), rows(os.path.join(top, "いつ.csv"))
    J, K, F = (json.load(open(os.path.join(top, f), encoding="utf-8")) for f in ("まとめ.json", "目隠し.json", "直し.json"))
    events, A = json.load(open(key, encoding="utf-8")), rd(os.path.abspath(ans))                 # the answers and the solutions are read once, from the files given
    old = json.load(open(os.path.join(raw, "段階27", "定格より下だけ_直し.json"), encoding="utf-8"))
    s = importlib.util.spec_from_file_location("m222", os.path.join(HERE, "code", "実験", "222_段階74の直し.py"))
    Z = importlib.util.module_from_spec(s)
    s.loader.exec_module(Z)
    B, W, D, Q, H, U = (rd(f) for f in ("元.csv", "いつ.csv", "直し_いつ.csv", "直し_続いた窓.csv", "直し_隠した低下.csv", "直し_自分だけ外した.csv"))
    L = Z.after_table(top)
    lims = {f: Z.A.limits(f, raw)[0] for f in Z.A.SITES}
    name = lambda r: T[r["site"]][int(r["i"])]

    # ---- one row per window, per decline, per comparison
    save("window_deviations.csv", ["farm", "turbine", "window_start", "deviation", "threshold", "alarm", "rows", "share_of_energy_below_rated"],
         [[NAMES[r["site"]], name(r), r["x"], r["e"], -lims[r["site"]][int(r["i"])], int(float(r["e"]) < -lims[r["site"]][int(r["i"])]), r["n"], r["s"]] for r in base])
    stay, back = (Z.found(W, D, L, Q, B, lims, k) for k in ("続く", "戻る"))
    length = {}
    for r in when:
        q = r["site"], int(r["i"]), r["日"]
        if length.setdefault(q, r["年"]) != r["年"]:
            raise SystemExit(f"stop: one onset day stands for two lengths of time {q}")
    save("onset_found.csv", ["farm", "turbine", "onset_day", "years_represented", "decline", "found_if_lasting_365_days", "found_if_lasting_to_end_of_record"],
         [[NAMES[q[0]], T[q[0]][q[1]], q[2], length[q[:3]], q[3], int(back[q]), int(stay[q])] for q in stay])
    pairs = Z.hidden(H, A, U, Q, B, lims, events)
    save("blinded_injections.csv", ["set", "farm", "turbine", "onset_day", "found", "found_if_alone"],
         [[v["組"], NAMES[v["site"]], T[v["site"]][v["i"]], v["日"], int(a), int(b)] for v, (a, b, _) in zip(events, pairs)])
    save("blinded_solutions.csv", ["set", "farm", "turbine", "window_start", "deviation", "threshold", "alarm"],
         [[k, NAMES[s], T[s][i], x, e, -t, int(h)] for k, s, i, x, e, t, h in A[["組", "site", "i", "x", "e", "閾値", "警報"]].itertuples(index=False)])
    save("slow_pairs.csv", ["farm", "turbine", "years_apart", "judged_year_start", "deviation", "threshold", "share_of_energy_below_rated"],
         [[NAMES[r["site"]], T[r["site"]][int(r["i"])], r["g"], f"{1970 + int(r['a']) // 12}-{int(r['a']) % 12 + 1:02d}", r["e"], r["閾値"], r["s"]] for r in rows(os.path.join(top, "年どうし.csv"))])
    save("as_planned_onset_scan.csv", ["farm", "turbine", "onset_day", "years_represented", "decline", "window_start", "window_kind", "deviation", "threshold", "alarm_without_decline", "new_alarm"],
         [[NAMES[r["site"]], name(r), r["日"], r["年"], r["低下"], r["x"], {"途中": "onset inside window", "前": "onset in learning year"}[r["窓"]], r["e"], "-" + r["閾値"], int(r["元から"] == "True"), int(r["新しく"] == "True")] for r in when])

    # ---- the values of the paper
    S = {"detection_from_window_start": {}, "slow_detection": {}}
    for s, o in OLD.items():
        q = old[o]
        S["detection_from_window_start"][s] = {"judged": q["1 基の急な低下"]["判定した数"], "alarms": {k: v[1] for k, v in q["1 基の急な低下"]["全部の行 → 定格より下だけ（警報の数）"].items()}}
        S["slow_detection"][s] = {g: {"judged": v["数"], "0%": v["年 0%"][1], "0.5%": v["年 0.5%"][1], "1%": v["年 1%"][1], "1.6%": v["年 1.6%"][1]} for g, v in q["1 基のゆっくりした低下（g ごと。全部の行・定格より下だけ・その%）"].items()}
    f, hid = J["見積もり 1：急な低下"], F["隠した試験（直した定義）"]
    both, lost, more = hid["両方で拾えた・一緒だと失った・一緒だと増えた"]
    watched = f["見張った年数（風車 × 年）"]
    S["watched"] = {"turbine_years": watched, "total": sum(watched.values()), "alarms": f["警報の数（まとめた後）"], "alarms_total": sum(f["警報の数（まとめた後）"].values()), "turbines_with_alarm": F["警報の鳴った風車"], "alarms_per_watched_year": f["警報 ÷ 見張った年数"]}
    S["main"] = {PLACES[p]: v for p, v in F["主（直した後・3%・365 日で戻る低下）"].items()}
    S["blinded"] = {"declines": hid["低下の数"], "found": hid["拾えた数"], "expected": hid["予想の数"], "found_share": hid["拾えた数"] / hid["低下の数"], "expected_share": hid["予想の数"] / hid["低下の数"], "difference": hid["差"], "passed": hid["答え"] == "はい", "borderline": hid["境目"],
                    "found_if_alone": hid["1 基だけなら拾えた数"], "ratio": hid["比"], "found_both_ways": both, "lost_together": lost, "gained_together": more, "by_farm": {s: dict(zip(("found", "found_if_alone", "declines"), v)) for s, v in hid["発電所ごと［拾えた・1 基だけ・低下］"].items()}}
    near, far = "365 日で戻る低下", "記録の終わりまで続く低下"
    S["sizes"] = {k: {"found_share": v[near]["拾える割合"], "turbines_never_found": v[near]["1 日も拾えない風車"], "limits": {PLACES.get(p, p): limit(w) for p, w in v[near]["上限"].items()},
                      "lasting_to_end_of_record": {"found_share": v[far]["拾える割合"], "limits": {PLACES.get(p, p): limit(w) for p, w in v[far]["上限"].items()}},
                      "sensitivity": {PLACES[p]: {"uncertain_detection": w["拾える割合と比の揺れも入れる"], "one_alarm_per_turbine": w["1 基の低下は何回でも 1 件"],
                                                  "missed_declines_approximation": dict(zip(("first_below_5_percent", "above_5_percent_again"), w["見逃した低下の後の 12 か月を除く近似式［初めて 5% を下回る・また上回る］"]))} for p, w in v[near + "・感度"].items()}} for k, v in F["急な低下"].items()}
    S["watched"]["total_onshore"] = sum(v for s, v in watched.items() if s != "Ama")
    for v in S["sizes"].values():                                       # share of the watched time, farms taken together
        v["found_share_pooled"] = {p: v["limits"][p]["sensitive_turbine_years"] / min(1.0, hid["比"]) / S["watched"][t] for p, t in (("all", "total"), ("onshore", "total_onshore"))}
    rang = [v["alarms"]["3%"] / v["judged"] for v in S["detection_from_window_start"].values()]
    S["window_alarm_min"], S["window_alarm_max"] = min(rang), max(rang)
    share = S["sizes"]["3%"]["found_share"].values()
    S["found_min"], S["found_max"] = min(share), max(share)
    S["never_found_total"] = sum(S["sizes"]["3%"]["turbines_never_found"].values())
    S["never_found_onshore"] = S["never_found_total"] - S["sizes"]["3%"]["turbines_never_found"]["Ama"]
    S["offshore_weight"] = S["sizes"]["3%"]["limits"]["Ama"]["sensitive_turbine_years"] / S["sizes"]["3%"]["limits"]["all"]["sensitive_turbine_years"]
    S["found_share_does_not_fall_with_size"] = F["低下が大きいほど、どこでも拾える割合が下がらない（365 日で戻る低下）"]
    g = J["見積もり 2：ゆっくりした低下"]
    S["slow"] = {}
    for n, to in PAIRS.items():
        v = slow(g[n])
        on = lambda d: sum(d[s] for s in NAMES if s != "Ama")
        S["slow"][to] = {"turbines_minus_watched": sum(v["turbines"].values()) - v["rates"]["1%"]["watched_total"], "turbines": sum(v["turbines"].values()), "turbines_onshore": on(v["turbines"]), "turbines_with_alarm": sum(v["turbines_with_alarm"].values()), "turbines_with_alarm_onshore": on(v["turbines_with_alarm"]), "names": v["names"],
                         "rates": {r: {"watched": w["watched_total"], "watched_onshore": on(w["watched"]), "two_step_limit": {PLACES[p[:-len("［直した・前］")]]: q[0] for p, q in F["ゆっくりした低下（参考値）"][n]["年 " + r].items()}} for r, w in v["rates"].items()}}
    R = rows(os.path.join(top, "直し_総当たり.csv"))
    G = json.load(open(os.path.join(top, "直し_総当たり.json"), encoding="utf-8"))
    normal = [r for r in R if r["種類"] in ("続く", "戻る")]
    ring = sum(r["元から鳴る"] == "1" for r in normal)
    if not (G["例"] == len(R) > 0 and G["同じ"] == G["例"] and G["照らした窓"] > 0 and G["窓のずれの違い"] == 0 and ring <= G["集まりと数まで比べた例"] <= len(normal)):
        raise SystemExit(f"stop: the brute-force check is incomplete or disagrees {G}")
    S["brute_force"] = {"windows": G["照らした窓"], "cases_with_all_windows": G["集まりと数まで比べた例"], "cases": len(R), "same": sum(r["総当たり"] == r["222"] for r in R), "found_only_by_brute_force": sum((r["総当たり"], r["222"]) == ("1", "0") for r in R), "found_only_by_the_rule": sum((r["総当たり"], r["222"]) == ("0", "1") for r in R)}
    S["as_planned"] = {"main": {PLACES[p]: v for p, v in F["先に決めた数（直す前）"].items()},
                       "sudden": {"sizes": {k: {"found_share": v["拾える割合"], "all": limit(v["4 か所"]), "all_if_alone": limit(v["4 か所（1 基だけが下がるとした時）"]), "by_farm": {s: limit(w) for s, w in v["発電所ごと"].items()}, "without_farm": {s: limit(w) for s, w in v["1 か所ずつ抜いた"].items()}} for k, v in f["低下の大きさごと"].items()}},
                       "blinded": {"declines": K["低下の数"], "found": K["拾えた数"], "expected": K["予想の数"], "difference": K["差"], "passed": K["答え"] == "はい", "found_if_alone": K["1 基だけなら拾えた数"], "ratio": K["比（拾えた ÷ 1 基だけなら拾えた）"], "path_check": K["道の照合（比べた窓・いちばん大きい違い）"],
                                   "new_alarms_without_decline": K["低下を入れていない風車で、新しく鳴った窓"], "windows_without_decline": K["低下を入れていない風車の窓"], "alarms_gone": K["元は鳴っていて、鳴らなくなった窓"]},
                       "slow": {"main_limit": J["見積もり 2 の主（風車の割合の上限・新しい組と古い組の大きい方）"], **{to: slow(g[n]) for n, to in PAIRS.items()}}}

    check(S, watched, F)
    json.dump(S, open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    replace(OUT, RESULTS)
    print("summary.json: the rows add up to the summary")


def replace(new, old):
    """Put the files just written into results/, one by one. The files they replace are kept aside and put back if anything fails. Other files in results/ are left alone"""
    os.makedirs(old, exist_ok=True)
    aside, done = tempfile.mkdtemp(), []
    try:
        for f in sorted(os.listdir(new)):
            if os.path.exists(os.path.join(old, f)):
                shutil.copy2(os.path.join(old, f), os.path.join(aside, f))
            os.replace(os.path.join(new, f), os.path.join(old, f))
            done.append(f)
    except BaseException:
        for f in done:
            if os.path.exists(os.path.join(aside, f)):
                shutil.copy2(os.path.join(aside, f), os.path.join(old, f))
            else:
                os.remove(os.path.join(old, f))
        raise
    finally:
        shutil.rmtree(aside)
        shutil.rmtree(new, ignore_errors=True)


def merged(starts):
    """number of alarms after joining windows that follow each other at three-month steps"""
    m = sorted(int(x[:4]) * 12 + int(x[5:7]) for x in starts)
    return sum(k == 0 or v - m[k - 1] > 3 for k, v in enumerate(m))


def at_most(k, S, lam):
    """probability of at most k alarms: (same rate, rates drawn from an exponential distribution)"""
    c = [1.0] + [0.0] * k
    for u in (lam * s / (1 + lam * s) for s in S):
        for j in range(k + 1):
            c[j] = (1 - u) * c[j] + (u * c[j - 1] if j else 0.0)
    return float(poisson.cdf(k, lam * sum(S))), sum(c)


def check(S, watched, F):
    """Add the rows just written up again and compare them with the summary"""
    read = lambda f: rows(os.path.join(OUT, f))
    code = {v: k for k, v in NAMES.items()}
    groups = {"onshore": ["Hill", "Pen", "Kel"], "all": list(NAMES), **{s: [s] for s in NAMES}}
    found, hidden, windows, solved, pairs = (read(f) for f in ("onset_found.csv", "blinded_injections.csv", "window_deviations.csv", "blinded_solutions.csv", "slow_pairs.csv"))
    # alarms
    bell = {}
    for r in windows + solved:
        if (float(r["deviation"]) < float(r["threshold"])) != (r["alarm"] == "1"):
            raise SystemExit(f"stop: alarm does not fit deviation and threshold {r}")
    for r in windows:
        bell.setdefault((code[r["farm"]], r["turbine"]), []).extend([r["window_start"]] * (r["alarm"] == "1"))
    k = {s: sum(merged(v) for q, v in bell.items() if q[0] == s) for s in NAMES}
    for s in NAMES:
        agree(f"alarms {s}", k[s], S["watched"]["alarms"][s])
        agree(f"turbines with an alarm {s}", sum(bool(v) for q, v in bell.items() if q[0] == s), F["警報の鳴った風車"][s])
    # shares found, sensitive years, limits
    r_ = min(1.0, S["blinded"]["ratio"])
    for size, v in S["sizes"].items():
        for col, u in (("found_if_lasting_365_days", v), ("found_if_lasting_to_end_of_record", v["lasting_to_end_of_record"])):
            years, total = {q: 0.0 for q in bell}, dict.fromkeys(NAMES, 0.0)
            for r in found:
                if math.isclose(float(r["decline"]), float(size[:-1]) / 100):
                    s = code[r["farm"]]
                    total[s] += float(r["years_represented"])
                    years[s, r["turbine"]] += float(r["years_represented"]) * int(r[col])
            for s in NAMES:
                agree(f"watched years {s}", total[s], watched[s])
                agree(f"share found {size} {s} {col}", sum(y for q, y in years.items() if q[0] == s) / watched[s], u["found_share"][s])
            for g, keep in groups.items():
                w = u["limits"][g]
                y, n = [r_ * t for q, t in years.items() if q[0] in keep], sum(k[s] for s in keep)
                agree(f"sensitive years {size} {g} {col}", sum(y), w["sensitive_turbine_years"])
                agree(f"alarms {g}", n, w["alarms"])
                agree(f"limit, same rate {size} {g} {col}", at_most(n, y, w["limit_same_rate"])[0], .05)
                agree(f"limit, varying rate {size} {g} {col}", at_most(n, y, w["limit_varying_rate"])[1], .05)
                agree(f"larger limit {size} {g} {col}", max(w["limit_same_rate"], w["limit_varying_rate"]), w["limit"])
    # main limit, brute-force check
    for g in ("all", "onshore"):
        agree(f"main {g}", S["main"][g], S["sizes"]["3%"]["limits"][g]["limit"])
    if S["brute_force"]["same"] != S["brute_force"]["cases"]:
        raise SystemExit(f"stop: the brute-force check disagrees in {S['brute_force']['cases'] - S['brute_force']['same']} cases")
    # blinded test
    b = S["blinded"]
    n, got, alone = len(hidden), sum(r["found"] == "1" for r in hidden), sum(r["found_if_alone"] == "1" for r in hidden)
    for name, v in (("declines", n), ("found", got), ("found_if_alone", alone), ("ratio", got / alone), ("found_share", got / n), ("expected_share", b["expected"] / n), ("difference", (got - b["expected"]) / n)):
        agree(f"blinded {name}", v, b[name])
    if b["passed"] != (abs(b["difference"]) <= .10):
        raise SystemExit("stop: blinded pass does not follow from the difference")
    for name, want in (("found_both_ways", "11"), ("lost_together", "01"), ("gained_together", "10")):
        agree(name, sum(r["found"] + r["found_if_alone"] == want for r in hidden), b[name])
    for s in NAMES:
        q = [r for r in hidden if code[r["farm"]] == s]
        for c, n in (("found", sum(r["found"] == "1" for r in q)), ("found_if_alone", sum(r["found_if_alone"] == "1" for r in q)), ("declines", len(q))):
            agree(f"blinded {c} {s}", n, b["by_farm"][s][c])
    agree("expected", sum(S["sizes"]["3%"]["lasting_to_end_of_record"]["found_share"][code[r["farm"]]] for r in hidden), b["expected"])
    # slow declines: one pair of periods per turbine
    for name, gap, pick in (("newest_pair", 3, max), ("oldest_pair", 3, min), ("two_years_newest_pair", 2, max)):
        last = {}
        for r in pairs:
            if int(r["years_apart"]) == gap:
                q = r["farm"], r["turbine"]
                if q not in last or pick(r["judged_year_start"], last[q]["judged_year_start"]) == r["judged_year_start"]:
                    last[q] = r
        v = S["slow"][name]
        for g, keep in (("", list(NAMES)), ("_onshore", ["Hill", "Pen", "Kel"])):
            use = [r for q, r in last.items() if code[q[0]] in keep]
            T_, m = len(use), sum(float(r["deviation"]) < float(r["threshold"]) for r in use)
            agree(f"turbines {name}{g}", T_, v["turbines" + g])
            agree(f"turbines with an alarm {name}{g}", m, v["turbines_with_alarm" + g])
            for rate, w in v["rates"].items():
                n = sum((1 + float(r["deviation"])) * (1 - float(rate[:-1]) / 100 * gap * float(r["share_of_energy_below_rated"])) - 1 < float(r["threshold"]) for r in use)
                agree(f"watched {name}{g} {rate}", n, w["watched" + g])
                q, end = w["two_step_limit"]["onshore" if g else "all"], (1.0 if n == 0 else float(beta.ppf(.975, T_ - n + 1, n)))
                left = lambda v: float(binom.cdf(m, T_, v * max(0.0, 1 - end / (1 - v))))
                if q is None:                                                   # no limit: even half cannot be rejected
                    if left(.5) <= .025:
                        raise SystemExit(f"stop: two-step limit {name}{g} {rate} should have a value")
                else:                                                           # q must be the largest value that cannot be rejected, and 0.5 must be rejected
                    if not (math.isfinite(q) and 0 <= q <= .5):
                        raise SystemExit(f"stop: two-step limit {name}{g} {rate} outside [0, 0.5]")
                    agree(f"two-step limit {name}{g} {rate}", left(q), .025)
                    if not all(left(v) <= .025 + 1e-12 for v in [q + (.5 - q) * j / 2000 for j in range(1, 2001)]):
                        raise SystemExit(f"stop: two-step limit {name}{g} {rate} is not the largest value left")


if __name__ == "__main__":
    main()
