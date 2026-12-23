"""207 の試験：作り物の月ごとの表（Hill と Pen・本番と同じ組の作り）で、①206 の判定と 207 の数え直しが同じか ②JSON と表を壊した写しに気づくか ③配列からの作り直しが、作り物の配列で 206 と同じで、表と JSON を同時に壊しても気づくか。実データは使わない。
使い方：.venv/bin/python -I 実験/test_207_数え直しが壊れに気づくか.py <写しを置く空のフォルダ>（約 5 分）"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import importlib.util
import json
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
work = sys.argv[1] if len(sys.argv) > 1 else ""
OK = [0, 0]


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


Z, N, C = load("m206", "206_修理の順番と時期の設計.py"), load("m207", "207_段階70の数え直し.py"), load("kurabe", "kurabe.py")


def check(name, ok):
    OK[0] += bool(ok)
    OK[1] += 1
    print("○" if ok else "×", name, flush=True)



def main():
    run = lambda f, *a: subprocess.run([sys.executable, "-I", os.path.join(HERE, f), *a], capture_output=True, text=True)
    path = lambda n: os.path.join(work, n)
    g = np.random.default_rng(5)
    out = []
    for site in ("Hill", "Pen"):
        n_ = len(Z.SITES[site]["names"])
        for b, n, how, k, team in Z.teams(site):
            e = g.normal(0, .02, (n_, 24)) + g.normal(0, .02, (n_, 1)) + np.cumsum(g.normal(0, .004, (n_, 24)), 1)
            F, c, s = g.uniform(5e5, 2e6, (n_, 24)), np.where(g.random((n_, 24)) < .05, 100, 4000), g.uniform(.5, .9, (n_, 24))
            for i in range(n_):
                out += [(site, b, n, how, k, i, int(i in team), 50000, q, c[i, q], F[i, q] * (1 + e[i, q]), F[i, q], F[i, q] * (1 + e[i, q]) * s[i, q]) for q in range(24)]
    d = pd.DataFrame(out, columns=["発電所", "始まり", "n", "選び方", "組", "風車", "直す", "学んだ行", "月", "行", "実際", "見込み", "低い"])
    for s in ("Hill", "Pen"):
        d[d["発電所"] == s].to_csv(path(s + ".csv"), index=False)
    r = run("206_修理の順番と時期の設計.py", "判定", path("Hill.csv"), path("Pen.csv"), path("答.json"))
    r2 = run("207_段階70の数え直し.py", path("答.json"), "表だけ", path("Hill.csv"), path("Pen.csv"))
    print("   ", r.stderr[-300:], (r2.stdout + r2.stderr).strip()[-300:])
    check("作り物の表：206 の判定と、別の解き方の数え直しが全部同じ", r.returncode == 0 and r2.returncode == 0)
    big = d.assign(実際=(d["見込み"] * (1 + 6 * (d["実際"] / d["見込み"] - 1))).clip(lower=1.0))
    big["低い"] = big["実際"] * d["低い"] / d["実際"]
    for s in ("Hill", "Pen"):
        big[big["発電所"] == s].to_csv(path(f"大_{s}.csv"), index=False)
    r = run("206_修理の順番と時期の設計.py", "判定", path("大_Hill.csv"), path("大_Pen.csv"), path("大.json"))
    r2 = run("207_段階70の数え直し.py", path("大.json"), "表だけ", path("大_Hill.csv"), path("大_Pen.csv"))
    V = list(json.load(open(path("大.json"), encoding="utf-8"))["判定"].values()) if r.returncode == 0 else []
    print("   ", r.stderr[-300:], (r2.stdout + r2.stderr).strip()[-300:], V[:3])
    check("揺れが大きくて 8% に届かない表：差を数にせず（値なし）、206 と数え直しが全部同じ", r.returncode == 0 and r2.returncode == 0 and None in V[1].values())
    edge = [None, 2.0, 7.7, 7.6999995, 7.7000005, 7.70001, 7.69999, 8.0, 7.9, 1.7, 1.0]     # 判定 1 の所だけを、届かない・境目を入れた組み合わせで 206 と比べる
    rnd, bad, seen = np.random.default_rng(88), [], {True: 0, False: 0, None: 0}
    for _ in range(20000):
        p = [tuple(edge[k] for k in rnd.integers(0, len(edge), 2)) for _ in range(2)]
        s = [float(v) for v in rnd.choice([-.4, -.3, -.29, .3, .4], 2)]
        for up in (False, True):
            a, b = Z.three([*(Z.side(*q) for q in p), *((v, v) for v in s)], not up), N.answer(p, s, up)
            seen[a] += 1
            if a is not b:
                bad.append((p, s, up, a, b))
    check(f"判定 1 の答え：20,000 組 × 2 向きで、206 と 207 が全部同じ（はい {seen[True]}・いいえ {seen[False]}・値なし {seen[None]}）{bad[:2]}", not bad and min(seen.values()) > 20)
    check("Codex round-88 の境目：一斉だけ届かず 4 回が 7.7000005% なら、決められない・逆向きも", N.answer([(None, 7.7000005), (2, 1)], [-.4, -.4], False) is None and N.answer([(7.7000005, None), (1, 2)], [.4, .4], True) is None and N.answer([(None, 7.7), (2, 1)], [-.4, -.4], False) is True)
    J = json.load(open(path("答.json"), encoding="utf-8"))
    mine = N.rebuild(*N.read([path("Hill.csv"), path("Pen.csv")]))
    if True:
        H = lambda j: j["発電所ごと"]["Hill"]["8 基・くじ"]["24 か月"]["一斉"]
        Q = list(J["判定"])
        BREAK = {"割合を 1 つ 0.01 ずらす": lambda j: H(j)["上がりごとの「言える」割合"].__setitem__(4, H(j)["上がりごとの「言える」割合"][4] + .01), "k80 を 0.001 ずらす": lambda j: H(j).update({"k80 %": (H(j)["k80 %"] or 9) + .001}), "答え 1 を変える": lambda j: j["判定"].update({Q[0]: None if j["判定"][Q[0]] else True}), "答え 2 を変える": lambda j: j["判定"].update({Q[5]: None if j["判定"][Q[5]] else True}),
                 "差を変える": lambda j: j["判定"][Q[2]].update({"Pen": 0.0}), "比べられるかの印": lambda j: H(j).update({N.FAIR: not H(j)[N.FAIR]}), "条件を 1 つ落とす": lambda j: j["発電所ごと"]["Pen"]["10 基・くじ"].pop("12 か月"), "始まりごとの値": lambda j: H(j)["始まりごとの k80 %"].update({"2017-01": 9.9}), "推定の SD": lambda j: H(j)["何も入れない時の推定の平均と SD %"].__setitem__(1, 9.9), "散らばりからの k80": lambda j: H(j).update({"散らばりからの k80 %": 9.9}), "使えた割合": lambda j: H(j).update({"使えた（風車・月）の割合": 1.0}), "推定に出る割合": lambda j: H(j).update({"入れた上がりが推定に出る割合（中央値）": .5})}
        for name, f in BREAK.items():
            j = json.loads(json.dumps(J))
            f(j)
            check("JSON の壊れ：" + name, len(C.compare(j, mine)[0]) > 0)
        for name, q in {"1 行を削る": d.iloc[1:], "1 行を重ねる": pd.concat([d, d.iloc[:1]]), "直す印を 1 基替える": d.assign(直す=np.where((d["組"] == 0) & (d["風車"] == 3) & (d["n"] == 4), 1 - d["直す"], d["直す"])), "値なし": d.assign(見込み=[np.inf, *d["見込み"].iloc[1:]])}.items():
            q.to_csv(path("壊れ.csv"), index=False)
            try:
                N.read([path("壊れ.csv")])
                check("表の壊れ：" + name, False)
            except SystemExit:
                check("表の壊れ：" + name, True)

        # 配列からの作り直し：5 基ぶんを、作り物の配列で
        n = len(Z.rows("2016-01", "2016-01", "2019-02"))
        wind = g.uniform(100, 2400, n)
        pw = np.minimum(wind[:, None] * (1 + g.normal(0, .05, (n, 6))), 2300).astype(np.float32)
        ok, dr = g.random((n, 6)) > .1, np.round(g.uniform(0, 360, n), 6)
        Z.G.update(power=pw, ok=ok, dir=dr, rated=2300.0, first="2016-01")
        N.W.update(p=pw, ok=ok, t=np.datetime64("2016-01-01T00:00") + np.arange(n) * np.timedelta64(10, "m"), d=dr, rated=2300)
        same = True
        for i in (0, 3):
            a = Z.one(("2016-01", 2, "くじ", 0, (0, 5), i))
            _, _, m, v = N.again((("Hill", "2016-01", 2, "くじ", 0), i, [0, 5]))
            same &= a[0][6] == m and all(a[q][8] == v[str(q)][0] and np.allclose(a[q][9:12], v[str(q)][1:], rtol=1e-9) for q in range(24))
        check("作り物の配列：月ごとの表の作り直しが 206 と同じ（直す組の風車と、待つ組の風車）", same)
        a = Z.monthly(0, [1, 2, 3, 4], "2016-02")
        check("学ぶ期間が 1 か月ずれた表には、配列からの作り直しが気づく", not np.allclose(a[2], [N.again((("Hill", "2016-01", 2, "くじ", 0), 0, [0, 5]))[3][str(q)][1] for q in range(24)], rtol=1e-9))
        print(f"\n{OK[0]}/{OK[1]}")
        raise SystemExit(OK[0] != OK[1])


if __name__ == "__main__":
    main()
