"""217 の試験（作り物だけ）：①作り物の発電所（Pen の形・14 基・2 年半）のファイルを 216 と 217 に通して、全部同じか ②判定の所を、くじで作った 300 の表で比べる ③計算と判定の JSON・元の配列を壊すと気づくか
使い方：.venv/bin/python -I 実験/test_217_数え直しが壊れに気づくか.py <写しを置く空のフォルダ>"""
import copy
import importlib.util
import json
import os
import subprocess
import sys

import numpy as np

HERE, work, got = os.path.dirname(os.path.abspath(__file__)), sys.argv[1], []
go = lambda f, *a: subprocess.run([sys.executable, "-I", os.path.join(HERE, f), *a], capture_output=True, text=True)


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


def ok(name, v):
    got.append(bool(v))
    print("○" if v else "×", name, flush=True)


def farm(raw):
    """Pen の形（14 基・2018-06〜2020-12）の作り物：風と揺れ・停止・T08 をいつも含む着氷の記録 9 件"""
    g, t0, N = np.random.default_rng(3), np.datetime64("2018-06-01", "s"), 14
    n = int((np.datetime64("2021-01-01") - np.datetime64("2018-06-01")).astype(int)) * 144
    x = np.convolve(g.normal(0, 1, n + 400), np.exp(-np.arange(400) / 60), "valid")[:n]
    P = np.clip(2050 * (np.clip(8 + 2.6 * x / x.std(), 1.5, 20) / 12) ** 3, 20, 2050)[:, None] * (1 + g.normal(0, .05, (n, N)))
    run = np.ones((n, N), bool)
    for i in range(N):
        for a in g.integers(50, n - 200, 400):
            b = a + int(g.integers(2, 45))
            run[a:b, i], P[a:b, i] = False, 0 if g.random() < .8 else 700
    rec, winter = [], [d for d in range(160, 920) if (np.datetime64("2018-06-01") + d).astype("datetime64[M]").astype(int) % 12 + 1 in (11, 12, 1, 2, 3, 4)]
    for k, d in enumerate(np.sort(g.choice(winter, 9, replace=False))):
        for i in {6, *g.choice(N, int(g.integers(0, 4)), replace=False).tolist()}:
            a = int(d) * 144 + int(g.integers(0, 144))
            b = a + int(g.integers(6, 30))
            run[a - 40:a, i] = True
            run[a:b, i], P[a:b, i] = False, 0
            P[a - 6:a, i] = np.maximum(P[a - 6:a, i], 400) * g.uniform(.4, 1.1)
            rec.append((i, t0 + np.timedelta64(a * 600 + 77, "s"), np.datetime64("NaT") if k == 4 else t0 + np.timedelta64(b * 600 - 30, "s")))
    i, on, off = (np.array(v) for v in zip(*sorted(rec, key=lambda q: q[1])))
    on, off = on.astype("datetime64[s]"), off.astype("datetime64[s]")
    m, c = load("m216", "216_着氷の警報で出力は下がり戻ったか.py"), load("m210", "210_着氷の出来事を数える.py")
    ice, has = m.ice_days(on, off, t0, n), g.random((n, N)) < .995
    for d in ("段階17/配列_Pen2", "段階71"):
        os.makedirs(os.path.join(raw, d))
    yaw, y = g.uniform(0, 360, n)[:, None] + g.normal(0, 3, (n, N)), (t0 + np.arange(n) * np.timedelta64(600, "s")).astype("datetime64[Y]").astype(int) + 1970
    pad = lambda v, k: np.concatenate([np.zeros((151 * 144, N), v.dtype), v[y == k]]) if k == 2018 else v[y == k]     # 2018 年の配列は 1 月から
    for k in (2018, 2019, 2020):
        np.savez(os.path.join(raw, "段階17/配列_Pen2", f"{k}.npz"), power=pad(P.astype(np.float32), k), yaw=pad((yaw % 360).astype(np.float32), k), ok=pad(run & has & ~ice[:, None], k))
    np.savez(os.path.join(raw, "段階71", "印_Pen.npz"), site="Pen", start=t0, run=run & has, has=has, i=i, on=on, off=off, code=np.full(len(i), 6690))
    E = c.count(run & has, has, t0, i, on, off, np.full(len(i), 6690), {6690}, c.MAIN)
    json.dump({"発電所ごと": {"Pen": {"出来事の一覧": E}}}, open(os.path.join(raw, "段階71", "件数.json"), "w", encoding="utf-8"), ensure_ascii=False)
    return sum(e["使える"] for e in E)


