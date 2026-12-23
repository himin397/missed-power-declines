"""段階 77【確かめ】：1 年分の記録で動く見張りの手順（段階 76 で固定した 1 つ）を、まだ見ていない 4 か所（中国 134 基・デンマーク 40 基・ブラジル 20 基と 32 基）に、1 回だけ当てる。
取り決め＝`結果/段階77_新しい4か所に短い手順を1回だけ当てる_取り決め_2026-12-22.md`
手順（段階 76 と同じ関数を使う）：LEARN か月で学び、続く SPAN か月と比べる。見込み＝ほかの全部の風車の出力と風向きからの回帰（`232` の deviation）。外す行＝`234` の usable（出力と風速だけ）。ずれ e から、同じ窓の全部の風車の中央値 m とばらつき s を取り、−(e − m) ÷ s が LINE を越えたら警報
低下＝比べる期間の頭から、1 基だけ、定格の 97% より低い行を 2・3・5% 下げる（比べる期間の行にだけ入れる。学び直さない）。見つける割合は、下がった風車のずれも入れて m・s を作り直して数える（実際に使う時と同じ）
使い方（python -I 実験/236_新しい4か所に1回だけ当てる.py に続けて。netCDF4 と pyarrow が要る）：
  配列 <データのフォルダ> <指紋のファイル> <配列を置く空のフォルダ>
  計算 <配列のフォルダ> <出力の CSV（まだ無いもの）>
  判定 <計算の CSV> <出力の JSON（まだ無いもの）>"""
import importlib.util
import json
import os
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m234", os.path.join(HERE, "234_記録なしで外す.py"))
F = importlib.util.module_from_spec(s)
s.loader.exec_module(F)
E, A = F.E, F.A
LEARN, SPAN, LINE = 6, 6, 2.5112                                          # 段階 76 で決めた手順（結果/段階76_結果_探索_2026-12-22.md）
HIT, FALSE = .50, .05                                                     # 判定の線：5% の低下を見つける割合の平均・低下なしの警報の平均
HIGH = 99.5                                                               # 定格の推定：学ぶ期間の、出力が 0 より大きい行の 99.5% 点の、風車の中央値（手元の 4 か所の本当の定格との違いは 1% 以内）
NAMES = {"China": "SDWPF（中国）", "Denmark": "Nørrekær Enge II（デンマーク）", "BrazilS": "Pedra do Sal（ブラジル）", "BrazilB": "Beberibe（ブラジル）"}
STARTS = {"China": ("2020-01", "2020-04", "2020-07", "2020-10", "2021-01"), "Denmark": ("1992-03", "1992-06"), "BrazilS": ("2013-08",), "BrazilB": ("2013-08",)}  # 3 か月ごと。記録の頭（デンマークは、風速の記録の始まる月）から、終わりを越えない所まで
LONG = {"China": ("2020-01", "2020-04", "2020-07")}                       # 補助：12＋6 か月（中国だけが足りる）
G = {}


# ---------- 配列 ----------
def tables(D, name):
    """(時刻, 出力, 風速, 風車ごとの向き か None, 塔の風向き か None)"""
    if name == "China":
        q = pd.read_parquet(os.path.join(D, "SDWPF/sdwpf_2001_2112_full.parquet"), columns=["TurbID", "Tmstamp", "Patv", "Wspd", "Ndir"])
        w = {k: q.pivot(index="Tmstamp", columns="TurbID", values=k).sort_index() for k in ("Patv", "Wspd", "Ndir")}
        return w["Patv"].index.to_numpy(), w["Patv"].to_numpy(float), w["Wspd"].to_numpy(float), w["Ndir"].to_numpy(float), None
    import netCDF4
    f = lambda v: np.ma.filled(v[...].astype(float), np.nan)
    if name == "Denmark":
        with netCDF4.Dataset(os.path.join(D, "Norrekaer/norre_m2_all.nc")) as z:
            T = [k[:-4] for k in z.variables if k.endswith("_pow")]
            t = np.datetime64("1991-12-22T23:36") + f(z["time"]).astype(int).astype("timedelta64[m]")
            return t, np.column_stack([f(z[k + "_pow"]) for k in T]), np.column_stack([f(z[k + "_wsn"]) for k in T]), None, f(z["d31_1"])
    with netCDF4.Dataset(os.path.join(D, "Brazil", {"BrazilS": "UEPS_v1.nc", "BrazilB": "UEBB_v1.nc"}[name])) as z:
        t = np.datetime64("1970-01-01T00:00") + np.round(f(z["Time"]) / 60).astype(int).astype("timedelta64[m]")
        return t, f(z["active_power_total"]).T, f(z["wind_speed_nacelle"]).T, None, f(z["sonic_wind_direction"])


