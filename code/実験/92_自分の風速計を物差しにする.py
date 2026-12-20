"""段階 22：各風車のナセルの風速計を物差しにして、発電所全体のずれの揺れを、気象データの物差し（段階 19・20）と同じ組で比べる。
使い方（.venv/bin/python -I 実験/92_自分の風速計を物差しにする.py に続けて）：
  計算 <気象のフォルダ> <発電所> <配列のフォルダ> <出力の CSV（まだ無いもの）>
  判定 <出力の JSON（まだ無いもの）> <Hill の CSV> <Pen の CSV> <Kel の CSV> <段階 19 の出力のフォルダ> <段階 20 の出力のフォルダ>
"""
import importlib.util
import json
import os
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


M93 = load("m93", "93_段階19と20の直し.py")                              # 参考尺度だけでなく、低下を実際に入れた時の警報の数も出す
A, B, alarms = M93.A, M93.B, M93.alarms
SITES, SHORT, P = ("HillOfTowie", "Penmanshiel", "Kelmarsh"), {"HillOfTowie": "Hill", "Penmanshiel": "Pen", "Kelmarsh": "Kel"}, B.P
LEAST = A.LEAST * 6                                                      # 10 分の行で 1,000 時間ぶん
T13_CUT, BASES = "2021-10", tuple(f"{y}-07" for y in range(2016, 2022))
G = {}


def density(t, p):
    """気温（度）と気圧（hPa）→ 空気の密度（kg/m3・湿り気は入れない）"""
    return p * 100.0 / (287.05 * (t + 273.15))


def put(h, first, wind, power, ok, direction, rho_hour):
    """10 分ごとの入力をそろえて G に置く。rho_hour は 1 時間ごと。行の数が合わなければ止める"""
    if not (len(wind) == len(power) == len(ok) == len(direction) == len(rho_hour) * 6):
        raise RuntimeError(f"長さが合わない：{len(wind)}・{len(power)}・{len(ok)}・{len(direction)}・{len(rho_hour)} × 6")
    r = np.deg2rad(direction)
    G.update(h=h, first=first, wind=wind, power=power, ok=ok, common=np.column_stack([np.repeat(rho_hour, 6), np.sin(r), np.cos(r)]))


def init(weather_folder, site, folder, end):
    os.environ["OMP_NUM_THREADS"] = "1"
    h, first = A.M69.suitei(site), A.M69.SITES[site]["first"]
    last = int(str(np.datetime64(end, "M") - 1)[:4])
    if site == "HillOfTowie":
        D = h.load(folder, list(range(2016, last + 1)))
        d = h.farm_direction(D["yaw"], D["ok"])
        D["ok"] = h.mask_works(D["ok"], A.M69.M63.M59.off_periods())     # 後付けの作業の期間は使わない（段階 14・19 と同じ）
    else:
        D = A.M69.read(h, site, folder, end)
        D["wind"] = np.concatenate([np.load(os.path.join(folder, f"{y}.npz"))["wind"] for y in range(first, last + 1)])
        d = h.farm_direction(D["yaw"], D["ok"])
    X, _ = A.weather(weather_folder, site, first, last)
    put(h, first, D["wind"], D["power"], D["ok"], d, density(X["ERA5"][:, 6], X["ERA5"][:, 7]))


def rows(a, W, i):
    """a の月から W か月の、風車 i の使える行"""
    f = lambda m: int((np.datetime64(m, "M").astype("datetime64[D]") - np.datetime64(f"{G['first']}-01-01", "D")).astype(int)) * 144
    a = np.datetime64(a, "M")
    t = np.arange(max(f(a), 0), min(f(a + W), len(G["ok"])))
    return t[G["ok"][t, i] & np.isfinite(G["wind"][t, i]) & np.isfinite(G["common"][t]).all(1)]


