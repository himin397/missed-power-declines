"""段階 27 の事後の確かめ・その 3（参考。判定は変えない）：低下を「使った行の全部」に入れた時と、「定格の 97% より低い行だけ」に入れた時の警報を、4 か所で同じ数え方で並べる。
翼の傷みは、定格で回っている時間の出力を減らさない（制御が風の余りを捨てているため）。段階 14〜27 の成績は、全部の行に同じ割合の低下を入れたもの。
式：ずれ＝(1 + e)(1 − k × s) − 1。s＝**そのずれ e の計算で実際に使った行**の発電量のうち、定格の 97% より低い行の割合（風車ごと・期間ごと。発電所全体の傾きでは、風車ごと・10 日ごと）。見込みは固定。当てはめはしない。
使った行を同じ条件で選び直し、行の数が、ずれの CSV に残っている数と 1 つでも違えば止まる。低下で定格を割る境目の行は入れていない（検知が難しく出る向き。程度は測っていない）。
【直し 2026-12-18】Codex 段階 27・1 回目の重大 1（s の行の選び方が e と違った）・重大 2（発電所全体は、1 つの中央値を全部に掛けていた）・推奨 6（float32 の足し算の誤差）。前の出力は `定格より下だけ.json`（使わない）
使い方：.venv/bin/python -I 実験/114_定格より下だけの低下.py <結果/生 のフォルダ> <出力の JSON（まだ無いもの）>
"""
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


J, N = load("m110", "110_洋上60基の判定.py"), load("m75", "75_続けて外れた時の計算.py")
M, M101, P = J.M, J.M101, J.M.P
TOP, KS, RATES, BLOCK = .97, (0, .01, .02, .03, .05), (0, .005, .01, .016), 1440
mon = lambda v: np.datetime64(v, "M").astype(int)
# 発電所：表の名前 → 配列・配列の最初の年・急な低下の CSV・年どうしの CSV・使える期間の最初・10 日ごとの CSV
SITES = {"Hill of Towie": ("HillOfTowie", "段階14/配列2", 2016, "段階17/Hill.csv", "段階18/Hill.csv", "2016-01", "段階25/Hill.csv"),
         "Penmanshiel": ("Penmanshiel", "段階17/配列_Pen2", 2018, "段階17/Pen_2.csv", "段階18/Pen.csv", "2018-07", "段階25/Pen.csv"),
         "Kelmarsh": ("Kelmarsh", "段階17/配列_Kel3", 2018, "段階17/Kel.csv", "段階18/Kel.csv", "2018-01", "段階25/Kel.csv")}


