"""193 の変異試験：コードを 1 か所ずつ壊した写しで test_193 を流し、試験が落ちるか（壊れに気づくか）を数える。作り物のデータだけ。元のファイルは変えない。
使い方：.venv/bin/python -I 実験/mutate_193.py <写しを置く空のフォルダ> [流す変異の名前だけ…]
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, TEST = "193_改修の済んだ群と途中の群.py", "test_193_改修の済んだ群と途中の群.py"
M = [('A の作業だけでなく全部を外す', 'if H.T[i] in A})', '})'),
     ('B の作業だけを外す', 'if H.T[i] in A})', 'if H.T[i] in B})'),
     ('窓の長さ', 'LEN, DAYS = 5, 30', 'LEN, DAYS = 6, 30'),
     ('日数', 'LEN, DAYS = 5, 30', 'LEN, DAYS = 5, 31'),
     ('本番の窓', 'REAL = {"2021": ("2022-10", "2023-10")}', 'REAL = {"2021": ("2022-11", "2023-10")}'),
     ('本番の分け方の数', '{"本番": 200,', '{"本番": 150,'),
     ('前の年の分け方の数', '"変化の無い年": 100}', '"変化の無い年": 90}'),
     ('変化の無い年に 2021-10 の窓を入れない', '"2019": ("2020-10", "2021-10")', '"2019": ("2020-10",)'),
     ('p の線', 'SURE, NEAR = .05,', 'SURE, NEAR = .04,'),
     ('境目の帯', 'NEAR = .05, (.03, .10)', 'NEAR = .05, (.00, .10)'),
     ('始まっていない相手：窓の中で始まるものも', 'np.datetime64(a) >= np.datetime64(end))', 'np.datetime64(a) >= np.datetime64(end) - 10)'),
     ('始まっていない相手：境を入れない', 'np.datetime64(a) >= np.datetime64(end))', 'np.datetime64(a) > np.datetime64(end))'),
     ('始まっていない相手に T13 を入れる', 'not in (t, STILL)', 'not in (t,)'),
     ('同じ分け方を重ねて入れる', 'if a not in [v[0] for v in out]:', 'if True:'),
     ('東なしに東を入れる', 'for t in s if t not in EAST) for s in (A, B))}', 'for t in s) for s in (A, B))}'),
     ('相手を自分の側に', 'y, i, b if i in a else a, months(y', 'y, i, a if i in a else b, months(y'),
     ('基準の始まり', 'months(y + "-07", 12), both) for i in (*a, *b)]\n        for', 'months(y + "-06", 12), both) for i in (*a, *b)]\n        for'),
     ('抜いた風車を相手に残す', '*(tuple(u for u in s if u != t) for s in (A, B))', 'A, B'),
     ('早い 3 基の基準が同じ年', 'far, months(f"{y - 1}-07", 12)', 'far, months(f"{y - 2}-07", 12)'),
     ('早い 3 基の年', 'range(2017, 2022)', 'range(2018, 2022)'),
     ('使えない相手の値も入れる', 'np.where(ok[s][:, refs], power[s][:, refs], np.nan)', 'power[s][:, refs].astype(float)'),
     ('相手の半分の線', '>= max(1, (len(refs) + 1) // 2))', '>= 1)'),
     ('自分の使えない行を落とさない', 'use = ok[s][:, i] & (np', 'use = (np'),
     ('風向きの無い行を落とさない', ' & np.isfinite(direction[s])\n', '\n'),
     ('基準の行が少なくても当てはめる', 'if len(y) < H.MIN_ROWS:', 'if len(y) < 0:'),
     ('窓の行が少なくても値を出す', 'if len(b) >= H.MIN_ROWS else', 'if len(b) >= 0 else'),
     ('実際と見込みを逆に', 'b.sum() / f.predict(a).sum() - 1', 'f.predict(a).sum() / b.sum() - 1'),
     ('表の重なりを見ない', 'if len(got) != len(set(got)) or set(got) != want or', 'if set(got) != want or'),
     ('表の過不足を見ない', 'or set(got) != want or not', 'or not'),
     ('表の値の無い行を見ない', ' or not np.isfinite(q.loc[q["種類"] != "早い 3 基", "m"]).all()', ''),
     ('窓の差の向き', 'DIFF: W[wins[0]] - W[wins[1]]}', 'DIFF: W[wins[1]] - W[wins[0]]}'),
     ('群の重みの向き', '[1 / len(a) if t in a else -1 / len(b) for', '[-1 / len(a) if t in a else 1 / len(b) for'),
     ('半分にしない', '(M * side(S)).sum(1) / 2', '(M * side(S)).sum(1)'),
     ('p：より大きいだけ', '(D >= D[0] - 1e-12)', '(D > D[0] + 1e-12)'),
     ('p：下の側', '(D >= D[0] - 1e-12)', '(D <= D[0] + 1e-12)'),
     ('95% 点', 'np.quantile(D, .95)', 'np.quantile(D, .90)'),
     ('見分けられる割合：線の上がりを入れない', '((D + d * more[t]) >= D[t]', '(D >= D[t]'),
     ('1 基抜き：窓を 1 つだけ', 'return [*d, d[0] - d[1]]', 'return [*d, d[0]]'),
     ('1 基抜き：割り算', 'x.loc[x["i"].isin(B), "m"].mean()) / 2', 'x.loc[x["i"].isin(B), "m"].mean())'),
     ('1 基抜きの p：元の D も数える', 'part(np.r_[v, u[1:]])', 'part(np.r_[v, u])'),
     ('1 基抜きで変わる風車：逆', '!= (main[k]["片側 p"] <= SURE)]', '== (main[k]["片側 p"] <= SURE)]'),
     ('1 基抜きで変わる風車：窓 2 を見る', '[flip(0), flip(2)]', '[flip(0), flip(1)]'),
     ('答え 2 に窓 2 の p を使う', 'bool(v[2]["片側 p"] <= SURE)', 'bool(v[1]["片側 p"] <= SURE)'),
     ('両方でなく、どちらか', 'return [*x, all(x)]', 'return [*x, any(x)]'),
     ('境目に窓 2 の p を使う', '<= NEAR[1]) for k in (0, 2)]', '<= NEAR[1]) for k in (0, 1)]'),
     ('参考：値の無い年を 0 と書く', 'None if np.isnan(m) else 100 * float(m)', '100 * float(np.nan_to_num(m))'),
     ('変化の無い年の表を照らさない', '    for k, q in P.items():\n        same_as(q, k)\n', '    same_as(P["本番"], "本番")\n'),
     ('T13 の確かめ：相手を取り違える', 'for k, s in (("A", A), ("B", B))]      # 窓', 'for k, s in (("A", B), ("B", A))]      # 窓'),
     ('T13 の確かめ：基準の月', 'STILL, s, months(y + "-07", 12)', 'STILL, s, months(y + "-10", 12)'),
     ('T13 の値を取り違える', 'f"相手が群 {k}": 100 * float(m) for k, m in zip(z["分け方"], z["m"])', 'f"相手が群 {k}": 100 * float(m) for k, m in zip(z["分け方"], z["m"].iloc[::-1])'),
     ('見分けられる割合：足した側だけ', '- 1e-12).mean() <= SURE for t in range(len(S))] for d', '- 1e-12).mean() <= SURE for t in range(len(S) // 2)] for d'),
     ('両方の割合：どちらか', 'zip(SIZES, a & b)', 'zip(SIZES, a | b)'),
     ('両方の割合：窓 2 を使う', 'found(list(W.values())[0], S)', 'found(list(W.values())[1], S)'),
     ('札 ③ の線：全部の窓', 'if w == f"{int(y) + 1}-10")', 'if w != DIFF)'),
     ('札 ③ の線：いちばん小さい値', 'return [max(v', 'return [min(v'),
     ('札 ①：両方の判定で変わる時だけ', '[any(flips), not', '[all(flips), not'),
     ('札 ②：見ない', 'not all(answers(east))', 'False'),
     ('札 ②：東なしの窓 1 だけ', 'not all(answers(east))', 'not answers(east)[0]'),
     ('札 ③：どちらかが越えればよい', 'main[0]["D %"] > line[0] and main[2]', 'main[0]["D %"] > line[0] or main[2]'),
     ('札 ③：線ちょうどを越えたとみなす', 'main[0]["D %"] > line[0]', 'main[0]["D %"] >= line[0]'),
     ('見えた：札を見ない', 'return bool(ans[2] and not any(tag))', 'return bool(ans[2])'),
     ('見えた：1 だけで決める', 'return bool(ans[2] and not any(tag))', 'return bool(ans[0] and not any(tag))'),
     ('前の出力：窓が欠けても使う', 'for ks in keys if all(k in have for k in ks) for k in ks]', 'for ks in keys for k in ks if k in have]'),
     ('前の出力：相手を見ない', 'have = {tuple(r[:6]): tuple(r)', "have = {(*tuple(r[:5]), dict((tuple(k[:5]), k[5]) for k in [x for v in [[(j[0], j[1], j[2], w, j[3], ' '.join(j[4])) for w, _ in j[6]] for j in J] for x in v]).get(tuple(r[:5]), r[5])): tuple(r)")]


def run(job):
    k, (name, a, b), src, test, folder = job
    if src.count(a) != 1:
        return name, f"書き換え先が {src.count(a)} か所"
    p, t = os.path.join(folder, f"m{k}.py"), os.path.join(folder, f"t{k}.py")
    fix = lambda s: s.replace("HERE = os.path.dirname(os.path.abspath(__file__))", f"HERE = {HERE!r}")
    open(p, "w", encoding="utf-8").write(fix(src.replace(a, b)))
    here = f'os.path.join(HERE, "{SRC}")'
    if test.count(here) != 1:
        return name, "試験が、壊した写しを読む形になっていない"
    open(t, "w", encoding="utf-8").write(fix(test).replace(here, repr(p)))
    return name, "気づく" if subprocess.run([sys.executable, "-I", t], capture_output=True, text=True).returncode else "見逃す"


def main():
    folder = sys.argv[1]
    if os.listdir(folder):
        sys.exit(f"止める：フォルダが空でない {folder}")
    src, test = (open(os.path.join(HERE, f), encoding="utf-8").read() for f in (SRC, TEST))
    jobs = [(0, ("そのまま（落ちないはず）", "import sys\n", "import sys\n"), src, test, folder)] + [(k, v, src, test, folder) for k, v in enumerate(M, 1) if len(sys.argv) < 3 or v[0] in sys.argv[2:]]
    with ThreadPoolExecutor(5) as ex:
        R = list(ex.map(run, jobs))
    for name, r in R:
        print(r, name)
    ok = sum(r == "気づく" for _, r in R[1:])
    print(f"\n{ok}/{len(R) - 1}・そのまま＝{R[0][1]}")
    raise SystemExit(ok != len(R) - 1 or R[0][1] != "見逃す")


if __name__ == "__main__":
    main()
