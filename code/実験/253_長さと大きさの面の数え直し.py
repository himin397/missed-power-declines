"""段階 80 の数え直し：249 と、その元の 218・220・222 の部品を使わずに、窓.csv から答え・有効年数・上限を作り直して、面.json と比べる。
共有している所＝配列の読み込みと回帰の形（221 の部品を通して 218 の arrays と 道具箱/mihari.py の fit）・元.csv（低下を入れない時のずれと見込み）・くじの日（段階 74 の いつ.csv）。閾値は、前の段階の表から作り直す。
- 計算するはずの窓を、日付から自分で数え、窓.csv の並びと 1 つずつ比べる
- 学び直しは、くじで 200 窓（種 82・升目ごとに 18 か 19）をやり直す。見込みが元のままの窓は、くじで 400 をやり直す
- みなし.csv は、くじの 400 が「該当の窓の全部」に入っていることと、40 窓の学び直し
- 札は、作り物_率の表.json から作り直す（表そのものは作り直さない）
- 段階 74 の値を使う 6 つの升目は、公開した表 results/onset_found.csv から作り直す
使い方：.venv/bin/python -I 実験/253_長さと大きさの面の数え直し.py <結果/生 のフォルダ> <段階 74 の出力フォルダ> <段階 80 の出力フォルダ> <onset_found.csv>
"""
import datetime as dt
import importlib.util
import json
import math
import os
import random
import sys
from multiprocessing import get_context

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


N, O = load("m221", "221_段階74の数え直し.py"), load("m223", "223_段階74の直しの数え直し.py")
PLACE, rows = N.PLACE, N.rows
DAYS, SIZE = [91, 182, 365, 0], [2, 3, 5, 10]
NEW = [(L, d) for L in DAYS for d in SIZE if d == 10 or L in (91, 182)]
FULL = {"Hill of Towie": "Hill", "Penmanshiel": "Pen", "Kelmarsh": "Kel", "Princess Amalia": "Ama"}
KEEP = {}


def day(v):
    return dt.date.fromisoformat(v)


def window(s, tau, L):
    """影響を受ける窓：[(頭, 種類)]。低下の日の集まりを、窓の 6 か月・その前の 12 か月と重ねて決める"""
    a = day(tau)
    z = a + dt.timedelta(days=L - 1) if L else dt.date(2100, 1, 1)           # 低下の最後の日
    out = []
    for k in range(PLACE[s][4]):
        x = N.month(PLACE[s][3], 3 * k)
        b, e, l = N.first(x), N.first(N.month(x, 6)) - dt.timedelta(days=1), N.first(N.month(x, -12))
        comp, learn = not (z < b or a > e), not (z < l or a >= b)
        if comp and learn:
            out.append((x, "前"))
        elif comp:
            out.append((x, "途中"))
        elif learn:
            out.append((x, "後"))
    return out


def redo(job):
    """窓 1 つのずれを、配列から作り直す"""
    if job is None:
        return "redo"
    raw, s, i, tau, L, d, x = job
    if s not in KEEP:
        KEEP.clear()
        KEEP[s] = N.Farm(s, raw)
    F = KEEP[s]
    a, z = F.at(day(tau)), F.at(day(tau) + dt.timedelta(days=L)) if L else len(F.p) + 1
    (tl, yl), (te, ye) = F.pick(i, N.first(N.month(x, -12)), N.first(x)), F.pick(i, N.first(x), N.first(N.month(x, 6)))
    for t, y in ((tl, yl), (te, ye)):
        y[(t >= a) & (t < z) & (y < .97 * F.rated)] *= 1 - d / 100
    xl, xe = F.table(i, tl), F.table(i, te)
    keep = ~np.isnan(xl).all(axis=0)
    return float(ye.sum() / N.A.M.fit(xl[:, keep], yl).predict(xe[:, keep]).sum() - 1)


