"""段階 69 の結果の後に足した確かめ（判定は変えない・Codex round-82 の推奨 1 と軽微 1 から）：
  1. 調整用の 1 月の相手に、まだ制御を受けていた T20 が残っていた。T20 も除いた 4 基（T01・T06・T09・T13）で、1 月の値を出し直す（風向きは 4 基と T07 から）。数え直し 201 も、同じ 4 基で当てる
  2. 値の無い 10 分をはさむと、「入と切の 100 分の組」に同じ状態どうしが入ることがある。本番で、そういう組の数と、判定に使った行がそこにいくつあるか
使い方：.venv/bin/python -I 実験/205_段階69の事後_1月の相手と組の中身.py <配列2 のフォルダ> <2026 年の配列のフォルダ> <本番_行.csv> <出力のフォルダ（空）>（約 2 分）"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import importlib.util
import json
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


old, new, main, out = sys.argv[1:5]
if os.listdir(out):
    raise SystemExit("止める：出力のフォルダが空でない")
Z, N = load("m200", "200_入り切りの試験で見えるか.py"), load("m201", "201_段階69の数え直し.py")
FOUR = ("T01", "T06", "T09", "T13")


class Alone:
    """200 の計算の中の並列を、1 つずつに替える（相手を替えた設定は、別のプロセスに伝わらないため）"""
    def __init__(self, n, init, args):
        init(*args)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def map(self, f, xs, chunksize=1):
        return [f(x) for x in xs]


Z.REF1, Z.get_context = FOUR, lambda _: type("並列なし", (), {"Pool": Alone})
table, answer = os.path.join(out, "1月_4基_行.csv"), os.path.join(out, "1月_4基.json")
Z.compute(old, new, "1月", table)
Z.decide(table, answer)
N.steady = lambda com: list(FOUR)
R, com, learnt = N.table(table)
J = json.load(open(answer, encoding="utf-8"))
bad, n = N.C.compare(J, N.rebuild(R, com, N.Same(max(int(v["続き"]) for v in com.values()) // 2 + 1)))
x, m = N.refit(R, com, learnt, old, new)
print(f"1 月（4 基）の数え直し：{n + m - len(bad + x)}/{n + m} が同じ", (bad + x)[:3])
for k, v in J["側ごと"].items():
    print(k, v["行（入・切）"], f"D {v['D %']:+.2f}%・p {v['片側 p']:.4f}・幅 {v['95% の幅 %（日の引き直し）'][0]:+.1f}〜{v['95% の幅 %（日の引き直し）'][1]:+.1f}")

q = pd.read_csv(main, float_precision="round_trip", keep_default_na=False, na_values=[""], dtype={"時": str, **{f"助け_{t}": str for t in Z.T}})
mid = Z.sectors(Z.lookup())
pairs = [p for p in mid if q[f"命令_{p[0]}"].abs().max() >= Z.LIMIT]
one = q.drop_duplicates("番号")
one = one[one["続き"] >= 0].assign(組=lambda v: v["続き"] // 2)
state = one.groupby("組")["入"].nunique()
runs = one.groupby("組")["続き"].nunique()
odd = set(state.index[(state == 1) & (runs == 2)])
used = {k: int((v["続き"] // 2).isin(odd).sum()) for k, v in {**Z.pick(q, pairs), **{"命令の無い時・" + a: b for a, b in Z.rest(q, pairs).items()}}.items()}
res = {"同じ状態どうしの 100 分の組": len(odd), "全部の組": int(len(state)), "そこに入った使った行": used}
json.dump(res, open(os.path.join(out, "組の中身.json"), "x", encoding="utf-8"), ensure_ascii=False, indent=1)
print(res)
raise SystemExit(bool(bad + x))
