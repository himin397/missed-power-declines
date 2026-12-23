"""段階 72（探索）：着氷の警報の前と、動き出した後の出力を、記録の無い相手の風車から見込んだ値と比べる（Hill of Towie・2016〜2018 年だけ）。
取り決め＝`結果/段階72_着氷の警報の前後の出力_探索の取り決め_2026-12-20.md`
使い方（.venv/bin/python -I 実験/214_… に続けて）：<結果/生> <出力の JSON（まだ無いもの）> [にせの選び方＝ずれだけ（1 回目）／大きさも（2 回目）]   （2019 年から後は、この段階では開けない）
  2 回目で足したもの（2026-12-20・1 回目を見た後）：①にせの警報を、最後の 1 時間の見込みの出力もそろえて（±25%）選び、1 件につき 10 行までくじで選んで平均する ②出来事ごとの割合の平均のほかに、実際と見込みの合計どうしで割った値と、出来事を引き直した幅
  3 回目で直したもの（2026-12-20・Codex round-90）：①見る行（基準の 7 日前〜動き出した後 3 日）を、年をまたぐ時も、学ぶ行から外す ②にせの警報の日時を残す ③まとめは「1 つの風車のにせの反復 → 出来事の中の風車 → 出来事」の順に平均する ④(c) にも、2 つの帯の両方に 3 行以上を求める。組をそろえた比べと幅は `実験/215`"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import importlib.util
import json
import sys
from multiprocessing import get_context

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("hs", os.path.join(HERE, "hot_suitei.py"))
H = importlib.util.module_from_spec(s)
s.loader.exec_module(H)
OPEN, HOUR, DAY = (2016, 2017, 2018), 6, 144
PRE = {"前 24〜12": (-24, -12), "前 12〜6": (-12, -6), "前 6〜3": (-6, -3), "前 3〜2": (-3, -2), "前 2〜1": (-2, -1), "前 1〜0": (-1, 0), "(a) 前 6〜2": (-6, -2)}
POST = {"後 0〜1": (0, 1), "後 1〜3": (1, 3), "後 3〜6": (3, 6), "後 6〜12": (6, 12), "後 12〜24": (12, 24), "後 24〜72": (24, 72), "(b) 後 0〜3": (0, 3)}
G = {}


def read(raw, years):
    """出力・向き・使える行・運転の印（どれも、開いてよい年だけ）と、行 0 の時刻"""
    if not set(years) <= set(OPEN) or list(years) != list(range(years[0], years[-1] + 1)):
        raise SystemExit(f"止める：この段階で開けるのは {OPEN} の続いた年だけ")
    z = [np.load(os.path.join(raw, "段階14", "配列2", f"{y}.npz")) for y in years]
    D = {k: np.concatenate([v[k] for v in z]) for k in ("power", "yaw", "ok")}
    m, t0 = np.load(os.path.join(raw, "段階71", "印_Hill.npz")), np.datetime64(f"{years[0]}-01-01", "s")
    a = int((t0 - m["start"].astype("datetime64[s]")) // np.timedelta64(600, "s"))
    run = m["run"][a:a + len(D["ok"])]
    return {**D, "run": run, "dir": H.farm_direction(D["yaw"], run), "t0": t0, "year": (t0 + np.arange(len(run)) * np.timedelta64(600, "s")).astype("datetime64[Y]").astype(int) + 1970,
            "rec": (m["i"], m["on"].astype("datetime64[s]"), m["off"].astype("datetime64[s]"), m["code"])}


def start(raw, years):
    G.update(read(raw, years))


def guess(i, peers, train, rows):
    """相手 peers の出力と風向きから、風車 i を見込む。train＝学ぶ行（使える行だけ）・rows＝見る行（運転の印の行だけ）。（見た行の番号, 実際, 見込み）"""
    from sklearn.ensemble import HistGradientBoostingRegressor

    def take(k, on):
        ref = np.where(on[np.ix_(k, peers)], G["power"][np.ix_(k, peers)], np.nan)
        use = on[k, i] & (2 * np.isfinite(ref).sum(1) >= len(peers)) & np.isfinite(G["dir"][k])
        r, ref = np.deg2rad(G["dir"][k][use]), ref[use]
        return k[use], np.column_stack([ref, np.sin(r), np.cos(r), np.nanmedian(ref, 1)]) if use.any() else None, G["power"][k[use], i].astype(float)
    _, x, y = take(train, G["ok"])
    k, u, e = take(rows, G["run"])
    if x is None or len(y) < 1000 or u is None:
        return k[:0], e[:0], e[:0]
    f = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0).fit(x, y).predict(u)
    return k, e, f


def ratio(k, e, f, a, b):
    """行 a〜b の（行の数, ずれ, 実際の合計, 見込みの合計）"""
    m = (k >= a) & (k < b)
    return [int(m.sum()), float(e[m].sum() / f[m].sum() - 1) if m.sum() and f[m].sum() > 0 else None, float(e[m].sum()), float(f[m].sum())]


def bands(k, e, f, t, back, first, stop):
    """時間の帯ごとの（行の数, ずれ）。t＝警報の行・back＝動き出した行・first＝出来事の始まりの行・stop＝その後に同じ風車の記録か別の出来事が始まる行"""
    out = {n: ratio(k, e, f, t + a * HOUR, t + b * HOUR) for n, (a, b) in PRE.items()}
    out |= {n: ratio(k, e, f, back + a * HOUR, min(back + b * HOUR, stop)) for n, (a, b) in POST.items()}
    out["基準 前 7〜1 日"] = ratio(k, e, f, first - 7 * DAY, first - DAY)
    return out


def learn(y, a, b):
    """学ぶ行：出来事のある年を除いた残りの年から、見る行 a〜b も除く（年をまたぐ出来事のため）"""
    m = G["year"] != y
    m[a:b] = False
    return np.flatnonzero(m)


def one(job):
    """1 つの（風車・出来事）"""
    i, peers, t, off, first, stop, y, tag = job
    n = len(G["run"])
    back = next((p for p in range(off, min(off + 3 * DAY, n)) if G["run"][p, i]), None)
    if back is None:
        return None
    a, b = max(first - 7 * DAY, 0), min(back + 3 * DAY, n)
    k, e, f = guess(i, peers, learn(y, a, b), np.arange(a, b))
    return {**tag, "風車": H.T[i], "相手": len(peers), "止まっていた時間": (back - t) / HOUR, "帯": bands(k, e, f, t, back, first, stop)}


def jobs(events):
    """段階 71 の使える（風車・出来事）→ one に渡す並び。最後の記録の終わりから後に動き出した所を「後」にする"""
    i_, on, off, code = G["rec"]
    off = np.where(np.isnat(off), on.astype("datetime64[D]") + np.timedelta64(1, "D"), off).astype("datetime64[s]")
    row = lambda v: int((np.datetime64(v, "s") - G["t0"]) // np.timedelta64(600, "s"))
    out, n = [], len(G["run"])
    for q, v in enumerate(events):
        a, b = np.datetime64(v["始まり"], "s"), np.datetime64(v["終わり"], "s")
        nxt = row(events[q + 1]["始まり"]) if q + 1 < len(events) else n
        if not v["使える"] or not 0 <= row(a) < n:
            continue
        for w in v["風車"]:
            if w["使える"]:
                j, t = w["風車"], np.datetime64(w["始まり"], "s")
                near = set(i_[(on <= t + np.timedelta64(6, "h")) & (off >= t - np.timedelta64(24, "h"))].tolist())
                peers = [p for p in range(G["run"].shape[1]) if p != j and p not in near]
                end = off[(i_ == j) & (on >= a) & (on <= b)].max()
                out.append((j, peers, row(t), row(end) + 1, row(a), nxt, int(v["始まり"][:4]), {"出来事": v["始まり"], "印の付いた風車": len(v["風車"])}))
    return out


def fakes(real, done, level, seed=72):
    """にせの警報：着氷の記録が前後 7 日に無い 5〜10 月に、同じ風車・同じ相手で、最後の 1 時間のずれが、本物の直前 1 時間のずれと同じくらい低い（差が 0.02 まで）行を、くじで 1 つ選ぶ。止まっていた時間も本物と同じと置く"""
    i_, on, off, code = G["rec"]
    g, n = np.random.default_rng(seed), len(G["run"])
    mon = (G["t0"] + np.arange(n) * np.timedelta64(600, "s")).astype("datetime64[M]").astype(int) % 12 + 1
    calm = np.isin(mon, range(5, 11))
    for a, b in zip(on, np.where(np.isnat(off), on, off)):
        p, q = (int((v - G["t0"]) // np.timedelta64(600, "s")) for v in (a, b))
        calm[max(p - 7 * DAY, 0):max(q + 7 * DAY, 0)] = False
    return [(*job, d["帯"]["前 1〜0"][1], d["止まっていた時間"], calm, int(g.integers(2 ** 31)), d["帯"]["前 1〜0"][3] / d["帯"]["前 1〜0"][0] if level else None) for job, d in zip(real, done) if d is not None and d["帯"]["前 1〜0"][1] is not None]


def fake(job):
    i, peers, _, _, _, _, y, tag, low, gap, calm, seed, level = job
    k, e, f = guess(i, peers, np.flatnonzero(G["year"] != y), np.flatnonzero(calm & (G["year"] == y)))
    if not len(k):
        return None
    n = len(G["run"])
    A, B, C = np.zeros(n + 1), np.zeros(n + 1), np.zeros(n + 1)
    A[k + 1], B[k + 1], C[k + 1] = e, f, 1
    A, B, C = np.cumsum(A), np.cumsum(B), np.cumsum(C)
    t = np.arange(DAY, n - 4 * DAY)
    with np.errstate(invalid="ignore", divide="ignore"):
        d, big = (A[t] - A[t - HOUR]) / (B[t] - B[t - HOUR]) - 1, (B[t] - B[t - HOUR]) / (C[t] - C[t - HOUR])
        like = np.ones(len(t), bool) if level is None else np.abs(big / level - 1) <= .25
    good = t[like & (C[t] - C[t - HOUR] >= 4) & (np.abs(d - low) <= .02) & calm[t - DAY] & calm[t + 3 * DAY] & (C[t] - C[t - 36] >= 18)]
    if not len(good):
        return None
    g, out = np.random.default_rng(seed), []
    for p in [g.choice(good)] if level is None else g.choice(good, min(10, len(good)), replace=False):
        out.append({**tag, "風車": H.T[i], "相手": len(peers), "選べた行": len(good), "にせの時刻": str(G["t0"] + np.timedelta64(int(p) * 600, "s")), "帯": bands(k, e, f, int(p), int(p) + int(round(gap * HOUR)), int(p), n)})
    return out


NAMES = [*PRE, *POST, "基準 前 7〜1 日", "(c) 戻り"]


def value(b, n):
    """1 つの帯の（ずれ, 実際の合計, 見込みの合計）。3 行に満たなければ None。(c)＝(b) − 後 24〜72（両方に 3 行以上）。合計は (c) には無い"""
    if n == "(c) 戻り":
        p, q = value(b, "(b) 後 0〜3"), value(b, "後 24〜72")
        return None if None in (p, q) else (p[0] - q[0], np.nan, np.nan)
    return None if b[n][0] < 3 or b[n][1] is None else tuple(b[n][1:])


def units(rows):
    """（出来事, 風車）→ 行の並び（本物は 1 つ・にせは反復の全部）"""
    out = {}
    for q in rows:
        for r in (q if isinstance(q, list) else [q]) if q else []:
            out.setdefault((r["出来事"], r["風車"]), []).append(r)
    return out


def turbine(reps, n):
    """1 つの（風車・出来事）の値：使える反復の平均。使えるものが無ければ None"""
    v = [x for x in (value(r["帯"], n) for r in reps) if x is not None]
    return np.mean(v, 0) if v else None


def events(U, n, keys=None):
    """出来事 → その中の風車の平均（ずれ, 実際, 見込み）"""
    E = {}
    for k, reps in U.items():
        v = turbine(reps, n) if keys is None or k in keys else None
        if v is not None:
            E.setdefault(k[0], []).append(v)
    return {e: np.mean(v, 0) for e, v in E.items()}


def lump(rows, few=None):
    """帯ごとの、出来事の数・平均・中央値・SD・下がった出来事の数・合計で割った値（幅は付けない。にせの側は同じ日を使い回すことがあるため）"""
    U, out = {k: v for k, v in units(rows).items() if few is None or v[0]["印の付いた風車"] <= few}, {}
    for n in NAMES:
        v = np.array(list(events(U, n).values())).reshape(-1, 3)
        out[n] = {"出来事": len(v), "平均 %": 100 * float(v[:, 0].mean()) if len(v) else None, "中央値 %": 100 * float(np.median(v[:, 0])) if len(v) else None, "SD %": 100 * float(v[:, 0].std(ddof=1)) if len(v) > 1 else None, "下がった出来事": int((v[:, 0] < 0).sum()),
                  "合計で割った %": 100 * float(v[:, 1].sum() / v[:, 2].sum() - 1) if len(v) and n != "(c) 戻り" else None}
    return out


def main(raw, out, *rest):
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    years, level = list(OPEN), rest == ("大きさも",)
    if rest not in (("大きさも",), ("ずれだけ",)):
        raise SystemExit("止める：にせの選び方は「ずれだけ」か「大きさも」")
    start(raw, years)
    J = jobs(json.load(open(os.path.join(raw, "段階71", "件数.json"), encoding="utf-8"))["発電所ごと"]["Hill"]["出来事の一覧"])
    with get_context("spawn").Pool(6, start, (raw, years)) as p:
        real = p.map(one, J, chunksize=1)
        false = p.map(fake, fakes(J, real, level), chunksize=1)
    R = {"（風車・出来事）": len(J), "動き出さなかったもの": sum(r is None for r in real), "にせの警報が選べた数": sum(r is not None for r in false),
         "全部": lump(real), "印の付いた風車が 5 基以下": lump(real, 5), "にせの警報（全部に対応）": lump(false), "にせの警報（5 基以下に対応）": lump(false, 5), "一覧": real, "にせの一覧": false}
    json.dump(R, open(out, "x", encoding="utf-8"), ensure_ascii=False, indent=1, allow_nan=False)
    print(json.dumps({k: v for k, v in R.items() if "一覧" not in k and not isinstance(v, dict)}, ensure_ascii=False))
    for k in ("全部", "印の付いた風車が 5 基以下", "にせの警報（全部に対応）", "にせの警報（5 基以下に対応）"):
        print("==", k)
        for n, v in R[k].items():
            f = lambda x: "—" if v[x] is None else f"{v[x]:.1f}"
            print(f"{n:<14} 出来事 {v['出来事']:>3}  平均 {f('平均 %'):>6}  中央値 {f('中央値 %'):>6}  SD {f('SD %'):>6}  下がった {v['下がった出来事']:>2}  合計 {f('合計で割った %')}")


if __name__ == "__main__":
    main(*sys.argv[1:])