def arrays(D, mark, out):
    if not os.path.isfile(mark):
        raise SystemExit("止める：取り決めの指紋が無い")
    if os.listdir(out):
        raise SystemExit("止める：配列のフォルダが空でない")
    for name in NAMES:
        t, p, v, yaw, d = tables(D, name)
        if not (np.diff(t).astype("timedelta64[m]").astype(int) > 0).all():
            raise SystemExit(f"止める：時刻の重なりか、並びの乱れ {name}")
        np.savez(os.path.join(out, name + ".npz"), time=t.astype("datetime64[m]"), power=p, wind=v, yaw=np.empty(0) if yaw is None else yaw, dir=np.empty(0) if d is None else d)
        print(name, p.shape, t[0], t[-1], flush=True)


# ---------- 計算 ----------
def rated(p):
    x = np.where(p > 0, p, np.nan)
    x = x[:, np.isfinite(x).sum(0) >= E.MIN_ROWS]
    return float(np.median(np.nanpercentile(x, HIGH, axis=0)))


def window(z, start, L, S, strict=True):
    """1 つの窓の {P, ok, d, cut, rated}。cut＝学ぶ行の数"""
    a = np.datetime64(start, "M")
    t = z["time"]
    k = np.flatnonzero((t >= A.day(a)) & (t < A.day(a + L + S)))
    learn = k[t[k] < A.day(a + L)]
    ok = F.usable(z["power"], z["wind"], learn, k) if strict else np.isfinite(z["power"][k]) & (z["power"][k] > 0)
    d = A.M.farm_direction(z["yaw"][k], ok) if z["yaw"].size else z["dir"][k]
    return {"P": z["power"][k], "ok": ok, "d": d, "cut": len(learn), "rated": rated(z["power"][learn])}


