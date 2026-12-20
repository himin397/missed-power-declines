"""218・219・220 の変異試験：コードを 1 か所ずつ壊した写しで test_218 を流し、試験が落ちるか（壊れに気づくか）を数える。作り物のデータだけ。元のファイルは変えない。
使い方：.venv/bin/python -I 実験/mutate_218.py <写しを置く空のフォルダ> [流す変異の名前だけ…]"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
F = {"A": "218_急な低下はいつ始まっても拾えるか.py", "K": "219_答えを隠した低下.py", "C": "220_多くても何件か.py"}
TEST = "test_218_多くても何件か.py"
M = [("A", "窓：見張る期間を越える", "int((z - SPAN - a).astype(int)) + 1, STEP)]", "int((z - a).astype(int)), STEP)]"),
     ("A", "窓：2 か月ごと", "SPAN, LEARN, STEP, DAY = .97, (.03, .02, .05), 20261274, 6, 12, 3, 144", "SPAN, LEARN, STEP, DAY = .97, (.03, .02, .05), 20261274, 6, 12, 2, 144"),
     ("A", "使う行：自分の印を見ない", "good = use[:, i] & (np", "good = (np"),
     ("A", "使う行：相手の数を見ない", "(np.isfinite(x).sum(1) >= max(1, (len(refs) + 1) // 2))", "(np.isfinite(x).sum(1) >= 1)"),
     ("A", "使う行：風向きの無い行も使う", " & np.isfinite(q)\n", "\n"),
     ("A", "相手に自分を入れる", "if j != i]\n    use = np", "]\n    use = np"),
     ("A", "相手の使えない行を消さない", "np.where(use[:, refs], np.array(p[t[0]:t[-1] + 1])[:, refs], np.nan)", "np.array(p[t[0]:t[-1] + 1])[:, refs]"),
     ("A", "学ぶ期間を、比べる期間と同じにする", "else (m - LEARN, m)", "else (m, m + SPAN)"),
     ("A", "低下：全部の行に入れる", "(t >= at) & (v < TOP * rated)", "(t >= at)"),
     ("A", "低下：始まりの前にも入れる", "(t >= at) & (v < TOP * rated)", "(v < TOP * rated)"),
     ("A", "低下：始まりの行を入れない", "(t >= at) & (v", "(t > at) & (v"),
     ("A", "低下：定格の線", "TOP, DROPS, SEED, SPAN, LEARN, STEP, DAY = .97,", "TOP, DROPS, SEED, SPAN, LEARN, STEP, DAY = .98,"),
     ("A", "学び直さない", "y = yl if at is None else fall(yl, tl, at, SITES[site][\"rated\"], drop)", "y = yl"),
     ("A", "学ぶ行の全部に低下を入れる", "fall(yl, tl, at, SITES", "fall(yl, tl, 0, SITES"),
     ("A", "s：定格の行も入れる", "low = float(v[v < TOP * SITES[site][\"rated\"]].sum())", "low = float(v.sum())"),
     ("A", "くじ：月の中で動かさない", ".integers(n)\n", ".integers(1)\n"),
     ("A", "くじ：風車で同じ日", "list(SITES).index(site), i, k]", "list(SITES).index(site), 0, k]"),
     ("A", "くじ：長さを全部同じにする", "n / 365.25))", "1 / 12))"),
     ("A", "くじ：間隔を見ない", "SPAN\n    out = []\n    for k in range(0, int((z - a).astype(int)), s[\"every\"])", "SPAN\n    out = []\n    for k in range(0, int((z - a).astype(int)), 1)"),
     ("A", "関わる窓：初日を含めない", "if day(m) <= t < day(m + SPAN)", "if day(m) < t < day(m + SPAN)"),
     ("A", "関わる窓：終わりの日を含める", "if day(m) <= t < day(m + SPAN)", "if day(m) <= t <= day(m + SPAN)"),
     ("A", "関わる窓：学ぶ期間の初日も含める", "elif day(m - LEARN) < t < day(m)", "elif day(m - LEARN) <= t < day(m)"),
     ("A", "関わる窓：学ぶ期間に混ざる窓を見ない", "out.append((x, \"前\"))", "pass"),
     ("A", "関わる窓：途中で始まる窓を見ない", "out.append((x, \"途中\"))", "pass"),
     ("A", "途中の窓も学び直した扱い", "f = f0 if kind == \"途中\" else expected(site, i, x, at, drop)", "f = f0"),
     ("A", "比べる行に低下を入れない", "float(fall(v, t, at, SITES[site][\"rated\"], drop).sum())", "float(v.sum())"),
     ("A", "元から鳴っていた窓も拾えた数に入れる", "\"新しく\": hit and not before})", "\"新しく\": hit})"),
     ("A", "拾えても残りを見る", "                if hit and not before:\n                    break\n", ""),
     ("A", "1 つ見たら終える", "                if hit and not before:\n                    break\n", "                break\n"),
     ("A", "元のずれが無くても計算する", "if np.isfinite(e0) else np.nan", "if True else np.nan"),
     ("A", "照合：ずれを見ない", "or not np.allclose(q[\"e\"], q[\"e_前\"], rtol=0, atol=1e-9)", ""),
     ("A", "照合：行の数を見ない", "or (q[\"n\"] != q[\"n_前\"]).any() ", ""),
     ("A", "照合：警報の数を見ない", "if got != old:", "if False:"),
     ("A", "照合：組の重なりを見ない", "if len(b) != len(windows(site)) * len(s[\"T\"]) or b.duplicated([\"i\", \"x\"]).any() or want.duplicated([\"i\", \"x\"]).any():", "if False:"),
     ("A", "own を使わない", "if k != \"own\" or os.path.exists(path) else array(site, \"power\")", "if k != \"own\" else array(site, \"power\")"),
     ("K", "並列：別のファイルの関数を渡す", "Pool(6, begin, (folder,))", "Pool(6, A.start, (folder,))"),
     ("K", "並列：フォルダを渡さない", "def begin(folder):\n    A.start(folder)", "def begin(folder):\n    A.start(\"\")"),
     ("K", "低下の大きさ", "SETS, CHANCE, DROP, LINE, EDGE = 4, .25, .03,", "SETS, CHANCE, DROP, LINE, EDGE = 4, .25, .05,"),
     ("K", "低下の割合", "SETS, CHANCE, DROP, LINE, EDGE = 4, .25,", "SETS, CHANCE, DROP, LINE, EDGE = 4, .5,"),
     ("K", "組の数", "SETS, CHANCE, DROP, LINE, EDGE = 4,", "SETS, CHANCE, DROP, LINE, EDGE = 3,"),
     ("K", "線", ".03, .10, (", ".03, .12, ("),
     ("K", "境目：遠い端", "(.07, .13)", "(.07, .15)"),
     ("K", "境目：近い端", "(.07, .13)", "(.04, .13)"),
     ("K", "日が期間の初めに寄る", "int(rg.integers(int((z - a).astype(int))))", "int(rg.integers(30))"),
     ("K", "作る：別の組にも入れる", "if (e[\"組\"], e[\"site\"]) == (k, site):", "if e[\"site\"] == site:"),
     ("K", "作る：期間の全部に入れる", "np.arange(len(q)), A.row(site, e[\"日\"])", "np.arange(len(q)), 0"),
     ("K", "作る：答えの数を画面に出す", "print(\"答えの指紋\", digest(key))", "print(\"答えの指紋\", digest(key), len(events))"),
     ("K", "作る：答えを問題のフォルダに置いても止めない", " or os.path.commonpath([os.path.abspath(folder), os.path.abspath(key)]) == os.path.abspath(folder)", ""),
     ("K", "解く：全部の組を同じ配列で", "os.path.join(folder, str(k)))\n        got", "os.path.join(folder, \"0\"))\n        got"),
     ("K", "解く：警報の向き", "d[\"警報\"] = d[\"e\"] < -d[\"閾値\"]", "d[\"警報\"] = d[\"e\"] > -d[\"閾値\"]"),
     ("K", "予想：長さの重みを付けない", "float((v[\"年\"] * v[\"拾えた\"]).sum() / v[\"年\"].sum())", "float(v[\"拾えた\"].mean())"),
     ("K", "予想：低下の大きさを混ぜる", "q = W[np.isclose(W[\"低下\"], drop)].groupby", "q = W.groupby"),
     ("K", "開ける：元から鳴っていた窓も数える", "if h and not was[s, i, x]}", "if h}"),
     ("K", "開ける：関わりの無い窓も数える", "w = [x for x, _ in A.near(e[\"site\"], e[\"日\"])", "w = [x for x in A.windows(e[\"site\"])"),
     ("K", "開ける：組を見ない", "if (e[\"組\"], e[\"site\"], e[\"i\"], x) in new]", "if any((k, e[\"site\"], e[\"i\"], x) in new for k in range(SETS))]"),
     ("K", "開ける：差の向き", "diff = (got - want) / n", "diff = (want - got) / n"),
     ("K", "判定：下の側だけ見る", "if abs(diff) <= LINE", "if diff >= -LINE"),
     ("K", "作る：32 ビットのまま置く", "q = np.array(p, float)", "q = np.array(p)"),
     ("K", "値の無い窓があっても止めない", "if not np.isfinite([*path.values(), *alone.values(), *S[\"e\"], *B[\"e\"]]).all():", "if False:"),
     ("K", "道の照合：ずれを見ない", "if not off <= 1e-9 or", "if"),
     ("K", "道の照合：窓の欠けを見ない", "or set(path) != {(n, x) for n, e in enumerate(events) for x, _ in A.near(e[\"site\"], e[\"日\"])} or set(path) != set(alone)", ""),
     ("K", "道の照合：相手を元の出力に戻す", "os.symlink(os.path.abspath(os.path.join(box, str(k), site, f + \".npy\"))", "os.symlink(os.path.join(tmp, \"元\", site, f + \".npy\")"),
     ("K", "1 基だけ：低下入りの配列で数える", "run(follow, list(enumerate(events)), os.path.join(tmp, \"元\"))", "run(follow, list(enumerate(events)), os.path.join(tmp, \"0\"))"),
     ("K", "1 基だけ：元から鳴っていた窓も数える", "][1] and not was[e[\"site\"], e[\"i\"], x]]", "][1]]"),
     ("K", "開ける：比の向き", "got / solo if solo else None", "solo / got if got else None"),
     ("K", "開ける：答えの指紋を見ない", "or digest(key) != h1 ", ""),
     ("K", "開ける：解答の指紋を見ない", " or digest(ans) != h2", ""),
     ("K", "開ける：低下の入った風車も、入っていない風車に数える", "len(new - mine)", "len(new)"),
     ("C", "ポアソン：k＋1 でなく k", "2 * (k + 1)) / 2", "2 * k) / 2"),
     ("C", "90% の上限", "MISS, MAIN, RATE, GAP = .05,", "MISS, MAIN, RATE, GAP = .10,"),
     ("C", "主の低下の大きさ", "MISS, MAIN, RATE, GAP = .05, .03,", "MISS, MAIN, RATE, GAP = .05, .05,"),
     ("C", "ポアソン：見張れた年数で割らない", "/ 2 / sum(S))", "/ 2)"),
     ("C", "ばらつく率：畳み込まない", "p = np.convolve(p, (1 - u) * u ** np.arange(k + 1))[:k + 1]", "p = p * (1 - u)"),
     ("C", "ばらつく率：見張れていない風車も数える", "S = [s for s in S if s > 0]", "S = [max(s, 1) for s in S]"),
     ("C", "小さい方を主にする", "max(a, b) if a is not None", "min(a, b) if a is not None"),
     ("C", "緩める比を掛けない", "S = [float(s) * loose for s in S]", "S = [float(s) for s in S]"),
     ("C", "比が 1 より大きければ、厳しくする", "pool(list(A.SITES), min(loose, 1.0))", "pool(list(A.SITES), loose)"),
     ("C", "発電所ごとは緩めない", "pool([s], min(loose, 1.0))", "pool([s])"),
     ("C", "値の無い窓があっても止めない", "if not (np.isfinite(B[\"e\"]).all() and np.isfinite(W[\"e\"]).all()):", "if False:"),
     ("C", "段階 17 の数え方：年 2 回", "* 12 / A.STEP", "* 12 / A.SPAN"),
     ("C", "見積もり 2：抜かない", "share(sum(v for t, v in m.items() if t != s), sum(v for t, v in N.items() if t != s))", "share(sum(m.values()), sum(N.values()))"),
     ("C", "警報をまとめない", "sum(b - a > GAP for a, b in zip(m, m[1:]))", "len(m) - 1"),
     ("C", "警報を全部 1 つにまとめる", "sum(b - a > GAP for a, b in zip(m, m[1:]))", "0"),
     ("C", "まとめる間隔", "RATE, GAP = .05, .03, .01, 3", "RATE, GAP = .05, .03, .01, 6"),
     ("C", "割合：m＋1 でなく m", "m + 1, N - m))", "max(m, .5), N - m))"),
     ("C", "見積もり 1：低下の大きさを混ぜる", "& np.isclose(W[\"低下\"], drop)].groupby([\"i\", \"日\"])", "].groupby([\"i\", \"日\"])"),
     ("C", "見積もり 1：拾えなかった日も足す", "by = (w[\"年\"] * w[\"拾えた\"]).groupby(\"i\").sum()", "by = w[\"年\"].groupby(\"i\").sum()"),
     ("C", "見積もり 1：欠けた風車で止めない", "if set(by.index) != set(range(len(s[\"T\"]))):", "if False:"),
     ("C", "見積もり 1：抜かない", "pool([t for t in A.SITES if t != s], min", "pool(list(A.SITES), min"),
     ("C", "見積もり 1：大きさの順を見ない", "all(a[s] <= b[s] for a, b in zip(sizes, sizes[1:]) for s in A.SITES)", "True"),
     ("C", "見積もり 2：いちばん古い組", "q = q.last() if last else q.first()", "q = q.first()"),
     ("C", "見積もり 2：いつも新しい組", "q = q.last() if last else q.first()", "q = q.last()"),
     ("C", "見積もり 2：離れた年数を掛けない", "(1 - r * g * q[\"s\"]) - 1 < q[\"閾値\"]", "(1 - r * q[\"s\"]) - 1 < q[\"閾値\"]"),
     ("C", "見積もり 2：全部の行に入れる", "(1 - r * g * q[\"s\"]) - 1 < q[\"閾値\"]", "(1 - r * g) - 1 < q[\"閾値\"]"),
     ("C", "見積もり 2：g で絞らない", "q = Q[Q[\"g\"] == g].sort_values", "q = Q.sort_values")]


def run(job):
    k, (which, name, a, b), src, folder = job
    if src[which].count(a) != 1:
        return name, f"書き換え先が {src[which].count(a)} か所"
    top = os.path.join(folder, f"m{k}")
    here = os.path.join(top, "実験")
    os.makedirs(here)
    os.symlink(os.path.join(os.path.dirname(HERE), "道具箱"), os.path.join(top, "道具箱"))
    for f in os.listdir(HERE):
        if f.endswith(".py") and f not in F.values():
            os.symlink(os.path.join(HERE, f), os.path.join(here, f))
    for c, f in F.items():
        open(os.path.join(here, f), "w", encoding="utf-8").write(src[c].replace(a, b) if c == which else src[c])
    return name, "気づく" if subprocess.run([sys.executable, "-I", os.path.join(HERE, TEST), here], capture_output=True, text=True).returncode else "見逃す"


def main():
    folder = sys.argv[1]
    if os.listdir(folder):
        sys.exit(f"止める：フォルダが空でない {folder}")
    src = {c: open(os.path.join(HERE, f), encoding="utf-8").read() for c, f in F.items()}
    jobs = [(0, ("C", "そのまま（落ちないはず）", "import json\nimport os\n", "import json\nimport os\n"), src, folder)] + [(k, v, src, folder) for k, v in enumerate(M, 1) if len(sys.argv) < 3 or v[1] in sys.argv[2:] or v[0] in sys.argv[2:]]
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
