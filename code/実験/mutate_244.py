"""243・244 をわざと壊した写しで test_244 を流し、試験が落ちるかを見る（6 並列）。使い方：.venv/bin/python -I 実験/mutate_244.py"""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
F3, F4, TEST = "243_渦発生器の前だけで見分けられる大きさ.py", "244_渦発生器の数える単位.py", "test_244_渦発生器.py"
MUT = [
    (F3, 'if not open_after:', 'if False:', "開けない守りを外す"),
    (F3, 'd.loc[d["after"] == 1, ["V", "D", "rho", "S", "I", "y", "c"]] = np.nan', 'd.loc[d["after"] == 1, ["V", "D", "rho", "S", "I", "y"]] = np.nan', "対照の出力を捨てない"),
    (F3, '"y_test(normalized)": "y", "y_ctrl(normalized)": "c"', '"y_test(normalized)": "c", "y_ctrl(normalized)": "y"', "試す風車と対照を取り違える"),
    (F3, 'd["t"].duplicated().any() or not d["t"].is_monotonic_increasing', 'not d["t"].is_monotonic_increasing', "時刻の重なりを通す"),
    (F3, 'd["t"].duplicated().any() or not d["t"].is_monotonic_increasing', 'd["t"].duplicated().any()', "順番の乱れを通す"),
    (F3, 'd[v].round(6)', 'd[v].round(3)', "丸めを粗くする"),
    (F3, 'expect(d, rows & (g != k), look, cols)', 'expect(d, rows, look, cols)', "自分のまとまりも学ぶ"),
    (F3, 'd["day"].to_numpy() // FOLD) % FOLDS', 'd["day"].to_numpy() // 3) % FOLDS', "まとまりの長さを変える"),
    (F3, '"対照と風向き": ["c", "sin", "cos"]', '"対照と風向き": ["sin", "cos"]', "主の見込みから対照を外す"),
    (F3, '"気象塔だけ": ["sin"', '"気象塔だけ": ["c", "sin"', "気象塔だけに対照を入れる"),
    (F3, 'day < first + WINDOW)', 'day < first + 20)', "偽の後を短くする"),
    (F4, 'after.sum() < 2500 or before.sum() < 8000', 'False', "行の足りない境目を出す"),
    (F4, 'float(r1 / r0 - 1)', 'float(r1 - 1)', "前の比で割らない"),
    (F4, 'for m, r in ((after, r1), (before, r0)):', 'for m, r in ((after, r1),):', "前の側のばらつきを足さない"),
    (F4, 'y[m] - r * f[m]) / f[m].sum() / r', 'y[m] - f[m]) / f[m].sum() / r', "比を引かない"),
    (F4, 'len(s) / max(len(s) - 1, 1)', '1', "小さい数の直しを外す"),
    (F4, 'if min(n) < 2:', 'if False:', "単位 1 つでも値を出す"),
    (F4, 'stats.t.sf(out["D"] / se, n[0] - 1)', 'stats.t.cdf(out["D"] / se, n[0] - 1)', "p の向きを逆にする"),
    (F4, 'stats.t.sf(out["D"] / se, n[0] - 1)', 'stats.norm.sf(out["D"] / se)', "自由度を使わない"),
    (F4, 'se = v ** 0.5 * (r1 / r0)', 'se = v ** 0.5', "標準誤差に比を掛けない"),
    (F4, 'k = (day - day.min()) // L', 'k = day // 2', "単位の長さを変える"),
    (F4, 'np.minimum(k, max((day.max() - day.min() + 1) // L, 1) - 1)', 'k', "半端な日を別のまとまりにする"),
    (F4, '"判定 1": yes(m[UNIT]["p"])', '"判定 1": yes(m["1 日"]["p"] if "1 日" in m else 0.9)', "判定 1 を別の単位で見る"),
    (F4, 'v < 0.5 * np.median(v[m])', 'v < 0.5 * np.mean(v)', "半分の決め方を変える"),
    (F4, 'for who in ("y", "c"):', 'for who in ("y",):', "対照の止まりを見ない"),
    (F4, 'if m.sum() >= 30:', 'if m.sum() >= 1:', "行の少ない風速でも外す"),
    (F4, 'and not first["境目"] ', '', "境目でも、はっきりにする"),
    (F4, 'and res["判定"]["厳しい側"]["答え"] == "はい" ', '', "厳しい側を見ない"),
    (F4, ' and not res["札：対照が動いた疑い"]["付く"]', '', "札を見ない"),
    (F4, '("補助：対照と気象塔での同じ判定", "補助：止まっていた行を外した同じ判定")))', '("補助：対照と気象塔での同じ判定",)))', "止まっていた行の補助を見ない"),
    (F4, 'b, a = before & up, after & up', 'b, a = before, after', "止まっていた行を外さない"),
    (F4, 'f[after] = M.expect(d, before, after, M.INPUTS[way])', 'f[after] = M.expect(d, before | after, after, M.INPUTS[way])', "後も学ぶ"),
    (F4, 'stats.t.sf(m[UNIT]["z"] / CALM, df)', 'stats.t.sf(m[UNIT]["z"], df)', "厳しい側を 1.25 で割らない"),
    (F4, 'stats.t.ppf(0.95, df) * m[UNIT]["SE"]', 'stats.t.ppf(0.975, df) * m[UNIT]["SE"]', "幅を 95% にする"),
    (F4, '"判定 2": yes(m["10 分"]["p"])', '"判定 2": yes(m[UNIT]["p"])', "判定 2 を別の単位で見る"),
    (F4, 'EDGE[0] <= p <= EDGE[1]', 'EDGE[0] <= p', "境目の上の端を外す"),
    (F4, '"対照と風向き", "7 日", 1.25', '"対照と気象塔", "7 日", 1.25', "主の見込みを替える"),
    (F4, 'e = d.assign(y=d["c"])', 'e = d', "対照の代わりに試す風車を見る"),
    (F4, 'day < day[after].min() + n)', 'day < day[after].min() + n + 1)', "範囲の日を 1 つ増やす"),
    (F4, '[["y", "c", "sin"]].isna().any().any()', '[["c", "sin"]].isna().any().any()', "値の無い行を通す"),
    (F4, 'judge(res[f"{MAIN}・全部"])', 'judge(res[f"{MAIN}・はじめの 35 日"])', "判定に使う範囲を替える"),
    (F4, 'judge(res["対照と気象塔・全部"])', 'judge(res[f"{MAIN}・全部"])', "補助を主と同じにする"),
]


def one(m):
    f, a, b, name = m
    d = tempfile.mkdtemp()
    for x in (F3, F4, TEST):
        shutil.copy(os.path.join(HERE, x), d)
    p = os.path.join(d, f)
    t = open(p, encoding="utf-8").read()
    if t.count(a) != 1:
        return name, f"置き換える所が {t.count(a)} 個"
    open(p, "w", encoding="utf-8").write(t.replace(a, b))
    r = subprocess.run([sys.executable, "-I", os.path.join(d, TEST)], capture_output=True, text=True, env={**os.environ, "KODO": d})
    return name, "気づいた" if r.returncode else "見逃した"


PICK = sys.argv[1:]                                                 # 名前を渡すと、その変異だけ
MUT = [m for m in MUT if not PICK or m[3] in PICK]
with ThreadPoolExecutor(6) as ex:
    R = list(ex.map(one, MUT))
print(f"変異 {sum(r == '気づいた' for _, r in R)}/{len(R)}", [x for x in R if x[1] != "気づいた"])
