"""段階 75 の数え直し：1 分値から、実験/228 を読み込まずに別の書き方で、行・見込み・判定の JSON を作り直して照らす（違えば「違う」と数え、終了コード 1）。
入れ替えと引き直しは別の乱数なので、p は標準誤差の 4 倍・SD は 5%・幅は 0.5 ポイント（助けられる側 1.0）まで許す。ほかは 1e-9（相対）。
使い方：.venv/bin/python -I 実験/229_段階75の数え直し.py <データのフォルダ> <計算の CSV> <判定の JSON>"""
import collections
import json
import math
import os
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

RNG = np.random.default_rng(20261222)
FREE = (1, 2, 3, 7)


def ang(sn, cs):
    return math.degrees(math.atan2(sn, cs)) % 360


def ten_minutes(folder):
    """{10 分の頭: {(信号, 風車): 平均}}。pandas の resample で作る"""
    s = pd.read_csv(os.path.join(folder, "SMARTEOLE_WakeSteering_SCADA_1minData.csv"), index_col="time", parse_dates=True)
    out = {}
    for t in range(1, 8):
        for name, x in (("p", s[f"active_power_{t}_avg"]), ("v", s[f"wind_speed_{t}_avg"]), ("low", s[f"derate_{t}"]), ("s", np.sin(np.radians(s[f"wind_direction_{t}_avg"]))), ("c", np.cos(np.radians(s[f"wind_direction_{t}_avg"])))):
            r = x.resample("10min")
            out[name, t] = r.mean().where(r.count() >= 8).round(6 if name == "p" else 15)
    n = np.radians(s["nacelle_position_6_avg"])
    a, b = np.sin(n).resample("10min"), np.cos(n).resample("10min")
    out["face", 6] = pd.Series([ang(x, y) if x == x and y == y else math.nan for x, y in zip(a.mean().where(a.count() >= 8), b.mean().where(b.count() >= 8))], index=a.mean().index)
    return pd.DataFrame(out)


def orders(folder):
    c = pd.read_csv(os.path.join(folder, "SMARTEOLE_WakeSteering_ControlLog_1minData.csv"))
    box = collections.defaultdict(list)
    for on, d, v, o in zip(c["control_log_offset_active_avg"], c["control_log_wind_direction_filt_60s_deg_avg"], c["control_log_wind_speed_filt_60s_avg"], c["control_log_offset_avg"]):
        if on == 1:
            box[int(d) % 360, int(v)].append(abs(o))
    return {k: float(np.median(v)) for k, v in box.items() if len(v) >= 5}


