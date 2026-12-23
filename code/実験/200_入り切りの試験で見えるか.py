"""段階 69（確かめ）：Hill of Towie の 2026-02-04〜04-30 の、50 分ごとの入り切りの試験で、向きと原因の分かっている実際の変化を、相手の風車と比べる物差しが見分けるか。
  試験＝風車の向きを、風上からわざとずらす（風下の風車を助けるため）。命令は「切」の時も計算だけされているので、同じ命令の出ている時を、実行した時（入）と、しなかった時（切）で比べられる
  見込み f：風車 i の出力を、制御を受けない相手（REF）の出力と風向きから、試験の前の期間で学んだ回帰（段階 14 からと同じ設定）で見込む。風向きは、制御を受けない風車（REF と T07）の向きだけから作る（制御を受ける風車は、入の時に向きそのものが動くため）
  組：設定表の（ずらす風車 a・助けられる風車 b）。組の時＝a への命令の大きさが LIMIT 度以上で、風向きが b を助ける範囲に近い 10 分
  差 D ＝（入の Σ実際 ÷ Σ見込み）÷（切の Σ実際 ÷ Σ見込み）− 1。ずらす側は a の行・助けられる側は b の行を、全部の組で合わせる
  片側 p：入と切の 1 組（100 分）ごとに、入と切の札をでたらめに入れ替えて（全部の風車で共通）D を出し直し、実際以上に極端な割合
  切り替わった直後の 10 分は使わない。側ごとに、入と切を合わせた行が ENOUGH の行より少ないか、日が ENOUGH の日より少なければ、判定しない（答えは空）
  発電所の入・切は、21 基のうち SAME 基以上で同じ値の時だけ決め、自分の記録がそれと違う風車の行（と、ずらす風車の記録が違う時の組の行）は使わない。命令が、設定表の風向きの範囲から AWAY 度より離れた時に出ている 10 分も使わない（どちらも、記録が途切れて古い値が残った時の守り）
  入り切りされるのは制御の全体なので、D は「向きのずらし」と「向きの自動の合わせ」の合計。命令の無い時の入と切の差を、同じ風車で並べる
種類：本番＝2026-02-04 から／1月＝2026-01-07 13 時から（調整用・西の 4 基だけ）／前の年＝2021・2022・2025 年の同じ日付（命令は設定表と風向きと風速 7〜12 m/s から作り、入り切りは同じ周期の札だけ）
計算：.venv/bin/python -I 実験/200_入り切りの試験で見えるか.py 計算 <配列2 のフォルダ> <2026 年の配列のフォルダ> <本番|1月|2021|2022|2025> <出力の CSV（まだ無いもの）>
判定：.venv/bin/python -I 実験/200_入り切りの試験で見えるか.py 判定 <計算の CSV> <出力の JSON（まだ無いもの）>
取り決め＝`結果/段階69_入り切りの試験で見えるか_取り決め_2026-12-20.md`"""
import csv
import importlib.util
import json
import os
import re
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


H = load("hs", "hot_suitei.py")
T = H.T
SET = os.path.join(HERE, "..", "参考", "段階14_HillOfTowie", "入り切りの設定")
REF = ("T01", "T06", "T09", "T13", "T17", "T18", "T20")                   # 2026-02-03 18 時より後に、制御を受けない風車（T07 は、T03 に助けられるので入れない）
REF1 = ("T01", "T06", "T09", "T13", "T20")                                # 1 月：T17・T18 も制御を受けていた
FEW = ("T01", "T13", "T18")                                               # 補助：公開元が相手に使っている 3 基
STILL = ("T07",)                                                         # 制御は受けないが、T03 に助けられる風車（風向きを作る時だけ使う）
SAME, AWAY = 14, 10.0                                                     # 発電所の入・切を決める風車の数・命令と風向きの食い違いの線（度。1 月の組の時は、いちばん離れて 4.4 度）
ENOUGH = (400, 15)                                                        # 判定に要る行（入＋切）と日
MOVED, NEAR = .8, .97                                                     # 実際の向きの動き ÷ 命令（1 月の中央値）・定格より下の線
LIMIT, LEAST, DRAWS, SEED = 5.0, 100.0, 4999, 69                          # 命令の大きさ（度）・見込みの下限（kW）・入れ替えの回数・乱数
WIND = (7.0, 12.0)                                                        # 前の年の、命令の出る風速（1 月の命令の 5〜95% 点から）
BOOT = 4000                                                               # 日の引き直し
POWER = (1.0, 1.9, 3.0)                                                   # ずらした角度から見込む損：cos の何乗か（1.9 を中心に、幅）
TEN = np.timedelta64(10, "m")
KINDS = {"本番": ("2026-02-04T00:00", "2026-05-01T00:00", "2025-01-01", "2025-10-28"), "1月": ("2026-01-07T13:00", "2026-02-01T00:00", "2025-01-01", "2025-10-28"),
         **{y: (f"{y}-02-04T00:00", f"{y}-05-01T00:00", f"{int(y) - 1}-01-01", f"{int(y) - 1}-10-28") for y in ("2021", "2022", "2025")}}      # 見る期間・学ぶ期間