def seal(V, L, d, place, how, top):
    """札と、世界から読んだ上限を、率の表から作り直す：(札, 境目, いちばん高い割合, 世界から読んだ上限)"""
    P = {}
    for v in V["場合"]:
        if v["長さ"] == L and round(100 * v["低下"]) == d:
            P.setdefault(v["率"], []).append(v[place][how])
    if any(len(v) != 2 for v in P.values()) or len(P) != len(V["率"]):
        raise SystemExit("止める：率の表の組が足りない")
    P = {r: max(v) for r, v in P.items()}
    rates = sorted(P)
    floor = next((r for k, r in enumerate(rates) if all(P[q] <= .05 for q in rates[k:])), None)
    if top is None or top > rates[-1]:
        return "値なし", False, None, floor
    if top <= rates[0]:
        at = P[rates[0]]
    else:
        hi = next(r for r in rates if r >= top)
        lo = max(r for r in rates if r < top)
        w = (math.log(top) - math.log(lo)) / (math.log(hi) - math.log(lo))
        at = P[lo] * (1 - w) + P[hi] * w
    worst = max([at] + [P[r] for r in rates if r >= top])
    return ("参考" if worst > .06 else "上限"), .05 < worst <= .06, worst, floor


def many(jobs):
    with get_context("spawn").Pool(6) as pool:
        return pool.map(redo, jobs, chunksize=1)


def once(k, S):
    """1 基は何回でも 1 件の上限"""
    S = [s for s in S if s > 0]
    if len(S) <= k:
        return None
    out = []
    for w in (0, 1):
        hi = 1.0
        while O.turbines(k, S, hi)[w] > .05:
            hi *= 2
        out.append(O.halve(lambda v: O.turbines(k, S, v)[w] > .05, 0.0, hi))
    return max(out)


