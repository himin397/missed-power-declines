"""段階 15-3：63 の出力（1 基ずつの e）を、組の値 D にまとめる。計算の当て直しはしない。
D の作り方は 6 通り（平均・中央値・行の数の重みつき平均 × そのままの組の値を引く／引かない）。2017・2018 年の比べ方 A で、0 からのずれが一番小さいものを 1 つ選ぶ。
使い方（.venv/bin/python -I 実験/64_まとめて見る_集計.py に続けて）：
  選ぶ <揺れの CSV（2017・2018 年の A）>
  揺れ <作り方の名前> <出力の JSON（まだ無いもの）> <揺れの CSV…>
  実際 <作り方の名前> <出力の JSON（まだ無いもの）> <実際の CSV> <揺れの CSV…> --感度 <揺れ_T21 の CSV…>
組の中に 1 基でも値の無い風車があれば、その組の D は作らず「判定不能」にする（誤報の分母・順位からも外し、外した数を書く）
"""
import json
import os
import sys
from itertools import combinations

import numpy as np
import pandas as pd

KINDS = ("平均", "中央値", "行の重み")
WAYS = [f"{k}{m}" for k in KINDS for m in ("", "−そのまま")]
SIZES = (1, 2, 3, 4, 6, 9)
KS = (0.005, 0.01, 0.011, 0.015, 0.02, 0.03)
TAIL, SEEN = 0.05, 0.80
OTHERS = 2                                     # 閾値を作るのに要る、ほかの年の数
CHOSEN = (2017, 2018)                          # まとめ方を選ぶのに使った年
PICKS = 20                                     # 1 つの組から取り出す、小さい組の数の上限


def center(g, kind):
    """1 つの組（行＝風車）をまとめた値。値の無い風車は入れない"""
    g = g[g["e"].notna()]
    if len(g) == 0:
        return np.nan
    if kind == "平均":
        return float(g["e"].mean())
    if kind == "中央値":
        return float(g["e"].median())
    return float(np.average(g["e"], weights=g["n_e"]))


def value(s, c, way):
    """（D, 直した側の値）。変化 k を入れると D は k×(1＋直した側の値) だけ動く（3 つのまとめ方のどれでも、e→(1+e)(1+k)−1 のため）"""
    if s["e"].isna().any() or c["e"].isna().any():
        return np.nan, np.nan
    kind = way.split("−")[0]
    a = center(s, kind)
    return (a - center(c, kind) if "−" in way else a), a


def table(d, way, sizes=(9,)):
    """比べ方 × 年 × 組 × 基の数 ごとの D。基の数が 9 より小さい時は、直した側から取り出した組（相手の 12 基は同じ）"""
    out = []
    for (con, y, k), g in d.groupby(["con", "year", "split"]):
        s, c = g[g["role"] == "直した"].sort_values("turbine"), g[g["role"] == "そのまま"]
        if len(s) != 9 or len(c) != 12:
            raise RuntimeError(f"組の数が合わない：{con}・{y}・{k}（{len(s)}・{len(c)}）")
        for n in sizes:
            ix = list(combinations(range(9), n))
            if len(ix) > PICKS:
                ix = [ix[j] for j in sorted(np.random.default_rng([n, k]).choice(len(ix), PICKS, replace=False))]
            for p in ix:
                D, a = value(s.iloc[list(p)], c, way)
                out.append({"con": con, "year": y, "split": k, "G": n, "D": D, "a": a})
    return pd.DataFrame(out)


def choose(d):
    d = d[(d["con"] == "A") & d["year"].isin([2017, 2018])]
    r = {w: table(d, w) for w in WAYS}
    return pd.DataFrame({w: {"0 からのずれ（二乗平均の平方根%）": np.sqrt((x["D"] ** 2).mean()) * 100, "2017%": np.sqrt((x[x["year"] == 2017]["D"] ** 2).mean()) * 100,
                             "2018%": np.sqrt((x[x["year"] == 2018]["D"] ** 2).mean()) * 100, "値の無い組": int(x["D"].isna().sum())} for w, x in r.items()}).T


def size80(v):
    """8 割が警報になる変化の大きさ。警報は「閾値より大きい」なので、必要な大きさの小さい方から 8 割目（切り上げ）より、わずかに大きい値"""
    return float(np.quantile(v, SEEN, method="higher")) + 1e-9


