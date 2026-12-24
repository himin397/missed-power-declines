"""Tables for the limits by length and size of the decline (section 4.4).
Usage: python -I make/grid.py export <raw results folder>   (writes results/limits_by_length_and_size.csv and results/checks_by_length_and_size.csv)
       python -I make/grid.py check                         (needs no raw data)
export writes both tables to temporary files and replaces the published ones only after the check; check reads the existing files without changing them.
Both modes stop if the two tables do not hold all 16 combinations, or if the cells that the paper already had (365 days and end of record; 2, 3 and 5 %) differ from results/summary.json.
For all 16 combinations, turbines_never_found has to be a whole number between zero and the number of turbines in the group, and the onshore and four-farm totals have to agree with the farms.
"""
import csv
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(HERE, "results")
LIMITS, CHECKS = os.path.join(RES, "limits_by_length_and_size.csv"), os.path.join(RES, "checks_by_length_and_size.csv")
SIZES, LENGTHS = ("2%", "3%", "5%", "10%"), {"91": "91", "182": "182", "365": "365", "終わりまで": "to_end_of_record"}
TURBINES = {"Hill": 21, "Pen": 14, "Kel": 6, "Ama": 60, "onshore": 41, "all": 101}
GROUPS = {"陸上 3 か所": "onshore", "4 か所": "all", "Hill": "Hill", "Pen": "Pen", "Kel": "Kel", "Ama": "Ama"}
HEAD1 = ["decline", "days", "group", "alarms", "found_share", "sensitive_turbine_years", "limit_same_rate", "limit_varying_rate", "limit", "turbines_never_found"]
HEAD2 = ["decline", "days", "group", "lowest_coverage", "coverage_at_one_per_year", "count_check_largest_share", "net_check_largest_share", "net_check_first_rate", "count_check_largest_share_noise_matched", "net_check_largest_share_noise_matched", "net_check_first_rate_noise_matched"]


def tables(raw):
    J = lambda *p: json.load(open(os.path.join(raw, "段階80", *p), encoding="utf-8"))
    cells, fixed = J("面.json")["升目"], J("札_洋上の揺れを合わせる.json")
    one, two = [], []
    for d in SIZES:
        for k, days in LENGTHS.items():
            v = cells[f"{d}・{k}"]
            never = v["1 日も拾えない風車"]
            onshore = sum(never[g] for g in ("Hill", "Pen", "Kel"))
            never = {**never, "陸上 3 か所": onshore, "4 か所": onshore + never["Ama"]}
            for g, group in GROUPS.items():
                q = v["上限"][g]
                one.append([d, days, group, q["警報"], v["拾えた割合"][g], q["見張れた年数"], q["①同じ率"], q["②ばらつく率"], q["上限（1 基 1 年あたり）"], never[g]])
                if group in ("onshore", "all"):
                    first, net = v["前の決め方の札"], q["増えた分だけで数えた時の札"]
                    a, b = (fixed[f"{d}・{k}｜{g}｜{how}"] for how in ("全部", "増えた分"))      # calculated again after the noise of the offshore farm had been matched to the records; onshore this only draws new random numbers, so it is left out
                    two.append([d, days, group, *([first["いちばん低い割合"], first["率ごと"]["1"]] if group == "onshore" else ["", ""]), q["札"]["いちばん高い割合"], net["いちばん高い割合"], q["世界から読んだ上限［全部・増えた分］"][1],
                                *([a["いちばん高い割合"], b["いちばん高い割合"], b["世界から読んだ上限"]] if group == "all" else ["", "", ""])])
    return one, two


