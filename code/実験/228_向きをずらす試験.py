"""段階 75（確かめ）：SMARTEOLE（フランス・Senvion MM82 が 7 基・2020-02-17〜05-24）の、1 時間ごとの入り切りの試験で、向きと原因の分かっている実際の変化を、相手の風車と比べる物差しが見分けるか。
  試験＝風上の SMV6 の向きを、風からわざと最大 20 度ずらす（風下の SMV5 を助けるため）。段階 69 と同じ比べ方の 2 例目
  入・切：時計の時間で決める（2020-02-17 0 時から数えて、奇数の時間が入）。制御の印（offset_active）は、風が弱いと入の時間でも消えるので使わない
  見込み f：風車 i の出力を、向きを変えない相手（REF）の出力と風向きから、**切の時間だけ**で学んだ回帰（設定は段階 14 から同じ）で見込む。学ぶ行と見る行は、日のまとまり（5 日）で 10 に分けて、必ず別にする（入だけが「学んでいない行」になる偏りを避ける）
  組の時：REF の風向きと風速を、制御の記録から作った命令の表に当てて、LIMIT 度以上の命令になる 10 分。入にも切にも同じ決め方を当てる
  差 D ＝（入の Σ実際 ÷ Σ見込み）÷（切の Σ実際 ÷ Σ見込み）− 1。ずらす側＝SMV6（下がるはず）・助けられる側＝SMV5（上がるはず）
  片側 p：続く切と入の 2 時間ごとに、札をでたらめに入れ替えて D を出し直し、実際以上に極端な割合。95% の幅：日を引き直す
  切り替わった直後の 10 分（毎時 0〜9 分）は使わない
下見：.venv/bin/python -I 実験/228_向きをずらす試験.py 下見 <データのフォルダ> <出力の JSON（まだ無いもの）>   … 入の時間の値は、読んだ所で消す
計算：.venv/bin/python -I 実験/228_向きをずらす試験.py 計算 <データのフォルダ> <指紋のファイル> <出力の CSV（まだ無いもの）>
判定：.venv/bin/python -I 実験/228_向きをずらす試験.py 判定 <計算の CSV> <出力の JSON（まだ無いもの）>
取り決め＝`結果/段階75_向きをずらす試験で見えるか_取り決め_2026-12-22.md`"""
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd

T = (1, 2, 3, 4, 5, 6, 7)
STEER, HELPED = 6, 5                                                      # ずらす風車・助けられる風車
REF = (1, 2, 3, 7)                                                        # 相手。SMV4 は、SMV6 の後ろの風が届きうる（真ん中は 195 度の風）ので、相手にも判定にも入れない
START = pd.Timestamp("2020-02-17")
RATED, NEAR = 2050.0, .97
LIMIT, LEAST = 5.0, 100.0                                                 # 命令の大きさ（度）・見込みの下限（kW）＝段階 69 と同じ
FULL, DAYS, FOLDS = 8, 5, 10                                              # 10 分に要る分の数・日のまとまり・分け方
WAKE = 220.0                                                              # 助けられる側は、風向きがこれより小さい時だけ（切の時間の下見で、SMV5 の出力が相手より 1 割以上低いのは 190〜219 度）
CALM = (195.0, 245.0)                                                     # 札 ④⑤ は、相手の風向きがこの外の時だけ（中では、風向きの読みの違いで、命令 0 の行にずらしが混じる）
ENOUGH = {"ずらす側": (200, 15), "助けられる側": (75, 15)}               # 判定に要る行と日。入・切の**それぞれ**で満たすこと
MOVED = .5                                                                # 実際に動いた向き ÷ 命令が、これより小さければ、試験が成り立っていない
DRAWS, BOOT, SEED = 4999, 4000, 75
POWER = (1.0, 1.9, 3.0)                                                   # ずらした角度から見込む損：cos の何乗か（段階 69 と同じ）
LOG, SCADA = "SMARTEOLE_WakeSteering_ControlLog_1minData.csv", "SMARTEOLE_WakeSteering_SCADA_1minData.csv"