def null(T):
    """比べ方 × 基の数ごとに、その年を抜いて作った閾値での誤報（良くなる側・悪くなる側）と、使った行の発電量が一律に k 変わった時の検知（両方の向き）。
    値の無い組は、閾値にも分母にも入れない。閾値を作る側に、値のある年が OTHERS 年無ければ、その年は「判定不能」として分母から外し、組の数を書く。
    判定できる年が 1 つも無ければ、割合と大きさは None（0% とは書かない）"""
    out = []
    for (con, n), g in T.groupby(["con", "G"]):
        rows, lost, unfit = [], int(g["D"].isna().sum()), {}
        g = g[g["D"].notna()]
        for y in sorted(g["year"].unique()):
            o, h = g[g["year"] != y]["D"], g[g["year"] == y]
            if g[g["year"] != y]["year"].nunique() < OTHERS:
                unfit[int(y)] = len(h)
                continue
            up, lo = o.quantile(1 - TAIL), o.quantile(TAIL)
            rows.append({"year": int(y), "n": len(h), "高い側": int((h["D"] > up).sum()), "低い側": int((h["D"] < lo).sum()), "中央値%": h["D"].median() * 100,
                         **{f"k{k * 100:g}": int((h["D"] + k * (1 + h["a"]) > up).sum()) for k in KS},
                         **{f"m{k * 100:g}": int((h["D"] - k * (1 + h["a"]) < lo).sum()) for k in KS}, "need": ((up - h["D"]) / (1 + h["a"])).tolist()})
        N = sum(r["n"] for r in rows)
        need = size80([v for r in rows for v in r["need"]]) if N else None
        rate = lambda k: sum(r[k] for r in rows) / N * 100 if N else None
        part = lambda ys: {"件": sum(r["n"] for r in rows if r["year"] in ys), **{q: sum(r[q] for r in rows if r["year"] in ys) for q in ("高い側", "低い側", "k1", "k2")}}
        out.append({"比べ方": con, "基の数": int(n), "件": N, "値が無くて外した組": lost, "閾値が作れず判定不能の組（年ごと）": unfit, "揺れSD%": g["D"].std() * 100, "0からのずれ%": float(np.sqrt((g["D"] ** 2).mean()) * 100),
                    "閾値_低い側%": g["D"].quantile(TAIL) * 100, "閾値_高い側%": g["D"].quantile(1 - TAIL) * 100,
                    "誤報_高い側%": rate("高い側"), "誤報_低い側%": rate("低い側"),
                    "検知%": {f"{k * 100:g}": rate(f"k{k * 100:g}") for k in KS},
                    "検知_下がる向き%": {f"{k * 100:g}": rate(f"m{k * 100:g}") for k in KS},
                    "8割が警報になる大きさ%": need * 100 if N else None, "その大きさでの警報の割合%": float(np.mean([need > v for r in rows for v in r["need"]]) * 100) if N else None,
                    "選ぶのに使った年": part(CHOSEN), "残りの年": part([r["year"] for r in rows if r["year"] not in CHOSEN]),
                    "年ごと": [{k: v for k, v in r.items() if k != "need"} for r in rows]})
    return out


def apart(d, way, draws=100, seed=20261216):
    """参考：風車どうしが独立だとしたら、同じ作り方の D の SD がいくつになるか。風車ごと・役割ごとの e の大きさ（二乗平均の平方根）を持つ正規乱数で、同じ組分けごとに、小さい組を draws 回選び直し、10 回ずつ作る。
    正規分布を仮定した目安で、実際の SD との差を、風車どうしの依存の証拠にはしない"""
    rng, out = np.random.default_rng(seed), []
    for con, g in d.groupby("con"):
        s = g.groupby(["role", "turbine"])["e"].agg(lambda v: np.sqrt((v ** 2).mean()))
        sets = g[g["year"] == g["year"].min()].groupby("split")
        for n in SIZES:
            v = []
            for _, h in sets:
                a, c = (s.loc[[(r, t) for t in h[h["role"] == r]["turbine"]]].to_numpy() for r in ("直した", "そのまま"))
                mid = {"平均": np.mean, "中央値": np.median}[way.split("−")[0]]          # 行の重みの参考は作っていない（KeyError で止まる）
                for _ in range(draws):
                    x, z = rng.standard_normal((10, n)) * a[rng.permutation(len(a))[:n]], rng.standard_normal((10, len(c))) * c
                    v.append(mid(x, 1) - (mid(z, 1) if "−" in way else 0))
            sd = float(np.concatenate(v).std() * 100)
            out.append({"比べ方": con, "基の数": n, "独立とした時のSD%": sd if np.isfinite(sd) else None})      # 値の無い風車があって尺度が作れない時は None
    return out


def pairs(T):
    """同じ組の、ある年の A と次の年の B（2024 年の夏を共有する形と同じ）。和＝元に戻ったか・差の半分＝2 回分の推定"""
    x = T[T["G"] == 9].pivot(index=["split", "year"], columns="con", values="D").reset_index()
    if "A" not in x or "B" not in x:
        return pd.DataFrame(columns=["split", "year", "A", "B", "和", "差の半分"])
    b = x[["split", "year", "B"]].assign(year=x["year"] - 1)
    p = x[["split", "year", "A"]].merge(b, on=["split", "year"]).dropna()
    return p.assign(和=p["A"] + p["B"], 差の半分=(p["A"] - p["B"]) / 2)


def side(e, lo, up):
    """閾値のどちら側か。値か閾値が無ければ判定不能"""
    if not np.isfinite([e, lo, up]).all():
        return "判定不能"
    return "高い側" if e > up else "低い側" if e < lo else "中"


