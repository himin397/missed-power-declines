"""249 と 250 の変異試験：コードを 1 か所ずつ壊した写しで test_249 を流し、試験が落ちるか（壊れに気づくか）を数える。作り物のデータだけ。元のファイルは変えない。
使い方：.venv/bin/python -I 実験/mutate_249.py <写しを置く空のフォルダ> [名前に含む字 …（その変異だけ）]"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
S, W, V, TEST = "249_長さと大きさの面.py", "250_作り物の世界で上限を試す.py", "255_作り物の世界から読む上限.py", "test_249_長さと大きさの面.py"
M = [
    ("窓の選び方：終わった後の窓を入れない", S, "and A.day(m - A.LEARN) < z:", "and A.day(m) < z:"),
    ("窓の選び方：学ぶ月の端", S, "and A.day(m - A.LEARN) < z:", "and A.day(m - A.LEARN) <= z:"),
    ("窓の選び方：始まりの端", S, "if A.day(m + A.SPAN) > t and", "if A.day(m + A.SPAN) >= t and"),
    ("窓の種類：頭がちょうど始まりの日", S, '"途中" if A.day(m) <= t', '"途中" if A.day(m) < t'),
    ("窓の種類：頭がちょうど終わりの日", S, '"前" if A.day(m) < z else', '"前" if A.day(m) <= z else'),
    ("窓の選び方：続く低下を 1 年で切る", S, 'np.datetime64("2999-01-01")', "t + 365"),
    ("ずれ：低下が戻らない", S, "until, rated = at + L * A.DAY if L else FAR,", "until, rated = FAR,"),
    ("ずれ：学び直さない", S, 'if kind != "途中":\n        if min', "if False:\n        if min"),
    ("ずれ：学ぶ行を下げない", S, "Z.lowered(yl, tl, at, until, rated, drop)).predict", "yl).predict"),
    ("ずれ：比べる行を下げない", S, "float(Z.lowered(ye, te, at, until, rated, drop).sum())", "float(ye.sum())"),
    ("ずれ：同じ値の使い回しで、低下の大きさを見ない", S, "WHOLE[site, i, x, drop] = e", "WHOLE.update({(site, i, x, q): e for q in SIZES})"),
    ("ずれ：戻る低下でも使い回す", S, "whole = not L and A.row", "whole = A.row"),
    ("始める時に、前の値を捨てない", S, "    WHOLE.clear()\n", ""),
    ("元から鳴る風車でも、終わった後の窓を見ない", S, 'if kind == "後" and not ring:', 'if kind == "後":'),
    ("元から鳴る風車でも、初めて鳴ったら終える", S, "if not ring and e < -lim:", "if e < -lim:"),
    ("鳴っても終えない", S, "if not ring and e < -lim:", "if False:"),
    ("鳴ったかの向き", S, "rows.append((site, i, tau, w, L, d, x, kind, e, bool(e < -lim)))", "rows.append((site, i, tau, w, L, d, x, kind, e, bool(e < lim)))"),
    ("元から鳴る印を付けない", S, "float(lims[site][i]), bool(bell[site, i]))", "float(lims[site][i]), False)"),
    ("くじの日を落とす", S, "for k in range(0, len(v), CHUNK)]", "for k in range(0, len(v) - 1, CHUNK)]"),
    ("値の無い窓でも止めない", S, 'if not np.isfinite(v["e"]).all():', "if False:"),
    ("元から鳴る風車の窓が足りなくても止めない", S, "            if got != want:", "            if False:"),
    ("ほかの風車の窓が足りなくても止めない", S, "if got != (near[:hit.index(True) + 1] if any(hit) else near):", "if False:"),
    ("元から鳴る風車：窓の外の警報を忘れる", S, " | (bell[s, i] - {x for x, _ in want}))", ")"),
    ("元から鳴る風車：消えた警報を残す", S, "(bell[s, i] - {x for x, _ in want})", "bell[s, i]"),
    ("元から鳴る風車：新しく鳴れば拾えた", S, "out[key] = Z.grown(s, i, bell[s, i], ", "out[key] = (lambda s, i, a, b: bool(b - a))(s, i, bell[s, i], "),
    ("みなしをやめた窓を見ない", S, "out[key] = any(hit) or any(more.get(key, {}).values())", "out[key] = any(hit)"),
    ("みなしをやめた窓が足りなくても止めない", S, "and set(more.get(key, {})) != tail:", "and False:"),
    ("みなした窓：拾えた組も入れる", S, "if not hit and not bell[s, i] and (L, d) not in KNOWN", "if not bell[s, i] and (L, d) not in KNOWN"),
    ("みなした窓：公開した升目も入れる", S, "not bell[s, i] and (L, d) not in KNOWN for", "not bell[s, i] for"),
    ("途中で終わる窓の数え：向き", S, "return int((end < q", "return int((end > q"),
    ("組が足りなくても止めない", S, "    if set(F) != want:", "    if set(F) - want:"),
    ("組が余っても止めない", S, "    if set(F) != want:", "    if want - set(F):"),
    ("切れた割合：始まりの日で数える", S, 'np.datetime64(tau, "D") + L > end', 'np.datetime64(tau, "D") > end'),
    ("切れた割合：年数の重みを付けない", S, "out[s] = sum(w for w, c in d if c) / sum(w for w, _ in d)", "out[s] = sum(c for _, c in d) / len(d)"),
    ("升目：見張れた年数でなく、見張った年数", S, "S[s][i] += year[s, i, tau] * hit", "S[s][i] += year[s, i, tau]"),
    ("升目：比を掛けない", S, "[y for s in keep for y in S[s]], loose)", "[y for s in keep for y in S[s]], 1.0)"),
    ("升目：比を掛けない時にも掛ける", S, 'C.bound(sum(k[s] for s in keep), [y for s in keep for y in S[s]])["上限', 'C.bound(sum(k[s] for s in keep), [y for s in keep for y in S[s]], loose)["上限'),
    ("升目：1 件の上限に、警報の数を使う", S, "Z.once(sum(ringing[s] for s in keep)", "Z.once(sum(k[s] for s in keep)"),
    ("升目：1 を越えても印を付けない", S, "top is None or top > WIDE", "top is None"),
    ("升目：値なしに印を付けない", S, "top is None or top > WIDE", "top is not None and top > WIDE"),
    ("例外：大きさの隣を見ない", S, " + [(name(L, a), name(L, b)) for L in LENGTHS for a, b in zip(SIZES, SIZES[1:])]", ""),
    ("例外：長さの隣を見ない", S, "[(name(a, d), name(b, d)) for d in SIZES for a, b in zip(LENGTHS, LENGTHS[1:])] + ", ""),
    ("例外：同じ値も例外にする", S, '["拾えた割合"][s] - 1e-12]', '["拾えた割合"][s] + 1e-12]'),
    ("世界：学ぶ月の低下を入れない（本当の低下）", W, " + LOW * d * part(l0, m)", ""),
    ("世界：低下を足しても警報が減る向き", W, "e - LOW * d * cover(t, z, m, e6)", "e + LOW * d * cover(t, z, m, e6)"),
    ("世界：本当の低下が起きない", W, "low[i, t - o:(t + L if L else end) - o] = 1", "pass"),
    ("世界：揺れの大きさ", W, "(lim / Z99)[:, None]", "(lim / 1.5)[:, None]"),
    ("世界：警報の数が増えなくても拾えた", W, " > base) * n / 365.25", " >= base) * n / 365.25"),
    ("世界：まとめずに数える", W, "return b[..., 0].astype(int) + (b[..., 1:] & ~b[..., :-1]).sum(-1)", "return b.sum(-1)"),
    ("世界：覆う割合の端", W, "np.minimum(z, hi) - np.maximum(a, lo)", "np.minimum(z, hi) - a"),
    ("世界：覆ったかの向き", W, "bool(top >= true)", "bool(top <= true)"),
    ("札：合格の線", W, '"上限" if low >= PASS', '"上限" if low > PASS'),
    ("札：境目を付けない", W, "bool(PASS <= low < EDGE)", "False"),
    ("札：値の出た回を見ない", W, 'if any(v["値が出た"] < ENOUGH * v["回"] for v in rows):', "if False:"),
    ("札：値の出た回の端", W, '< ENOUGH * v["回"] for v in rows):', '<= ENOUGH * v["回"] for v in rows):'),
    ("札：率の形の良い方を採る", W, 'ok = {r: min(', 'ok = {r: max('),
    ("札：覆う範囲で、低い率の失敗を見ない", W, "if all(ok[q] >= PASS for q in RATES if q <= r)]", "if ok[r] >= PASS]"),
    ("5c の札：上限より上を見ない", S, "worst = max([at] + [p for r, p in P if r >= top])", "worst = at"),
    ("5c の札：上限ちょうどを見ない", S, "worst = max([at] + [p for r, p in P if r >= top])", "worst = max([p for r, p in P if r >= top])"),
    ("5c の札：対数で間を取らない", S, "np.interp(np.log(top), np.log([r for r, _ in P])", "np.interp(top, ([r for r, _ in P])"),
    ("5c の札：境目の端", S, '"上限" if worst <= NEAR', '"上限" if worst < NEAR'),
    ("5c の札：境目を付けない", S, "bool(LINE < worst <= NEAR)", "False"),
    ("5c の札：表の外でも付ける", S, "if top is None or top > P[-1][0]:", "if top is None:"),
    ("世界から読んだ上限：いちばん低い 5% 以下の率", S, "        if p > LINE:\n            break\n        good = r", "        if p <= LINE:\n            good = r"),
    ("表の読み方：率の形の小さい方", S, 'max(out.get(v["率"], 0.0), v[place][how])', 'min(out.get(v["率"], 1.0), v[place][how])'),
    ("表の読み方：升目を見ない", S, 'if (v["長さ"], v["低下"]) == (L, d):', "if True:"),
    ("率の表：重なった日を 2 回数える", V, "np.cumsum(low, 1)[:, :-1] > 0", "np.cumsum(low, 1)[:, :-1]"),
    ("率の表：低下が戻らない", V, "np.minimum(t + L, end - o) if L else", "np.full(n, end - o) if L else"),
    ("率の表：増えた分に、揺れの警報も入れる", V, "int((now - W.runs(e < -lim[:, None])).sum())", "int(now.sum())"),
    ("率の表：洋上も陸上と同じ割合", V, '"Ama": .57', '"Ama": .85'),
    ("率の表：4 か所に洋上を入れない", V, 'if p == "4 か所" or s in Z.LAND', "if s in Z.LAND"),
    ("率の表：警報の数ちょうどを入れない", V, 'float(np.mean(np.array(v[0]) <= BELLS[p]))', 'float(np.mean(np.array(v[0]) > BELLS[p]))'),
    ("札：全部の回を分母にする", W, 'v["覆った"] / v["値が出た"] for v in rows', 'v["覆った"] / 1100 for v in rows'),
]


def run(job):
    k, (name, src, a, b), text, folder = job
    if text[src].count(a) != 1:
        return name, f"変異の元の字が {text[src].count(a)} か所"
    here = os.path.join(folder, f"{k:03d}")
    os.makedirs(here)
    os.symlink(os.path.join(os.path.dirname(HERE), "道具箱"), os.path.join(folder, "道具箱")) if not os.path.lexists(os.path.join(folder, "道具箱")) else None
    for f in os.listdir(HERE):
        if f.endswith(".py") and f != src:
            os.symlink(os.path.join(HERE, f), os.path.join(here, f))
    open(os.path.join(here, src), "w", encoding="utf-8").write(text[src].replace(a, b))
    return name, "気づく" if subprocess.run([sys.executable, "-I", os.path.join(HERE, TEST), here], capture_output=True, text=True, timeout=900, env={**os.environ, "OMP_NUM_THREADS": "1"}).returncode else "見逃す"


def main():
    folder = sys.argv[1]
    if os.listdir(folder):
        sys.exit(f"止める：フォルダが空でない {folder}")
    text = {f: open(os.path.join(HERE, f), encoding="utf-8").read() for f in (S, W, V)}
    jobs = [(0, ("そのまま（落ちないはず）", S, "import json\nimport os\n", "import json\nimport os\n"), text, folder)] + [(k, v, text, folder) for k, v in enumerate(M, 1) if not sys.argv[2:] or any(w in v[0] for w in sys.argv[2:])]
    os.symlink(os.path.join(os.path.dirname(HERE), "道具箱"), os.path.join(folder, "道具箱"))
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