def plain(w, i):
    """回帰を使わない比べ方（記述）：自分の出力の合計 ÷ ほかの風車の出力の中央値の合計 の、比べる期間 ÷ 学ぶ期間 − 1"""
    x = np.where(w["ok"], w["P"], np.nan)
    o = np.delete(x, i, 1)
    use = np.isfinite(x[:, i]) & (np.isfinite(o).sum(1) >= (o.shape[1] + 1) // 2)
    r = []
    for m in (slice(w["cut"], None), slice(0, w["cut"])):
        k = np.flatnonzero(use[m]) + (m.start or 0)
        if len(k) < E.MIN_ROWS:
            return np.nan
        r.append(x[k, i].sum() / np.nanmedian(o[k], 1).sum())
    return float(r[0] / r[1] - 1)


def init(folder):
    os.environ["OMP_NUM_THREADS"] = "1"
    G["folder"] = folder


def job(z):
    name, start, L, S, i, strict = z
    if G.get("key") != z[:4] + (strict,):
        if G.get("name") != name:
            with np.load(os.path.join(G["folder"], name + ".npz")) as f:
                G["z"] = {k: f[k] for k in f.files}
            G["name"] = name
        G["w"], G["key"] = window(G["z"], start, L, S, strict), z[:4] + (strict,)
    w = G["w"]
    e, n = E.deviation(w["P"], w["ok"], w["d"], w["rated"], i, np.arange(w["cut"]), np.arange(w["cut"], len(w["ok"])))
    return {"発電所": name, "始まり": start, "学ぶ": L, "比べる": S, "外し方": "手順" if strict else "外さない", "風車": i, "学ぶ行": int(w["ok"][:w["cut"], i].sum()), "行": n, "定格の推定": w["rated"], "回帰なし": plain(w, i), **{f"e{round(100 * q)}": v for q, v in e.items()}}


def plans(sizes):
    J = [(n, x, LEARN, SPAN, i, k) for n in NAMES for x in STARTS[n] for k in (True, False) for i in range(sizes[n])]
    return J + [(n, x, 12, 6, i, True) for n, X in LONG.items() for x in X for i in range(sizes[n])]


def compute(folder, out):
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    sizes = {n: np.load(os.path.join(folder, n + ".npz"))["power"].shape[1] for n in NAMES}
    J = plans(sizes)
    print("仕事", len(J), sizes, flush=True)
    with get_context("spawn").Pool(6, init, (folder,)) as pool:
        R = []
        for k, r in enumerate(pool.imap_unordered(job, J, chunksize=3), 1):
            R.append(r)
            if k % 300 == 0:
                print(k, flush=True)
    pd.DataFrame(R).sort_values(["学ぶ", "外し方", "発電所", "始まり", "風車"]).to_csv(out, index=False)
    print("書いた", len(R))


# ---------- 判定 ----------
def marks(q, col="e0"):
    """窓ごとの m・s（低下なしのずれから。4 基に満たない窓は使わない）と点数。z0＝低下なし・z2〜z5＝その風車だけを下げ、m・s もその風車を下げた後の値で作り直した点数・x2〜x5＝m・s を下げる前のままにした点数（補助）"""
    q = E.center(q)
    q = q.assign(**{("z0" if k == 0 else f"x{k}"): -(q[f"e{k}"] - q["m"]) / q["s"] for k in (0, 2, 3, 5)}, z2=np.nan, z3=np.nan, z5=np.nan)
    for _, k in q.groupby(["発電所", "学ぶ", "始まり"]).indices.items():
        e = q["e0"].to_numpy()[k]
        for d in (2, 3, 5):
            x = np.tile(e, (len(e), 1))
            np.fill_diagonal(x, q[f"e{d}"].to_numpy()[k])
            c = np.median(x, 1)
            q.iloc[k, q.columns.get_loc(f"z{d}")] = -(np.diag(x) - c) / (1.4826 * np.median(np.abs(x - c[:, None]), 1))
    return q


def table(q, line, col="z"):
    """発電所ごとの［窓×風車・警報・2・3・5% を見つける割合］と、4 か所を同じ重みで平均した割合"""
    R = {n: [len(g), *(float((g["z0" if k == 0 else f"{col}{k}"] > line).mean()) for k in (0, 2, 3, 5))] for n, g in q.groupby("発電所")}
    return {"発電所ごと［窓×風車・警報・2・3・5%］": R, "平均［警報・2・3・5%］": [float(np.mean([v[k] for v in R.values()])) for k in (1, 2, 3, 4)]}


def spread(q, line, n=4000):
    """平均［警報・3%・5%］の 95% の幅：発電所の中で、風車を引き直す（同じ風車の窓は一緒に動かす）。**4 か所そのものと、窓の選ばれ方の揺れは入っていない**（窓ごとの揺れの方が大きい。取り決め 3 節）"""
    g, D = np.random.default_rng(77), []
    for _, v in q.groupby("発電所"):
        a = v.assign(a=v["z0"] > line, b=v["z3"] > line, c=v["z5"] > line, n=1).groupby("風車")[["a", "b", "c", "n"]].sum().to_numpy(float)
        t = a[g.integers(0, len(a), (n, len(a)))].sum(1)
        D.append(t[:, :3] / t[:, 3:])
    m = np.mean(D, 0)
    return {k: [float(np.quantile(m[:, j], x)) for x in (.025, .975)] for j, k in enumerate(("警報", "3%", "5%"))}


def plain_table(q):
    """回帰を使わない比べ方（記述）：同じ窓の中央値とばらつきで点数にし、警報の平均が、手順と同じになる線で、3% を見つける割合。低下は、出力の合計を 3% 下げたのと同じとみなす（定格に近い行も下がるので、手順より有利）"""
    x = q.assign(e0=q["回帰なし"], e2=(1 + q["回帰なし"]) * .98 - 1, e3=(1 + q["回帰なし"]) * .97 - 1, e5=(1 + q["回帰なし"]) * .95 - 1)
    return marks(x)


def decide(path, out):
    q = pd.read_csv(path)
    if q.duplicated(["発電所", "始まり", "学ぶ", "外し方", "風車"]).any():
        raise SystemExit("止める：行の重なりがある")
    a = q[(q["学ぶ"] == LEARN) & (q["外し方"] == "手順")]
    want = {(n, x) for n in NAMES for x in STARTS[n]}
    m = marks(a)
    if set(zip(a["発電所"], a["始まり"])) != want:
        raise SystemExit(f"止める：発電所と窓がそろわない {sorted(want ^ set(zip(a['発電所'], a['始まり'])))}")
    T, able = table(m, LINE), set(m["発電所"]) == set(NAMES)                   # 1 か所でも丸ごと値なしなら、判定しない（平均を 3 か所に替えない）
    fa, hit = T["平均［警報・2・3・5%］"][0], T["平均［警報・2・3・5%］"][3]
    lost = sorted(f"{n} {x}" for n, x in want - set(zip(m["発電所"], m["始まり"])))
    all_ = {n: [float((m[m["発電所"] == n][f"z{k}"] > LINE).sum() / (a["発電所"] == n).sum()) for k in (3, 5)] for n in NAMES}
    B = T["発電所ごと［窓×風車・警報・2・3・5%］"]
    three = [float(np.mean([v[k] for v in ([[np.mean([B[n][j] for n in ("BrazilS", "BrazilB")]) for j in range(5)], B["China"], B["Denmark"]])])) for k in (1, 2, 3, 4)] if able else None
    p = plain_table(a)
    lp = E.line(p, p["z0"], max(fa, 1e-9))
    own = {n: E.line(g, g["z0"], .02) for n, g in m.groupby("発電所")}
    R = {"判定": {"1. 5% の低下を見つける割合（4 か所の平均）が 50% 以上か": bool(hit >= HIT) if able else None, "2. 低下を入れない時の警報の割合（同）が 5% 以下か": bool(fa <= FALSE) if able else None, "_境目（1：40〜60%・2：4〜7%）": [bool(.40 <= hit <= .60), bool(.04 <= fa <= .07)],
                "札（①5% が 30% に満たない発電所がある・②警報が 10% を越える発電所がある・③値の無い風車が 1 割を越える窓がある）": [any(v[4] < .30 for v in T["発電所ごと［窓×風車・警報・2・3・5%］"].values()), any(v[1] > .10 for v in T["発電所ごと［窓×風車・警報・2・3・5%］"].values()),
                                                                                                          bool((a["e0"].isna().groupby([a["発電所"], a["始まり"]]).mean() > .10).any())]},
         "手順": T, "落ちた窓": lost, "値なしを「見つけない」に数えた時［3%・5%］": all_, "ブラジル 2 か所を 1 つにまとめた 3 か所の平均［警報・2・3・5%］": three, "m・s を下げる前のままにした時（段階 76 の数え方）": table(m, LINE, "x"), "95% の幅（風車の引き直し）": spread(m, LINE), "窓ごと［風車・値なし・警報・3%・5%・ばらつき s %・中央値 m %・3% でずれが動いた幅の中央値 %・学ぶ行の中央値・比べる行の中央値］": {f"{n} {x}": [len(g), int(a[(a["発電所"] == n) & (a["始まり"] == x)]["e0"].isna().sum()), float((g["z0"] > LINE).mean()), float((g["z3"] > LINE).mean()), float((g["z5"] > LINE).mean()), 100 * float(g["s"].iloc[0]), 100 * float(g["m"].iloc[0]), 100 * float((g["e3"] - g["e0"]).median()), float(g["学ぶ行"].median()), float(g["行"].median())] for (n, x), g in m.groupby(["発電所", "始まり"])},
         "警報の出た風車（低下なし）": [[r.発電所, r.始まり, int(r.風車), 100 * r.e0, r.z0] for r in m[m["z0"] > LINE].itertuples()], "定格の推定（窓ごと）": {f"{n} {x}": float(v) for (n, x), v in a.groupby(["発電所", "始まり"])["定格の推定"].first().items()},
         "補助（判定は変えない）": {"行を外さない": table(marks(q[(q["学ぶ"] == LEARN) & (q["外し方"] == "外さない")]), LINE), "12＋6 か月（中国だけ）": table(marks(q[q["学ぶ"] == 12]), LINE), "回帰を使わない（警報の平均を手順にそろえた線）": {"線": lp, **table(p, lp)}, "その発電所の警報が 2% になる線なら（後から見た形）［線・3%・5%］": {n: [own[n], float((g["z3"] > own[n]).mean()), float((g["z5"] > own[n]).mean())] for n, g in m.groupby("発電所")}}}
    with open(out, "x", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1, allow_nan=False)
    print(json.dumps(R["判定"], ensure_ascii=False, indent=1), "\n書いた", out)


if __name__ == "__main__":
    {"配列": arrays, "計算": compute, "判定": decide}[sys.argv[1]](*sys.argv[2:])
