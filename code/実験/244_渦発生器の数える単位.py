"""段階 79：変化 D と、数える単位（10 分・1 日・7 日・14 日）ごとの標準誤差・片側 p。
  D ＝（後の Σ実際 ÷ Σ見込み）÷（前の Σ実際 ÷ Σ見込み）− 1。標準誤差は、比の線形化：単位ごとの（実際 − 比 × 見込み）の和の二乗和から（前と後を足す）。
下見（印 0 と作り物の組だけ）：.venv/bin/python -I 実験/244_….py 下見 <zip> <出力.json>
本番（指紋の後に 1 回）：       .venv/bin/python -I 実験/244_….py 本番 <zip> <出力.json>"""
import importlib.util
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location("m243", os.path.join(HERE, "243_渦発生器の前だけで見分けられる大きさ.py"))
M = importlib.util.module_from_spec(_s)
_s.loader.exec_module(M)
import numpy as np  # noqa: E402（243 が、並列の数を決めてから読む）
from scipy import stats  # noqa: E402

UNITS = {"10 分": None, "1 日": 1, "7 日": 7, "14 日": 14}
WAYS = ("対照と気象塔", "対照と風向き")


def blocks(day, L):
    """初めの日から L 日ずつの番号。L 日に足りない終わりの日は、最後のまとまりに入れる"""
    k = (day - day.min()) // L
    return np.minimum(k, max((day.max() - day.min() + 1) // L, 1) - 1)


def measure(y, f, day, before, after):
    """実際・見込み・日・前・後 → D と、単位ごとの標準誤差・単位の数・片側 p（上がる側）"""
    r1, r0 = y[after].sum() / f[after].sum(), y[before].sum() / f[before].sum()
    out = {"D": float(r1 / r0 - 1), "後の比": float(r1), "前の比": float(r0)}
    for name, L in UNITS.items():
        v, n = 0.0, []
        for m, r in ((after, r1), (before, r0)):
            u = (y[m] - r * f[m]) / f[m].sum() / r
            k = np.arange(m.sum()) if L is None else blocks(day[m], L)
            s = np.bincount(np.unique(k, return_inverse=True)[1], weights=u)
            v += len(s) / max(len(s) - 1, 1) * (s ** 2).sum()
            n.append(len(s))
        if min(n) < 2:                                              # 単位が 1 つでは、ばらつきが出せない
            out[name] = {"SE": None, "後の単位": n[0], "前の単位": n[1], "z": None, "p": None}
            continue
        se = v ** 0.5 * (r1 / r0)
        out[name] = {"SE": float(se), "後の単位": n[0], "前の単位": n[1], "z": float(out["D"] / se), "p": float(stats.t.sf(out["D"] / se, n[0] - 1))}
    return out


def expected(d, before, after, way):
    f = M.crossed(d, before, M.INPUTS[way])
    f[after] = M.expect(d, before, after, M.INPUTS[way])
    return f


def quiet(job):
    """付ける前の中の偽の境目 1 つ。見る = y（試す 1 基）か c（対照の 1 基）"""
    path, name, first, way, forward, *who = job
    who = who[0] if who else "y"
    d = M.load(path, name)
    ok, day = (d["after"] == 0).to_numpy(), d["day"].to_numpy()
    after = ok & (day >= first) & (day < first + M.WINDOW)
    before = ok & ((day < first - M.GAP) if forward else ((day < first - M.GAP) | (day >= first + M.WINDOW + M.GAP)))
    if after.sum() < 2500 or before.sum() < 8000:
        return None
    d = d.assign(y=d[who])
    return {"組": name[24:-5], "始まり": first, "見込み": way + ("" if who == "y" else "（対照を見る）"), "前だけで学ぶ": forward, "後の行": int(after.sum()), **measure(d["y"].to_numpy(), expected(d, before, after, way), day, before, after)}


def preview(path, out):
    jobs = [(path, n, s, w, fw) for n, last in ((M.VG, 416), (M.PITCH, 213)) for s in range(0, last - M.WINDOW + 1, 14) for w in WAYS for fw in (False, True) if not fw or s >= 150]
    jobs += [(path, M.VG, s, "気象塔だけ", fw, "c") for s in range(0, 416 - M.WINDOW + 1, 14) for fw in (False, True) if not fw or s >= 150]
    with ProcessPoolExecutor(6) as ex:
        rows = [r for r in ex.map(quiet, jobs) if r]
    table = []
    for key in sorted({(r["組"], r["見込み"], r["前だけで学ぶ"]) for r in rows}):
        g = [r for r in rows if (r["組"], r["見込み"], r["前だけで学ぶ"]) == key]
        D = np.array([r["D"] for r in g])
        table.append({"組": key[0], "見込み": key[1], "前だけで学ぶ": key[2], "数": len(g), "D の二乗平均の根": float((D ** 2).mean() ** 0.5),
                      **{u: {"SE の中央値": float(np.median([r[u]["SE"] for r in g])), "z の二乗平均の根": float(np.mean([r[u]["z"] ** 2 for r in g]) ** 0.5),
                             "片側 p<0.05（上がった）": sum(r[u]["p"] < 0.05 for r in g), "両側 p<0.05": sum(min(r[u]["p"], 1 - r[u]["p"]) < 0.025 for r in g)} for u in UNITS}})
    json.dump({"表": table, "偽の境目": rows}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for t in table:
        print(t["組"], t["見込み"], "前だけ" if t["前だけで学ぶ"] else "前後", "n", t["数"], "D の根 %.2f%%" % (100 * t["D の二乗平均の根"]),
              *(f"| {u}: SE {100 * t[u]['SE の中央値']:.2f}% z {t[u]['z の二乗平均の根']:.1f} 上がった {t[u]['片側 p<0.05（上がった）']} 両側 {t[u]['両側 p<0.05']}" for u in UNITS))


MAIN, UNIT, CALM = "対照と風向き", "7 日", 1.25      # 主の見込み・主の単位・厳しい側の補助で標準誤差に掛ける数
LINE, EDGE = 0.05, (0.03, 0.10)
SPANS = {"全部": None, "はじめの 14 日": 14, "はじめの 35 日": 35}    # 14 日＝Lee 2015・35 日＝Shin 2018 の「後」の長さ


def judge(m):
    """measure の答え → 判定 1（7 日のまとまり）・厳しい側の補助（標準誤差を 1.25 倍）・判定 2（10 分を独立と見る）"""
    df, yes = m[UNIT]["後の単位"] - 1, lambda p: {"p": p, "答え": "はい" if p < LINE else "いいえ", "境目": EDGE[0] <= p <= EDGE[1]}
    q = stats.t.ppf(0.95, df) * m[UNIT]["SE"]
    return {"判定 1": yes(m[UNIT]["p"]), "厳しい側": yes(float(stats.t.sf(m[UNIT]["z"] / CALM, df))), "判定 2": yes(m["10 分"]["p"]), "90% の幅": [m["D"] - q, m["D"] + q]}


def running(d, before):
    """2 基とも、付ける前の同じ風速（1 m/s ごと）の出力の中央値の半分以上の行（真偽）。付ける前の行が 30 に満たない風速では外さない"""
    k, ok = np.floor(d["V"].to_numpy()).astype(int), np.ones(len(d), bool)
    for who in ("y", "c"):
        v = d[who].to_numpy()
        for b in np.unique(k):
            m = before & (k == b)
            if m.sum() >= 30:
                ok &= ~((k == b) & (v < 0.5 * np.median(v[m])))
    return ok


def control(d, before, after):
    """付けていない 1 基を、気象塔だけから見込んだ時の、見かけの変化"""
    e = d.assign(y=d["c"])
    return measure(e["y"].to_numpy(), expected(e, before, after, "気象塔だけ"), e["day"].to_numpy(), before, after)


def final(path, out, name):
    d = M.load(path, name, open_after=True)
    after, day = (d["after"] == 1).to_numpy(), d["day"].to_numpy()
    before, y = ~after, d["y"].to_numpy()
    if d[["y", "c", "sin"]].isna().any().any():
        raise SystemExit("止める：値の無い行")
    res = {"組": name[24:-5], "前の行": int(before.sum()), "後の行": int(after.sum())}
    for way in (*WAYS, "気象塔だけ"):
        f = expected(d, before, after, way)
        for span, n in SPANS.items():
            a = after if n is None else after & (day < day[after].min() + n)
            res[f"{way}・{span}"] = measure(y, f, day, before, a)
    res["対照の 1 基・気象塔だけ"] = c = control(d, before, after)
    up = running(d, before)
    b, a = before & up, after & up
    res["止まっていた行を外す"] = measure(y, np.where(up, expected(d, b, a, MAIN), 0), day, b, a)
    res["外した行"] = {"前": int((before & ~up).sum()), "後": int((after & ~up).sum())}
    res["判定"] = judge(res[f"{MAIN}・全部"])
    res["補助：対照と気象塔での同じ判定"] = judge(res["対照と気象塔・全部"])
    res["補助：止まっていた行を外した同じ判定"] = judge(res["止まっていた行を外す"])
    p = c[UNIT]["p"]
    res["札：対照が動いた疑い"] = {"両側 p": 2 * min(p, 1 - p), "付く": 2 * min(p, 1 - p) < LINE}
    first = res["判定"]["判定 1"]
    res["はっきり見えた"] = bool(first["答え"] == "はい" and not first["境目"] and res["判定"]["厳しい側"]["答え"] == "はい" and not res["札：対照が動いた疑い"]["付く"]
                          and all(res[k]["判定 1"]["答え"] == "はい" for k in ("補助：対照と気象塔での同じ判定", "補助：止まっていた行を外した同じ判定")))
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in res.items():
        print(k, v if not isinstance(v, dict) or "D" not in v else f"D {100 * v['D']:+.2f}% " + " ".join(f"{u} SE {100 * v[u]['SE']:.2f}% p {v[u]['p']:.4f}（後 {v[u]['後の単位']}）" for u in UNITS if v[u]["SE"] is not None))


if __name__ == "__main__":
    if sys.argv[1] == "下見":
        preview(*sys.argv[2:])
    elif sys.argv[1] in ("予行", "本番"):
        final(*sys.argv[2:], M.PITCH if sys.argv[1] == "予行" else M.VG)
    else:
        raise SystemExit("止める：下見・予行・本番のどれか")
