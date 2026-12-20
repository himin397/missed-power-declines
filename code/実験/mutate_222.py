"""222 の変異試験：コードを 1 か所ずつ壊した写しで test_222 を流し、試験が落ちるか（壊れに気づくか）を数える。作り物のデータだけ。元のファイルは変えない。
使い方：.venv/bin/python -I 実験/mutate_222.py <写しを置く空のフォルダ> [名前に含む字 …（その変異だけ）]"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, TEST = "222_段階74の直し.py", "test_222_段階74の直し.py"
M = [('並列：219 の関数をそのまま渡す', 'return run(follow, jobs, folder)', 'return run(f, jobs, folder)'),
     ('戻る低下：戻らない', '(t >= at) & (t < until) & (v', '(t >= at) & (v'),
     ('戻る低下：始まりの前も下げる', '(t >= at) & (t < until) & (v', '(t < until) & (v'),
     ('戻る低下：定格の近くも下げる', '& (v < A.TOP * rated), v * (1.0 - drop), v)', ', v * (1.0 - drop), v)'),
     ('戻るまでの日数', 'SEED, HALF = 365,', 'SEED, HALF = 540,'),
     ('途中で始まる窓の見込みを学び直す', 'f = f0 if kind == "途中" else A.expected(site, i, x, at, drop)', 'f = f0'),
     ('学ぶ期間の途中で終わっても止めない', 'if kind == "前" and until < A.row(site, A.day(x)):', 'if False:'),
     ('終わった後の窓：元から鳴らない風車で見ない', 'out[key] = hit or any(e < t for e in more.values())', 'out[key] = hit'),
     ('終わった後の窓：元から鳴らない風車で足りなくても止めない', 'if kind == "戻る" and set(more) != (set() if hit else set(after(s, tau))):', 'if False:'),
     ('まだ拾えていない組：計算し直した窓を見ない', 'dict(zip(v["x"], v["e"])), **again.get(k, {})}.values())}', 'dict(zip(v["x"], v["e"]))}.values())}'),
     ('終わった後の窓：始まりの端', 'if t <= A.day(np.datetime64(x, "M") - A.LEARN) < t + YEAR', 'if t < A.day(np.datetime64(x, "M") - A.LEARN) < t + YEAR'),
     ('終わった後の窓：終わりを見ない', 'if t <= A.day(np.datetime64(x, "M") - A.LEARN) < t + YEAR', 'if t <= A.day(np.datetime64(x, "M") - A.LEARN)'),
     ('終わった後の窓：学ぶ行を下げない', 'lowered(yl, tl, at, at + YEAR * A.DAY, rated, drop)', 'yl'),
     ('終わった後の窓：学ぶ行が終わらない低下', 'lowered(yl, tl, at, at + YEAR * A.DAY, rated, drop)', 'A.fall(yl, tl, at, rated, drop)'),
     ('365 日を越える窓を見ない', '> np.datetime64(tau, "D") + YEAR', '> np.datetime64(tau, "D") + 9999'),
     ('365 日ちょうどの端', 'A.SPAN) > np', 'A.SPAN) >= np'),
     ('元から鳴る風車をやり直さない', 'if (s, i) in ring:', 'if False:'),
     ('遅く鳴った組をやり直さない', '            if late(x, tau):', '            if False:'),
     ('遅く鳴った組の、その窓だけやり直す', 'near[[w[0] for w in near].index(x):]', 'near[[w[0] for w in near].index(x):][:1]'),
     ('拾えた：警報が 1 つでもあれば', 'return C.merge([(i, x) for x in after]) > C.merge([(i, x) for x in before])', 'return bool(set(after) - set(before))'),
     ('拾えた：まとめずに数える', 'return C.merge([(i, x) for x in after]) > C.merge([(i, x) for x in before])', 'return len(after) > len(before)'),
     ('窓が足りなくても止めない（元から鳴る風車）', 'if set(new) != set(near) or kind', 'if kind'),
     ('終わった後の窓が足りなくても止めない', ' or kind == "戻る" and set(more) != set(after(s, tau)):', ':'),
     ('続いた窓：学ぶ行を下げない', 'predict(xe[:, has]).sum()) - 1.0})\n    return out\n\n\ndef follow', 'predict(xe[:, has]).sum()) - 1.0 + .02})\n    return out\n\n\ndef follow'),
     ('続いた窓：始まりの端', '>= np.datetime64(tau, "D")]', '> np.datetime64(tau, "D")]'),
     ('続いた窓：元の値のまま（round-95 の後の数え方）', 'else {x: long[s, i, d][x] for x in rest(s, tau)}', 'else {}'),
     ('続いた窓：鳴らない風車で見ない', 'out[key] = hit or any(e < t for e in more.values())', 'out[key] = hit or kind == "戻る" and any(e < t for e in more.values())'),
     ('隠した試験：1 基だけの時に、続いた窓を見ない', '**alone[n], **{x: long[s, i][x] for x in far}}', '**alone[n]}'),
     ('隠した試験：外した時に、続いた窓を求めない', ' or set(off[n]) != near | far:', ':'),
     ('外した：関わる窓だけ', ' + rest(e["site"], e["日"])]\n\n\ndef run(', ']\n\n\ndef run('),
     ('遅く鳴った組の計算し直しが無くても止めない', 'if list(new) != (near[near.index(x):] if x and late(x, tau) else []):', 'if False:'),
     ('関わらない窓の、元の警報を忘れる', ' | (bell[s, i] - set(new) - set(more)))', ')'),
     ('終わった後の窓で、元の警報を残す', '(bell[s, i] - set(new) - set(more))', '(bell[s, i] - set(new))'),
     ('続く低下にも、終わった後の窓を使う', 'gone.get(key, {}) if kind == "戻る" else', '(gone.get(key) or {x: 9.0 for x in after(s, tau)}) if True else'),
     ('続くと戻るを取り違える', 'dict(zip(v["x"], v[kind]))', 'dict(zip(v["x"], v["続く"]))'),
     ('見張れた年数：拾えなくても足す', '+= w[s, i, tau, d] * hit', '+= w[s, i, tau, d]'),
     ('隠した試験：値の無い窓で止めない', 'if not (np.isfinite(H["道"]).all() and np.isfinite(H["1 基だけ"]).all() and np.isfinite(S["e"]).all() and np.isfinite(U["e"]).all()):', 'if False:'),
     ('隠した試験：窓が足りなくても止めない', 'if set(alone[n]) != near or set(off[n]) != near | far:', 'if False:'),
     ('隠した試験：元の記録と比べる（round-94 の後の数え方）', 'out.append((grown(s, i, left, now)', 'out.append((grown(s, i, was, now)'),
     ('隠した試験：1 基だけの時に、ほかの窓の元の値を使わない', 'ring({**base[s, i], **alone[n], ', 'ring({**alone[n], '),
     ('隠した試験：外した時に、ほかの窓の値を使わない', 'ring({**solved[v["組"], s, i], **off[n]})', 'ring(off[n])'),
     ('何も入れない時：大きく違っても止めない', 'if gap > 1e-3 or ', 'if '),
     ('何も入れない時：鳴ったかの違いを見ない', ' or (e < -lims[s][i]) != (was[s, i, x] < -lims[s][i]):', ':'),
     ('揺れ：風車を引き直さない', '[rg.integers(len(v), size=(draws, len(v)))]', '[np.tile(np.arange(len(v)), (draws, 1))]'),
     ('揺れ：比の揺れを入れない', 'rg.dirichlet(np.asarray(pairs, float) + .5, draws).T', '(np.asarray(pairs, float)[:, None] / sum(pairs) * np.ones(draws))'),
     ('揺れ：失ったと増えたを取り違える', 'both, lost, more = rg', 'both, more, lost = rg'),
     ('揺れ：比を 1 で止めない', 'np.minimum(1.0, (both + more) / (both + lost))', '((both + more) / (both + lost))'),
     ('揺れ：①だけを見る', '.mean() - C.MISS, lo) for w in (0, 1)])', '.mean() - C.MISS, lo) for w in (0,)])'),
     ('近似式：除かない', 'max(0.0, 1 - lam * (1 - p))', '1.0'),
     ('近似式：①だけを見る', 'return max(v[0] for v in tails(', 'return min(v[0] for v in tails('),
     ('近似式：上の端を探さない', 'while z < 1e3 and high(z) < 0:', 'while z < 1e3:'),
     ('1 基は何回でも 1 件：②を見ない', 'for hit in (lambda m: -np.expm1(-m), lambda m: m / (1 + m)))', 'for hit in (lambda m: -np.expm1(-m),))'),
     ('1 基は何回でも 1 件：風車の数を見ない', 'if len(S) <= k:', 'if False:'),
     ('2 段の上限：1 段目を使わない', 'q * max(0.0, 1 - end / (1 - q))', 'q * N / total'),
     ('2 段の上限：1 段目を 5% で', 'beta.ppf(1 - C.MISS / 2, total', 'beta.ppf(1 - C.MISS, total'),
     ('2 段の上限：2 段目を 5% で', 'q * max(0.0, 1 - end / (1 - q)))) - C.MISS / 2', 'q * max(0.0, 1 - end / (1 - q)))) - C.MISS'),
     ('2 段の上限：半分で捨てられなくても出す', 'if left(HALF) > 0:', 'if False:'),
     ('見積もり 2：直した数と前の数の順', 'lambda keep: [two_step(sum(m[s] for s in keep), sum(N[s] for s in keep), sum(tot[s] for s in keep)), C.share(sum(m[s] for s in keep), sum(N[s] for s in keep))]', 'lambda keep: [C.share(sum(m[s] for s in keep), sum(N[s] for s in keep)), two_step(sum(m[s] for s in keep), sum(N[s] for s in keep), sum(tot[s] for s in keep))]')]


def run(job):
    k, (name, a, b), src, folder = job
    if src.count(a) != 1:
        return name, f"書き換え先が {src.count(a)} か所"
    top = os.path.join(folder, f"m{k}")
    here = os.path.join(top, "実験")
    os.makedirs(here)
    os.symlink(os.path.join(os.path.dirname(HERE), "道具箱"), os.path.join(top, "道具箱"))
    for f in os.listdir(HERE):
        if f.endswith(".py") and f != SRC:
            os.symlink(os.path.join(HERE, f), os.path.join(here, f))
    open(os.path.join(here, SRC), "w", encoding="utf-8").write(src.replace(a, b))
    return name, "気づく" if subprocess.run([sys.executable, "-I", os.path.join(HERE, TEST), here], capture_output=True, text=True, timeout=600).returncode else "見逃す"


def main():
    folder = sys.argv[1]
    if os.listdir(folder):
        sys.exit(f"止める：フォルダが空でない {folder}")
    src = open(os.path.join(HERE, SRC), encoding="utf-8").read()
    jobs = [(0, ("そのまま（落ちないはず）", "import json\nimport os\n", "import json\nimport os\n"), src, folder)] + [(k, v, src, folder) for k, v in enumerate(M, 1) if not sys.argv[2:] or any(w in v[0] for w in sys.argv[2:])]
    with ThreadPoolExecutor(6) as ex:
        R = list(ex.map(run, jobs))
    for name, r in R:
        if r != "気づく":
            print(r, name)
    n = sum(r == "気づく" for _, r in R[1:])
    print(f"\n{n}/{len(R) - 1}・そのまま＝{R[0][1]}")
    raise SystemExit(n != len(R) - 1 or R[0][1] != "見逃す")


if __name__ == "__main__":
    main()