def band(v, e):
    """推定 e の参考区間（90%）＝変化の無い年の 95%・5% 点を引いたもの。値が無ければ作らない"""
    v = v.dropna()
    if not np.isfinite(e) or not len(v):
        return None
    return [round((e - v.quantile(1 - TAIL)) * 100, 2), round((e - v.quantile(TAIL)) * 100, 2)]


def real(r, T, way, T21=None):
    """T＝変化の無い年の D（主）・T21＝T21 の外し方も本番に合わせた D（感度）。判定は主で行い、感度で側が変わったら「割れた」と書く"""
    R = table(r, way)
    P = lambda v: round(float(v) * 100, 2) if np.isfinite(v) else None
    S, raw = {}, {}
    nulls = {"主": T, **({"感度（T21 を本番と同じに外す）": T21} if T21 is not None else {})}
    for con, y in (("A", 2024), ("B", 2025)):
        x = R[(R["con"] == con) & (R["year"] == y)]
        e = raw[con] = float(x[x["split"] == 0]["D"].iloc[0])
        S[f"{con}_{y}"] = q = {"推定%": P(e)}
        for name, t in nulls.items():
            v = t[(t["con"] == con) & (t["G"] == 9)]
            lo, up = v["D"].quantile(TAIL), v["D"].quantile(1 - TAIL)
            q[name] = {"参考区間90%": band(v["D"], e), "閾値%（低い側・高い側）": [P(lo), P(up)], "閾値の外": side(e, lo, up), "値が無くて外した組": int(v["D"].isna().sum())}
        q["閾値の外"] = q["主"]["閾値の外"] if len({q[n]["閾値の外"] for n in nulls}) == 1 else "主と感度で割れた"
        v = T[(T["con"] == con) & (T["G"] == 9) & (T["split"] == 0)]
        q["実際の 9 基の、変化の無い年の値%"] = {int(a): P(b) for a, b in zip(v["year"], v["D"])}
        me = r[(r["con"] == con) & (r["year"] == y) & (r["split"] == 0)].sort_values(["role", "turbine"])
        q["1 基ずつ"] = {t["turbine"]: {"e%": P(t["e"]), "行_比べる": int(t["n_e"]), **({"行_決める": int(t["n_b"]), "使った行の発電量の割合": round(float(t["share"]), 3)} if "n_b" in me else {})}
                      for _, t in me.iterrows()}
        z = x[x["split"] > 0]["D"]
        if len(z):
            z, lost = z.dropna(), int(z.isna().sum())
            ok = np.isfinite(e) and len(z) > 0
            q["同じ年の中の、くじの組"] = {"読み方": "変えた風車を含む組替えの中での順位。くじの割り当てではないので、偶然の確率（p 値）ではない", "組": len(z), "値が無くて外した組": lost,
                                "実際の組以上": int((z >= e).sum()) if ok else "判定不能", "5〜95%点%": [P(z.quantile(.05)), P(z.quantile(.95))] if len(z) else None}
    a, b = raw["A"], raw["B"]
    for key, col, e in (("和", "和", a + b), ("差の半分（期間を共有する 2 つの値の要約）", "差の半分", (a - b) / 2)):
        S[key] = {"推定%": P(e)}
        for name, t in nulls.items():
            v = pairs(t)[col]
            S[key][name] = {"参考区間90%": band(v, e), "閾値%（低い側・高い側）": [P(v.quantile(TAIL)), P(v.quantile(1 - TAIL))], "閾値の外": side(e, v.quantile(TAIL), v.quantile(1 - TAIL)), "件": len(v)}
    return S


def save(x, p):
    if os.path.exists(p):
        sys.exit(f"止める：出力が既にある {p}")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(x, fh, ensure_ascii=False, indent=1)
    print(json.dumps(x, ensure_ascii=False, indent=1))


def main():
    what = sys.argv[1]
    read = lambda ps: pd.concat([pd.read_csv(p) for p in ps], ignore_index=True)
    if what == "選ぶ":
        print(choose(read(sys.argv[2:])).round(3).to_string())
        return
    way, out = sys.argv[2:4]
    if way not in WAYS:
        sys.exit(f"止める：作り方は {WAYS}")
    if what == "揺れ":
        d = read(sys.argv[4:])
        save({"まとめ": null(table(d, way, SIZES)), "独立とした時の参考": apart(d, way)}, out)
    elif what == "実際":
        rest = sys.argv[5:]
        if "--感度" not in rest:
            sys.exit("止める：--感度 の後に、揺れ_T21 の CSV を渡す")
        k = rest.index("--感度")
        save(real(pd.read_csv(sys.argv[4]), table(read(rest[:k]), way), way, table(read(rest[k + 1:]), way)), out)
    else:
        sys.exit("止める：選ぶ・揺れ・実際")


if __name__ == "__main__":
    main()
