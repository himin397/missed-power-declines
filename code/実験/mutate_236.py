"""236 の変異試験：コードを 1 か所ずつ壊した写しで test_236 を流し、試験が落ちるか（壊れに気づくか）を数える。元のファイルは変えない。新しい 4 か所のデータは使わない。
使い方：.venv/bin/python -I 実験/mutate_236.py <写しを置く空のフォルダ> [名前に含む字 …（その変異だけ）]"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, TEST = "236_新しい4か所に1回だけ当てる.py", "test_236_新しい4か所.py"
M = [("線", "= 6, 6, 2.5112", "= 6, 6, 2.0"), ("学ぶ月", "= 6, 6, 2.5112", "= 7, 5, 2.5112"), ("判定の線 1", "HIT, FALSE = .50", "HIT, FALSE = .45"), ("判定の線 2", "= .50, .05", "= .50, .07"),
     ("定格の点", "HIGH = 99.5", "HIGH = 90.0"), ("窓：学ぶ期間の端", "learn = k[t[k] < A.day(a + L)]", "learn = k[t[k] < A.day(a + L + 1)]"), ("窓：終わりの端", "(t < A.day(a + L + S))", "(t < A.day(a + L + S + 1))"),
     ("窓：始まりを見ない", "(t >= A.day(a)) & ", ""), ("外す行を使わない", "if strict else np", "if False else np"), ("外す行：比べる期間も中央値に", "F.usable(z[\"power\"], z[\"wind\"], learn, k)", "F.usable(z[\"power\"], z[\"wind\"], k, k)"),
     ("外さない補助：0 も残す", "& (z[\"power\"][k] > 0)", ""), ("定格：全部の期間から", "rated(z[\"power\"][learn])", "rated(z[\"power\"][k])"), ("風向き：塔だけを見る", "if z[\"yaw\"].size else z[\"dir\"][k]", "if False else z[\"dir\"][k] if z[\"dir\"].size else np.zeros(len(k))"),
     ("低下の列の名前", "e{round(100 * q)}\": v for q, v in e.items()}}\n\n\ndef plans", "e{round(100 * (q or 0))}\": e[0] for q, v in e.items()}}\n\n\ndef plans"),
     ("仕事：前の窓を使い回す", "if G.get(\"key\") != z[:4] + (strict,):", "if not G.get(\"key\"):") , ("仕事の一覧：補助を落とす", "for k in (True, False) for i", "for k in (True,) for i"), ("仕事の一覧：12＋6 をデンマークにも", "LONG = {\"China\": (\"2020-01\", \"2020-04\", \"2020-07\")}", "LONG = {\"China\": (\"2020-01\", \"2020-04\", \"2020-07\"), \"Denmark\": (\"1992-03\",)}"),
     ("窓の一覧：終わりを越える", '"2020-10", "2021-01"), "Denmark"', '"2020-10", "2021-01", "2021-04"), "Denmark"'), ("点数：向きを逆に", '-(q[f"e{k}"] - q["m"]) / q["s"]', '(q[f"e{k}"] - q["m"]) / q["s"]'), ("自分を下げずに m・s を作る", "np.fill_diagonal(x, q[f\"e{d}\"].to_numpy()[k])", "pass"), ("自分を入れない版の列を使う", 'float((g["z0" if k == 0 else f"{col}{k}"] > line).mean())', 'float((g["z0" if k == 0 else f"x{k}"] > line).mean())'), ("1 か所値なしでも判定する", 'set(m["発電所"]) == set(NAMES)                 ', "True                 "), ("3 か所の平均：まとめない", 'for n in ("BrazilS", "BrazilB")]) for j', 'for n in ("BrazilS",)]) for j'), ("値なしを分母に入れない", "/ (a[\"発電所\"] == n).sum())", "/ (m[\"発電所\"] == n).sum())"), ("点数：ばらつきで割らない", '-(q[f"e{k}"] - q["m"]) / q["s"]', '-(q[f"e{k}"] - q["m"]) / .01'),
     ("点数：中央値を引かない", '-(q[f"e{k}"] - q["m"]) / q["s"]', '-(q[f"e{k}"]) / q["s"]'), ("平均：窓×風車の重み", "float(np.mean([v[k] for v in R.values()])) for k in (1, 2, 3, 4)", "float(np.average([v[k] for v in R.values()], weights=[v[0] for v in R.values()])) for k in (1, 2, 3, 4)"),
     ("判定 1：3% の低下で見る", 'T["平均［警報・2・3・5%］"][3]\n', 'T["平均［警報・2・3・5%］"][2]\n'), ("判定 2：向き", "bool(fa <= FALSE)", "bool(fa >= FALSE)"), ("判定：外さない版も混ぜる", '(q["学ぶ"] == LEARN) & (q["外し方"] == "手順")]\n', '(q["学ぶ"] == LEARN)]\n'),
     ("札 ①の線", "any(v[4] < .30", "any(v[4] < .0"), ("札 ②の線", "any(v[1] > .10", "any(v[1] > .50"), ("札 ③の線", ".mean() > .10).any())", ".mean() > .20).any())"), ("行の重なりを見ない", "    if q.duplicated([", "    if False and q.duplicated(["), ("窓の抜けを見ない", "if set(zip(a[\"発電所\"], a[\"始まり\"])) != want:", "if False:"),
     ("警報の一覧：線を見ない", 'm[m["z0"] > LINE].itertuples()', 'm[m["z0"] > 9].itertuples()'), ("幅：引き直さない", "g.integers(0, len(a), (n, len(a)))", "np.tile(np.arange(len(a)), (n, 1))"),
     ("回帰なし：学ぶ期間で割らない", "float(r[0] / r[1] - 1)", "float(r[0] - 1)"), ("回帰なし：自分も入れる", "o = np.delete(x, i, 1)", "o = x"), ("指紋を見ない", "    if not os.path.isfile(mark):\n", "    if False:\n"), ("配列の上書き", "    if os.listdir(out):\n", "    if False:\n"), ("計算の上書き", "    if os.path.exists(out):\n", "    if False:\n"),
     ("補助：12＋6 に 6＋6 を使う", 'marks(q[q["学ぶ"] == 12])', 'marks(q[(q["学ぶ"] == 6) & (q["外し方"] == "手順")])')]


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
    p = os.path.join(here, SRC)
    with open(p, "w", encoding="utf-8") as f:
        f.write(src.replace(a, b))
    return name, "気づく" if subprocess.run([sys.executable, "-I", os.path.join(HERE, TEST), p], capture_output=True, text=True, timeout=1500, env={**os.environ, "OMP_NUM_THREADS": "1"}).returncode else "見逃す"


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
