"""段階 73（確かめ）：着氷の警報が出た時に、その風車の出力は、相手から見込んだ値より実際に下がり、その後に元に戻ったか。
取り決め＝`結果/段階73_着氷の警報で出力は下がり元に戻ったか_取り決め_2026-12-20.md`
  見込み：風車 i を、その出来事の相手（警報の 24 時間前〜6 時間後に着氷の記録が重ならない風車）の出力と風向きから。学ぶのは、出来事のある冬（7 月〜翌年 6 月）の、前の冬と次の冬の「使える行」
  q＝警報の直前 1 時間のずれが、同じ風車・同じ冬の「警報の無い 1 時間」（前後 60 日・着氷の日の外・見込みの出力が ±25%）の中で、下から何番目か
  d＝動き出した後 3 時間のずれ −「氷の記録の無い 1〜6 時間の停止」の後 3 時間のずれの中央値（同じ風車・同じ冬の 11〜4 月・見込みの出力がいちばん近い 10 回）
  d2＝動き出した後 3 時間のずれ −「警報の無い 1 時間のうち、下から 5% の低い 1 時間」の、同じ長さだけ後の 3 時間のずれの平均（低い時を選んだだけで、後にも残る分を引く）
  r＝動き出した後 24〜72 時間のずれ − 出来事の前 7〜1 日のずれ（前の出来事の終わりの 24 時間後から・次の出来事の始まりの 6 時間前まで。出来事は、使えないものも含む全部）
  並べるだけ：同じ出来事で、着氷の記録の付かなかった風車を、同じ時刻・同じ数え方で（印の無い風車）／警報の無い 1 時間のうち、下から 5% の低い 1 時間の、同じだけ後の値
使い方（.venv/bin/python -I 実験/216_… に続けて）：
  計算 <結果/生> <発電所＝Hill・Pen・Kel> <始まりの年> <終わりの年> <出力の JSON（まだ無いもの）>    … この年の外の、着氷の日の出力は、読んだ直後に消して使わない
  判定 <計算の JSON> <出力の JSON（まだ無いもの）>"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import importlib.util
import json
import sys
from multiprocessing import get_context

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


Z = load("m214", "214_着氷の警報の前後の出力.py")                         # 見込みの部品（guess）だけを使う
SITES = {"Hill": ("段階14/配列2", 2300.0, [f"T{k:02d}" for k in range(1, 22)], None),
         "Pen": ("段階17/配列_Pen2", 2050.0, [f"T{k:02d}" for k in (1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15)], "T08"),
         "Kel": ("段階17/配列_Kel2", 2050.0, [f"T{k:02d}" for k in range(1, 7)], None)}
HOUR, DAY, TEN = 6, 144, np.timedelta64(600, "s")
BANDS = {"前 24〜12": (-24, -12), "前 12〜6": (-12, -6), "前 6〜3": (-6, -3), "前 3〜2": (-3, -2), "前 2〜1": (-2, -1), "前 1〜0": (-1, 0)}
AFTER = {"後 0〜1": (0, 1), "後 1〜3": (1, 3), "後 0〜3": (0, 3), "後 3〜6": (3, 6), "後 6〜12": (6, 12), "後 12〜24": (12, 24), "後 24〜72": (24, 72)}
LEAST, LAST, NEAR, LEVEL, MANY, STOPS = 3, 4, 60, .25, 50, 5              # 帯に要る行・直前の 1 時間に要る行・比べる 1 時間を取る日数・見込みの出力の幅・①に要る数・②に要る数
CLOSE, TIMES, CALM, CLEAR, OTHERS = 10, 3.0, 24, 6, 5                     # ②に使う、見込みの出力が近い順の数・大きさの違いの上限（倍）・前の出来事の後に空ける時間・次の出来事の前に空ける時間・印の無い風車を見るのに要る相手の数
LOW, HALF, EVENTS, KNOTS, BACK, DRAWS = .05, .5, 15, 10, 2.0, 9999       # q の線・判定 1 の割合・要る出来事・要るまとまり・判定 3 の幅（ポイント）・引き直し
DEEP = (-.2, -.3, -.4)
G = {}


# ---------- 読む ----------
def start(raw, site, a, b):
    """出力・使える行・運転の印・風向き・着氷の日・冬の名前。着氷の日の出力は、年 a〜b の分だけを残す"""
    folder, rated, names, _ = SITES[site]
    m = np.load(os.path.join(raw, "段階71", f"印_{site}.npz"))
    t0, run = m["start"].astype("datetime64[s]"), m["run"].copy()
    n, y0 = len(run), int(str(t0)[:4])
    last = int(str(t0 + TEN * (n - 1))[:4])
    skip = int((t0 - np.datetime64(f"{y0}-01-01", "s")) // TEN)
    z = [np.load(os.path.join(raw, folder, f"{y}.npz")) for y in range(y0, last + 1)]
    P, yaw, ok = (np.concatenate([v[k] for v in z])[skip:skip + n] for k in ("power", "yaw", "ok"))
    on, off = m["on"].astype("datetime64[s]"), m["off"].astype("datetime64[s]")
    ice = ice_days(on, off, t0, n)
    month = (t0 + np.arange(n) * TEN).astype("datetime64[M]").astype(int)
    year, mon = month // 12 + 1970, month % 12 + 1
    shut = ice & ~((year >= a) & (year <= b))
    P[shut], run[shut] = np.nan, False
    if (ok & (ice[:, None] | ~m["run"])).any() or ok.shape != run.shape:
        raise SystemExit("止める：使える行が、着氷の日か、運転の印の外にある")
    Z.G.update(power=P, ok=ok, run=run, dir=Z.H.farm_direction(yaw, run))
    G.update(n=n, N=len(names), t0=t0, ice=ice, winter=year - (mon < 7), cold=np.isin(mon, (11, 12, 1, 2, 3, 4)), rated=rated, names=names, rec=(m["i"], on, np.where(np.isnat(off), on.astype("datetime64[D]") + np.timedelta64(1, "D"), off).astype("datetime64[s]")))


def ice_days(on, off, t0, n):
    """着氷の日（どれか 1 基でも記録のある日。始まりの日から終わりの日まで。終わりが無ければ始まりの日だけ）の、行の印"""
    out, d = np.zeros(n, bool), np.timedelta64(86400, "s")
    for p, q in zip(on, off):
        a = int((p - t0) // d)
        b = a if np.isnat(q) else int((q - t0) // d)
        if b >= 0:
            out[max(a, 0) * DAY:(b + 1) * DAY] = True
    return out


def row(t):
    return int((np.datetime64(t, "s") - G["t0"]) // TEN)


# ---------- 使う（風車・出来事） ----------
def jobs(events, a, b, only=None):
    """段階 71 の一覧の、年 a〜b に始まる使える（風車・出来事）。(風車, 相手, 警報の行, 最後の記録の次の行, 出来事の始まりの行, 前の出来事の終わりの次の行, 次の出来事の始まりの行, 出来事の情報)"""
    i_, on, off = G["rec"]
    out, hour, K = [], np.timedelta64(3600, "s"), {d: knots([(v["始まり"], v["終わり"]) for v in events], d) for d in (7, 14)}
    for q, v in enumerate(events):
        if not v["使える"] or not a <= int(v["始まり"][:4]) <= b:
            continue
        s, e = np.datetime64(v["始まり"], "s"), np.datetime64(v["終わり"], "s")
        before = row(events[q - 1]["終わり"]) + 1 if q else 0
        after = row(events[q + 1]["始まり"]) if q + 1 < len(events) else G["n"]
        for w in v["風車"]:
            if not w["使える"] or only not in (None, G["names"][w["風車"]]):
                continue
            j, t = w["風車"], np.datetime64(w["始まり"], "s")
            near = set(i_[(on <= t + 6 * hour) & (off >= t - 24 * hour)].tolist())
            end = off[(i_ == j) & (on >= s) & (on <= e)].max()
            out.append((j, [p for p in range(G["N"]) if p != j and p not in near], row(t), row(end) + 1, row(s), before, after, {"出来事": v["始まり"], "終わり": v["終わり"], "風車": G["names"][j], "印の付いた風車": len(v["風車"]), "まとまり": [K[d][v["始まり"], v["終わり"]] for d in (7, 14)]}))
    return out


def plain(events, real, done):
    """印の無い風車：出来事ごとに、いちばん早い警報の（風車・出来事）の時刻を借りて、着氷の記録の付かなかった風車 1 基ずつを、残りの印の無い風車から見る"""
    out, seen = [], set()
    marked = {v["始まり"]: {w["風車"] for w in v["風車"]} for v in events}
    for job, r in sorted(zip(real, done), key=lambda q: (q[0][4], q[0][2], q[0][0])):
        name = job[7]["出来事"]
        if name in seen or not r["動き出した"]:
            continue
        seen.add(name)
        rest = [p for p in job[1] if p not in marked[name]]
        for p in rest if len(rest) > OTHERS else []:
            out.append((p, [q for q in rest if q != p], job[2], job[2] + r["止まっていた行"], *job[4:7], {**job[7], "風車": G["names"][p], "印": False}))
    return out


# ---------- 1 つの（風車・出来事） ----------
def ratio(k, e, f, a, b, least=LEAST):
    """行 a〜b の（行の数, ずれ, 実際の合計, 見込みの合計）。行が足りなければ ずれ は None"""
    p, q = np.searchsorted(k, [a, max(a, b)])
    return [int(q - p), float(e[p:q].sum() / f[p:q].sum() - 1) if q - p >= least else None, float(e[p:q].sum()), float(f[p:q].sum())]


def hours(k, e, f, first, back, level):
    """①警報の無い 1 時間の（始まりの行, ずれ）：出来事の始まりの前後 60 日・着氷の日の外・出来事の 1 日前〜動き出した 3 日後の外・見込みの出力が level の ±25%"""
    lo, hi = max(first - NEAR * DAY, 0), min(first + NEAR * DAY, G["n"])
    out = []
    for a in range(-(-lo // HOUR) * HOUR, hi - HOUR + 1, HOUR):
        if G["ice"][a] or first - DAY < a + HOUR and a < back + 3 * DAY:
            continue
        p, q = np.searchsorted(k, [a, a + HOUR])
        if q - p >= LAST and abs(f[p:q].mean() / level - 1) <= LEVEL:
            out.append((a, e[p:q].sum() / f[p:q].sum() - 1))
    return np.array(out).reshape(-1, 2)


def lows(k, e, f, h, wait):
    """①のうち、ずれが下から 5% までの 1 時間の、wait 行だけ後から数えた 0〜3 時間・24〜72 時間のずれの平均（着氷の日にかかるものは使わない）。選び方だけで、後にどれだけ低く残り、どれだけ戻るかの目安"""
    got = {"0〜3": [], "24〜72": []}
    for a in h[h[:, 1] <= np.percentile(h[:, 1], 5), 0].astype(int):
        b = a + HOUR + wait
        for n, (p, q) in {"0〜3": (0, 3), "24〜72": (24, 72)}.items():
            v = ratio(k, e, f, b + p * HOUR, b + q * HOUR)[1] if not G["ice"][a:b + q * HOUR].any() else None
            if v is not None:
                got[n].append(v)
    return {n: [len(v), float(np.mean(v)) if v else None] for n, v in got.items()}


def restarts(i, k, e, f, w, level):
    """②氷の記録の無い停止の後 3 時間のずれ：冬 w の 11〜4 月・運転の印が 1〜6 時間切れ、そのうち 1 時間以上は出力が定格の 1% 未満（弱い風の待機・保守・故障の停止を含む。抑制だけの切れ目は入らない）・直前の 1 時間に 4 行以上運転・停止と後の 3 時間が着氷の日の外・後の 3 時間の見込みの出力が level の 3 分の 1〜3 倍。level にいちばん近い（比の対数で）10 回まで。（その並び, 大きさをそろえない時の数, 使った中でいちばん遠い倍率）"""
    run, P = Z.G["run"][:, i], Z.G["power"][:, i]
    d = np.diff(run.astype(int))
    off, on = np.flatnonzero(d == -1) + 1, np.flatnonzero(d == 1) + 1
    every = []
    for a in off:
        j = np.searchsorted(on, a)
        if j == len(on) or a < HOUR or on[j] + 3 * HOUR > G["n"]:
            continue
        b = on[j]
        if not HOUR <= b - a <= 6 * HOUR or G["winter"][a] != w or not G["cold"][a] or G["ice"][a:b + 3 * HOUR].any() or run[a - HOUR:a].sum() < LAST or (P[a:b] < .01 * G["rated"]).sum() < HOUR:
            continue
        c, v, _, g = ratio(k, e, f, b, b + 3 * HOUR)
        if v is not None:
            every.append((abs(float(np.log(g / c / level))), v))
    best = [x for x in sorted(every, key=lambda x: x[0]) if x[0] <= np.log(TIMES)][:CLOSE]
    return np.array([v for _, v in best]), len(every), float(np.exp(best[-1][0])) if best else None


def one(job):
    i, peers, t, off, first, before, after, tag = job
    back = next((p for p in range(off, min(off + 3 * DAY, after)) if Z.G["run"][p, i]), None)
    if back is None:
        return {**tag, "相手": len(peers), "動き出した": False}
    w = int(G["winter"][first])
    train = np.flatnonzero(np.isin(G["winter"], (w - 1, w + 1)))
    k, e, f = Z.guess(i, peers, train, np.flatnonzero(G["winter"] == w))
    fit = Z.G["ok"][np.ix_(train, [i, *peers])]
    learned = int((fit[:, 0] & (2 * fit[:, 1:].sum(1) >= len(peers)) & np.isfinite(Z.G["dir"][train])).sum())      # 回帰に使った行の数
    B = {n: ratio(k, e, f, t + a * HOUR, t + b * HOUR) for n, (a, b) in BANDS.items()}
    B["前 1〜0"] = ratio(k, e, f, t - HOUR, t, LAST)
    B |= {n: ratio(k, e, f, back + a * HOUR, min(back + b * HOUR, after - CLEAR * HOUR)) for n, (a, b) in AFTER.items()}
    B["前 7〜1 日"] = ratio(k, e, f, max(first - 7 * DAY, before + CALM * HOUR if before else 0), first - DAY)
    out = {**tag, "相手": len(peers), "動き出した": True, "冬": w, "止まっていた行": back - t, "学んだ行": learned, "帯": B, "q": None, "d": None, "d2": None, "r": None, "①": 0, "②": 0}
    if B["前 1〜0"][1] is not None:
        p, q = np.searchsorted(k, [t - HOUR, t])
        out["直前の見込み kW"] = level = float(f[p:q].mean())
        H_ = hours(k, e, f, first, back, level)
        h = H_[:, 1]
        out["①"], out["①の分位（5・50・95%）"] = len(h), [float(np.percentile(h, v)) for v in (5, 50, 95)] if len(h) else None
        if len(h) >= MANY:
            out["q"] = float((1 + (h <= B["前 1〜0"][1]).sum()) / (1 + len(h)))
            out["①で深い割合"] = [float((h <= v).mean()) for v in DEEP]
            out["低い 1 時間の後"] = lows(k, e, f, H_, back - t)
    if B["後 0〜3"][1] is not None:
        s, out["②（大きさをそろえない）"], out["②のいちばん遠い倍率"] = restarts(i, k, e, f, w, B["後 0〜3"][3] / B["後 0〜3"][0])
        out["②"], out["②の中央値"] = len(s), float(np.median(s)) if len(s) else None
        if len(s) >= STOPS:
            out["d"] = B["後 0〜3"][1] - out["②の中央値"]
        if "低い 1 時間の後" in out and out["低い 1 時間の後"]["0〜3"][0] >= STOPS:
            out["d2"] = B["後 0〜3"][1] - out["低い 1 時間の後"]["0〜3"][1]
    if None not in (B["後 24〜72"][1], B["前 7〜1 日"][1]):
        out["r"] = B["後 24〜72"][1] - B["前 7〜1 日"][1]
    return out


def compute(raw, site, a, b, out):
    a, b = int(a), int(b)
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    start(raw, site, a, b)
    E = json.load(open(os.path.join(raw, "段階71", "件数.json"), encoding="utf-8"))["発電所ごと"][site]["出来事の一覧"]
    J = jobs(E, a, b, SITES[site][3])
    with get_context("spawn").Pool(6, start, (raw, site, a, b)) as p:
        got = p.map(one, J, chunksize=1)
        other = p.map(one, plain(E, J, got), chunksize=1)
    with open(out, "x", encoding="utf-8") as f:
        json.dump({"発電所": site, "年": [a, b], "一覧": got, "印の無い風車": other}, f, ensure_ascii=False, indent=1, allow_nan=False)
    print(site, a, b, "（風車・出来事）", len(got), "・動き出さなかったもの", sum(not g["動き出した"] for g in got), "・q のあるもの", sum(g.get("q") is not None for g in got), "・d", sum(g.get("d") is not None for g in got), "・d2", sum(g.get("d2") is not None for g in got), "・r", sum(g.get("r") is not None for g in got), "・印の無い風車", len(other), flush=True)


# ---------- 判定 ----------
def events(rows, key, f):
    """出来事 → （風車の値を f でまとめたもの, まとまり〔7 日・14 日〕）"""
    E = {}
    for r in rows:
        if r.get(key) is not None:
            E.setdefault((r["出来事"], *r["まとまり"]), []).append(r[key])
    return {e: float(f(v)) for e, v in sorted(E.items())}


def knots(E, days):
    """発電所の出来事の全部（始まり, 終わり。使えないものも含む）を時刻の順につなぎ、前までのいちばん遅い終わりから days 日を越えて空いたら次のまとまり"""
    out, k, late = {}, -1, None
    for s, e in sorted(E):
        if late is None or np.datetime64(s) - late > np.timedelta64(days * 86400, "s"):
            k += 1
        late = max(late, np.datetime64(e)) if late is not None else np.datetime64(e)
        out[s, e] = k
    return out


def spread(E, which, seed):
    """平均 %・まとまりの数・両側 90% の端。端は、まとまりを引き直した 5%・95%（9,999 回）と、まとまりの合計から出した t の幅の、広い方（まとまりが少ないと、引き直しの端は狭く出やすいため）。which＝0 は 7 日・1 は 14 日のまとまり"""
    from scipy.stats import t as student
    if not E:
        return {"出来事": 0, "まとまり": 0, "平均": None, "5%": None, "95%": None, "引き直しの端": None, "t の端": None}
    ids = sorted({e[1 + which] for e in E})
    n, s, c = len(ids), np.zeros(len(ids)), np.zeros(len(ids))
    for e, v in E.items():
        s[ids.index(e[1 + which])] += 100 * v
        c[ids.index(e[1 + which])] += 1
    g = np.random.default_rng([73, seed]).integers(0, n, (DRAWS, n))
    m, mean = s[g].sum(1) / c[g].sum(1), s.sum() / c.sum()
    a = [float(np.percentile(m, 5)), float(np.percentile(m, 95))]
    w = student.ppf(.95, n - 1) * np.sqrt(n / (n - 1) * ((s - mean * c) ** 2).sum()) / c.sum() if n > 1 else None
    b = [float(mean - w), float(mean + w)] if n > 1 else None
    return {"出来事": len(E), "まとまり": n, "平均": float(mean), "5%": min(a[0], b[0]) if b else a[0], "95%": max(a[1], b[1]) if b else a[1], "引き直しの端": a, "t の端": b}


def judge(rows, drop=()):
    """3 つの問いの値と答え。足りない時と、指紋の前に記述へ移した問い（drop）は None"""
    Q, D, L, R = events(rows, "q", np.median), events(rows, "d", np.mean), events(rows, "d2", np.mean), events(rows, "r", np.mean)
    enough = lambda E, k: k not in drop and len(E) >= EVENTS and len({e[1] for e in E}) >= KNOTS
    k = sum(v <= LOW for v in Q.values())
    d, low, r = spread(D, 0, 2), spread(L, 0, 2), spread(R, 0, 3)
    tops = [v["95%"] for v in (d, low)]
    part = k / len(Q) if Q else None
    return {"1": {"答え": part >= HALF if enough(Q, "1") else None, "q が 0.05 以下の出来事": k, "値のある出来事": len(Q), "まとまり": len({e[1] for e in Q}), "割合": part, "境目（40〜60%）": part is not None and .4 <= part <= .6},
            "2": {"答え": max(tops) < 0 if enough(D, "2") and enough(L, "2") else None, "停止の後との差 d": d, "低い 1 時間の後との差 d2": low, "境目（大きい方の上の端が −1〜+1）": None not in tops and -1 <= max(tops) <= 1, "14 日でつないだ d・d2": [spread(D, 1, 2), spread(L, 1, 2)]},
            "3": {"答え": -BACK <= r["5%"] and r["95%"] <= BACK if enough(R, "3") else None, **r, "境目（どちらかの端が ±1.5〜±2.5）": r["5%"] is not None and any(1.5 <= abs(v) <= 2.5 for v in (r["5%"], r["95%"])), "14 日でつないだ幅": spread(R, 1, 3)}}


ENDS = {"全部": ["警報の時に、相手から見込んだ値より下がり、動き出した後も残り、1〜3 日で戻った", "下がって戻った例"], "戻り": ["警報の時刻に低く、1〜3 日後には前の週の水準だった。低い時を選んだことで出る分と分けていない", "見えたとは言えない例（警報の時刻に低かった）"], "低い": ["警報の時刻に低かった。戻ったとは言えない", "見えたとは言えない例（警報の時刻に低かった）"],
        "いいえ": ["警報の時刻に低かった出来事は、半分に届かなかった", "見えたとは言えない例"], "なし": ["数が足りず分からない", "入れない"]}


def ending(J):
    """答えの組み合わせ → 取り決めの 4 節の表の（書くこと, 3c 節の札）"""
    a, b, c = (J[k]["答え"] for k in "123")
    return ENDS["なし" if a is None else "いいえ" if not a else "低い" if not c else "全部" if b else "戻り"]


def describe(rows):
    """記述：帯ごとの、出来事の（中央値・四分位・下がった数）と、比べる相手の深い割合"""
    out = {}
    for n in [*BANDS, *AFTER, "前 7〜1 日"]:
        E = events([{**r, "v": r["帯"][n][1]} for r in rows if r["動き出した"]], "v", np.mean)
        v = 100 * np.array(list(E.values()))
        out[n] = {"出来事": len(v), "25・50・75%": [float(np.percentile(v, p)) for p in (25, 50, 75)] if len(v) else None, "下がった出来事": int((v < 0).sum())}
    pool = lambda f: {e: np.mean(v, 0) for e, v in f.items()}
    X, X2, Y = {}, {}, {}
    for r in rows:                                                          # 合計どうし：出来事の中は風車で平均し、出来事で合計してから割る
        if r.get("d") is not None:
            X.setdefault(r["出来事"], []).append([r["帯"]["後 0〜3"][2], r["帯"]["後 0〜3"][3] * (1 + r["②の中央値"])])
        if r.get("d2") is not None:
            X2.setdefault(r["出来事"], []).append([r["帯"]["後 0〜3"][2], r["帯"]["後 0〜3"][3] * (1 + r["低い 1 時間の後"]["0〜3"][1])])
        if r.get("r") is not None:
            Y.setdefault(r["出来事"], []).append([r["帯"]["後 24〜72"][2], r["帯"]["後 24〜72"][3] * (1 + r["帯"]["前 7〜1 日"][1])])
    total = lambda E: 100 * float(sum(v[0] for v in pool(E).values()) / sum(v[1] for v in pool(E).values()) - 1) if E else None
    after = {n: events([{**r, "v": r["低い 1 時間の後"][n][1]} for r in rows if r.get("低い 1 時間の後")], "v", np.mean) for n in ("0〜3", "24〜72")}
    skip = {}
    for c in sorted({r["冬"] for r in rows if r["動き出した"]}):
        skip[str(c)] = [100 * float(np.mean(list(E.values()))) if E else None for k in ("d", "d2", "r") for E in [events([r for r in rows if r.get("冬") != c], k, np.mean)]]
    deep = [r["①で深い割合"] for r in rows if r.get("q") is not None]
    last = [r["帯"]["前 1〜0"][1] for r in rows if r.get("q") is not None]
    return {"帯": out, "深い低下の割合 %（−20・−30・−40% 以下）": {"見込みの出力をそろえた、着氷の日の外の 1 時間（風車・出来事の平均）": [100 * float(np.mean([d[j] for d in deep])) for j in range(3)] if deep else None, "警報の直前（風車・出来事）": [100 * float(np.mean([v <= x for v in last])) for x in DEEP] if last else None},
            "合計どうしの d・d2・r %": [total(X), total(X2), total(Y)], "冬を 1 つずつ抜いた d・d2・r の平均 %": skip, "低い 1 時間（下から 5%）の後 %": {n: [len(E), 100 * float(np.mean(list(E.values()))) if E else None] for n, E in after.items()},
            "値の無かった（風車・出来事）": {"q": sum(r.get("q") is None for r in rows), "d": sum(r.get("d") is None for r in rows), "d2": sum(r.get("d2") is None for r in rows), "r": sum(r.get("r") is None for r in rows), "q：直前の 1 時間の行が足りない": sum(r["動き出した"] and r["帯"]["前 1〜0"][1] is None for r in rows), "q：①が足りない": sum(r["動き出した"] and r["帯"]["前 1〜0"][1] is not None and r["q"] is None for r in rows), "d：②が足りない": sum(r["動き出した"] and r["帯"]["後 0〜3"][1] is not None and r["d"] is None for r in rows)},
            "①の数の中央値": float(np.median([r["①"] for r in rows if r["動き出した"]])) if rows else None, "②の数の中央値（使った・そろえない）": [float(np.median([r.get(k, 0) for r in rows if r["動き出した"]])) for k in ("②", "②（大きさをそろえない）")] if rows else None, "②のいちばん遠い倍率の中央値": float(np.median(far)) if (far := [r["②のいちばん遠い倍率"] for r in rows if r.get("②のいちばん遠い倍率") is not None]) else None, "止まっていた時間の中央値": float(np.median([r["止まっていた行"] for r in rows if r["動き出した"]])) / HOUR if rows else None}


def decide(src, out, *drop):
    """drop＝指紋の前に、判定から記述へ移した問いの番号"""
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    d = json.load(open(src, encoding="utf-8"))
    rows = d["一覧"]
    if len({(r["出来事"], r["風車"]) for r in rows}) != len(rows):
        raise SystemExit("止める：同じ（風車・出来事）が 2 度ある")
    J, plain_ = judge(rows, drop), d["印の無い風車"]
    R = {"発電所": d["発電所"], "年": d["年"], "（風車・出来事）": len(rows), "出来事": len({r["出来事"] for r in rows}), "動き出さなかったもの": sum(not r["動き出した"] for r in rows), "判定": J, "書くこと": ending(J)[0], "3c 節の札": ending(J)[1], "記述": describe(rows), "印の無い風車（同じ時刻・判定にしない）": {"（風車・出来事）": len(plain_), **{k: {"値のあるもの": len(v), "中央値": float(np.median(v)) if v else None} for k in ("q", "d", "d2", "r") for v in [[r[k] for r in plain_ if r.get(k) is not None]]}, "q が 0.05 以下の割合 %": 100 * float(np.mean([r["q"] <= LOW for r in plain_ if r.get("q") is not None])) if any(r.get("q") is not None for r in plain_) else None, "出来事の平均": {k: spread(events(plain_, k, np.mean), 0, 2) for k in ("d", "d2", "r")}},
         "分けて見た値（判定にしない）": {"印の付いた風車が 5 基以下": judge([r for r in rows if r["印の付いた風車"] <= 5]), "改修の冬（2022/23）を除く": judge([r for r in rows if r.get("冬") != 2022]), "冬ごとの q が 0.05 以下の出来事": {str(w): [sum(v <= LOW for v in Q.values()), len(Q)] for w in sorted({r["冬"] for r in rows if r["動き出した"]}) for Q in [events([r for r in rows if r.get("冬") == w], "q", np.median)]}}}
    with open(out, "x", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1, allow_nan=False)
    print(json.dumps({k: v for k, v in R.items() if k != "分けて見た値（判定にしない）"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"計算": compute, "判定": decide}[sys.argv[1]](*sys.argv[2:])