def main():
    if sys.argv[1:] == ["並列"]:
        print("並列", many([None, None]))
        return
    raw, top, out, public = sys.argv[1:]
    os.environ["OMP_NUM_THREADS"] = "1"
    J = json.load(open(os.path.join(out, "面.json"), encoding="utf-8"))
    base, W, S400 = rows(os.path.join(top, "元.csv")), rows(os.path.join(out, "窓.csv")), rows(os.path.join(out, "みなし.csv"))
    late = rows(os.path.join(out, "後の窓.csv")) if os.path.exists(os.path.join(out, "後の窓.csv")) else None
    bad, n = [], 0

    def same(name, x, y, tol=1e-9):
        nonlocal n
        n += 1
        if (x is None) != (y is None) or x is not None and not (x == y or isinstance(x, (int, float)) and isinstance(y, (int, float)) and math.isclose(x, y, rel_tol=1e-9, abs_tol=tol)):
            bad.append((name, x, y))
    E = {(r["site"], int(r["i"]), r["x"]): (float(r["e"]), float(r["見込み"])) for r in base}
    lims = {s: N.thresholds(rows(os.path.join(raw, N.A.SITES[s]["table"])), s, N.A.SITES[s]["T"]) for s in PLACE}
    bell = {(s, i): {x for (a, b, x), (e, _) in E.items() if (a, b) == (s, i) and e < -lims[s][i]} for s, v in PLACE.items() for i in range(v[0])}
    year = {}
    for r in rows(os.path.join(top, "いつ.csv")):
        year[r["site"], int(r["i"]), r["日"]] = float(r["年"])
    k, ringing = {s: sum(O.episodes(s, bell[s, i]) for i in range(v[0])) for s, v in PLACE.items()}, {s: sum(bool(bell[s, i]) for i in range(v[0])) for s, v in PLACE.items()}
    for s in PLACE:
        same(f"警報 {s}", J["警報"][s], k[s])
        same(f"元から鳴る風車 {s}", J["元から鳴る風車"][s], ringing[s])

    # ---- 窓の並びと、鳴ったか・拾えたか
    runs = {}
    for r in W:
        runs.setdefault((r["site"], int(r["i"]), r["日"], int(r["長さ"]), round(100 * float(r["低下"]))), []).append(r)
    want = {(s, i, t, L, d) for s, i, t in year for L, d in NEW + [(365, 3)]}
    same("組の集まり", set(runs) == want and sum(map(len, runs.values())) == len(W), True)
    more = {}
    for r in late or []:
        more.setdefault((r["site"], int(r["i"]), r["日"], int(r["長さ"]), round(100 * float(r["低下"]))), {})[r["x"]] = float(r["e"])
    hit, tail = {}, []
    for (s, i, t, L, d), v in runs.items():
        full, lim = window(s, t, L), -lims[s][i]
        plan = full if bell[s, i] else [w for w in full if w[1] != "後"]
        rung = [float(r["e"]) < lim for r in v]
        if not bell[s, i] and any(rung):
            plan = plan[:rung.index(True) + 1]
        same(f"窓の並び {s} {i} {t} {L} {d}", [(r["x"], r["窓"]) for r in v] == plan, True)
        same(f"鳴ったか {s} {i} {t} {L} {d}", [r["鳴る"] == "True" for r in v] == rung and all(math.isfinite(float(r["e"])) for r in v), True)
        new = {r["x"] for r, h in zip(v, rung) if h}
        if bell[s, i]:
            hit[s, i, t, L, d] = O.episodes(s, new | {x for x in bell[s, i] if x not in {w for w, _ in full}}) > O.episodes(s, bell[s, i])
        else:
            hit[s, i, t, L, d] = any(rung) or any(e < lim for e in more.get((s, i, t, L, d), {}).values())
            if not any(rung) and (L, d) != (365, 3):
                tail += [(s, i, t, L, d, x) for x, c in full if c == "後"]

    # ---- みなし
    pick = [(r["site"], int(r["i"]), r["日"], int(r["長さ"]), round(100 * float(r["低下"])), r["x"]) for r in S400]
    same("みなした窓の数", J["みなし"]["みなした窓"], len(tail))
    same("みなしのくじ：重なり無し・該当の窓の中", len(set(pick)) == len(pick) == min(400, len(tail)) and set(pick) <= set(tail), True)
    same("みなし：鳴った数", J["みなし"]["鳴った窓"], sum(float(r["e"]) < -lims[r["site"]][int(r["i"])] for r in S400))
    if late is not None:
        same("後の窓の全部", {(*q, x) for q, v in more.items() for x in v} == set(tail), True)

    # ---- くじで学び直し
    random.seed(82)
    by = {}
    for r in W:
        if r["窓"] != "途中":
            by.setdefault((int(r["長さ"]), round(100 * float(r["低下"]))), []).append(r)
    some = [r for j, c in enumerate(sorted(by)) for r in random.sample(by[c], min(len(by[c]), 200 // len(by) + (j < 200 % len(by))))] + random.sample(S400, min(40, len(S400)))
    key = lambda r: (raw, r["site"], int(r["i"]), r["日"], int(r["長さ"]), round(100 * float(r["低下"])), r["x"])
    some.sort(key=lambda r: list(PLACE).index(r["site"]))
    for r, e in zip(some, many([key(r) for r in some])):
        same(f"学び直し {key(r)[1:]}", float(r["e"]), e)
    farms = {}
    for r in sorted(random.sample([r for r in W if r["窓"] == "途中"], 400), key=lambda r: r["site"]):
        s, i, tau, L, d, x = key(r)[1:]
        if s not in farms:
            farms.clear()
            farms[s] = N.Farm(s, raw)
        F = farms[s]
        t, y = F.pick(i, N.first(x), N.first(N.month(x, 6)))
        y[(t >= F.at(day(tau))) & (t < (F.at(day(tau) + dt.timedelta(days=L)) if L else 10 ** 12)) & (y < .97 * F.rated)] *= 1 - d / 100
        same(f"見込みが元のままの窓 {key(r)[1:]}", float(r["e"]), float(y.sum() / E[s, i, x][1] - 1))

    # ---- 升目
    old = {}
    for r in rows(public):
        s = FULL[r["farm"]]
        q = s, N.A.SITES[s]["T"].index(r["turbine"]), r["onset_day"], round(100 * float(r["decline"]))
        old[(*q[:3], 365, q[3])], old[(*q[:3], 0, q[3])] = r["found_if_lasting_365_days"] == "1", r["found_if_lasting_to_end_of_record"] == "1"
    same("3%・365 日：公開した答えと同じ", sum(hit[q] != old[q] for q in hit if q[3:] == (365, 3)), 0)
    loose, places = J["比"], {"陸上 3 か所": ["Hill", "Pen", "Kel"], "4 か所": list(PLACE), **{s: [s] for s in PLACE}}
    ends = {s: N.first(N.month(v[3], 3 * (v[4] - 1) + 6)) for s, v in PLACE.items()}
    share = {}
    for L in DAYS:
        for d in SIZE:
            name, src = f"{d}%・{L or '終わりまで'}", hit if (L, d) in NEW else old
            v = J["升目"][name]
            same(f"{name} 段階 74 の値", v["段階 74 の値"], (L, d) not in NEW)
            Y = {s: [math.fsum(w for (a, b, t), w in year.items() if (a, b) == (s, i) and src[a, b, t, L, d]) for i in range(PLACE[s][0])] for s in PLACE}
            T = {s: math.fsum(w for (a, _, _), w in year.items() if a == s) for s in PLACE}
            for s in PLACE:
                same(f"{name} {s} 切れた割合", v["見張りの終わりで切れた割合"][s], math.fsum(w for (a, _, t), w in year.items() if a == s and (not L or day(t) + dt.timedelta(days=L) > ends[s])) / T[s])
                same(f"{name} {s} 1 日も拾えない風車", v["1 日も拾えない風車"][s], sum(y == 0 for y in Y[s]))
            for p, keep in places.items():
                ys, m = [y for s in keep for y in Y[s]], sum(k[s] for s in keep)
                share[p, L, d] = math.fsum(ys) / math.fsum(T[s] for s in keep)
                same(f"{name} {p} 拾えた割合", v["拾えた割合"][p], share[p, L, d])
                u = v["上限"][p]
                if math.fsum(ys) == 0:
                    same(f"{name} {p} 値なし", u["上限（1 基 1 年あたり）"], None)
                    continue
                mine = N.limit(m, ys, loose)
                for c in ("警報", "見張れた年数", "①同じ率", "②ばらつく率", "上限（1 基 1 年あたり）"):
                    same(f"{name} {p} {c}", u[c], mine[c], 1e-8)
                same(f"{name} {p} 比を掛けない", u["比を掛けない時の上限"], N.limit(m, ys)["上限（1 基 1 年あたり）"], 1e-8)
                same(f"{name} {p} 1 件", u["1 基に何回起きても警報は 1 件"], once(sum(ringing[s] for s in keep), [y * loose for y in ys]), 1e-8)
                same(f"{name} {p} 何も言えない", u["ほとんど何も言えない"], mine["上限（1 基 1 年あたり）"] is None or mine["上限（1 基 1 年あたり）"] > 1)
    V = json.load(open(os.path.join(out, "作り物_率の表.json"), encoding="utf-8"))
    for L in DAYS:
        for d in SIZE:
            for p in ("陸上 3 か所", "4 か所"):
                u = J["升目"][f"{d}%・{L or '終わりまで'}"]["上限"][p]
                for j, (how, field) in enumerate((("全部", "札"), ("増えた分", "増えた分だけで数えた時の札"))):
                    name, edge, worst, floor = seal(V, L, d, p, how, u["上限（1 基 1 年あたり）"])
                    same(f"札 {L} {d} {p} {how}", (u[field]["札"], u[field]["境目"]) == (name, edge), True)
                    same(f"札の割合 {L} {d} {p} {how}", u[field]["いちばん高い割合"], worst)
                    same(f"世界から読んだ上限 {L} {d} {p} {how}", u["世界から読んだ上限［全部・増えた分］"][j], floor)
    worse = set()
    for s in PLACE:
        for a in DAYS:
            for d in SIZE:
                for b, c in ([(DAYS[DAYS.index(a) + 1], d)] if a else []) + ([(a, SIZE[SIZE.index(d) + 1])] if d != 10 else []):
                    if share[s, b, c] < share[s, a, d] - 1e-12:
                        worse.add((s, f"{d}%・{a or '終わりまで'}", f"{c}%・{b or '終わりまで'}"))
    same("例外の一覧", {tuple(v[:3]) for v in J["長いほど・大きいほど拾いやすい、の例外"]} == worse, True)
    for b in bad[:30]:
        print("違う", b)
    print(f"数え直し：{n - len(bad)}/{n} が同じ・学び直した窓 {len(some)}")
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main()
