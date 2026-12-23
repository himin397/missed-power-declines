"""段階 14-6（事後）：59 の結果を見た後の確かめ。判定は変えない。
①誤報がどの風車・どの時期に偏るか ②大きく外れた行の中身 ③T13 の値の並び（同じ時期の残り 20 基の中での順位・変化の無い期間の T13）
④設計の時に書いた「揺れの小さい 9 基」とほかの 12 基に分けた、警報の割合 ⑤T13 の 90% 区間を、取り決めの文のとおり（T13 自身の揺れの 5%・95% 点）に計算したもの
（④⑤は Codex 段階 14・2回目の指摘で足した）
使い方：.venv/bin/python -I 実験/61_段階14_事後の確かめ.py <59 の出力フォルダ>
"""
import importlib.util
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m59", os.path.join(HERE, "59_HillOfTowieの確かめ.py"))
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)


QUIET = [f"T{i:02d}" for i in range(1, 9)] + ["T14"]          # 取り決めの「設計の結果」に書いた、3 か月の SD が 0.4〜0.9% の 9 基


def groups(conf, thr):
    """W・組・閾値の作り方・入れた低下ごとの、警報の数と行の数"""
    rows = []
    for W in (3, 6):
        x = conf[(conf["W"] == W) & conf["e"].notna()]
        for name, g in (("揺れの小さい 9 基", x[x["turbine"].isin(QUIET)]), ("ほかの 12 基", x[~x["turbine"].isin(QUIET)]), ("T16 を外した 20 基", x[x["turbine"] != "T16"])):
            for how, v in thr[W].items():
                for k, h in g.groupby("k", sort=False):
                    f = int((h["e"] < -h["turbine"].map(v[0])).sum())
                    rows.append({"W": W, "組": name, "閾値": how, "入れた低下%": abs(k) * 100, "警報": f, "n": len(h), "割合%": round(f / len(h) * 100, 1)})
    return pd.DataFrame(rows)


def main():
    src = sys.argv[1]
    R = {k: pd.read_csv(os.path.join(src, k + ".csv")) for k in ("設計の揺れ", "確かめ", "T13の改修", "全基の改修の後", "離れた年どうしの揺れ")}
    pd.set_option("display.width", 220, "display.max_rows", 200, "display.max_columns", 40)
    design = {W: g[g["e"].notna()] for W, g in R["設計の揺れ"].groupby("W")}
    thr = {W: M.thresholds(g) for W, g in design.items()}
    for W in (3, 6):
        lo = thr[W]["風車ごと"][0]
        h = R["確かめ"]
        h = h[(h["W"] == W) & (h["k"] == 0)].copy()
        h["警報"] = h["e"] < -h["turbine"].map(lo)
        h["e%"], h["閾値%"] = (h["e"] * 100).round(2), (-h["turbine"].map(lo) * 100).round(2)
        print(f"\n=== W={W}：誤報 {int(h['警報'].sum())}/{int(h['e'].notna().sum())}（値が無い行 {int(h['e'].isna().sum())}）")
        print("風車ごと：", {t: f"{int(v)}/{n}" for t, v, n in zip(*[h.groupby("turbine")["警報"].agg(["sum", "size"]).query("sum>0").reset_index()[c] for c in ("turbine", "sum", "size")])})
        print("時期ごと：", h.groupby("cut")["警報"].sum().to_dict())
        print("時期ごとの e の中央値%：", (h.groupby("cut")["e"].median() * 100).round(2).to_dict())
        print(h[h["警報"]][["turbine", "cut", "e%", "閾値%", "n_e", "share"]].sort_values("e%").to_string(index=False))
        print("上下に大きく外れた行：")
        print(h[h["e"].abs() > 0.04][["turbine", "cut", "e%", "n_e", "share"]].to_string(index=False))
        d = design[W]
        print("設計の期間の揺れ（SD%）と確かめの期間の揺れ（SD%）：")
        print(pd.DataFrame({"設計": (d.groupby("turbine")["e"].std() * 100).round(2), "確かめ": (h.groupby("turbine")["e"].std() * 100).round(2)}).T.to_string())
    r = R["T13の改修"]
    for W, g in r.groupby("W"):
        g = g[g["e"].notna()].sort_values("e", ascending=False)
        rank = list(g["turbine"]).index("T13") + 1
        print(f"\nT13 の改修・W={W}：T13 は {len(g)} 基の中で上から {rank} 番目・上位 3 基 {[(t, round(e * 100, 2)) for t, e in zip(g['turbine'][:3], g['e'][:3])]}・下位 3 基 {[(t, round(e * 100, 2)) for t, e in zip(g['turbine'][-3:], g['e'][-3:])]}")
    a = pd.concat([R["設計の揺れ"], R["確かめ"].query("k==0")])
    for W in (3, 6):
        x = a[(a["W"] == W) & (a["turbine"] == "T13")]
        print(f"変化の無い期間の T13・W={W}：", {c: round(e * 100, 2) for c, e in zip(x["cut"], x["e"])})
    q = groups(R["確かめ"], thr)
    q["数"] = q["警報"].astype(str) + "/" + q["n"].astype(str)
    print("\n組ごとの警報（入れた低下 0 は誤報）\n", q.pivot(index=["W", "組", "閾値"], columns="入れた低下%", values="数").to_string())
    for W, g in r.groupby("W"):
        e, v = float(g[g["turbine"] == "T13"]["e"].iloc[0]), design[W][design[W]["turbine"] == "T13"]["e"]
        lo, hi = thr[W]["風車ごと"][0]["T13"], thr[W]["風車ごと"][1]["T13"]
        print(f"T13 の 90% 区間・W={W}：59 の作り方（全基の形 × T13 の尺度）{(e - hi) * 100:.2f}〜{(e + lo) * 100:.2f}%・取り決めの文のとおり（T13 自身の 5%・95% 点・{len(v)} 期間）{(e - v.quantile(.95)) * 100:.2f}〜{(e - v.quantile(.05)) * 100:.2f}%")
    g = R["全基の改修の後"]
    for (b, w), q in g.groupby(["base", "bW"]):
        print(f"\n全基の改修の後・見込み {b} から {w} か月（%）：", {t: round(e * 100, 2) for t, e in zip(q["turbine"], q["e"])})
    v = R["離れた年どうしの揺れ"]
    print("離れた年どうし・T13：", [(c, b, int(w), round(e * 100, 2)) for c, b, w, e in v[v["turbine"] == "T13"][["cut", "base", "bW", "e"]].itertuples(index=False)])


if __name__ == "__main__":
    main()
