"""194 の試験：①193 の仕事の一覧から作った、乱数の m の表 3 通りで、193 の判定と 194 の数え直しが最後まで通り、全部同じになるか ②判定の JSON の葉と、m の表を壊した写しに、どれも気づくか。実データは使わない。
使い方：.venv/bin/python -I 実験/test_194_判定の壊れに気づくか.py <写しを置く空のフォルダ>"""
import contextlib
import copy
import csv
import importlib.util
import io
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
work = sys.argv[1]
OK = [0, 0]


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


Z, C = load("m193", "193_改修の済んだ群と途中の群.py"), load("kurabe", "kurabe.py")


def check(name, ok):
    OK[0] += bool(ok)
    OK[1] += 1
    print("○" if ok else "×", name, flush=True)


def make(folder, seed, up):
    """風車ごとの動き（乱数）から m を作る。up＝窓 2022-10 で群 A に足す上がり"""
    os.makedirs(folder)
    g, w, f = np.random.default_rng(seed), Z.works(), {}
    for which, name in (("変化の無い年", "前.csv"), ("本番", "本番.csv")):
        memo, out = {}, []
        for kind, n, y, i, refs, _, wins in Z.jobs(which, w):
            for win, _ in wins:
                x = memo.setdefault((y, win), dict(zip(Z.H.T, g.normal(0, .008, 21) + [up * (win == "2022-10" and t in Z.A) for t in Z.H.T])))
                m = x[i] - np.mean([x[j] for j in refs]) + g.normal(0, .002)
                out.append((kind, n, y, win, i, " ".join(refs), 40000, int(g.integers(500, 15000)), np.nan if kind == "早い 3 基" and g.random() < .2 else m))
        pd.DataFrame(out, columns=["種類", "分け方", "組", "窓", "i", "相手", "基準の行", "窓の行", "m"]).to_csv(os.path.join(folder, name), index=False)
    with contextlib.redirect_stdout(io.StringIO()):
        Z.decide(os.path.join(folder, "前.csv"), os.path.join(folder, "本番.csv"), os.path.join(folder, "まとめ.json"))


def recount(folder):
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "194_段階68の数え直し.py"), os.path.join(folder, "前.csv"), os.path.join(folder, "本番.csv"), os.path.join(folder, "まとめ.json"), "表だけ"], capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()[-300:]


for k, up in enumerate((0.0, .02, .01)):
    make(os.path.join(work, str(k)), k, up)
with ThreadPoolExecutor(3) as ex:
    for k, (code, line) in enumerate(ex.map(lambda v: recount(os.path.join(work, str(v))), range(3))):
        check(f"作り替えた表 {k}：数え直しが全部同じ", code == 0)
        print("   ", line.split("[")[0] if code == 0 else line)
J = json.load(open(os.path.join(work, "1", "まとめ.json"), encoding="utf-8"))


def leaves(x, path=()):
    if isinstance(x, dict):
        return [v for k in x for v in leaves(x[k], (*path, k))]
    if isinstance(x, list) and x:
        return [v for k in range(len(x)) for v in leaves(x[k], (*path, k))]
    return [path]


L, miss = leaves(J), 0
for p in L:
    X = copy.deepcopy(J)
    x = X
    for k in p[:-1]:
        x = x[k]
    v = x[p[-1]]
    x[p[-1]] = not v if isinstance(v, bool) else v + .001 if isinstance(v, (int, float)) else "ほか"
    miss += not C.compare(X, J, 1e-9)[0]
check(f"判定の JSON の葉 {len(L)} 個を 1 つずつ壊すと、全部に気づく", miss == 0 and len(L) > 350)


def spoil(job):
    n, (name, file, change) = job
    f = os.path.join(work, f"壊れ{n}")
    os.makedirs(f)
    for x in ("前.csv", "本番.csv", "まとめ.json"):
        src = os.path.join(work, "1", x)
        if x != file:
            os.symlink(src, os.path.join(f, x))
        elif x.endswith(".json"):
            j = json.load(open(src, encoding="utf-8"))
            change(j)
            json.dump(j, open(os.path.join(f, x), "w", encoding="utf-8"), ensure_ascii=False)
        else:
            rows = list(csv.DictReader(open(src, encoding="utf-8")))
            cols, rows = list(rows[0]), change(rows)
            with open(os.path.join(f, x), "w", encoding="utf-8", newline="") as h:
                w = csv.DictWriter(h, cols)
                w.writeheader()
                w.writerows(rows)
    code, line = recount(f)
    return name, code != 0 and "Traceback" not in line


R = "本番.csv"
some = lambda kind, f: lambda q: [f(r) if r["種類"] == kind else r for r in q]
first = lambda kind, f: lambda q: (lambda k: [*q[:k], f(q[k]), *q[k + 1:]])(next(k for k, r in enumerate(q) if r["種類"] == kind))
more = lambda r: {**r, "m": str(float(r["m"] or 0) + .01)}
JOBS = [("1 行を削る", R, lambda q: q[1:]), ("1 行を重ねる", R, lambda q: [*q, q[0]]), ("1 行を別の行の写しに替える（件数は同じ）", R, lambda q: [q[1], *q[1:]]), ("群の値を空に", R, first("群", lambda r: {**r, "m": ""})), ("群の値を 1 つだけ 0.01 ずらす", R, first("群", more)), ("群の値の符号を逆に", R, some("群", lambda r: {**r, "m": str(-float(r["m"]))})),
        ("窓を入れ替える", R, some("群", lambda r: {**r, "窓": {"2022-10": "2023-10", "2023-10": "2022-10"}[r["窓"]]})), ("分け方の番号を入れ替える", R, some("群", lambda r: {**r, "分け方": {"0": "1", "1": "0"}.get(r["分け方"], r["分け方"])})), ("相手を 1 基替える", R, first("群", lambda r: {**r, "相手": " ".join(r["相手"].split()[1:] + ["T13"])})),
        ("東なしの値を 1 つだけずらす", R, first("東なし", more)), ("抜きの値を 1 つだけずらす", R, first("抜き", more)), ("早い 3 基の値を 1 つだけずらす", R, first("早い 3 基", more)), ("窓の行の数を変える", R, some("群", lambda r: {**r, "窓の行": "1"})),
        ("変化の無い年の値を 1 つだけずらす", "前.csv", first("群", more)), ("T13 の値をずらす", "前.csv", first("T13", more)), ("答えを逆に", "まとめ.json", lambda j: j["判定"].update({next(iter(j["判定"])): "ほか"})), ("変化の無い年を 1 つ落とす", "まとめ.json", lambda j: j["変化の無い年"].pop("2017"))]
with ThreadPoolExecutor(3) as ex:
    for name, ok in ex.map(spoil, enumerate(JOBS)):
        check("壊れ：" + name, ok)
print(f"\n{OK[0]}/{OK[1]}")
raise SystemExit(OK[0] != OK[1])
