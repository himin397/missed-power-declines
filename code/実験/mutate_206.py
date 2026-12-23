"""206 の変異試験：コードを 1 か所ずつ壊した写しで test_206 を流し、試験が落ちるか（壊れに気づくか）を数える。作り物のデータだけ。元のファイルは変えない。
使い方：.venv/bin/python -I 実験/mutate_206.py <写しを置く空のフォルダ> [流す変異の名前だけ…]"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, TEST = "206_修理の順番と時期の設計.py", "test_206_修理の順番と時期の設計.py"
M = [('Hill の終わりが改修に入る', '"end": "2021-09"', '"end": "2021-12"'),
     ('Amalia の終わりが制御の更新に入る', '"end": "2015-10"', '"end": "2016-01"'),
     ('判定の n の組を増やさない', 'range(S["more"] if n == S["main"] else S["sets"])', 'range(S["sets"])'),
     ('近い所からの組：遠い所から', 'np.argsort(d, kind="stable")[:n]', 'np.argsort(-d, kind="stable")[:n]'),
     ('近い所からの組：数の上限を見ない', 'if n == S["main"] and k < S["close"]:', 'if n == S["main"] and S["place"]:'),
     ('くじ：始まりを種に入れない', '.index(site), a, n, k])\n                out', '.index(site), 0, n, k])\n                out'),
     ('直す組の風車も相手に入れる', 'wait = [j for j in range(G["ok"].shape[1]) if j not in team]', 'wait = list(range(G["ok"].shape[1]))'),
     ('相手に自分を入れる', 'monthly(i, [j for j in wait if j != i], b)', 'monthly(i, wait, b)'),
     ('相手の半分の線', '>= (len(refs) + 1) // 2)', '>= 1)'),
     ('自分の使えない行を落とさない', 'use = G["ok"][k, i] & (np', 'use = (np'),
     ('学ぶ行が足りなくても出す', 'if len(y) < LEAST or not len(e):', 'if len(y) < 1 or not len(e):'),
     ('学ぶ期間に試験の月を入れる', 'np.arange(z, z + edge[0]), np', 'np.arange(z, z + edge[3]), np'),
     ('月の割り当てが 1 つずれる', 'side="right")', 'side="left") + 1'),
     ('低い行の線', 'TOP, SEED = 12, 24, 432, .97, 70', 'TOP, SEED = 12, 24, 432, .5, 70'),
     ('低い行を分けない', 'np.where(e < TOP * G["rated"], e, 0.0)', 'e'),
     ('直す印を付けない', 'int(i in team), m, q', '0, m, q'),
     ('一斉を最初に直す', 'int(np.floor(length * (j + 1) / (k + 1) + .5))', 'int(np.floor(length * j / (k + 1) + .5))'),
     ('4 回を 3 回に', '"4 回": 4}', '"4 回": 3}'),
     ('予定のくじ：番号の順に直す', 'g.permutation(team), np.full', 'np.array(team), np.full'),
     ('待つ組も直す', 's = g.permutation(team), np.full(N, length)', 's = g.permutation(team), np.full(N, 0)'),
     ('0 番も入れ替える', 'np.vstack([np.arange(N), [', 'np.vstack([np.arange(N)[::-1], ['),
     ('月ごとの平均を引かない', 'Z[np.arange(len(r)), r], Z[np.arange(len(r)), w.shape[0] + c] = 1, 1', 'Z[np.arange(len(r)), r] = 1'),
     ('風車ごとの平均を引かない', 'Z[np.arange(len(r)), r], Z[np.arange(len(r)), w.shape[0] + c] = 1, 1', 'Z[np.arange(len(r)), w.shape[0] + c] = 1'),
     ('重みを付けない', 'v = w[r, c] / w[r, c].mean()', 'v = np.ones(len(r))'),
     ('直した月を、次の月からに', 'c[None, :] >= plan[P][:, r]', 'c[None, :] > plan[P][:, r]'),
     ('上がりを、直す前にも入れる', 'h = (1 + e) * s * X[0]', 'h = (1 + e) * s'),
     ('上がりを、定格の行にも入れる', 'h = (1 + e) * s * X[0]', 'h = (1 + e) * X[0]'),
     ('入れ替えは、上がりを入れる前の表で', '(a + k * b >= a[0] + k * b[0] - 1e-12)', '(a >= a[0] + k * b[0] - 1e-12)'),
     ('p の向き', '>= a[0] + k * b[0] - 1e-12)', '<= a[0] + k * b[0] + 1e-12)'),
     ('行の足りない月も使う', 'np.where(n[:, :length] >= LEAST, F[:, :length], 0.0)', 'F[:, :length]'),
     ('12 か月でも 24 か月ぶん使う', 'LENGTHS = (24, 12)', 'LENGTHS = (24, 24)'),
     ('予定は 1 通りだけ', 'ORDERS, DRAWS = 5, 999', 'ORDERS, DRAWS = 1, 999'),
     ('入れ替えの回数', 'ORDERS, DRAWS = 5, 999', 'ORDERS, DRAWS = 5, 99'),
     ('p の線', 'rate = [float(np.mean([g[8][0][j] <= .05', 'rate = [float(np.mean([g[8][0][j] <= .5'),
     ('8 割の線', 'if v >= .8:', 'if v >= .5:'),
     ('きざみの間をつながない', '+ (KS[j] - KS[j - 1]) * (.8 - rate[j - 1]) / (v - rate[j - 1])', ''),
     ('組の過不足を見ない', 'if len(got) != len(want) or any(want.get(g) != t for g, t in zip(got, v["直す"])) or len(set(got)) != len(got):', 'if False:'),
     ('値の無い行を見ない', 'if not np.isfinite(d[["行", "実際", "見込み", "低い"]].to_numpy(float)).all():', 'if False:'),
     ('散らばりの倍数', 'NORMAL = 1.6448536269514722 + 0.8416212335729143', 'NORMAL = 1.6448536269514722'),
     ('推定に出る割合で割らない', '"散らばりからの k80 %": 100 * NORMAL * sd / gain,', '"散らばりからの k80 %": 100 * NORMAL * sd,'),
     ('鳴りやすすぎの線', 'NOISY = .003, .022, .10', 'NOISY = .003, .022, .20'),
     ('判定 1 の線', 'BETTER, LIGHT, NOISY = .003,', 'BETTER, LIGHT, NOISY = .001,'),
     ('判定 2 の線', 'LIGHT, NOISY = .003, .022,', 'LIGHT, NOISY = .003, .030,'),
     ('判定 1：片方の発電所だけで「はい」', 'return False if any(no) else True if all(yes) else None', 'return True if any(yes) else False if any(no) else None'),
     ('判定 1：散らばりからの値を見ない', 'every = [*(side(*p) for p in pair.values()), *((g, g) for g in calm.values())]', 'every = [*(side(*p) for p in pair.values())]'),
     ('判定 1：差の向き', 'return b[0] - a[1], b[1] - a[0]', 'return a[0] - b[1], a[1] - b[0]'),
     ('判定 2：片方だけで「はい」', 'all(v <= 100 * LIGHT + 1e-9 for v in one.values())', 'any(v <= 100 * LIGHT + 1e-9 for v in one.values())'),
     ('判定 2：比べられない時も答える', 'for v in one.values()) if all(fair.values()) else None', 'for v in one.values()) if True else None'),
     ('届かない k80 を 100 と置く（差）', 'v is not None else (top, inf) for v in (one, four)', 'v is not None else (100.0, 100.0) for v in (one, four)'),
     ('決められない時も「いいえ」', 'return False if any(no) else True if all(yes) else None', 'return all(yes)'),
     ('届かない側の端を 0.5 ゆるめる', 'top, inf = 100 * KS[-1], float("inf")', 'top, inf = 100 * KS[-1] + .5, float("inf")'),
     ('差の JSON に 100 との差を書く', 'gap = {s: None if None in p else p[1] - p[0] for s, p in pair.items()}', 'gap = {s: far({"k80 %": p[1]}) - far({"k80 %": p[0]}) for s, p in pair.items()}'),
     ('届かない時を 0 と置く', 'far = lambda v: 100.0 if', 'far = lambda v: 0.0 if'),
     ('判定を 12 か月で', '基・くじ"]["24 か月"] for s in ("Hill", "Pen")}', '基・くじ"]["12 か月"] for s in ("Hill", "Pen")}')]


def run(job):
    k, (name, a, b), src, test, folder = job
    if src.count(a) != 1:
        return name, f"書き換え先が {src.count(a)} か所"
    p, t = os.path.join(folder, f"m{k}.py"), os.path.join(folder, f"t{k}.py")
    fix = lambda s: s.replace("HERE = os.path.dirname(os.path.abspath(__file__))", f"HERE = {HERE!r}")
    open(p, "w", encoding="utf-8").write(fix(src.replace(a, b)))
    here = f'load("m206", "{SRC}")'
    if test.count(here) != 1:
        return name, "試験が、壊した写しを読む形になっていない"
    open(t, "w", encoding="utf-8").write(fix(test).replace(here, f'load("m206", {p!r})'))
    return name, "気づく" if subprocess.run([sys.executable, "-I", t], capture_output=True, text=True).returncode else "見逃す"


def main():
    folder = sys.argv[1]
    if os.listdir(folder):
        sys.exit(f"止める：フォルダが空でない {folder}")
    src, test = (open(os.path.join(HERE, f), encoding="utf-8").read() for f in (SRC, TEST))
    jobs = [(0, ("そのまま（落ちないはず）", "import sys\n", "import sys\n"), src, test, folder)] + [(k, v, src, test, folder) for k, v in enumerate(M, 1) if len(sys.argv) < 3 or v[0] in sys.argv[2:]]
    with ThreadPoolExecutor(6) as ex:
        R = list(ex.map(run, jobs))
    for name, r in R:
        print(r, name)
    ok = sum(r == "気づく" for _, r in R[1:])
    print(f"\n{ok}/{len(R) - 1}・そのまま＝{R[0][1]}")
    raise SystemExit(ok != len(R) - 1 or R[0][1] != "見逃す")


if __name__ == "__main__":
    main()