G = {}


# ---------- 設定 ----------
def lookup():
    """{ずらす風車: (度ごとのずらし, 度ごとの、助けられる風車の名前)}"""
    d = pd.read_csv(os.path.join(SET, "wake-steering-lookup.csv"), keep_default_na=False)
    return {t: (g["yaw_offset_degrees"].astype(float).to_numpy(), g["dependent_device_name"].to_numpy()) for t, g in d.sort_values(["device_name", "wind_direction_degrees"]).groupby("device_name")}


def sectors(L):
    """{(a, b): b を助けるためにずらす風向きの真ん中（度）}。設定表で LIMIT 度以上の範囲から"""
    out = {}
    for a, (o, b) in L.items():
        for k in sorted({x for x, v in zip(b, o) if abs(v) >= LIMIT}):
            w = np.deg2rad(np.flatnonzero((b == k) & (np.abs(o) >= LIMIT)))
            out[a, str(k)] = float(np.rad2deg(np.arctan2(np.sin(w).mean(), np.cos(w).mean())) % 360)
    return out


def northing():
    """{風車: [(いつから, 補正)…]}"""
    out = {}
    for line in open(os.path.join(SET, "HOT_DY_Design_northing.yaml"), encoding="utf-8"):
        m = re.search(r"'(T\d\d)', ([\d\-]+ [\d:]+), (-?[\d.]+)\]", line)
        if m:
            out.setdefault(m[1], []).append((np.datetime64(m[2].replace(" ", "T")), float(m[3])))
    if set(out) != set(T):
        raise SystemExit("止める：方位の補正が 21 基そろわない")
    return {t: sorted(v) for t, v in out.items()}


def true_yaw(yaw, time, C):
    out = np.array(yaw, float)
    for i, t in enumerate(T):
        for a, c in C[t]:
            out[time >= a, i] = (yaw[time >= a, i] + c) % 360
    return out


def helped(a, d, mid):
    """風車 a がずらす時に、風向き d で助ける相手（範囲の真ん中がいちばん近いもの）"""
    B = [b for x, b in mid if x == a]
    far = np.abs(H.wrap(np.asarray(d, float)[:, None] - np.array([mid[a, b] for b in B])))
    return np.array(B)[np.argmin(far, 1)]


# ---------- 計算 ----------
def runs(on):
    """入り切りの並び（0・1、分からない所は NaN）→（続きの番号, 切り替わった直後の 10 分か）。分からない所は −1・True"""
    ok = np.isfinite(on)
    r, first = np.full(len(on), -1), np.ones(len(on), bool)
    k = -1
    for i in range(len(on)):
        if not ok[i]:
            continue
        new = i == 0 or not ok[i - 1] or on[i] != on[i - 1]
        k += new
        r[i], first[i] = k, new
    return r, first


def clean(on):
    """10 分の中の入り切りの平均 → 0・1。切り替えの印は 10 分の頭から 0.1 秒ほど遅れて付くので、0.99 以上を入・0.01 以下を切とし、あいだは NaN"""
    return np.where(on >= .99, 1.0, np.where(on <= .01, 0.0, np.nan))


def farm_state(c):
    """10 分 × 21 基の 0・1・NaN → （発電所の入・切：SAME 基以上が同じ値ならその値・無ければ NaN, 風車ごとに、それと同じか）"""
    s = np.where((c == 1).sum(1) >= SAME, 1.0, np.where((c == 0).sum(1) >= SAME, 0.0, np.nan))
    return s, c == s[:, None]


def away(d, offsets):
    """風向き d が、その風車の設定表で LIMIT 度以上ずらす風向きから、いちばん近い所で何度離れているか（風向きが無ければ NaN）"""
    return np.abs(H.wrap(np.asarray(d, float)[:, None] - np.flatnonzero(np.abs(offsets) >= LIMIT)[None, :])).min(1)