def one(job):
    """job＝（風車, 基準の始まり, 長さ, [(名前, 後の始まり, 長さ), …]）→ `87` の one と同じ列"""
    i, b, bW, after = job
    x = lambda t: np.column_stack([G["wind"][t, i], G["common"][t]])
    y = lambda t: G["power"][t, i].astype(float)
    tb = rows(b, bW, i)
    m = A.fit(x(tb), y(tb)) if len(tb) >= LEAST else None
    out = []
    for name, a, W in after:
        te = rows(a, W, i)
        r = {"物差し": "自分", "名前": name, "b": b, "a": a, "turbine": G["h"].T[i], "n_b": len(tb), "n_e": len(te), "実際": np.nan, "見込み": np.nan, "当てはまり": np.nan}
        if m is not None and len(te) >= (LEAST if W >= 9 else LEAST * W // 9):
            f, v = m.predict(x(te)), y(te)
            r.update(実際=float(v.sum()), 見込み=float(f.sum()), 当てはまり=float(np.corrcoef(f, v)[0, 1] ** 2))
            for k in A.COMMON[1:]:
                r[f"実際_{k:g}"] = float(G["h"].change(v, -k, (float((G["h"].shape(v) * v).sum()), float(v.sum()))).sum())
        out.append(r)
    return out


def plan(site):
    """同じ基準で当てる組をまとめて、当てはめの回数を減らす"""
    J, n = {}, len(A.M69.SITES[site]["T"])
    add = lambda i, b, bW, *after: J.setdefault((i, str(b), bW), []).extend(after)
    for r, i, b, W, after in A.plan_years(site):
        if r == "両方":
            add(i, b, W, *after)
    a, z = (np.datetime64(v, "M") for v in A.SPAN[site])
    t = a + 36
    while t + 12 <= z:                                                    # 段階 20 と同じ：後の 12 か月をそろえて、基準 3 年
        for i in range(n):
            add(i, t - 36, 36, ("基準3年", str(t), 12))
        t += A.STEP
    for b in A.SAMPLES[site]:                                             # 変化の無い組（後付けの例と同じ形）
        for i in range(n):
            add(i, b, 12, ("変化なし", str(np.datetime64(b, "M") + 23), 9))
    if site in A.REAL:
        end, skip = np.datetime64(A.REAL[site][0], "M") + 12, A.REAL[site][1]
        for i, w in enumerate(A.M69.SITES[site]["T"]):
            if w != skip:
                add(i, end - 36, 36, ("実例_基準3年", str(end + 11), 9))
                for b in BASES:
                    add(i, b, 12, (f"実例_前{b}", str(end + 11), 9))
            c = np.datetime64(T13_CUT, "M")
            add(i, c - 12, 12, *((f"T13の改修_{W}か月", str(c), W) for W in (3, 6)))
    return [(*k, v) for k, v in J.items()]


def calc(wf, site, folder, out):
    end = "2025-01" if site in A.REAL else f"{int(str(np.datetime64(A.SPAN[site][1], 'M') - 1)[:4]) + 1}-01"
    J = plan(site)
    print(site, len(J), "回の当てはめ・配列は", end, "の前まで", flush=True)
    with get_context("spawn").Pool(6, init, (wf, site, folder, end)) as pool:
        d = pd.DataFrame([r for x in pool.imap(one, J, chunksize=4) for r in x])
    d.to_csv(out, index=False)
    print(out, len(d), "行・値の無い行", int(d["見込み"].isna().sum()))


def middle(d):
    """組ごとの、風車のずれの中央値・風車の数・風車の間の散らばり・合計の比"""
    d = d[d["見込み"].notna()].assign(e=lambda q: q["実際"] / q["見込み"] - 1)
    g = d.groupby(["名前", "b", "a"])
    return pd.DataFrame({"E": g["e"].median(), "n": g.size(), "s": g["e"].std(ddof=1), "合計": g["実際"].sum() / g["見込み"].sum() - 1, "r2": g["当てはまり"].median()})


def same(x, y):
    """2 つの表で、組と風車の両方に値がある行だけを残す"""
    k = ["名前", "b", "a", "turbine"]
    x, y = (d[d["見込み"].notna()].set_index(k) for d in (x, y))
    both = x.index.intersection(y.index)
    return x.loc[both].reset_index(), y.loc[both].reset_index()


rms = lambda v: float(np.sqrt(np.mean(np.square(np.asarray(v, float)))))


def compare(own, met):
    """同じ組で、自分・気象・2 つの平均 の S を並べる"""
    a, b = (middle(d) for d in same(own, met))
    mix = (a["E"] + b["E"]) / 2
    r = {"件": len(a), "風車の数（中央値）": float(a["n"].median())}
    for name, e in (("自分", a["E"]), ("気象", b["E"]), ("2つの平均", mix), ("自分（合計の比）", a["合計"]), ("気象（合計の比）", b["合計"])):
        r[name] = {**alarms(e), "最小%": P(e.min()), "最大%": P(e.max())}
    s = float(np.sqrt((a["s"] ** 2).mean()))
    r["風車の間の散らばり%（自分・気象）"] = [P(s), P(np.sqrt((b["s"] ** 2).mean()))]
    r["ばらばらなら、自分の中央値の揺れ%"] = P(1.2533 * s / np.sqrt(a["n"].mean()))
    r["自分と気象の E の相関"] = round(float(a["E"].corr(b["E"])), 2) if len(a) > 3 else None
    r["見込みと実際の相関係数の二乗（自分）"] = round(float(a["r2"].median()), 3)
    return r, {"自分": rms(a["E"]), "気象": rms(b["E"]), "2つの平均": rms(mix)}


def judge(files, old19, old20):
    R, S, none = {}, {}, []
    for site, f in zip(SITES, files):
        d, m = pd.read_csv(f), pd.read_csv(os.path.join(old19, SHORT[site] + "_年.csv"))
        m = m[m["物差し"] == B.MAIN]
        R[site] = {}
        for g in sorted({int(v[1:]) for v in m["名前"]}):
            r, s = compare(d[d["名前"] == f"g{g}"], m[m["名前"] == f"g{g}"])
            R[site][f"g{g}"] = r
            if g == 1:
                S[site] = s
        m3 = pd.read_csv(os.path.join(old20, SHORT[site] + ".csv"))
        R[site]["基準3年"], s3 = compare(d[d["名前"] == "基準3年"], m3[(m3["物差し"] == B.MAIN) & (m3["名前"] == "基準3年")])
        S[site + "_3年"] = s3
        v = d[d["名前"] == "g1"]
        v = v[v["見込み"].notna()].assign(e=lambda q: q["実際"] / q["見込み"] - 1)
        v["差"] = v["e"] - v.groupby(["b", "a"])["e"].transform("median")
        far = v[v["差"].abs() > .05]
        R[site]["g1 で、ほかの風車の中央値から 5% より離れた行"] = {"数": [len(far), len(v)], "風車ごと": {t: int(n) for t, n in far["turbine"].value_counts().items()}}
        none.append(middle(d[d["名前"] == "変化なし"]).assign(発電所=site))
    none, d = pd.concat(none).reset_index(), pd.read_csv(files[0])
    c = d[d["名前"].str.startswith("実例_") & d["見込み"].notna()]
    k = c.groupby("turbine")["名前"].nunique()
    keep = sorted(k[k == len(BASES) + 1].index)                        # どの基準でも値のある風車だけ（顔ぶれをそろえる。Codex 段階 17〜21 の推奨 4）
    real = middle(c[c["turbine"].isin(keep)]).reset_index().set_index("名前")["E"]
    main, year = float(real["実例_基準3年"]), {b: float(real[f"実例_前{b}"]) for b in BASES}
    case = {"a. 変化の無い組の全部より大きい": bool(main > none["E"].max()), "b. どの 12 か月の基準でもプラス": bool(all(v > 0 for v in year.values())), "c. Hill の S の 1.645 倍より大きい": bool(main > 1.645 * S["HillOfTowie"]["自分"])}
    R["実例（Hill の 20 基の後付け）"] = {"風車": len(keep), "外した風車": sorted(set(d[d["名前"].str.startswith("実例_")]["turbine"]) - set(keep)), "基準 3 年の E%": P(main), "基準の 12 か月を変えた E%": {b: P(v) for b, v in year.items()}, "変化の無い組の E%": {f"{t['発電所']} {t['b']}": P(t["E"]) for _, t in none.iterrows()}, **case}
    t13 = {}
    for W in (3, 6):
        g = d[(d["名前"] == f"T13の改修_{W}か月") & d["見込み"].notna()].assign(e=lambda q: q["実際"] / q["見込み"] - 1).sort_values("e", ascending=False)
        rest = g[g["turbine"] != "T13"]["e"]
        x = g[g["turbine"] == "T13"]["e"]
        t13[f"{W}か月"] = {"T13 の e%": P(x.iloc[0]), "残りの中央値%": P(rest.median()), "差%": P(x.iloc[0] - rest.median()), "残りの散らばり（SD）%": P(rest.std(ddof=1)), "上から": [list(g["turbine"]).index("T13") + 1, len(g)]} if len(x) else None
    R["T13 だけの改修（1 基 1 回）"] = t13
    pool = {k: {n: rms([S[s + k][n] for s in SITES]) for n in ("自分", "気象", "2つの平均")} for k in ("", "_3年")}
    rate = lambda key, n, k: {s: [R[s][key][n][f"警報の数：{k}%"], R[s][key][n]["件"]] for s in SITES}
    R["判定"] = {"1. g＝1 で、自分の方が小さい": {s: bool(S[s]["自分"] < S[s]["気象"]) for s in SITES}, "2. g＝1 で、平均がどちらよりも小さい": {s: bool(S[s]["2つの平均"] < min(S[s]["自分"], S[s]["気象"])) for s in SITES},
               "3 か所まとめた S%（基準 1 年・g＝1）": {n: P(v) for n, v in pool[""].items()}, "3 か所まとめた S%（基準 3 年）": {n: P(v) for n, v in pool["_3年"].items()},
               "3. g＝1 の参考尺度が、3 か所とも 3%・2% より小さい": {n: [bool(all(B.TIMES * S[s][n] < k for s in SITES)) for k in (.03, .02)] for n in ("自分", "2つの平均")},
               "3. g＝1 で、実際に入れた低下の警報（数・件）": {n: {f"{k}%": rate("g1", n, k) for k in (1, 2, 3)} for n in ("自分", "気象", "2つの平均")},
               "3. g＝1 で、3 か所とも 8 割以上が警報になる（3%・2%）": {n: [bool(all(a >= .8 * b for a, b in rate("g1", n, k).values())) for k in (3, 2)] for n in ("自分", "気象", "2つの平均")},
               "5. 実例が見えた（a・b・c が全部そろう）": bool(all(case.values()))}
    return R


def main():
    what, *a = sys.argv[1:]
    out = a[3] if what == "計算" else a[0]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    if what == "計算" and len(a) == 4:
        calc(*a)
    elif what == "判定" and len(a) == 6:
        R = judge(a[1:4], *a[4:])
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(R, fh, ensure_ascii=False, indent=1)
        print(json.dumps(R, ensure_ascii=False, indent=1))
    else:
        sys.exit("止める：使い方が違う")


if __name__ == "__main__":
    main()
