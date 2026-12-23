"""段階 73 の数え直し。`実験/216` と `214` の関数は使わず、別の書き方で、全部の（風車・出来事）の見込みから判定まで出し直して 1e-9 で比べる。
  見込みは、回帰も学び直す。印の無い風車の分も全部
  計算：時刻を 10 分の番号でなく日時で扱い、行の選び方は印（真偽の配列）で、合計は印の積で出す（216 は番号の範囲と並びの検索）。使う組も、段階 71 の一覧から作り直す
  判定：216 の JSON の値でなく、ここで出し直した値から。幅は同じ乱数の決まり（種 [73, 問いの番号]）で、まとまりを 1 つずつ数えて出す
  同じ物を使う所：段階 14・17 の配列と段階 71 の印・風向きの部品（hot_suitei）・回帰の部品（scikit-learn。同じ設定）
使い方：.venv/bin/python -I 実験/217_段階73の数え直し.py <結果/生> <計算の JSON> <判定の JSON> [記述へ移した問いの番号…] [保存=<作り直した値の JSON>]"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import importlib.util
import json
import statistics
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FARM = {"Hill": ("段階14/配列2", 2300, list(range(1, 22)), None), "Pen": ("段階17/配列_Pen2", 2050, [1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15], 8), "Kel": ("段階17/配列_Kel2", 2050, [1, 2, 3, 4, 5, 6], None)}
W, same, total, bad = {}, 0, 0, []
H, D = pd.Timedelta(hours=1), pd.Timedelta(days=1)


def check(name, ok):
    global same, total
    total += 1
    same += bool(ok)
    if not ok and len(bad) < 30:
        bad.append(name)


def alike(a, b, name):
    """2 つの値（辞書・並び・数・文字）を、全部の項目で比べる"""
    if isinstance(a, dict) and isinstance(b, dict):
        check(name + "：項目の名前", list(a) == list(b) or set(a) == set(b))
        for k in a:
            if k in b:
                alike(a[k], b[k], f"{name}・{k}")
    elif isinstance(a, list) and isinstance(b, list):
        check(name + "：長さ", len(a) == len(b))
        for k, (x, y) in enumerate(zip(a, b)):
            alike(x, y, f"{name}・{k}")
    elif isinstance(a, float) and isinstance(b, (int, float)) and not isinstance(b, bool):
        check(f"{name}（{a} と {b}）", abs(a - b) <= 1e-9 * max(1, abs(a)))
    else:
        check(f"{name}（{a} と {b}）", type(a) is type(b) and a == b)


def open_(raw, site, a, b):
    folder, rated, number, _ = FARM[site]
    m = np.load(os.path.join(raw, "段階71", f"印_{site}.npz"))
    t = pd.date_range(pd.Timestamp(m["start"].item()), periods=len(m["run"]), freq="10min")
    z = {y: np.load(os.path.join(raw, folder, f"{y}.npz")) for y in sorted(set(t.year))}
    pick = lambda k: np.concatenate([z[y][k][-int((t.year == y).sum()):] for y in z])
    rec = pd.DataFrame({"i": m["i"], "on": pd.to_datetime(m["on"]), "off": pd.to_datetime(m["off"])})
    day, cold = t.normalize(), set()
    for p, q in zip(rec["on"], rec["off"]):
        cold |= set(pd.date_range(p.normalize(), p.normalize() if pd.isna(q) else q.normalize(), freq="D"))
    ice = np.asarray(day.isin(sorted(cold)))
    hide = ice & ((t.year < a) | (t.year > b))
    run, power = m["run"] & ~hide[:, None], pick("power").copy()             # 元の配列の精度（float32）のまま。直すと、相手の真ん中の値が変わり、木の分かれ方まで変わる
    power[hide] = np.nan
    s = importlib.util.spec_from_file_location("hs", os.path.join(HERE, "hot_suitei.py"))
    hs = importlib.util.module_from_spec(s)
    s.loader.exec_module(hs)
    rec["off"] = rec["off"].fillna(rec["on"].dt.normalize() + D)
    W.update(t=t, run=run, power=power, ok=pick("ok"), dir=hs.farm_direction(pick("yaw"), run), ice=ice, rec=rec, season=np.asarray(t.year - (t.month <= 6)), month=np.asarray(t.month), rated=rated, number=number)


def chained(events):
    """出来事の全部（使えないものも）→ まとまりの番号 [7 日, 14 日]"""
    d = pd.DataFrame({"s": pd.to_datetime([v["始まり"] for v in events]), "z": pd.to_datetime([v["終わり"] for v in events])})
    late = d["z"].cummax().shift()
    return np.column_stack([((d["s"] - late) > x * D).cumsum() for x in (7, 14)]).tolist()


def wanted(events, a, b, only):
    out = []
    for k, v in enumerate(events):
        if v["使える"] and a <= pd.Timestamp(v["始まり"]).year <= b:
            for w in v["風車"]:
                if w["使える"] and (only is None or W["number"][w["風車"]] == only):
                    out.append((k, w["風車"], w["始まり"]))
    return out


def fit(i, peers, learn, see):
    from sklearn.ensemble import HistGradientBoostingRegressor
    def table(on, rows):
        v = np.where(on[:, peers], W["power"][:, peers], np.nan)[rows]
        return np.hstack([v, np.sin(np.deg2rad(W["dir"][rows]))[:, None], np.cos(np.deg2rad(W["dir"][rows]))[:, None], np.nanmedian(v, axis=1)[:, None]])
    good = lambda on: on[:, i] & (np.where(on[:, peers], np.isfinite(W["power"][:, peers]), False).sum(1) >= len(peers) / 2) & np.isfinite(W["dir"])
    L, E = np.flatnonzero(good(W["ok"]) & learn), np.flatnonzero(good(W["run"]) & see)
    f = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0).fit(table(W["ok"], L), W["power"][L, i].astype(float)).predict(table(W["run"], E))
    e, p = np.zeros(len(W["t"])), np.zeros(len(W["t"]))
    e[E], p[E] = W["power"][E, i], f
    seen = np.zeros(len(W["t"]), bool)
    seen[E] = True
    return len(L), seen, e, p


def pair(job):
    """1 つの（風車・出来事）を、日時と印で数え直す。loan＝印の無い風車の時に借りる（警報の時刻, 動き出した時刻, 相手）"""
    k, i, at, events, loan = job
    t, v, rec = W["t"], events[k], W["rec"]
    s, z, at = pd.Timestamp(v["始まり"]), pd.Timestamp(v["終わり"]), pd.Timestamp(at)
    peers = sorted(set(range(W["run"].shape[1])) - {i} - set(rec["i"][(rec["on"] <= at + 6 * H) & (rec["off"] >= at - 24 * H)]))
    if loan:
        peers = loan[2]
    out = {"出来事": v["始まり"], "終わり": v["終わり"], "風車": f"T{W['number'][i]:02d}", "印の付いた風車": len(v["風車"]), "まとまり": chained(events)[k], "相手": len(peers), **({"印": False} if loan else {})}
    ten = lambda x: x.floor("10min")
    end = rec["off"][(rec["i"] == i) & (rec["on"] >= s) & (rec["on"] <= z)].max()
    nxt = ten(pd.Timestamp(events[k + 1]["始まり"])) if k + 1 < len(events) else t[-1] + pd.Timedelta(minutes=10)
    prev = ten(pd.Timestamp(events[k - 1]["終わり"])) + pd.Timedelta(minutes=10) + D if k else t[0]
    go = pd.Timestamp(loan[1]) if loan else ten(end) + pd.Timedelta(minutes=10)
    later = t[(t >= go) & (t < min(go + 3 * D, nxt)) & W["run"][:, i]]
    if not len(later):
        return {**out, "動き出した": False}
    back, year = later[0], s.year - (s.month <= 6)
    n, seen, e, p = fit(i, peers, np.isin(W["season"], [year - 1, year + 1]), W["season"] == year)

    def band(a, b, least=3):
        m = seen & np.asarray((t >= a) & (t < b))
        return [int(m.sum()), float(e[m].sum() / p[m].sum() - 1) if m.sum() >= least else None, float(e[m].sum()), float(p[m].sum())]
    c = ten(at)
    B = {f"前 {a}〜{b}": band(c - a * H, c - b * H, 4 if b == 0 else 3) for a, b in ((24, 12), (12, 6), (6, 3), (3, 2), (2, 1), (1, 0))}
    B.update({f"後 {a}〜{b}": band(back + a * H, min(back + b * H, nxt - 6 * H)) for a, b in ((0, 1), (1, 3), (0, 3), (3, 6), (6, 12), (12, 24), (24, 72))})
    first = ten(s)
    B["前 7〜1 日"] = band(max(first - 7 * D, prev), first - D)
    out.update({"動き出した": True, "冬": int(year), "止まっていた行": int((back - c) / pd.Timedelta(minutes=10)), "学んだ行": n, "帯": B, "q": None, "d": None, "d2": None, "r": None, "①": 0, "②": 0})
    if B["前 1〜0"][1] is not None:
        m = seen & np.asarray((t >= c - H) & (t < c))
        out["直前の見込み kW"] = size = float(p[m].sum() / m.sum())
        f = pd.DataFrame({"h": t.floor("h"), "e": e, "p": p, "n": seen.astype(int), "ice": W["ice"]})[(t >= first - 60 * D) & (t < first + 60 * D)]
        q = f.groupby("h").agg(e=("e", "sum"), p=("p", "sum"), n=("n", "sum"), ice=("ice", "any"), full=("e", "size"))
        q = q[(q["full"] == 6) & (q["n"] >= 4) & ~q["ice"]]
        q = q[((q.index + H <= first - D) | (q.index >= back + 3 * D)) & ((q["p"] / q["n"] / size - 1).abs() <= .25)]
        x = (q["e"] / q["p"] - 1).to_numpy()
        out["①"], out["①の分位（5・50・95%）"] = len(x), [float(np.quantile(x, u)) for u in (.05, .5, .95)] if len(x) else None
        if len(x) >= 50:
            out["q"] = (1 + sum(1 for u in x if u <= B["前 1〜0"][1])) / (len(x) + 1)
            out["①で深い割合"] = [sum(1 for u in x if u <= y) / len(x) for y in (-.2, -.3, -.4)]
            away, late = q.index[x <= np.quantile(x, .05)], {"0〜3": [], "24〜72": []}
            for h in away:
                z0 = h + H + (back - c)
                for n_, (a, b) in (("0〜3", (0, 3)), ("24〜72", (24, 72))):
                    if not W["ice"][np.asarray((t >= h) & (t < z0 + b * H))].any():
                        u = band(z0 + a * H, z0 + b * H)[1]
                        late[n_] += [] if u is None else [u]
            out["低い 1 時間の後"] = {n_: [len(u), float(np.mean(u)) if u else None] for n_, u in late.items()}
    r, stops = pd.Series(W["run"][:, i]), []
    size = B["後 0〜3"][3] / B["後 0〜3"][0] if B["後 0〜3"][1] is not None else None
    block = (r != r.shift()).cumsum()
    for _, g in r.groupby(block) if size else []:
        a, b = g.index[0], g.index[-1] + 1
        if r[a] or not 6 <= b - a <= 36 or a < 6 or b + 18 > len(r) or W["season"][a] != year or W["month"][a] not in (11, 12, 1, 2, 3, 4):
            continue
        if W["ice"][a:b + 18].any() or r[a - 6:a].sum() < 4 or np.nansum(W["power"][a:b, i] < W["rated"] / 100) < 6:
            continue
        n_, u, _, f_ = band(t[b], t[b] + 3 * H)
        if u is not None:
            big = f_ / n_ / size
            stops.append((max(big, 1 / big), u))
    if size:
        near_ = pd.DataFrame(stops, columns=["x", "u"]).sort_values("x", kind="stable")
        near_ = near_[near_["x"] <= 3].head(10)
        out["②（大きさをそろえない）"], out["②のいちばん遠い倍率"] = len(stops), float(near_["x"].max()) if len(near_) else None
        out["②"], out["②の中央値"] = len(near_), float(near_["u"].median()) if len(near_) else None
        if len(near_) >= 5:
            out["d"] = B["後 0〜3"][1] - out["②の中央値"]
        if out.get("低い 1 時間の後", {"0〜3": [0]})["0〜3"][0] >= 5:
            out["d2"] = B["後 0〜3"][1] - out["低い 1 時間の後"]["0〜3"][1]
    if B["後 24〜72"][1] is not None and B["前 7〜1 日"][1] is not None:
        out["r"] = B["後 24〜72"][1] - B["前 7〜1 日"][1]
    return out


# ---------- 判定 ----------
def table(rows, key, how):
    d = pd.DataFrame([{"s": pd.Timestamp(r["出来事"]), "k7": r["まとまり"][0], "k14": r["まとまり"][1], "v": r[key]} for r in rows if r.get(key) is not None], columns=["s", "k7", "k14", "v"])
    return d.groupby("s", as_index=False).agg({"k7": "first", "k14": "first", "v": how}).sort_values("s").reset_index(drop=True)


def width(d, by, seed):
    from scipy.special import stdtrit
    if not len(d):
        return {"出来事": 0, "まとまり": 0, "平均": None, "5%": None, "95%": None, "引き直しの端": None, "t の端": None}
    g = (d["v"] * 100).groupby(d[by]).agg(["sum", "size"]).to_numpy(float)
    n, mean = len(g), float(d["v"].mean() * 100)
    draw = np.random.default_rng([73, seed]).integers(0, n, (9999, n))
    m = [g[x, 0].sum() / g[x, 1].sum() for x in draw]
    a = [float(np.quantile(m, .05)), float(np.quantile(m, .95))]
    b = None
    if n > 1:
        far = sum((x - mean * c) ** 2 for x, c in g)
        w = float(stdtrit(n - 1, .95)) * (far * n / (n - 1)) ** .5 / len(d)
        b = [float(mean - w), float(mean + w)]
    ends = a if b is None else [min(a[0], b[0]), max(a[1], b[1])]
    return {"出来事": len(d), "まとまり": n, "平均": mean, "5%": ends[0], "95%": ends[1], "引き直しの端": a, "t の端": b}


def verdict(rows, drop=()):
    q, d, l, r = table(rows, "q", "median"), table(rows, "d", "mean"), table(rows, "d2", "mean"), table(rows, "r", "mean")
    many = lambda x, k: k not in drop and len(x) > 14 and x["k7"].nunique() > 9
    k, x, x2, y = int((q["v"] <= .05).sum()), width(d, "k7", 2), width(l, "k7", 2), width(r, "k7", 3)
    both = [v["95%"] for v in (x, x2) if v["95%"] is not None]
    share = k / len(q) if len(q) else None
    return {"1": {"答え": (2 * k >= len(q)) if many(q, "1") else None, "q が 0.05 以下の出来事": k, "値のある出来事": len(q), "まとまり": int(q["k7"].nunique()), "割合": share, "境目（40〜60%）": share is not None and .4 <= share <= .6},
            "2": {"答え": (x["95%"] < 0 and x2["95%"] < 0) if many(d, "2") and many(l, "2") else None, "停止の後との差 d": x, "低い 1 時間の後との差 d2": x2, "境目（大きい方の上の端が −1〜+1）": len(both) == 2 and abs(max(both)) <= 1, "14 日でつないだ d・d2": [width(d, "k14", 2), width(l, "k14", 2)]},
            "3": {"答え": (max(abs(y["5%"]), abs(y["95%"])) <= 2) if many(r, "3") else None, **y, "境目（どちらかの端が ±1.5〜±2.5）": y["5%"] is not None and (1.5 <= abs(y["5%"]) <= 2.5 or 1.5 <= abs(y["95%"]) <= 2.5), "14 日でつないだ幅": width(r, "k14", 3)}}


def words(J):
    a, b, c = (J[k]["答え"] for k in ("1", "2", "3"))
    if a is None:
        return ["数が足りず分からない", "入れない"]
    if not a:
        return ["警報の時刻に低かった出来事は、半分に届かなかった", "見えたとは言えない例"]
    if not c:
        return ["警報の時刻に低かった。戻ったとは言えない", "見えたとは言えない例（警報の時刻に低かった）"]
    if b:
        return ["警報の時に、相手から見込んだ値より下がり、動き出した後も残り、1〜3 日で戻った", "下がって戻った例"]
    return ["警報の時刻に低く、1〜3 日後には前の週の水準だった。低い時を選んだことで出る分と分けていない", "見えたとは言えない例（警報の時刻に低かった）"]


def notes(rows):
    live = [r for r in rows if r["動き出した"]]
    B = {}
    for n in live[0]["帯"] if live else []:
        v = 100 * table([{**r, "x": r["帯"][n][1]} for r in live], "x", "mean")["v"].to_numpy()
        B[n] = {"出来事": len(v), "25・50・75%": [float(np.quantile(v, u)) for u in (.25, .5, .75)] if len(v) else None, "下がった出来事": int(sum(v < 0))}
    has = [r for r in rows if r.get("q") is not None]
    med = lambda k: float(statistics.median([r.get(k, 0) for r in live])) if live else None
    two = pd.DataFrame([{"s": r["出来事"], "c": r["冬"], "d": r["d"], "d2": r["d2"], "r": r["r"], "a2": r["帯"]["後 0〜3"][2], "b2": r["帯"]["後 0〜3"][3] * (1 + (r["低い 1 時間の後"]["0〜3"][1] if r["d2"] is not None else 0)), "a": r["帯"]["後 0〜3"][2], "b": r["帯"]["後 0〜3"][3] * (1 + (r.get("②の中央値") or 0)), "x": r["帯"]["後 24〜72"][2], "y": r["帯"]["後 24〜72"][3] * (1 + (r["帯"]["前 7〜1 日"][1] or 0))} for r in live], columns=["s", "c", "d", "d2", "r", "a", "b", "a2", "b2", "x", "y"])
    def pooled(key, up, down):
        g = two[two[key].notna()].groupby("s")[[up, down]].mean()
        return 100 * float(g[up].sum() / g[down].sum() - 1) if len(g) else None
    mean = lambda f, key: 100 * float(f[f[key].notna()].groupby("s")[key].mean().mean()) if f[key].notna().any() else None
    two[["d", "d2", "r"]] = two[["d", "d2", "r"]].astype(float)
    far = {n: table([{**r, "x": r["低い 1 時間の後"][n][1]} for r in rows if r.get("低い 1 時間の後")], "x", "mean")["v"] for n in ("0〜3", "24〜72")}
    none = lambda f: sum(1 for r in rows if f(r))
    return {"帯": B, "深い低下の割合 %（−20・−30・−40% 以下）": {"見込みの出力をそろえた、着氷の日の外の 1 時間（風車・出来事の平均）": [100 * statistics.fmean(r["①で深い割合"][j] for r in has) for j in range(3)] if has else None, "警報の直前（風車・出来事）": [100 * sum(r["帯"]["前 1〜0"][1] <= u for r in has) / len(has) for u in (-.2, -.3, -.4)] if has else None},
            "合計どうしの d・d2・r %": [pooled("d", "a", "b"), pooled("d2", "a2", "b2"), pooled("r", "x", "y")], "冬を 1 つずつ抜いた d・d2・r の平均 %": {str(c): [mean(two[two["c"] != c], v) for v in ("d", "d2", "r")] for c in sorted(set(two["c"]))}, "低い 1 時間（下から 5%）の後 %": {n: [len(v), 100 * float(v.mean()) if len(v) else None] for n, v in far.items()},
            "値の無かった（風車・出来事）": {"q": none(lambda r: r.get("q") is None), "d": none(lambda r: r.get("d") is None), "d2": none(lambda r: r.get("d2") is None), "r": none(lambda r: r.get("r") is None), "q：直前の 1 時間の行が足りない": none(lambda r: r["動き出した"] and r["帯"]["前 1〜0"][0] < 4), "q：①が足りない": none(lambda r: r["動き出した"] and r["帯"]["前 1〜0"][0] >= 4 and r["①"] < 50), "d：②が足りない": none(lambda r: r["動き出した"] and r["帯"]["後 0〜3"][0] >= 3 and r["②"] < 5)},
            "①の数の中央値": med("①"), "②の数の中央値（使った・そろえない）": [med("②"), med("②（大きさをそろえない）")] if live else None, "②のいちばん遠い倍率の中央値": float(statistics.median(v)) if (v := [r["②のいちばん遠い倍率"] for r in live if r.get("②のいちばん遠い倍率") is not None]) else None, "止まっていた時間の中央値": med("止まっていた行") / 6 if live else None}


def remake(raw, site, y0, y1):
    """（本物の（風車・出来事）, 印の無い風車）を、元の配列から全部作り直す"""
    E = json.load(open(os.path.join(raw, "段階71", "件数.json"), encoding="utf-8"))["発電所ごと"][site]["出来事の一覧"]
    open_(raw, site, y0, y1)
    K = wanted(E, y0, y1, FARM[site][3])
    with get_context("spawn").Pool(6, open_, (raw, site, y0, y1)) as p:
        mine = p.map(pair, [(*k, E, None) for k in K], chunksize=1)
        extra, done = [], set()
        for (k, i, at), r in sorted(zip(K, mine), key=lambda q: (q[0][0], pd.Timestamp(q[0][2]).floor("10min"), q[0][1])):     # 出来事ごとに、いちばん早い警報の時刻を借りる
            if k in done or not r["動き出した"]:
                continue
            done.add(k)
            c = pd.Timestamp(at)
            near = set(W["rec"]["i"][(W["rec"]["on"] <= c + 6 * H) & (W["rec"]["off"] >= c - 24 * H)]) | {w["風車"] for w in E[k]["風車"]}
            rest = sorted(set(range(W["run"].shape[1])) - near)
            if len(rest) > 5:
                extra += [(k, x, at, E, (at, c.floor("10min") + r["止まっていた行"] * pd.Timedelta(minutes=10), [y for y in rest if y != x])) for x in rest]
        calm = p.map(pair, extra, chunksize=1)
    return mine, calm


def compare(C, J, mine, calm, site, y0, y1, drop):
    """216 の 2 つの JSON と、作り直した値を、全部の項目で比べる"""
    key = lambda r: (r["出来事"], r["風車"])
    check("発電所と年", [C["発電所"], C["年"]] == [site, [y0, y1]] and set(C) == {"発電所", "年", "一覧", "印の無い風車"})
    for name, theirs, ours in (("一覧", C["一覧"], mine), ("印の無い風車", C["印の無い風車"], calm)):
        check(f"{name}の組が、過不足なく 1 つずつ", sorted(map(key, theirs)) == sorted(map(key, ours)) and len(set(map(key, theirs))) == len(theirs))
        D_ = {key(r): r for r in theirs}
        for r in ours:
            alike(D_.get(key(r), {}), r, f"{name} {r['出来事']} {r['風車']}")
    V = verdict(mine, drop)
    have = lambda k: [r[k] for r in calm if r.get(k) is not None]
    quiet = {"（風車・出来事）": len(calm), **{k: {"値のあるもの": len(have(k)), "中央値": float(statistics.median(have(k))) if have(k) else None} for k in ("q", "d", "d2", "r")}, "q が 0.05 以下の割合 %": 100 * sum(v <= .05 for v in have("q")) / len(have("q")) if have("q") else None, "出来事の平均": {k: width(table(calm, k, "mean"), "k7", 2) for k in ("d", "d2", "r")}}
    low = lambda rows: (lambda q: [int((q["v"] <= .05).sum()), len(q)])(table(rows, "q", "median"))
    alike(J, {"発電所": site, "年": [y0, y1], "（風車・出来事）": len(mine), "出来事": len({r["出来事"] for r in mine}), "動き出さなかったもの": len([r for r in mine if not r["動き出した"]]), "判定": V, "書くこと": words(V)[0], "3c 節の札": words(V)[1], "記述": notes(mine), "印の無い風車（同じ時刻・判定にしない）": quiet,
              "分けて見た値（判定にしない）": {"印の付いた風車が 5 基以下": verdict([r for r in mine if r["印の付いた風車"] < 6]), "改修の冬（2022/23）を除く": verdict([r for r in mine if r.get("冬") != 2022]), "冬ごとの q が 0.05 以下の出来事": {str(w): low([r for r in mine if r.get("冬") == w]) for w in sorted({r["冬"] for r in mine if r["動き出した"]})}}}, "判定の JSON")


def main(raw, a, b, *drop):
    keep = [v[3:] for v in drop if v.startswith("保存=")]
    drop = [v for v in drop if not v.startswith("保存=")]
    C, J = (json.load(open(p, encoding="utf-8")) for p in (a, b))
    site, (y0, y1) = C["発電所"], C["年"]
    mine, calm = remake(raw, site, y0, y1)
    if keep:
        json.dump([mine, calm], open(keep[0], "x", encoding="utf-8"), ensure_ascii=False)
    compare(C, J, mine, calm, site, y0, y1, drop)
    print(f"数え直し：{same}/{total} が同じ", bad)
    sys.exit(0 if same == total else 1)


if __name__ == "__main__":
    main(*sys.argv[1:])