def prepare(old, new, kind):
    a, b, c, e = KINDS[kind]
    last = int(c[:4]) if kind in ("本番", "1月") else int(a[:4])
    D = H.load(old, range(2016, last + 1))
    X = {k: D[k] for k in ("power", "yaw", "ok", "wind", "time")}
    if kind in ("本番", "1月"):
        z = [np.load(os.path.join(new, f"2026-{m}.npz")) for m in (("01",) if kind == "1月" else ("02", "03", "04"))]
        t = np.concatenate([v["start"].astype("datetime64[m]") + np.arange(len(v["ok"])) * TEN for v in z])
        X = {k: np.concatenate([X[k], t if k == "time" else np.concatenate([v[k] for v in z])]) for k in X}
        on, same = farm_state(np.concatenate([clean(v["on"]) for v in z]))
        off = np.concatenate([v["offset"] for v in z])
    X["ref"] = REF1 if kind == "1月" else REF
    calm = [T.index(t) for t in (*X["ref"], *STILL)]
    X["dir"] = np.round(H.farm_direction(true_yaw(X["yaw"], X["time"], northing())[:, calm], X["ok"][:, calm]), 6)         # 丸める：風車の並びで最後の桁（1e-13 度）が変わり、木の分かれ方まで変わることがあるため（1 月の T11 で、見込みの合計が 0.03% 動いた）
    w = (X["time"] >= np.datetime64(a)) & (X["time"] < np.datetime64(b))
    X["fit"] = (X["time"] >= np.datetime64(c)) & (X["time"] < np.datetime64(e))
    if kind in ("本番", "1月"):
        here = w[-len(on):]
        X["on"], X["offset"], X["same"] = on[here], off[here], same[here]
    else:
        n = np.arange(int(w.sum()))
        X["on"] = ((n // 5) % 2 == 0).astype(float)
        d, L = X["dir"][w], lookup()
        O = np.zeros((len(n), 21))
        for t, (o, _) in L.items():
            v = X["wind"][w, T.index(t)]
            with np.errstate(invalid="ignore"):
                go = np.isfinite(d) & (v >= WIND[0]) & (v <= WIND[1])
            O[go, T.index(t)] = o[np.floor(d[go] % 360).astype(int)]
        X["offset"], X["same"] = O, np.ones((len(n), 21), bool)
    X["w"] = np.flatnonzero(w)
    return X


def init(old, new, kind):
    os.environ["OMP_NUM_THREADS"] = "1"
    G.update(prepare(old, new, kind))


def guess(t, refs):
    """風車 t を、相手 refs から見込む。（学んだ行の数, 見る期間の使える行の番号, 実際, 見込み）"""
    from sklearn.ensemble import HistGradientBoostingRegressor
    i, J = T.index(t), [T.index(j) for j in refs if j != t]

    def rows(k):
        ref = np.where(G["ok"][np.ix_(k, J)], G["power"][np.ix_(k, J)], np.nan)
        use = G["ok"][k, i] & (np.isfinite(ref).sum(1) >= (len(J) + 1) // 2) & np.isfinite(G["dir"][k])
        r = np.deg2rad(G["dir"][k][use])
        return np.flatnonzero(use), np.column_stack([ref[use], np.sin(r), np.cos(r), np.nanmedian(ref[use], 1)]), G["power"][k[use], i].astype(float)
    _, x, y = rows(np.flatnonzero(G["fit"]))
    n, u, e = rows(G["w"])
    f = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0).fit(x, y).predict(u)
    return len(y), n, e, f


def expect(t):
    """主の見込みと、補助（公開元の相手 3 基）の見込み"""
    m, n, e, f = guess(t, G["ref"])
    _, n3, _, f3 = guess(t, FEW)
    return pd.DataFrame({"番号": n, "風車": t, "学んだ行": m, "実際": e, "見込み": f, "相手か": int(t in G["ref"])}).merge(pd.DataFrame({"番号": n3, "見込み3": f3}), on="番号", how="left", validate="one_to_one")


def compute(old, new, kind, out):
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    X = prepare(old, new, kind)
    run, first = runs(X["on"])
    d, L = X["dir"][X["w"]], lookup()
    mid = sectors(L)
    com = pd.DataFrame({"番号": np.arange(len(run)), "時": X["time"][X["w"]].astype("datetime64[m]").astype(str), "入": X["on"], "続き": run, "直後": first.astype(int), "風向き": d, **{f"命令_{t}": X["offset"][:, T.index(t)] for t in T}})
    for a in sorted({a for a, _ in mid}):
        com["助け_" + a] = np.where(np.isfinite(d), helped(a, np.where(np.isfinite(d), d, 0), mid), "")
        com["離れ_" + a], com["同じ_" + a] = away(d, L[a][0]), X["same"][:, T.index(a)].astype(int)
    with get_context("spawn").Pool(6, init, (old, new, kind)) as p:
        got = p.map(expect, T, chunksize=1)
    R = pd.concat(got)
    R["同じ"] = X["same"][R["番号"].to_numpy(), R["風車"].map(T.index).to_numpy()].astype(int)                           # 自分の入・切の記録が、発電所と同じか
    R.merge(com, on="番号", validate="many_to_one").to_csv(out, index=False)
    print(kind, "行", len(R), "・10 分の数", len(run), "・入り切りの分からない 10 分", int(np.isnan(X["on"]).sum()), "・組の時（大きさ LIMIT 度以上）", {t: int((np.abs(X["offset"][:, T.index(t)]) >= LIMIT).sum()) for t in T if (np.abs(X["offset"][:, T.index(t)]) >= LIMIT).any()}, flush=True)


# ---------- 判定 ----------
def usable(q):
    return q[(q["直後"] == 0) & q["入"].isin([0, 1]) & (q["見込み"] >= LEAST) & (q["同じ"] == 1)]


def idle(q):
    """どの風車にも命令の出ていない時の、使える行。比べる相手と T07 は制御を受けないので、その命令は見ない"""
    out = set(q.loc[q["相手か"] == 1, "風車"]) | set(STILL)
    return usable(q)[lambda x: (x[[f"命令_{t}" for t in T if t not in out]].abs() < 1e-9).all(axis=1)]


def pick(q, pairs):
    """{側: 組ごとの行の表}。ずらす側＝a の行・助けられる側＝b の行・どの組にも出ない風車の、どれかの組の時の行（制御を受けない相手と、制御は受ける風車に分ける）"""
    q = usable(q)
    at = {p: q[(q[f"命令_{p[0]}"].abs() >= LIMIT) & (q[f"助け_{p[0]}"] == p[1]) & (q[f"離れ_{p[0]}"] <= AWAY) & (q[f"同じ_{p[0]}"] == 1)] for p in pairs}
    side = lambda k: pd.concat([v[v["風車"] == p[k]].assign(組=f"{p[0]}→{p[1]}", 命令=v[f"命令_{p[0]}"]) for p, v in at.items()], ignore_index=True)
    calm = [t for t in T if t not in {t for p in pairs for t in p}]
    any_ = q[q["番号"].isin(set().union(*(set(v["番号"]) for v in at.values()))) & q["風車"].isin(calm)]
    any_ = any_.assign(組="", 命令=0.0)
    return {"ずらす側": side(0), "助けられる側": side(1), "制御を受けない相手": any_[any_["相手か"] == 1], "組に出ないが制御を受ける": any_[any_["相手か"] == 0]}


def rest(q, pairs):
    """どの命令も出ていない時の行を、主の側と同じ風車で分けたもの（向きの自動の合わせだけの、入と切の差を見る）"""
    x = idle(q)
    a, b = {p[0] for p in pairs}, {p[1] for p in pairs}
    return {"ずらす側の風車": x[x["風車"].isin(a)], "助けられる側の風車": x[x["風車"].isin(b)], "制御を受けない相手": x[x["相手か"] == 1], "組に出ないが制御を受ける": x[(x["相手か"] == 0) & ~x["風車"].isin(a | b)]}


def gap(on, e, f):
    """入と切の、実際 ÷ 見込みの比 − 1。片方に行が無ければ NaN"""
    s = [e[on].sum(), f[on].sum(), e[~on].sum(), f[~on].sum()]
    return s[0] / s[1] / (s[2] / s[3]) - 1 if s[1] > 0 and s[3] > 0 and s[2] > 0 else np.nan


def flips(n):
    """入れ替えの札：（DRAWS 回 × 100 分の組）。0 番は実際のまま"""
    return np.vstack([np.zeros(n, bool), np.random.default_rng(SEED).integers(0, 2, (DRAWS, n)).astype(bool)])


def test(x, F, sign):
    """D と片側 p（sign＝−1 なら下がる側・＋1 なら上がる側・0 なら両側）・入れ替えた時の SD。入れ替えごとの合計は、100 分の組ごとの合計から出す"""
    if not len(x):
        return {"行（入・切）": [0, 0], "100 分の組": 0, "日": 0, "D %": None, "片側 p": None, "入れ替えた時の SD %": None}
    on, e, f, c = x["入"].to_numpy() == 1, x["実際"].to_numpy(float), x["見込み"].to_numpy(float), x["続き"].to_numpy(int) // 2
    u, k = np.unique(c, return_inverse=True)
    S = np.array([np.bincount(k, v * m, len(u)) for m in (on, ~on) for v in (e, f)])                        # 入の実際・入の見込み・切の実際・切の見込み
    W = F[:, u]
    a = [np.where(W, S[2 + j], S[j]).sum(1) for j in (0, 1)] + [np.where(W, S[j], S[2 + j]).sum(1) for j in (0, 1)]
    with np.errstate(divide="ignore", invalid="ignore"):
        D = a[0] / a[1] / (a[2] / a[3]) - 1
    v = D[np.isfinite(D)]
    z = np.abs(v) if sign == 0 else sign * v
    p = float((z >= (abs(D[0]) if sign == 0 else sign * D[0]) - 1e-12).mean()) if np.isfinite(D[0]) else None
    return {"行（入・切）": [int(on.sum()), int((~on).sum())], "100 分の組": len(u), "日": int(x["時"].str[:10].nunique()), "D %": 100 * float(D[0]) if np.isfinite(D[0]) else None, "片側 p": p, "入れ替えた時の SD %": 100 * float(v[1:].std())}


def width(x):
    """D の 95% の幅：日を、重ねを許して引き直す"""
    on, day = x["入"].to_numpy() == 1, x["時"].str[:10]
    u, k = np.unique(day, return_inverse=True)
    S = np.array([np.bincount(k, v * m, len(u)) for m in (on, ~on) for v in (x["実際"].to_numpy(float), x["見込み"].to_numpy(float))])
    g = np.random.default_rng(SEED)
    a = np.array([S[:, g.integers(0, len(u), len(u))].sum(1) for _ in range(BOOT)]).T
    with np.errstate(divide="ignore", invalid="ignore"):
        D = a[0] / a[1] / (a[2] / a[3]) - 1
    return [100 * float(np.quantile(D[np.isfinite(D)], v)) for v in (.025, .975)]


def loss(x, n, part=1.0):
    """命令の part 倍だけずれ、出力が cos の n 乗で減るとした時の、入の見込みの損 %（見込みの出力で重みを付けた平均）"""
    v = x[x["入"] == 1]
    return 100 * float((v["見込み"] * (np.cos(np.deg2rad(part * v["命令"])) ** n - 1)).sum() / v["見込み"].sum()) if len(v) else None


def season(q):
    """記述：季節をまたぐ比べ方の揺れ。どの組の命令も出ていない時の、切だけの（実際 ÷ 見込み）− 1 %（学んだ期間からの動き）と、同じ時の入と切の差 %"""
    x = idle(q)
    out = {}
    for t, v in x.groupby("風車"):
        on = v["入"].to_numpy() == 1
        e, f = v["実際"].to_numpy(float), v["見込み"].to_numpy(float)
        out[t] = [100 * float(e[~on].sum() / f[~on].sum() - 1), 100 * gap(on, e, f)]
    r = np.array(list(out.values()))
    return {"風車ごと［切だけの、学んだ期間からの動き %・入と切の差 %］": out, "二乗平均の根 %［同］": [float(np.sqrt((r[:, k] ** 2).mean())) for k in (0, 1)]}


def dropped(q, pairs):
    """守りで落とした数と、相手に命令の出ていた数（0 でなければ、記録か設定の読み違いの疑い）"""
    u, one = q.drop_duplicates("番号"), q.groupby("風車")["同じ"].agg(lambda v: int((v == 0).sum()))
    out = sorted(set(q.loc[q["相手か"] == 1, "風車"]) | set(STILL))
    return {"入・切の記録が発電所と違った行": {t: int(v) for t, v in one.items() if v}, "命令が、設定表の風向きから 10 度より離れていた 10 分": {a: int(((u[f"命令_{a}"].abs() >= LIMIT) & (u[f"離れ_{a}"] > AWAY)).sum()) for a in sorted({a for a, _ in pairs})},
            "制御を受けないはずの風車に、命令の出ていた 10 分": {t: int((u[f"命令_{t}"].abs() > 1e-9).sum()) for t in out}}


def decide(path, out):
    q = pd.read_csv(path, float_precision="round_trip", keep_default_na=False, na_values=[""], dtype={"時": str, **{f"助け_{t}": str for t in T}})
    mid = sectors(lookup())
    pairs = [p for p in mid if q[f"命令_{p[0]}"].abs().max() >= LIMIT]
    if q.duplicated(["番号", "風車"]).any() or not np.isfinite(q[["実際", "見込み"]].to_numpy(float)).all():
        raise SystemExit("止める：行の重なりか、値の無い行がある")
    X, F = pick(q, pairs), flips(int(q["続き"].max()) // 2 + 1)
    sign = {"ずらす側": -1, "助けられる側": 1, "制御を受けない相手": 0, "組に出ないが制御を受ける": 0}
    two = ("ずらす側", "助けられる側")
    main = {k: {**test(v, F, sign[k]), "95% の幅 %（日の引き直し）": width(v) if len(v) else None} for k, v in X.items()}
    sure = lambda v: bool(v["片側 p"] is not None and v["片側 p"] <= .05)
    able = [sum(main[k]["行（入・切）"]) >= ENOUGH[0] and main[k]["日"] >= ENOUGH[1] for k in two]
    ans = [sure(main[k]) if a else None for k, a in zip(two, able)]
    one = {k: {p: test(v, F, sign[k]) for p, v in X[k].groupby("組")} for k in ("ずらす側", "助けられる側")}
    solo = {t: test(v, F, -1) for t, v in X["ずらす側"].groupby("風車")}
    without = {k: {t: test(X[k][X[k]["風車"] != t], F, sign[k]) for t in sorted(set(X[k]["風車"]))} for k in ("ずらす側", "助けられる側")}
    cross = lambda v: bool(sure(v) and v["95% の幅 %（日の引き直し）"][0] <= 0 <= v["95% の幅 %（日の引き直し）"][1])
    tag = [*(not all(sure(v) for v in without[k].values()) for k in two), sure(main["制御を受けない相手"]), *(cross(main[k]) for k in two)]
    sub = {"見込みを使わない（実際の出力だけ）": lambda v: v.assign(見込み=1.0), "公開元の相手 3 基": lambda v: v[v["見込み3"] >= LEAST].assign(見込み=lambda u: u["見込み3"]), "定格より下だけ（見込みが定格の 97% より低い）": lambda v: v[v["見込み"] < NEAR * H.RATED]}
    R = {"判定": {"1. 向きをずらした風車は、出力が下がったと見えるか（片側 p 0.05 以下）": ans[0], "2. 助けられる側の風車は、出力が上がったと見えるか（同）": ans[1], "_判定に足りる行と日があるか（1・2）": able, "_境目（1・2。p 0.03〜0.10）": [bool(main[k]["片側 p"] is not None and .03 <= main[k]["片側 p"] <= .10) for k in two],
                "札（①1 を、風車 1 基抜きで失う・②2 を、同・③制御を受けない相手でも入と切が違う〔両側 p 0.05 以下〕・④1 の p は 0.05 以下なのに日の幅が 0 をまたぐ・⑤2 で、同）": tag, "_行の無い組": [f"{a}→{b}" for a, b in mid if f"{a}→{b}" not in set(X["ずらす側"]["組"]) | set(X["助けられる側"]["組"])]}, "側ごと": main, "組ごと": one, "ずらす風車ごと": solo, "1 基抜き": without, "補助（先に決めた）": {n: {k: test(f(X[k]), F, sign[k]) for k in two} for n, f in sub.items()}, "命令の無い時の入と切の差（向きの自動の合わせだけ・両側 p）": {k: test(v, F, 0) for k, v in rest(q, pairs).items()},
         "ずらした角度から見込む損 %（cos の 1・1.9・3 乗）": {"全部": [loss(X["ずらす側"], n) for n in POWER], "全部・命令の 8 割だけ動いた時": [loss(X["ずらす側"], n, MOVED) for n in POWER], **{t: [loss(v, n) for n in POWER] for t, v in X["ずらす側"].groupby("風車")}}, "季節をまたぐ比べ方の揺れ（記述）": season(q), "守りで落とした数": dropped(q, pairs)}
    with open(out, "x", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1, allow_nan=False)
    print("書いた", out)


if __name__ == "__main__":
    {"計算": compute, "判定": decide}[sys.argv[1]](*sys.argv[2:])