class Below:
    """使った行の数・発電量・定格より下の発電量を、どの期間でもすぐ出せる形に積み上げたもの"""

    def __init__(self, D, first, rated):
        ok, n = D["ok"], D["ok"].shape[1]
        self.first = np.datetime64(first, "D")
        turn = (np.isfinite(D["yaw"]) & ok).sum(1) >= min(3, n)             # 風向きが決まる時刻（mihari.farm_direction と同じ）
        mates = (ok.sum(1)[:, None] - ok) >= max(1, n // 2)                # 相手の半分以上に値がある時刻（mihari.shift と同じ：相手は n−1 基）
        self.f = {"相手": self.pile(D["power"], ok & mates & turn[:, None], rated), "風速計": self.pile(D["power"], ok & turn[:, None] & np.isfinite(D["wind"]), rated)}

    @staticmethod
    def pile(p, use, rated):
        zero = np.zeros((1, p.shape[1]))
        made = np.where(use, p, 0.0).astype(float)
        add = lambda v: np.vstack([zero, np.cumsum(v, 0)])
        return add(use.astype(float)), add(made), add(np.where(p < TOP * rated, made, 0.0))

    def at(self, m):
        return int((np.datetime64(m, "M").astype("datetime64[D]") - self.first).astype(int)) * 144

    def part(self, kind, a, b, i):
        """行 a〜b の、風車 i の [使った行の数, s]"""
        c, e, w = self.f[kind]
        if a < 0 or b >= len(c):
            raise SystemExit(f"止める：配列に無い期間（行 {a}〜{b}）")
        y = e[b, i] - e[a, i]
        return int(round(c[b, i] - c[a, i])), float((w[b, i] - w[a, i]) / y) if y > 0 else 0.0


def attach(d, B, begin, months):
    """d の行ごとに s を付ける。使った行の数が、CSV の数（n）と違えば止まる"""
    got = [B.part("相手", B.at(a), B.at(np.datetime64(int(mon(a)) + months, "M")), i) for a, i in zip(begin, d["i"])]
    bad = sum(g[0] != n for g, n in zip(got, d["n"]))
    if bad:
        raise SystemExit(f"止める：使った行の数が、ずれの CSV と {bad}/{len(d)} 行で違う")
    return d.assign(s=[g[1] for g in got])


def quick(d, n, design, confirm, B):
    """急な低下（閾値を 1% 点にした方法・段階 17 の「厳しく」と同じ）。d＝x・i・e・n"""
    lim = M.limits(d, range(n), design[0], design[1])
    X = [str(np.datetime64(confirm[0], "M") + k) for k in range(0, mon(confirm[1]) - M.SPAN - mon(confirm[0]) + 1, M.STEP)]
    q = d[d["x"].isin(X) & d["e"].notna()]
    q = attach(q, B, q["x"], M.SPAN)
    t = -q["i"].map(lim)
    hit = lambda k, f: int(((1 + q["e"]) * (1 - k * f) - 1 < t).sum())
    return {"判定した数": len(q), "s の中央値・最小・最大%": [P(f(q["s"]), 1) for f in (np.median, np.min, np.max)], "全部の行 → 定格より下だけ（警報の数）": {f"{k * 100:g}%": [hit(k, 1.0), hit(k, q["s"])] for k in KS}, "同（%）": {f"{k * 100:g}%": [P(hit(k, 1.0) / len(q), 1), P(hit(k, q["s"]) / len(q), 1)] for k in KS}}


def slow(d, first, B):
    """ゆっくりした低下（その時までのデータだけの閾値・段階 23 と同じ）。d＝b・g・i・e・n"""
    d = d[d["e"].notna()].assign(a=lambda v: v["b"].map(mon) + 12 * v["g"])
    q = pd.concat([v.assign(閾値=M.past_limit(d[d["a"] + 12 <= a], i, g)) for (a, g, i), v in d[d["a"] >= mon(first) + M.LONG].groupby(["a", "g", "i"])])
    q = q[q["閾値"].notna()]
    q = attach(q, B, [np.datetime64(int(a), "M") for a in q["a"]], 12)
    hit = lambda v, r, g, f: int(((1 + v["e"]) * (1 - r * g * f) - 1 < v["閾値"]).sum())
    return {int(g): {"数": len(v), **{f"年 {r * 100:g}%": [hit(v, r, g, 1.0), hit(v, r, g, v["s"]), P(hit(v, r, g, v["s"]) / len(v), 1)] for r in RATES}} for g, v in q.groupby("g") if g <= 5}


def whole(d, B, T):
    """発電所全体の傾き（段差を除く・段階 25 と同じ）。低下は、風車ごと・10 日ごとの s を掛けて、残差に入れる"""
    W, bad, count = {}, 0, 0
    for (b, t), x in d.groupby(["b", "turbine"]):
        x = x.sort_values("まとまり")
        E, n, i = x["E"].to_numpy(), x["n"].to_numpy(), T.index(t)
        a, z = B.at(b), B.at(np.datetime64(int(mon(b)) + M.LONG, "M"))
        if not np.isfinite(E).mean() >= M.HAVE:
            continue
        got = [B.part("風速計", a + BLOCK * k, min(a + BLOCK * (k + 1), z), i) for k in x["まとまり"]]
        bad += sum(g[0] != m for g, m in zip(got, n))
        count += len(n)
        W.setdefault(b, []).append((E, n, np.array([g[1] for g in got])))
    if bad:
        raise SystemExit(f"止める：10 日ごとの行の数が、CSV と {bad}/{count} 個で違う")

    def middle(r, part):
        return np.array([np.median([M.slope((1 + E) * (1 - r * M101.years(len(E)) * (s if part else 1.0)) - 1, n)[0] for E, n, s in v]) for _, v in sorted(W.items())])
    z = middle(0, False)
    S = M101.rms(z)
    R = {"窓": len(z), "S%": P(S), "低下なしの傾き%": [P(v) for v in z]}
    for r in RATES[1:]:
        u, v = middle(r, False), middle(r, True)
        R[f"年 {r * 100:g}%"] = {"警報の数（全部の行 → 定格より下だけ）": [int((u < -1.645 * S).sum()), int((v < -1.645 * S).sum())], "傾きに出た割合%（定格より下だけ・窓の中央値・最小・最大）": [P(f((z - v) / r), 1) for f in (np.median, np.min, np.max)]}
    return R


def table_of(raw, key, folder, first):
    """陸上の発電所の [使った行を積み上げた表, 風車の名前, 期間の決まり]"""
    c = N.M69.SITES[key]
    T, z = list(c["T"]), c["confirm"][1]
    if key == "HillOfTowie":                                                # 翼の後付けの作業の期間は使わない（段階 14・25 と同じ）
        h = N.M69.suitei(key)
        D = h.load(os.path.join(raw, folder), list(range(first, int(str(np.datetime64(z, "M") - 1)[:4]) + 1)))
        D["ok"] = h.mask_works(D["ok"], N.M69.M63.M59.off_periods())
    else:
        y = [dict(np.load(os.path.join(raw, folder, f"{v}.npz"))) for v in range(first, int(str(np.datetime64(z, "M") - 1)[:4]) + 1)]
        D = {k: np.concatenate([a[k] for a in y]) for k in ("power", "wind", "yaw", "ok")}
    return Below(D, f"{first}-01-01", c["rated"]), T, c


def onshore(raw, key, folder, first, f1, f2, start, f3):
    B, T, c = table_of(raw, key, folder, first)
    rd = lambda f: pd.read_csv(os.path.join(raw, f)).rename(columns={"n_e": "n"})
    a, y = rd(f1), rd(f2)
    a = a[(a["kind"] == "e6") & (a["k"] == 0)].assign(i=lambda v: v["turbine"].map(T.index))
    y = y[y["r"] == 0].assign(i=lambda v: v["turbine"].map(T.index))
    return {"風車": len(T), "1 基の急な低下": quick(a, len(T), c["design"], c["confirm"], B), "1 基のゆっくりした低下（g ごと。全部の行・定格より下だけ・その%）": slow(y, start, B), "発電所全体の傾き": whole(rd(f3), B, T)}


def offshore(raw):
    A, n = os.path.join(raw, "段階27", "配列"), int((np.datetime64("2015-10-01") - np.datetime64("2008-01-01")).astype(int)) * 144
    D = {k: np.array(np.load(os.path.join(A, f + ".npy"), mmap_mode="r")[:n]) for k, f in (("power", "power"), ("wind", "wind"), ("yaw", "yaw"), ("temp", "temp"), ("ok", "ok_主"))}
    with np.errstate(invalid="ignore"):
        D["wind"][~np.isfinite(pd.DataFrame(D.pop("temp")).median(axis=1).to_numpy())] = np.nan      # 気温の無い時刻は、風速計の側では使っていない（109 と同じ）
    B = Below(D, "2008-01-01", 2000.0)
    a, y = (pd.read_csv(os.path.join(raw, "段階27", k + ".csv")).assign(i=lambda v: v["turbine"].map(J.T.index)) for k in ("急", "ゆっくり"))
    return {"風車": 60, "1 基の急な低下": quick(a, 60, (J.DESIGN, J.CONFIRM), (J.CONFIRM, J.END), B), "1 基のゆっくりした低下（g ごと。全部の行・定格より下だけ・その%）": slow(y, J.FIRST, B), "発電所全体の傾き": whole(pd.read_csv(os.path.join(raw, "段階27", "並び_主.csv")), B, J.T)}


def main():
    raw, out = sys.argv[1:3]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    R = {}
    for name, v in SITES.items():
        R[name] = onshore(raw, *v)
        print(name, json.dumps(R[name], ensure_ascii=False), flush=True)
    R["Princess Amalia（洋上）"] = offshore(raw)
    print(json.dumps(R["Princess Amalia（洋上）"], ensure_ascii=False))
    json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