def load(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def nested(limits=LIMITS, checks=CHECKS):
    """{'limits': {size: {days: {group: {column: number}}}}, 'checks': the same, 'count': numbers counted over the cells} for make/build.py and make/figures.py"""
    out = {}
    for name, path, skip in (("limits", limits, 3), ("checks", checks, 3)):
        out[name] = {}
        for r in load(path):
            out[name].setdefault(r["decline"], {}).setdefault(r["days"], {})[r["group"]] = {k: float(v) for k, v in list(r.items())[skip:] if v != ""}
    C = [(g, v) for d in out["checks"].values() for q in d.values() for g, v in q.items()]
    L = [q for d in out["limits"].values() for q in d.values()]
    out["count"] = {"below_93": sum(v["lowest_coverage"] < .93 for g, v in C if g == "onshore"),
                    "count_check_max": max(v["count_check_largest_share"] for _, v in C),
                    "count_check_max_matched": max(v["count_check_largest_share_noise_matched"] for g, v in C if g == "all"),
                    "net_above_5_all_matched": sum(v["net_check_largest_share_noise_matched"] > .05 for g, v in C if g == "all"),
                    **{f"net_above_5_{g}": sum(v["net_check_largest_share"] > .05 for h, v in C if h == g) for g in ("onshore", "all")},
                    **{f"offshore_weight_{n}": f(1 - q["onshore"]["sensitive_turbine_years"] / q["all"]["sensitive_turbine_years"] for q in L) for n, f in (("min", min), ("max", max))},
                    **{f"onshore_{n}": f(q["onshore"]["limit"] for q in L) for n, f in (("min", min), ("max", max))},
                    **{f"onshore_10_{n}": f(q["onshore"]["limit"] for q in out["limits"]["10%"].values()) for n, f in (("min", min), ("max", max))}}
    days = list(LENGTHS.values())                                              # neighbouring cells, farm by farm: is the longer or the larger decline harder to find?
    near = {"by_length": [((d, a), (d, b)) for d in SIZES for a, b in zip(days, days[1:])], "by_size": [((a, k), (b, k)) for k in days for a, b in zip(SIZES, SIZES[1:])]}
    gap = {n: [out["limits"][p[0]][p[1]][g]["found_share"] - out["limits"][q[0]][q[1]][g]["found_share"] for p, q in v for g in ("Hill", "Pen", "Kel", "Ama")] for n, v in near.items()}
    for n, v in gap.items():
        out["count"].update({n: len(v), "harder_" + n: sum(x > 1e-12 for x in v)})
    out["count"]["harder_most"] = max(gap["by_length"])
    r = json.load(open(os.path.join(RES, "summary.json"), encoding="utf-8"))["blinded"]["ratio"]
    out["count"].update(ratio_080=r / .8, ratio_080_2_91=out["limits"]["2%"]["91"]["onshore"]["limit"] * r / .8)
    return out


def check(limits=LIMITS, checks=CHECKS):
    N = nested(limits, checks)
    for name, groups in (("limits", set(GROUPS.values())), ("checks", {"onshore", "all"})):
        if {(d, k): set(q) for d, v in N[name].items() for k, q in v.items()} != {(d, k): groups for d in SIZES for k in LENGTHS.values()}:
            sys.exit(f"stop: {name} does not hold all 16 combinations")
    for d, v in N["limits"].items():                                               # turbines_never_found: a whole number within the group, and the totals add up
        for k, q in v.items():
            x = {g: w.get("turbines_never_found") for g, w in q.items()}
            if any(y is None or y != int(y) or not 0 <= y <= TURBINES[g] for g, y in x.items()):
                sys.exit(f"stop: turbines_never_found is missing or out of range, {d}, {k}")
            if x["onshore"] != x["Hill"] + x["Pen"] + x["Kel"] or x["all"] != x["onshore"] + x["Ama"]:
                sys.exit(f"stop: turbines_never_found does not add up, {d}, {k}")
    S = json.load(open(os.path.join(RES, "summary.json"), encoding="utf-8"))["sizes"]
    n = 0
    for d in ("2%", "3%", "5%"):
        for days, v in (("365", S[d]["limits"]), ("to_end_of_record", S[d]["lasting_to_end_of_record"]["limits"])):
            for g in GROUPS.values():
                if not math.isclose(N["limits"][d][days][g]["limit"], v[g]["limit"], rel_tol=1e-9):
                    sys.exit(f"stop: {d}, {days}, {g} differs from summary.json")
                n += 1
        for g, x in S[d]["turbines_never_found"].items():
            if N["limits"][d]["365"][g]["turbines_never_found"] != x:
                sys.exit(f"stop: turbines never found, {d}, {g} differs from summary.json")
    print("16 combinations;", n, "limits agree with summary.json")


def main():
    if sys.argv[1:] == ["check"]:
        return check()
    if sys.argv[1:2] != ["export"] or len(sys.argv) != 3:
        sys.exit(__doc__)
    new = [p + ".new" for p in (LIMITS, CHECKS)]
    try:
        for path, head, rows in zip(new, (HEAD1, HEAD2), tables(sys.argv[2])):
            with open(path, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(head)
                w.writerows(rows)
        check(*new)
        for a, b in zip(new, (LIMITS, CHECKS)):
            os.replace(a, b)
    finally:
        for p in new:
            if os.path.exists(p):
                os.remove(p)


if __name__ == "__main__":
    main()