def build(folder):
    X, cmd = ten_minutes(folder), orders(folder)
    X = X[X.index.minute != 0]
    t0 = pd.Timestamp(2020, 2, 17)
    hours = [int((t - t0).total_seconds() // 3600) for t in X.index]
    good = {t: (X["p", t] > 0) & (X["low", t] == 0) for t in range(1, 8)}
    D, V = [], []
    for k in range(len(X)):
        sn = [(X["s", t].iat[k], X["c", t].iat[k], X["v", t].iat[k]) for t in FREE if good[t].iat[k]]
        h = [math.hypot(a, b) for a, b, _ in sn]                                       # 本体は、10 分の円の平均を角度に直してから、もう一度平均する
        u = [(a / r, b / r) for (a, b, _), r in zip(sn, h) if r == r and r > 0]
        w = [x for *_, x in sn if x == x]
        full = len(u) >= 3 and len(w) >= 3
        D.append(round(ang(sum(a for a, _ in u) / len(u), sum(b for _, b in u) / len(u)), 6) if full else math.nan)
        V.append(sum(w) / len(w) if full else math.nan)
    D, V = np.array(D), np.array(V)
    O = np.array([cmd.get((int(d) % 360, int(v)), 0.0) if d == d else 0.0 for d, v in zip(D, V)])
    rows = []
    for i in (6, 5, 1, 2, 3, 7):
        J = [t for t in FREE if t != i]
        F = np.column_stack([X["p", t].where(good[t]).to_numpy() for t in J])
        keep = [k for k in range(len(X)) if X["p", i].iat[k] == X["p", i].iat[k] and np.isfinite(F[k]).sum() * 2 >= len(J) and D[k] == D[k]]
        Z = np.array([[*F[k], np.sin(np.deg2rad(D[k])), np.cos(np.deg2rad(D[k])), np.nanmedian(F[k])] for k in keep])      # 正弦は本体と同じ関数：最後の桁が違うだけで、木の分かれ目をまたぐことがある（作り物の 49,704 行で 1 行あった）
        y, g = X["p", i].to_numpy()[keep], good[i].to_numpy()[keep]
        H = np.array(hours)[keep]
        part = np.array([(h // 120) % 10 for h in H])
        f = np.empty(len(keep))
        for q in set(part):
            a = (part != q) & (H % 2 == 0) & g
            f[part == q] = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0).fit(Z[a], y[a]).predict(Z[part == q])
        for n, k in enumerate(keep):
            rows.append((str(X.index[k]), hours[k], hours[k] % 2, i, int(g[n]), y[n], f[n], D[k], V[k], O[k], X["face", 6].iat[k] if i == 6 else math.nan))
    return pd.DataFrame(rows, columns=["時", "時間", "入", "風車", "使える", "実際", "見込み", "風向き", "風速", "命令", "向き"])


def D_of(L):
    a = [math.fsum(r[k] for r in L if r[0] == on) for on in (1, 0) for k in (1, 2)]
    return a[0] / a[1] / (a[2] / a[3]) - 1


def again(x, sign, spread=False):
    """組ごとの合計を辞書で作り、入れ替えを 1 回ずつ数える"""
    L = list(zip(x["入"], x["実際"], x["見込み"]))
    on = sum(r[0] for r in L)
    day = [t[:10] for t in x["時"]]
    out = {"行（入・切）": [int(on), len(L) - int(on)], "2 時間の組": len({h // 2 for h in x["時間"]}), "日": len(set(day)), "日（入・切）": [len({d for d, r in zip(day, L) if r[0] == k}) for k in (1, 0)]}
    if on in (0, len(L)):
        return {**out, "D %": None, "p": None, "入れ替えた時の SD %": None}
    d0 = D_of(L)
    G = collections.defaultdict(lambda: [0.0] * 4)
    for h, (o, e, f) in zip(x["時間"], L):
        G[h // 2][0 if o else 2] += e
        G[h // 2][1 if o else 3] += f
    A = np.array(list(G.values()))
    B = A[:, [2, 3, 0, 1]]
    m = RNG.random((8000, len(A))) < .5
    S = m @ B + (~m) @ A
    d = S[:, 0] / S[:, 1] / (S[:, 2] / S[:, 3]) - 1
    d = d[np.isfinite(d)]
    p = float(np.mean(np.abs(d) >= abs(d0)) if sign == 0 else np.mean(sign * d >= sign * d0))
    out |= {"D %": 100 * d0, "p": p, "入れ替えた時の SD %": 100 * float(d.std())}
    if spread:
        E = collections.defaultdict(lambda: [0.0] * 4)
        for t, (o, e, f) in zip(day, L):
            E[t][0 if o else 2] += e
            E[t][1 if o else 3] += f
        E = np.array(list(E.values()))
        S = RNG.multinomial(len(E), [1 / len(E)] * len(E), 8000) @ E
        d = S[:, 0] / S[:, 1] / (S[:, 2] / S[:, 3]) - 1
        out["95% の幅 %（日の引き直し）"] = [100 * float(v) for v in np.nanpercentile(d, [2.5, 97.5])]
    return out


def judge(q):
    f = q[q["見込み"] >= 100]
    A, side = f[f["使える"] == 1], {}
    take = lambda x: {"ずらす側": x[(x["風車"] == 6) & (x["命令"] >= 5)], "助けられる側": x[(x["風車"] == 5) & (x["命令"] >= 5) & (x["風向き"] < 220)], "向きを変えない相手": x[x["風車"].isin(FREE) & (x["命令"] >= 5)]}
    X, sg = take(A), {"ずらす側": -1, "助けられる側": 1, "向きを変えない相手": 0}
    side = {k: again(v, sg[k], True) for k, v in X.items()}
    a, b = side["ずらす側"], side["助けられる側"]
    yes = lambda v: v["p"] is not None and v["p"] <= .05
    over = lambda v: yes(v) and v["95% の幅 %（日の引き直し）"][0] <= 0 <= v["95% の幅 %（日の引き直し）"][1]
    can = [min(a["行（入・切）"]) >= 200 and min(a["日（入・切）"]) >= 15, min(b["行（入・切）"]) >= 75 and min(b["日（入・切）"]) >= 15]
    Z = A[A["命令"] == 0]
    far = (Z["風向き"] < 195) | (Z["風向き"] > 245)
    rest, inner = ({str(t): again(Z[m & (Z["風車"] == t)], 0) for t in sorted(set(Z["風車"][m]))} for m in (far, ~far))
    six = A[(A["風車"] == 6)]
    dev = np.array([(x - y + 180) % 360 - 180 for x, y in zip(six["向き"], six["風向き"])])
    o, on = six["命令"].to_numpy(), six["入"].to_numpy()
    turn = {}
    for n, m in (("5 度以上の全部", o >= 5), ("15 度以上", o >= 15), ("5〜15 度", (o >= 5) & (o < 15))):
        u, v = float(np.nanmedian(dev[m & (on == 1)])), float(np.nanmedian(dev[m & (on == 0)]))
        turn[n] = [u, v, u - v, float(np.median(o[m & (on == 1)]))]
    share = turn["5 度以上の全部"][2] / turn["5 度以上の全部"][3]
    hurt = lambda n, r=1.0: 100 * float(np.average(np.cos(np.radians(r * o6)) ** n, weights=f6)) - 100
    s6 = X["ずらす側"][X["ずらす側"]["入"] == 1]
    o6, f6 = s6["命令"].to_numpy(), s6["見込み"].to_numpy()
    two = ("ずらす側", "助けられる側")
    both = lambda g: {k: again(g(X[k]), sg[k]) for k in two}
    phi = lambda z: .5 * math.erfc(-z / math.sqrt(2))
    return {"判定": [yes(a) if can[0] else None, yes(b) if can[1] else None, can, abs(share) >= .5, [.03 <= v["p"] <= .10 for v in (a, b)], [yes(side["向きを変えない相手"]), over(a), over(b), *(yes(rest[t]) if t in rest else None for t in ("6", "5"))]],
            "側ごと": side, "相手ごと": {str(t): again(X["向きを変えない相手"][X["向きを変えない相手"]["風車"] == t], 0) for t in FREE},
            "補助（先に決めた）": {"見込みを使わない（実際の出力だけ）": both(lambda v: v.assign(見込み=1.0)), "定格より下だけ（見込みが定格の 97% より低い）": both(lambda v: v[v["見込み"] < 1988.5]), "助けられる側を 220 度で切らない": {"助けられる側": again(A[(A["風車"] == 5) & (A["命令"] >= 5)], 1)},
                              "抑制の印や出力 0 以下でも落とさない": {k: again(take(f)[k], sg[k]) for k in two}, "命令 15 度以上": both(lambda v: v[v["命令"] >= 15]), "命令 5〜15 度": both(lambda v: v[v["命令"] < 15])},
            "命令の無い時の入と切の差（風向き 195〜245 度の外・両側 p）": rest, "命令の無い時の入と切の差（同・中。ずらしの漏れが混じりうる・記述）": inner, "SMV6 の向きが実際に動いた大きさ（度。入・切・差・命令）": turn,
            "入と切の行の釣り合い": {k: {"見込みの平均の比（入 ÷ 切）": np.mean(v["見込み"][v["入"] == 1]) / np.mean(v["見込み"][v["入"] == 0]), **{c + "の中央値［入・切］": [float(np.median(v[c][v["入"] == s])) for s in (1, 0)] for c in ("風向き", "風速", "命令")}} for k, v in X.items()},
            "抑制の印か出力 0 以下で落とした行［落とした・残した］": {str(t): {n: [sum((w["入"] == s) & (w["使える"] == u)) for u in (0, 1)] for n, s in (("入", 1), ("切", 0))} for t in range(1, 8) if t != 4 for w in [f[(f["風車"] == t) & (f["命令"] >= 5)]]},
            "本番の SD で、変化の大きさ % ごとに「はい」になる割合": {k: {str(z): phi(z / side[k]["入れ替えた時の SD %"] - 1.645) for z in (0, 1, 2, 3, 5, 7, 10, 15)} for k in two},
            "実際に動いた割合から見込む損 %（cos の 1・1.9・3 乗）": [hurt(n, share) for n in (1, 1.9, 3)], "ずらした角度から見込む損 %（命令どおり・cos の 1・1.9・3 乗）": [hurt(n) for n in (1, 1.9, 3)]}


def same(a, b, path=""):
    """（照らした数, 違い）。許す差は、いちばん下の名前で決める"""
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return 1, [f"{path}：名前が違う {sorted(set(a) ^ set(b))}"]
        r = [same(a[k], b[k], f"{path}/{k}") for k in a]
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return 1, [f"{path}：長さが違う"]
        r = [same(x, y, f"{path}[{k}]") for k, (x, y) in enumerate(zip(a, b))]
    else:
        if a is None or b is None or isinstance(a, (bool, np.bool_)) or isinstance(b, (bool, np.bool_)):
            ok = (a is None) == (b is None) and (a is None or bool(a) == bool(b))
        else:
            loose = 4 * math.sqrt(max(b * (1 - b), 1e-4) * (1 / 5000 + 1 / 8000)) if path.endswith("/p") else abs(b) * .05 if path.endswith("SD %") else (1.0 if "助けられる" in path else .5) if "95% の幅" in path else .05 if "「はい」になる割合" in path else 1e-9 * max(1, abs(b))
            ok = abs(a - b) <= loose
        return 1, [] if ok else [f"{path}：本体 {a}・数え直し {b}"]
    return sum(n for n, _ in r), [e for _, x in r for e in x]


def main(folder, table, answer):
    old, new = pd.read_csv(table, float_precision="round_trip", dtype={"時": str}), build(folder)
    if len(old) != len(new):
        print(f"違う：行の数 {len(old)}・{len(new)}")
        return 1
    key = ["風車", "時"]
    a, b = (x.sort_values(key).reset_index(drop=True) for x in (old, new))
    bad = [f"行の {c}：{int(n)} 個" for c in new.columns for n in [(a[c] != b[c]).sum() if c in ("時", "時間", "入", "風車", "使える") else (~np.isclose(a[c].to_numpy(float), b[c].to_numpy(float), rtol=1e-9, atol=1e-7, equal_nan=True)).sum()] if n]
    J = json.load(open(answer, encoding="utf-8"))
    J["判定"] = list(J["判定"].values())
    n, w = same(J, judge(new))
    print(f"行 {len(new)}×{len(new.columns)} 列・違い {bad or 'なし'}\n判定の JSON：同じ {n - len(w)}/{n}")
    print("\n".join(w))
    return int(bool(bad or w))


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
