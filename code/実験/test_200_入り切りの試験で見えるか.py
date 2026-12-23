"""199 と 200 の試験（作り物のデータと、公開の設定ファイルだけ）。使い方：.venv/bin/python -I 実験/test_200_入り切りの試験で見えるか.py"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import importlib.util
import json
import tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


Z, M = load("m200", "200_入り切りの試験で見えるか.py"), load("m199", "199_2026年の10分値の整理.py")
OK = [0, 0]


def check(name, ok):
    OK[0] += bool(ok)
    OK[1] += 1
    print("○" if ok else "×", name, flush=True)


def stops(f, *a):
    try:
        f(*a)
    except SystemExit as e:
        return "止める" in str(e)
    return False


H180 = lambda v: (v + 180) % 360 - 180
close = lambda a, b, t=1e-9: np.allclose(np.array(a, float), np.array(b, float), atol=t, rtol=0, equal_nan=True)
# --- 1. 変わった時だけ書かれる記録 → 10 分ごと（199）
MIN = 60 * 10 ** 6
m, lo, hi = M.held(np.array([5, 12, 30]) * MIN, np.array([1.0, 0.0, 4.0]), 0, 5)
check("10 分ごと：時間で重みを付けた平均・最初の記録より前を含む 10 分は値なし・前の値が続く・区切りちょうどの値は次の 10 分から", close(m, [np.nan, .2, 0, 4, 4]) and close(lo, [np.nan, 0, 0, 4, 4]) and close(hi, [np.nan, 1, 0, 4, 4]))
m, _, _ = M.held(np.array([0, 10 * MIN + 100000]), np.array([0.0, 1.0]), 0, 2)
check("切り替えの印が 10 分の頭から 0.1 秒遅れても、ほぼ 1 になる", close(m, [0, 1 - .1 / 600]))
m, _, _ = M.held(np.array([20, 0]) * MIN, np.array([3.0, 1.0]), 0, 3)
check("時刻の順でない記録も、並べ直して使う", close(m, [1, 1, 3]))

# --- 2. 設定・入り切り・役割
L, mid = Z.lookup(), Z.sectors(Z.lookup())
check("設定表：8 つの組・風向きの真ん中（T02→T05 は 224.5 度・T14→T11 は 57.5 度）", set(mid) == {("T02", "T05"), ("T03", "T04"), ("T03", "T07"), ("T05", "T04"), ("T11", "T12"), ("T11", "T14"), ("T14", "T11"), ("T21", "T19")} and abs(mid["T02", "T05"] - 224.5) < 1 and abs(mid["T14", "T11"] - 57.5) < 1)
check("組：ずらしが負だけの設定でも拾う・5 度に満たない風向きは、真ん中の計算に入れない・北をまたいでも角度で平均する", (lambda u: list(u) == [("T09", "T10")] and abs(H180(u["T09", "T10"] - 1)) < .01)(Z.sectors({"T09": (np.where(np.isin(np.arange(360), [359, 0, 1, 2, 3]), -8.0, np.where(np.arange(360) == 90, 4.0, 0.0)), np.where(np.isin(np.arange(360), [359, 0, 1, 2, 3, 90]), "T10", ""))})))
check("助ける相手：風向きの近い方（T03 は 206 度なら T07・273 度なら T04・境をまたいでも角度で測る）", Z.helped("T03", [206.0, 273.0, 350.0, 120.0], mid).tolist() == ["T07", "T04", "T04", "T07"])
check("比べる相手は、制御を受けない 7 基（ずらす風車・助けられる風車と重ならない）・1 月は T17・T18 を入れない", set(Z.REF) == {"T01", "T06", "T09", "T13", "T17", "T18", "T20"} and not set(Z.REF) & {t for p in mid for t in p} and set(Z.REF) - set(Z.REF1) == {"T17", "T18"})
C = Z.northing()
t = np.array(["2025-08-07T13:00", "2025-08-07T13:10"], "datetime64[m]")
y = Z.true_yaw(np.full((2, 21), 350.0), t, C)
check("方位の補正：その日からの値に替わる（T03 は 2025-08-07 13:10 から −177.5 度）・360 度で折り返す", abs(y[0, 2] - 347.93) < .01 and abs(y[1, 2] - 172.54) < .01 and abs(y[0, 4] - 4.76) < .01)
check("入り切りを 0・1 に：0.99 以上は入・0.01 以下は切・あいだと値なしは分からない", close(Z.clean(np.array([1, .9998, .99, .5, .01, 0, np.nan])), [1, 1, 1, np.nan, 0, 0, np.nan]))
c_ = np.ones((5, 21))
c_[1, :7], c_[2, :8], c_[3], c_[4, :14] = 0, np.nan, 0, 0
s_, same_ = Z.farm_state(c_)
check("発電所の入・切：14 基以上が同じ値なら決まる・13 基なら分からない・違う記録の風車だけに印が付く", close(s_, [1, 1, np.nan, 0, 0]) and same_[0].all() and same_[1].sum() == 14 and not same_[1, :7].any() and not same_[2].any() and same_[4].sum() == 14)
check("命令と風向きの離れ：範囲の中は 0〜1 度・外は近い端から・北をまたぐ・風向きが無ければ値なし", (lambda v: abs(v[0]) < 1 and abs(v[1] - 10) < 1e-9 and abs(v[2] - 20) < 1e-9 and np.isnan(v[3]))(Z.away([352.0, 20.0, 330.0, np.nan], np.where(np.isin(np.arange(360), range(350, 360)) | (np.arange(360) <= 10), -6.0, 4.0))))
r, f = Z.runs(np.array([np.nan, 1, 1, 0, 0, np.nan, 0, 1]))
check("続きの番号と、切り替わった直後：分からない所の後も直後とみなす", r.tolist() == [-1, 0, 0, 1, 1, -1, 2, 3] and f.tolist() == [True, True, False, True, False, True, True, True])
check("見る期間と学ぶ期間：本番は 2026-02-04 から 4 月末・学ぶのは 2025 年 1 月〜10-27（制御の前試しの前）・1 月は 2 月に入らない・前の年も同じ形", Z.KINDS["本番"] == ("2026-02-04T00:00", "2026-05-01T00:00", "2025-01-01", "2025-10-28") and Z.KINDS["1月"][1] == "2026-02-01T00:00" and all(v[1] <= f"{int(k) + 0}-05-01T00:00" and v[3] < v[0][:10] for k, v in Z.KINDS.items() if k.isdigit()))


# --- 2b. 配列から、見る期間の形を作る（作り物の 1 か月と 2025 年）
with tempfile.TemporaryDirectory() as d_:
    g = np.random.default_rng(3)
    for y in range(2016, 2026):
        n_ = int((np.datetime64(f"{y + 1}-01-01") - np.datetime64(f"{y}-01-01")).astype(int)) * 144 if y == 2025 else (366 if y % 4 == 0 else 365) * 144
        np.savez(os.path.join(d_, f"{y}.npz"), **{k_: np.full((n_, 21), 500, np.float32) for k_ in ("power", "wind", "rpm", "yaw", "pitch")}, ok=np.ones((n_, 21), bool))
    n_ = 31 * 144
    yaw_, on_ = np.full((n_, 21), 100, np.float32), np.repeat(((np.arange(n_) // 5) % 2)[:, None], 21, 1).astype(float)
    yaw_[:, [Z.T.index(t) for t in ("T02", "T03", "T05", "T11", "T14", "T21", "T08", "T10", "T12", "T15", "T16", "T17", "T18")]] = 190
    on_[2000:2100, 3] = 1 - on_[2000:2100, 3]
    np.savez(os.path.join(d_, "2026-01.npz"), power=np.full((n_, 21), 700, np.float32), wind=np.full((n_, 21), 8, np.float32), yaw=yaw_, ok=np.ones((n_, 21), bool), on=on_, offset=np.zeros((n_, 21)), start=np.datetime64("2026-01-01"))
    P_ = Z.prepare(d_, d_, "1月")
    c_, w0 = np.median(Z.H.wrap(np.array([Z.northing()[t][-1][1] for t in (*Z.REF1, "T07")]))), 6 * 144 + 78
    check("見る期間の形：1 月は 01-07 13 時から・学ぶのは 2025-10-27 まで・風向きは制御を受けない風車だけから（受ける 13 基が 90 度動いても変わらない）・小数 6 桁", len(P_["w"]) == n_ - w0 and str(P_["time"][P_["w"][0]]) == "2026-01-07T13:00" and int(P_["fit"].sum()) == 300 * 144 and P_["ref"] == Z.REF1 and abs(Z.H.wrap(P_["dir"][P_["w"][0]] - 100 - c_)) < 10 and (np.round(P_["dir"], 6) == P_["dir"]).all())
    six = [Z.T.index(t) for t in (*Z.REF1, "T07")]
    want = lambda idx: np.round(Z.H.farm_direction(Z.true_yaw(yaw_, P_["time"][-n_:], Z.northing())[:, idx], np.ones((n_, len(idx)), bool)), 6)
    check("風向きは、相手の 5 基と T07 の 6 基から作った値と同じ（T07 を抜いた 5 基の値とは違う）", (P_["dir"][-n_:] == want(six)).all() and (P_["dir"][-n_:] != want(six[:-1])).all())
    check("入り切り：1 基（T04）だけ記録が逆の 100 行でも、発電所の入・切は決まり、T04 だけに印が付く", np.isfinite(P_["on"]).all() and (~P_["same"]).sum() == 100 and not P_["same"][2000 - w0: 2100 - w0, 3].any() and (P_["on"] == on_[w0:, 0]).all())


# --- 3. 見込み（1 基）
def world(up=0.0):
    g = np.random.default_rng(0)
    n = 6000
    w = g.uniform(300, 2000, n)
    P = (w[:, None] * (1 + g.normal(0, .03, (n, 21)))).astype(np.float32)
    P[5000:, 1] *= 1 + up
    O = np.ones((n, 21), bool)
    O[100:200, [Z.T.index(t) for t in Z.REF[:4]]] = False                 # 7 基のうち 4 基が使えない（足りない）
    O[200:300, [Z.T.index(t) for t in Z.REF[:3]]] = False                 # 3 基（足りる）
    O[5000:5050, 1] = False
    P[~O] = 9999
    d = np.full(n, 200.0)
    d[5050:5060] = np.nan
    return {"power": P, "ok": O, "dir": d, "fit": np.arange(n) < 5000, "w": np.arange(5000, n), "ref": Z.REF}


Z.G.update(world(.05))
k, n, e, f = Z.guess("T02", Z.REF)
check("見込み：入れた 5% の上がりが戻る・学んだ行は相手が半分以上使える行だけ・使えない行と風向きの無い行を落とす・番号は見る期間の中の番号", abs(e.sum() / f.sum() - 1.05) < .01 and k == 4900 and n.tolist() == list(range(60, 1000)))
k, n, e, f = Z.guess("T01", Z.REF)
chk = Z.expect("T02")
check("主と補助の見込み：行は主の見込みの行・補助は公開元の 3 基（T01・T13・T18）から・相手の印", len(chk) == 940 and list(chk.columns) == ["番号", "風車", "学んだ行", "実際", "見込み", "相手か", "見込み3"] and (chk["相手か"] == 0).all() and abs(chk["実際"].sum() / chk["見込み3"].sum() - 1.05) < .01 and not np.allclose(chk["見込み"], chk["見込み3"]) and (Z.expect("T18")["相手か"] == 1).all() and Z.FEW == ("T01", "T13", "T18"))
check("相手の風車そのものを見込む時は、自分を相手に入れない（自分を入れると、揺れまで当ててしまう）", k < 5000 and abs(e.sum() / f.sum() - 1) < .01 and np.std(e / f) > .025)


# --- 4. 判定
PUSHERS = ("T02", "T03", "T05", "T11", "T14", "T21")


def rows(pair=("T02", "T05"), days=60, a=0.0, b=0.0, c=0.0, noise=.08, seed=1, offset=12.0, every=2):
    """1 日 144 の 10 分。every 日ごとに、組の命令が出る。a・b・c＝入の時の、ずらす側・助けられる側・関わらない風車の変化"""
    g, out = np.random.default_rng(seed), []
    for k in range(days * 144):
        run, first, on = k // 5, int(k % 5 == 0), float((k // 5) % 2 == 0)
        go = (k // 144) % every == 0 and 30 <= k % 144 < 90
        for t in (pair[0], pair[1], "T01", "T08"):
            f = 1000.0
            e = f * (1 + g.normal(0, noise)) * (1 + (on * go * {pair[0]: a, pair[1]: b}.get(t, c)))
            out.append({"番号": k, "風車": t, "学んだ行": 100, "実際": e, "見込み": f, "相手か": int(t in Z.REF), "同じ": 1, "見込み3": f * 1.1 if k % 7 else np.nan, "時": f"2026-02-{1 + k // 144 % 28:02d}T{k // 144:03d}", "入": on, "続き": run, "直後": first, "風向き": 224.0, **{f"命令_{u}": (offset if u == pair[0] and go else 0.0) for u in Z.T}, **{f"助け_{u}": (pair[1] if u == pair[0] else "T12") for u in PUSHERS}, **{f"離れ_{u}": 3.0 for u in PUSHERS}, **{f"同じ_{u}": 1 for u in PUSHERS}})
    return pd.DataFrame(out)


q = rows(a=-.05, b=.08)
q["時"] = [f"d{v // 144:04d}xxxxx" for v in q["番号"]]
X = Z.pick(q, [("T02", "T05")])
n = 30 * 60 * 4 // 5
check("組の行：命令の大きさが 5 度以上・切り替わった直後は入れない・ずらす側と助けられる側の風車を取り違えない・組に出ない風車は、制御を受けない相手と、制御を受けるものに分ける", len(X["ずらす側"]) == n and set(X["ずらす側"]["風車"]) == {"T02"} and set(X["助けられる側"]["風車"]) == {"T05"} and set(X["制御を受けない相手"]["風車"]) == {"T01"} and set(X["組に出ないが制御を受ける"]["風車"]) == {"T08"} and len(X["制御を受けない相手"]) == len(X["組に出ないが制御を受ける"]) == n and (X["ずらす側"]["命令"] == 12).all() and (X["ずらす側"]["直後"] == 0).all())
check("しきい：命令が 4.9 度なら入らない・5 度ちょうどと負の命令は入る・見込みが 100 kW に満たない行は使わない", len(Z.pick(rows(offset=4.9), [("T02", "T05")])["ずらす側"]) == 0 and len(Z.pick(rows(offset=-5.0), [("T02", "T05")])["ずらす側"]) == n and len(Z.pick(q.assign(見込み=99.0), [("T02", "T05")])["ずらす側"]) == 0)
check("別の組の相手を助ける時の行は、この組に入れない", len(Z.pick(q.assign(助け_T02="T12"), [("T02", "T05")])["ずらす側"]) == 0)
cut = lambda **k: {a: len(b) for a, b in Z.pick(q.assign(**k), [("T02", "T05")]).items()}
first = q["番号"] < q["番号"].max() // 2
half = cut(同じ=lambda v: np.where((v["風車"] == "T05") & first, 0, 1))
check("守り：自分の入・切の記録が違う行は、その風車だけ落ちる・ずらす風車の記録が違う時は組の全部が落ちる・命令が範囲から 10 度を越えて離れていれば落ちる（10 度ちょうどは残る）", half["ずらす側"] == n and 0 < half["助けられる側"] < n and set(cut(同じ_T02=0).values()) == {0} and set(cut(離れ_T02=10.1).values()) == {0} and cut(離れ_T02=10.0)["ずらす側"] == n)
drop = Z.dropped(q.assign(同じ=lambda v: np.where((v["風車"] == "T05") & first, 0, 1), 離れ_T02=11.0, 命令_T18=2.0), [("T02", "T05")])
check("落とした数を書き出す：記録の違う行・離れた 10 分・相手に命令の出ていた 10 分", list(drop.values())[:2] == [{"T05": int((first & (q["風車"] == "T05")).sum())}, {"T02": 30 * 60}] and list(drop.values())[2] == {"T01": 0, "T07": 0} and Z.dropped(q.assign(命令_T01=2.0), [("T02", "T05")])["制御を受けないはずの風車に、命令の出ていた 10 分"]["T01"] == 60 * 144)
re_ = Z.rest(q.assign(命令_T01=2.0, 命令_T07=-3.0), [("T02", "T05")])
check("命令の無い時：相手と T07 に古い命令が残っていても、行を落とさない・ほかの風車に命令があれば落とす・自分の記録が違う行は落とす", all(len(v) for v in re_.values()) and not len(Z.idle(q.assign(命令_T08=2.0))) and not len(Z.idle(q.assign(同じ=0))))
re_ = Z.rest(q, [("T02", "T05")])
check("命令の無い時の行：直後を除く・組の命令が出ている時は入れない・主の側と同じ風車で分ける", all(len(v) == (60 * 144 * 4 // 5 - n) for v in re_.values()) and [set(v["風車"]) for v in re_.values()] == [{"T02"}, {"T05"}, {"T01"}, {"T08"}])
on = np.array([True, True, False, False])
check("入と切の差：(入の実際÷見込み)÷(切の実際÷見込み)−1・片方に行が無ければ値なし", close(Z.gap(on, np.array([11., 11, 10, 10]), np.array([10., 10, 10, 10])), .1) and np.isnan(Z.gap(np.ones(4, bool), np.ones(4), np.ones(4))))
x = X["ずらす側"].iloc[:400].copy()
F = Z.flips(int(q["続き"].max()) // 2 + 1)
r = Z.test(x, F, -1)


def slow(x, F, sign):
    """定義どおりに：100 分の組ごとに札を入れ替えた表を作り直して、差を 1 回ずつ出す"""
    D = []
    for w in F:
        o = (x["入"].to_numpy() == 1) ^ w[x["続き"].to_numpy(int) // 2]
        D.append(Z.gap(o, x["実際"].to_numpy(float), x["見込み"].to_numpy(float)))
    D = np.array(D)
    return 100 * D[0], (np.abs(D) >= abs(D[0]) - 1e-12).mean() if sign == 0 else (sign * D >= sign * D[0] - 1e-12).mean(), 100 * D[1:].std()


check("入れ替え：組ごとの合計から出した p と SD が、1 回ずつ数え直した値と同じ（下がる側・上がる側・両側）・0 番は実際のまま", not F[0].any() and F.shape[0] == 5000 and all(close([Z.test(x, F[:300], s)[k] for k in ("D %", "片側 p", "入れ替えた時の SD %")], slow(x, F[:300], s)) for s in (-1, 1, 0)))
check("行の数・100 分の組の数・日の数・行が無い時は値なし", r["行（入・切）"] == [int((x["入"] == 1).sum()), int((x["入"] == 0).sum())] and r["100 分の組"] == x["続き"].floordiv(2).nunique() and r["日"] == x["時"].str[:10].nunique() and Z.test(x.iloc[:0], F, -1)["片側 p"] is None)
w = Z.width(X["ずらす側"])
check("95% の幅：入れた −5% を含み、0 を含まない・日ごとに引き直す（1 日しか無ければ幅は 0）", w[0] < -5 < w[1] < 0 and close(np.diff(Z.width(X["ずらす側"][X["ずらす側"]["時"] == X["ずらす側"]["時"].iloc[0]])), 0))
check("ずらした角度から見込む損：入の行だけ・見込みで重みを付ける", close(Z.loss(pd.DataFrame({"入": [1, 1, 0], "見込み": [1., 3, 9], "命令": [0., 20, 20]}), 2), 100 * .75 * (np.cos(np.deg2rad(20)) ** 2 - 1)) and close(Z.loss(pd.DataFrame({"入": [1], "見込み": [1.], "命令": [20.]}), 1.9, .8), 100 * (np.cos(np.deg2rad(16)) ** 1.9 - 1)))
s1 = Z.season(pd.DataFrame({"直後": [0] * 8 + [1], "入": [1, 1, 0, 0] * 2 + [0], "見込み": 1000.0, "実際": [1100, 1100, 1050, 1050, 900, 900, 900, 900, 9999], "風車": ["T01"] * 4 + ["T02"] * 4 + ["T01"], "相手か": 0, "同じ": 1, **{f"命令_{t}": 0.0 for t in Z.T}}))
check("季節をまたぐ揺れ：切だけの動き・入と切の差・二乗平均の根", close(s1["風車ごと［切だけの、学んだ期間からの動き %・入と切の差 %］"]["T01"], [5, 100 * (1.1 / 1.05 - 1)]) and close(s1["二乗平均の根 %［同］"], [np.sqrt((25 + 100) / 2), 100 * (1.1 / 1.05 - 1) / np.sqrt(2)]))
with tempfile.TemporaryDirectory() as d_:
    def go(name, q):
        a, b = os.path.join(d_, name + ".csv"), os.path.join(d_, name + ".json")
        q.to_csv(a, index=False)
        Z.decide(a, b)
        return json.load(open(b, encoding="utf-8"))
    J = go("効く", q)
    v = list(J["判定"].values())
    check("ずらす側 −5%・助けられる側 +8% を入れた作り物：1・2 とも「はい」・札 ③〜⑤ は付かない", v[:2] == [True, True] and v[2] == [True, True] and v[4][2:] == [False] * 3 and abs(J["側ごと"]["ずらす側"]["D %"] + 5) < 1 and abs(J["側ごと"]["助けられる側"]["D %"] - 8) < 1 and set(J["ずらす風車ごと"]) == {"T02"} and set(J["組ごと"]["ずらす側"]) == {"T02→T05"})
    check("1 基しかない側は、1 基抜きで失うので札 ①② が付く・損の見込みは 3 つの乗数で大きくなる", v[4][:2] == [True, True] and (lambda u: u[0] > u[1] > u[2])(J["ずらした角度から見込む損 %（cos の 1・1.9・3 乗）"]["全部"]) and J["ずらした角度から見込む損 %（cos の 1・1.9・3 乗）"]["全部・命令の 8 割だけ動いた時"][1] > J["ずらした角度から見込む損 %（cos の 1・1.9・3 乗）"]["全部"][1])
    u = J["補助（先に決めた）"]
    z = X["ずらす側"]
    raw = Z.test(z.assign(見込み=1.0), F, -1)
    k3 = Z.test(z[z["見込み3"].notna()].assign(見込み=lambda v: v["見込み3"]), F, -1)
    check("補助：見込みを使わない時・公開元の 3 基の時（値のある行だけ）・定格より下だけの時・行の無い組の名前", close([u["見込みを使わない（実際の出力だけ）"]["ずらす側"]["D %"], u["公開元の相手 3 基"]["ずらす側"]["D %"]], [raw["D %"], k3["D %"]]) and sum(u["公開元の相手 3 基"]["ずらす側"]["行（入・切）"]) == int(z["見込み3"].notna().sum()) and u["定格より下だけ（見込みが定格の 97% より低い）"]["ずらす側"] == {k_: J["側ごと"]["ずらす側"][k_] for k_ in u["定格より下だけ（見込みが定格の 97% より低い）"]["ずらす側"]} and len(v[5]) == 7 and "T02→T05" not in v[5])
    top = go("定格", q.assign(見込み=lambda v_: np.where(v_["番号"] % 2, 2240.0, 1000.0)))["補助（先に決めた）"]["定格より下だけ（見込みが定格の 97% より低い）"]["ずらす側"]
    check("定格より下だけ：見込みが定格の 97%（2,231 kW）以上の行を除く", 0 < sum(top["行（入・切）"]) < len(z))
    c_ = J["命令の無い時の入と切の差（向きの自動の合わせだけ・両側 p）"]
    check("命令の無い時：何も入れていないので差は小さい", set(c_) == {"ずらす側の風車", "助けられる側の風車", "制御を受けない相手", "組に出ないが制御を受ける"} and all(abs(x_["D %"]) < 1 for x_ in c_.values()))
    few = go("少ない", q[q["番号"] < 14 * 144])["判定"]
    check("行か日が足りない時は判定しない（答えは空・何日あるかは出す）", list(few.values())[:3] == [None, None, [False, False]])
    thin = q[(q["番号"] < 40 * 144) & (q["番号"] % 144 < 50)]
    thin_ = go("行が足りない", thin)
    check("日が 20 日あっても、行が 400 に満たなければ判定しない", sum(thin_["側ごと"]["ずらす側"]["行（入・切）"]) == 320 and thin_["側ごと"]["ずらす側"]["日"] == 20 and list(thin_["判定"].values())[:3] == [None, None, [False, False]])
    sway = q.assign(見込み=lambda v_: 1000.0 + 37 * (v_["番号"] % 11), 見込み3=lambda v_: np.where(v_["番号"] % 7, 900.0 + 53 * (v_["番号"] % 5), np.nan))
    g_, z_ = go("見込みが揺れる", sway), Z.pick(sway, [("T02", "T05")])["ずらす側"]
    got_ = [g_["補助（先に決めた）"][k_]["ずらす側"]["D %"] for k_ in ("見込みを使わない（実際の出力だけ）", "公開元の相手 3 基")]
    hand = [100 * Z.gap(v_["入"].to_numpy() == 1, v_["実際"].to_numpy(), f_) for v_, f_ in ((z_, np.ones(len(z_))), (z_[z_["見込み3"].notna()], z_["見込み3"].dropna().to_numpy()))]
    check("補助：見込みが行ごとに違う時も、見込みなし・3 基の見込みの差は、手で出した値と同じで、主の差とは違う", close(got_, hand) and min(abs(v_ - g_["側ごと"]["ずらす側"]["D %"]) for v_ in got_) > 1e-6)
    one_day = go("日が足りない", q.assign(時=[f"d{k // 144 % 20:04d}xxxxx" for k in q["番号"]]))["判定"]
    check("行が足りても、日が 15 日に満たなければ判定しない", list(one_day.values())[2] == [False, False])
    two = pd.concat([q, rows(("T11", "T12"), a=-.05, b=.08, seed=2).assign(番号=lambda v: v["番号"] + 10000, 続き=lambda v: v["続き"] + 2000, 時=lambda v: [f"e{k // 144:04d}xxxxx" for k in v["番号"]])], ignore_index=True)
    v = list(go("2 組", two)["判定"].values())
    check("2 つの組のどちらでも見える作り物：1 基抜いても残るので、札 ①② は付かない", v[:2] == [True, True] and v[4] == [False] * 5)
    v = list(go("無し", rows(seed=5).assign(時=q["時"]))["判定"].values())
    check("何も入れない作り物：両方とも「いいえ」", v[:2] == [False, False])
    v = list(go("逆", rows(a=.05, b=-.08).assign(時=q["時"]))["判定"].values())
    check("逆向きの変化：両方とも「いいえ」（向きを見る）", v[:2] == [False, False])
    v = list(go("全体", rows(a=-.05, b=.08, c=.05).assign(時=q["時"]))["判定"].values())
    check("制御を受けない相手でも入と切が違う作り物：札 ③ が付く", v[4][2] is True)
    wild = q.assign(実際=lambda v_: np.where((v_["番号"] // 144 == 0) & (v_["風車"] == "T02"), v_["実際"] * np.where(v_["入"] == 1, .2, 1), np.where(v_["風車"] == "T02", 1000.0 + v_["番号"] % 3, v_["実際"])))
    g_ = go("1 日だけ", wild)
    v = list(g_["判定"].values())
    check("1 日だけの大きな下がりで p が 0.05 以下になる作り物：日の幅が 0 をまたげば札 ④ が付く", v[4][3] is bool(v[0] and g_["側ごと"]["ずらす側"]["95% の幅 %（日の引き直し）"][1] >= 0) and v[4][3] is True and v[4][4] is False)
    check("行の重なり・値の無い行で止まる", stops(go, "重なり", pd.concat([q, q.iloc[:1]])) and stops(go, "値なし", q.assign(見込み=[np.nan, *q["見込み"].iloc[1:]])))
print(f"\n{OK[0]}/{OK[1]}")
raise SystemExit(OK[0] != OK[1])