def main():
    if os.listdir(work):
        sys.exit("止める：フォルダが空でない")
    raw = os.path.join(work, "生")
    ok("作り物の発電所を作れた（使える出来事 6 件以上）", farm(raw) >= 6)
    A, B = os.path.join(work, "a.json"), os.path.join(work, "b.json")
    r1, r2 = go("216_着氷の警報で出力は下がり戻ったか.py", "計算", raw, "Pen", "2018", "2020", A), go("216_着氷の警報で出力は下がり戻ったか.py", "判定", A, B)
    KEEP = os.path.join(work, "keep.json")
    r3 = go("217_段階73の数え直し.py", raw, A, B, "保存=" + KEEP)
    print("   ", (r1.stdout + r1.stderr).strip()[-300:], r2.stderr[-300:], (r3.stdout + r3.stderr).strip()[-900:])
    C, J = json.load(open(A, encoding="utf-8")), json.load(open(B, encoding="utf-8"))
    ok("216 と 217 が全部同じ（q・d・r のある組がそれぞれ 4 つ以上・印の無い風車 40 以上）", r3.returncode == 0 and all(sum(r.get(k) is not None for r in C["一覧"]) >= 4 for k in ("q", "d", "d2", "r")) and len(C["印の無い風車"]) >= 40)
    P, Q, g, n = load("m216", "216_着氷の警報で出力は下がり戻ったか.py"), load("m217", "217_段階73の数え直し.py"), np.random.default_rng(9), 0
    seen = set()
    for t in range(300):
        d = np.sort(g.choice(np.arange(0, 1500), int(g.integers(8, 34)), replace=False))
        rows = [{"出来事": str(np.datetime64("2019-01-01T00:00:00") + np.timedelta64(int(v) * 86400 + int(g.integers(0, 80000)), "s")), "まとまり": [int(v) // 20, int(v) // 45], "風車": w, "印の付いた風車": 1, "動き出した": True, **{k: None if g.random() < .1 else x for k, x in (("q", float(g.choice([.01, .05, .2, .6], p=[.4, .1, .3, .2]))), ("d", float(g.normal(-.03, .06))), ("d2", float(g.normal(-.03, g.choice([.02, .06])))), ("r", float(g.normal(0, g.choice([.01, .05])))))}} for v in d for w in ("T01", "T02")[:int(g.integers(1, 3))]]
        for r in rows:
            r["終わり"] = str(np.datetime64(r["出来事"]) + np.timedelta64(7200, "s"))
        for e in {r["出来事"][:10] for r in rows}:                                # 同じ日の 2 基は、1 つの出来事にする
            same = [r for r in rows if r["出来事"][:10] == e]
            for r in same:
                r["出来事"], r["終わり"] = same[0]["出来事"], same[0]["終わり"]
        out = [(), (), ("2",), ("3",)][t % 4]
        a, b = P.judge(rows, out), Q.verdict(rows, out)
        Q.total = Q.same = 0
        Q.alike(a, b, "表")
        n += Q.total == Q.same and P.ending(a) == Q.words(b)
        seen.add(tuple(P.ending(a)))
        seen |= {(k, a[k]["答え"]) for k in "123"}
    ok(f"判定：くじの表 300 で、値・答え・終え方が全部同じ（{n}/300・出た形 {len(seen)}）", n == 300 and {(k, v) for k in "123" for v in (True, False, None)} <= seen)

    mine, calm = json.load(open(KEEP, encoding="utf-8"))                       # 作り直した値は 1 度だけ出し、壊した JSON と比べる

    def broken(name, f, which):
        c, j = copy.deepcopy(C), copy.deepcopy(J)
        f(c["一覧"] if which == "計算" else c if which == "全体" else j)
        Q.total = Q.same = 0
        Q.compare(c, j, mine, calm, "Pen", 2018, 2020, [])
        ok(f"壊れに気づく：{name}", Q.same < Q.total)
    Q.total = Q.same = 0
    Q.compare(C, J, mine, calm, "Pen", 2018, 2020, [])
    ok(f"壊していなければ全部同じ（{Q.same}/{Q.total}）", Q.same == Q.total > 1000)
    k = next(k for k, r in enumerate(C["一覧"]) if None not in (r.get("q"), r.get("d"), r.get("r")))
    for name, f, w in (("q を 0.001 ずらす", lambda c: c[k].update(q=c[k]["q"] + .001), "計算"), ("帯の値を 1e-6 ずらす", lambda c: c[k]["帯"]["後 0〜3"].__setitem__(1, c[k]["帯"]["後 0〜3"][1] + 1e-6), "計算"), ("② の数", lambda c: c[k].update(**{"②": c[k]["②"] + 1}), "計算"), ("まとまりの番号", lambda c: c[k].update(まとまり=[99, 99]), "計算"), ("低い 1 時間の後", lambda c: next(r for r in c if r.get("低い 1 時間の後"))["低い 1 時間の後"]["0〜3"].__setitem__(0, 999), "計算"), ("組を 1 つ落とす", lambda c: c.pop(k), "計算"), ("組を 1 つ落として、別の組を写す", lambda c: c.__setitem__(k, copy.deepcopy(c[k - 1])), "計算"),
                       ("答え 1", lambda j: j["判定"]["1"].update(答え=not j["判定"]["1"]["答え"]), "判定"), ("幅の端", lambda j: j["判定"]["2"]["低い 1 時間の後との差 d2"].update({"95%": 9.9}), "判定"), ("書くこと", lambda j: j.update(書くこと="戻った"), "判定"), ("札", lambda j: j.update({"3c 節の札": "下がって戻った例。"}), "判定"), ("合計どうし", lambda j: j["記述"]["合計どうしの d・d2・r %"].__setitem__(0, 1.0), "判定"), ("冬を抜いた値", lambda j: j["記述"]["冬を 1 つずつ抜いた d・d2・r の平均 %"].popitem(), "判定"), ("印の無い風車のまとめ", lambda j: j["印の無い風車（同じ時刻・判定にしない）"].update({"（風車・出来事）": 0}), "判定"), ("5 基以下の値", lambda j: j["分けて見た値（判定にしない）"]["印の付いた風車が 5 基以下"]["1"].update({"値のある出来事": 99}), "判定"), ("記述の中央値", lambda j: j["記述"]["帯"]["前 1〜0"]["25・50・75%"].__setitem__(1, 0.0), "判定")):
        broken(name, f, w)
    broken("印の無い風車を 1 つ落とす", lambda c: c["印の無い風車"].pop(), "全体")
    broken("印の無い風車の値", lambda c: next(r for r in c["印の無い風車"] if r["q"] is not None).update(q=.5), "全体")
    broken("年", lambda c: c.update(年=[2018, 2021]), "全体")
    v = P.judge(C["一覧"], ("3",)), Q.verdict(mine, ["3"])
    ok("記述へ移した問いは、両方とも答えない", v[0]["3"]["答え"] is None and v[1]["3"]["答え"] is None)
    p = os.path.join(raw, "段階17/配列_Pen2", "2019.npz")
    z = dict(np.load(p))
    z["power"][:, 3] *= 1.001
    np.savez(p, **z)
    r = go("217_段階73の数え直し.py", raw, A, B)
    ok("壊れに気づく：元の配列の出力が 0.1% 違う", r.returncode == 1 and "数え直し：" in r.stdout)
    print(f"{sum(got)}/{len(got)}")
    sys.exit(0 if all(got) else 1)


if __name__ == "__main__":
    main()