# ---------- 読む ----------
def hour(t):
    return ((t - START) // pd.Timedelta("1h")).to_numpy()


def circ(a, axis=None):
    r = np.deg2rad(a)
    return np.rad2deg(np.arctan2(np.nanmean(np.sin(r), axis), np.nanmean(np.cos(r), axis))) % 360


def table(folder):
    """命令の表：入の時間の制御の記録から、SMV6 の風向き（1 度）×風速（1 m/s）ごとの命令の中央値。印の付いた分だけ。5 分に満たないますは 0"""
    c = pd.read_csv(os.path.join(folder, LOG), parse_dates=["time"])
    c = c[c["control_log_offset_active_avg"] == 1]
    d, v = (c[f"control_log_{k}_avg"].to_numpy() for k in ("wind_direction_filt_60s_deg", "wind_speed_filt_60s"))
    g = pd.DataFrame({"d": d // 1 % 360, "v": v // 1, "o": c["control_log_offset_avg"].abs().to_numpy()}).groupby(["d", "v"])["o"].agg(["median", "size"])
    M = np.zeros((360, 40))
    for (a, b), r in g.iterrows():
        if r["size"] >= 5:
            M[int(a), int(b)] = r["median"]
    return M


def command(M, d, v):
    ok = np.isfinite(d) & np.isfinite(v)
    out = np.zeros(len(d))
    out[ok] = M[np.floor(d[ok] % 360).astype(int) % 360, np.clip(np.floor(v[ok]), 0, 39).astype(int)]
    return out


def tens(folder, seal):
    """1 分値 → 10 分値。seal＝True なら、入の時間と切り替わった直後の 10 分の値を、読んだ所で消す"""
    cols = ["time"] + [f"{k}_{t}_avg" for k in ("active_power", "wind_speed", "wind_direction") for t in T] + [f"derate_{t}" for t in T] + [f"nacelle_position_{STEER}_avg"]
    s = pd.read_csv(os.path.join(folder, SCADA), usecols=cols, parse_dates=["time"])
    if s["time"].duplicated().any() or not s["time"].is_monotonic_increasing:
        raise SystemExit("止める：時刻の重なりか、並びの乱れがある")
    h = hour(s["time"])
    if seal:
        s.loc[(h % 2 == 1) | (s["time"].dt.minute < 10).to_numpy(), cols[1:]] = np.nan
    b = s["time"].dt.floor("10min")
    P, V, W, R = (s[[k % t for t in T]].to_numpy(float) for k in ("active_power_%d_avg", "wind_speed_%d_avg", "wind_direction_%d_avg", "derate_%d"))
    key, at = np.unique(b.to_numpy(), return_inverse=True)

    def mean(x):
        n = np.stack([np.bincount(at, np.isfinite(x[:, j]), len(key)) for j in range(x.shape[1])], 1)
        t = np.stack([np.bincount(at, np.nan_to_num(x[:, j]), len(key)) for j in range(x.shape[1])], 1)
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(n >= FULL, t / n, np.nan)
    sin, cos = mean(np.sin(np.deg2rad(W))), mean(np.cos(np.deg2rad(W)))
    p, low = np.round(mean(P), 6), mean(R)                                # 丸める：合計の順番で最後の桁（1e-13）が変わり、回帰の木の分かれ目をまたぐことがあるため
    N = np.deg2rad(s[[f"nacelle_position_{STEER}_avg"]].to_numpy(float))
    face = np.rad2deg(np.arctan2(mean(np.sin(N)), mean(np.cos(N))))[:, 0] % 360
    return {"time": pd.DatetimeIndex(key), "power": p, "wind": mean(V), "dir": np.rad2deg(np.arctan2(sin, cos)) % 360, "face": face, "low": low, "ok": np.isfinite(p) & (p > 0) & (low == 0)}


def farm(X):
    """相手の風向き（円の平均・3 基以上）と風速（平均・3 基以上）"""
    j = [T.index(t) for t in REF]
    d, v = np.where(X["ok"][:, j], X["dir"][:, j], np.nan), np.where(X["ok"][:, j], X["wind"][:, j], np.nan)
    few = (np.isfinite(d).sum(1) < 3) | (np.isfinite(v).sum(1) < 3)
    with warnings.catch_warnings():                                       # 相手が 1 基も無い行の平均の警告。下で NaN にする
        warnings.simplefilter("ignore", RuntimeWarning)
        D, V = circ(d, 1), np.nanmean(v, 1)
    D[few], V[few] = np.nan, np.nan
    return np.round(D, 6), V


# ---------- 見込み ----------
def expect(X, d, i):
    """風車 i の（行の番号, 実際, 見込み, 使えるか）。学ぶのは、切の時間の、別のまとまりの、使える行だけ。抑制の印か出力 0 以下の行も、見込みは出して「使えるか」を False にする（落とした数と補助のため）"""
    from sklearn.ensemble import HistGradientBoostingRegressor
    J = [T.index(j) for j in REF if j != i]
    x = np.where(X["ok"][:, J], X["power"][:, J], np.nan)
    h, late = hour(X["time"].to_series()), X["time"].minute >= 10
    use = np.flatnonzero(np.isfinite(X["power"][:, T.index(i)]) & (np.isfinite(x).sum(1) >= (len(J) + 1) // 2) & np.isfinite(d) & late)
    r = np.deg2rad(d[use])
    Z, y = np.column_stack([x[use], np.sin(r), np.cos(r), np.nanmedian(x[use], 1)]), X["power"][use, T.index(i)]
    fold, good = (h[use] // 24 // DAYS) % FOLDS, X["ok"][use, T.index(i)]
    off = (h[use] % 2 == 0) & good
    f = np.full(len(use), np.nan)
    for k in range(FOLDS):
        a, b = off & (fold != k), fold == k
        if b.any():
            f[b] = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0).fit(Z[a], y[a]).predict(Z[b])
    return use, y, f, good


def rows(folder, seal):
    X, M = tens(folder, seal), table(folder)
    d, v = farm(X)
    o, h = command(M, d, v), hour(X["time"].to_series())
    out = []
    for i in (STEER, HELPED, *REF):
        use, y, f, good = expect(X, d, i)
        out.append(pd.DataFrame({"時": X["time"][use].astype(str), "時間": h[use], "入": h[use] % 2, "風車": i, "使える": good.astype(int), "実際": y, "見込み": f, "風向き": d[use], "風速": v[use], "命令": o[use], "向き": X["face"][use] if i == STEER else np.nan}))
    return pd.concat(out, ignore_index=True)


# ---------- 判定 ----------
def pick(q, every=False):
    """側ごとの行。every＝True なら、抑制の印や出力 0 以下でも落とさない（補助）"""
    q = q[(q["見込み"] >= LEAST) & ((q["使える"] == 1) | every)]
    a = q[q["命令"] >= LIMIT]
    return {"ずらす側": a[a["風車"] == STEER], "助けられる側": a[(a["風車"] == HELPED) & (a["風向き"] < WAKE)], "向きを変えない相手": a[a["風車"].isin(REF)]}


def ratio(S):
    with np.errstate(divide="ignore", invalid="ignore"):
        return S[0] / S[1] / (S[2] / S[3]) - 1


def test(x, sign, on=None):
    """D・p（sign＝−1 下がる側・＋1 上がる側・0 両側）・入れ替えた時の SD。入れ替えは 2 時間の組ごと"""
    on = x["入"].to_numpy() == 1 if on is None else on
    e, f = x["実際"].to_numpy(float), x["見込み"].to_numpy(float)
    u, k = np.unique(x["時間"].to_numpy() // 2, return_inverse=True)
    n = {"行（入・切）": [int(on.sum()), int((~on).sum())], "2 時間の組": len(u), "日": int(x["時"].str[:10].nunique()), "日（入・切）": [int(x["時"][m].str[:10].nunique()) for m in (on, ~on)]}
    if not on.any() or on.all():
        return {**n, "D %": None, "p": None, "入れ替えた時の SD %": None}
    S = np.array([np.bincount(k, v * m, len(u)) for m in (on, ~on) for v in (e, f)])
    W = np.vstack([np.zeros(len(u), bool), np.random.default_rng(SEED).integers(0, 2, (DRAWS, len(u))).astype(bool)])
    D = ratio([np.where(W, S[(j + 2) % 4], S[j]).sum(1) for j in range(4)])
    z = np.abs(D) if sign == 0 else sign * D
    return {**n, "D %": 100 * float(D[0]), "p": float((z[np.isfinite(z)] >= z[0] - 1e-12).mean()), "入れ替えた時の SD %": 100 * float(np.nanstd(D[1:]))}


def width(x):
    on = x["入"].to_numpy() == 1
    u, k = np.unique(x["時"].str[:10], return_inverse=True)
    S = np.array([np.bincount(k, v * m, len(u)) for m in (on, ~on) for v in (x["実際"].to_numpy(float), x["見込み"].to_numpy(float))])
    g = np.random.default_rng(SEED)
    D = ratio(np.array([S[:, g.integers(0, len(u), len(u))].sum(1) for _ in range(BOOT)]).T)
    return [100 * float(np.nanquantile(D, v)) for v in (.025, .975)]


def loss(x, n, part=1.0):
    """命令の part 倍だけずれ、出力が cos の n 乗で減るとした時の損 %（見込みの出力で重みを付けた平均）"""
    f = x["見込み"].to_numpy(float)
    return 100 * float((f * (np.cos(np.deg2rad(part * x["命令"].to_numpy(float))) ** n - 1)).sum() / f.sum())


def moved(x):
    """SMV6 の向き − 相手の風向き（度）の中央値：[入, 切, 入 − 切, 命令の中央値（入）]。命令の大きさの帯ごと"""
    g = (x["向き"] - x["風向き"] + 180) % 360 - 180
    out = {}
    for name, m in (("5 度以上の全部", x["命令"] >= LIMIT), ("15 度以上", x["命令"] >= 15), ("5〜15 度", (x["命令"] >= LIMIT) & (x["命令"] < 15))):
        a, b = (float(np.nanmedian(g[m & (x["入"] == k)])) if (m & (x["入"] == k)).any() else None for k in (1, 0))
        out[name] = [a, b, None if a is None or b is None else a - b, float(x["命令"][m & (x["入"] == 1)].median()) if a is not None else None]
    return out


def reach(sd):
    """1 回の D の SD（%）から、変化の大きさごとに、片側 p 0.05 以下になる割合（正規で近似）"""
    from math import erf, sqrt
    return {str(z): round(.5 * (1 + erf((z / sd - 1.645) / sqrt(2))), 2) for z in (0, 1, 2, 3, 5, 7, 10, 15)}


def dropped(q):
    """組の時（見込み 100 kW 以上）に、抑制の印か出力 0 以下で落とした行の数。{風車: 入・切ごとに [落とした, 残した]}"""
    a = q[(q["見込み"] >= LEAST) & (q["命令"] >= LIMIT)]
    return {str(t): {n: [int(((v["入"] == k) & (v["使える"] == 0)).sum()), int(((v["入"] == k) & (v["使える"] == 1)).sum())] for n, k in (("入", 1), ("切", 0))} for t, v in a.groupby("風車")}


def balance(x):
    """入と切で、行の選ばれ方が違わないか：見込みの平均の比（入 ÷ 切）と、風向き・風速・命令の中央値 [入, 切]"""
    a, b = x[x["入"] == 1], x[x["入"] == 0]
    if not len(a) or not len(b):
        return None
    return {"見込みの平均の比（入 ÷ 切）": float(a["見込み"].mean() / b["見込み"].mean()), **{k + "の中央値［入・切］": [float(a[k].median()), float(b[k].median())] for k in ("風向き", "風速", "命令")}}


def scout(folder, out):
    """切の時間だけで：行の数・見込みの当たり方・風向きごとの SMV5 の落ち込み・何も無い時の SD・見込む損"""
    q = rows(folder, True)
    if (q["入"] == 1).any():
        raise SystemExit("止める：入の時間の行が残っている")
    R = {}
    for k, x in pick(q).items():
        fake = (x["時間"].to_numpy() // 2) % 2 == 1                                   # 切の時間を 1 つおきに「入」に見立てる（続く 4 時間を 1 組）
        y = x.assign(時間=x["時間"] // 2)
        R[k] = {**test(y, 0, fake), "見込みの当たり方 二乗平均の根 %": 100 * float(np.sqrt(((x["実際"] - x["見込み"]) ** 2).mean()) / x["実際"].mean()), "行": len(x), "日": int(x["時"].str[:10].nunique())}
        R[k]["本番の行（切と同じ数だけ入があるとして）での SD % の見込み"] = R[k]["入れ替えた時の SD %"] / 2 ** .5
        R[k]["変化の大きさ % ごとの、判定が「はい」になる割合"] = reach(R[k]["入れ替えた時の SD %"] / 2 ** .5)
    a = pick(q)["ずらす側"]
    R["見込む損 %（cos の 1・1.9・3 乗）"] = [loss(a, n) for n in POWER]
    R["見込む損 %（命令の 8 割だけ動いた時・同）"] = [loss(a, n, .8) for n in POWER]
    R["命令の大きさ（行の中央値・5・95% 点）"] = [float(v) for v in np.quantile(a["命令"], (.5, .05, .95))]
    R["定格の 97% より低い見込みの割合"] = float((a["見込み"] < NEAR * RATED).mean())
    R["抑制の印か出力 0 以下で落とした行"] = dropped(q)
    w = q[(q["見込み"] >= LEAST) & (q["使える"] == 1) & (q["風速"] < 11)]
    p = w.pivot_table(index="時", columns="風車", values="実際")
    p["d"] = w.groupby("時")["風向き"].first() // 5 * 5
    p = p.dropna()
    ref = p[list(REF)].mean(axis=1)
    R["切の時の、風向きごとの出力 ÷ 相手の平均［行・SMV6・SMV5］"] = {int(k): [len(g), float(g[STEER].sum() / ref[g.index].sum()), float(g[HELPED].sum() / ref[g.index].sum())] for k, g in p.groupby("d") if 170 <= k < 260}
    with open(out, "x", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
    print(json.dumps(R, ensure_ascii=False, indent=1))


def compute(folder, mark, out):
    if not os.path.isfile(mark):
        raise SystemExit("止める：取り決めの指紋が無い")
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    q, z = rows(folder, False), rows(folder, True)
    if not q[q["入"] == 0].reset_index(drop=True).equals(z.reset_index(drop=True)):
        raise SystemExit("止める：封を外すと、切の時間の行が変わる（入の値が、学ぶ側か行の選びに漏れている）")
    q.to_csv(out, index=False)
    print("書いた", len(q), "行", flush=True)


def decide(path, out):
    q = pd.read_csv(path, float_precision="round_trip", dtype={"時": str})
    if q.duplicated(["時", "風車"]).any() or not np.isfinite(q[["実際", "見込み", "風向き", "風速", "命令"]].to_numpy(float)).all():
        raise SystemExit("止める：行の重なりか、値の無い行がある")
    X, sign, two = pick(q), {"ずらす側": -1, "助けられる側": 1, "向きを変えない相手": 0}, ("ずらす側", "助けられる側")
    main = {k: {**test(v, sign[k]), "95% の幅 %（日の引き直し）": width(v)} for k, v in X.items()}
    sure = lambda v: bool(v["p"] is not None and v["p"] <= .05)
    able = [min(main[k]["行（入・切）"]) >= ENOUGH[k][0] and min(main[k]["日（入・切）"]) >= ENOUGH[k][1] for k in two]
    cross = lambda v: bool(sure(v) and v["95% の幅 %（日の引き直し）"][0] <= 0 <= v["95% の幅 %（日の引き直し）"][1])
    zero = q[(q["見込み"] >= LEAST) & (q["使える"] == 1) & (q["命令"] == 0)]
    inside = zero["風向き"].between(*CALM)
    rest = {str(t): test(v, 0) for t, v in zero[~inside].groupby("風車")}
    turn = moved(q[(q["風車"] == STEER) & (q["見込み"] >= LEAST) & (q["使える"] == 1)])
    share = turn["5 度以上の全部"][2] / turn["5 度以上の全部"][3] if turn["5 度以上の全部"][2] is not None else None
    sub = {"見込みを使わない（実際の出力だけ）": lambda v: v.assign(見込み=1.0), "定格より下だけ（見込みが定格の 97% より低い）": lambda v: v[v["見込み"] < NEAR * RATED],
           "助けられる側を 220 度で切らない": None, "抑制の印や出力 0 以下でも落とさない": "every", "命令 15 度以上": lambda v: v[v["命令"] >= 15], "命令 5〜15 度": lambda v: v[v["命令"] < 15]}
    R = {"判定": {"1. 向きをずらした風車は、出力が下がったと見えるか（片側 p 0.05 以下）": sure(main[two[0]]) if able[0] else None, "2. 助けられる側の風車は、出力が上がったと見えるか（同）": sure(main[two[1]]) if able[1] else None,
                "_判定に足りる行と日があるか（1・2）": able, "_向きが命令の半分以上動いたか（いいえなら、試験が成り立たず「比べられない」と読む）": bool(share is not None and abs(share) >= MOVED), "_境目（1・2。p 0.03〜0.10）": [bool(main[k]["p"] is not None and .03 <= main[k]["p"] <= .10) for k in two],
                "札（①向きを変えない相手でも入と切が違う〔両側 p 0.05 以下〕・②1 の p は 0.05 以下なのに日の幅が 0 をまたぐ・③2 で、同・④命令が無く、風向きが 195〜245 度の外の時でも SMV6 の入と切が違う〔両側 p 0.05 以下〕・⑤SMV5 で、同）": [sure(main["向きを変えない相手"]), *(cross(main[k]) for k in two), *(sure(rest[str(t)]) if str(t) in rest else None for t in (STEER, HELPED))]},
         "側ごと": main, "相手ごと": {str(t): test(v, 0) for t, v in X["向きを変えない相手"].groupby("風車")},
         "補助（先に決めた）": {n: {two[1]: test(q[(q["風車"] == HELPED) & (q["使える"] == 1) & (q["命令"] >= LIMIT) & (q["見込み"] >= LEAST)], 1)} if g is None else {k: test(pick(q, True)[k] if g == "every" else g(X[k]), sign[k]) for k in two} for n, g in sub.items()},
         "命令の無い時の入と切の差（風向き 195〜245 度の外・両側 p）": rest, "命令の無い時の入と切の差（同・中。ずらしの漏れが混じりうる・記述）": {str(t): test(v, 0) for t, v in zero[inside].groupby("風車")},
         "SMV6 の向きが実際に動いた大きさ（度。入・切・差・命令）": turn, "入と切の行の釣り合い": {k: balance(v) for k, v in X.items()}, "抑制の印か出力 0 以下で落とした行［落とした・残した］": dropped(q),
         "本番の SD で、変化の大きさ % ごとに「はい」になる割合": {k: reach(main[k]["入れ替えた時の SD %"]) for k in two if main[k]["入れ替えた時の SD %"]},
         "実際に動いた割合から見込む損 %（cos の 1・1.9・3 乗）": [loss(X["ずらす側"][X["ずらす側"]["入"] == 1], n, share) for n in POWER] if share is not None else None,
         "ずらした角度から見込む損 %（命令どおり・cos の 1・1.9・3 乗）": [loss(X["ずらす側"][X["ずらす側"]["入"] == 1], n) for n in POWER]}
    with open(out, "x", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1, allow_nan=False)
    print("書いた", out)


if __name__ == "__main__":
    {"下見": scout, "計算": compute, "判定": decide}[sys.argv[1]](*sys.argv[2:])
