"""210 の変異試験：コードを 1 か所ずつ壊した写しで test_210 を流し、試験が落ちるか（壊れに気づくか）を数える。作り物のデータだけ。元のファイルは変えない。
使い方：.venv/bin/python -I 実験/mutate_210.py <写しを置く空のフォルダ> [流す変異の名前だけ…]"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, TEST = "210_着氷の出来事を数える.py", "test_210_着氷の出来事を数える.py"
M = [('前の行の線', 'bool(before >= w / 2 and', 'bool(before >= w / 3 and'),
     ('基準の線を見ない', 'and base >= DAY and back', 'and back'),
     ('戻りの線を見ない', 'and base >= DAY and back >= DAY)', 'and base >= DAY)'),
     ('1 日の行の数', 'WEEK, DAY, ENOUGH = 24, 6, 7, 144, 10', 'WEEK, DAY, ENOUGH = 24, 6, 7, 143, 10'),
     ('次へ進む件数', 'ENOUGH = 24, 6, 7, 144, 10', 'ENOUGH = 24, 6, 7, 144, 9'),
     ('相手の、前の静かな時間', 'CALM_BEFORE, CALM_AFTER, WEEK, DAY, ENOUGH = 24,', 'CALM_BEFORE, CALM_AFTER, WEEK, DAY, ENOUGH = 6,'),
     ('相手の、後の静かな時間', 'ENOUGH = 24, 6, 7', 'ENOUGH = 24, 0, 7'),
     ('相手の、前の静かな時間（端）', 'aoff >= t - CALM_BEFORE * h', 'aoff >= t - (CALM_BEFORE + 2) * h'),
     ('記録の付いた風車も相手に', 'if q != j and q not in near]', 'if q != j]'),
     ('自分も相手に', 'if q != j and q not in near]', 'if q == j or q not in near]'),
     ('相手が運転しているかを見ない', '(run[a:b][:, peers].sum(1) >= need)', '(len(peers) >= need)'),
     ('自分が運転しているかを見ない', 'int((run[a:b, j] & (run', 'int((True & (run'),
     ('相手の割合の分母', 'o["相手の割合"] * (N - 1)', 'o["相手の割合"] * len(near_) if False else 11'),
     ('空きの端', 'on[1:] > late[:-1]', 'on[1:] >= late[:-1]'),
     ('つなぎ：すぐ前の記録の終わりだけ', 'late = np.maximum.accumulate(off)', 'late = off'),
     ('空きの時間を使わない', 'np.timedelta64(hours, "h"))]', 'np.timedelta64(24, "h"))]'),
     ('終わりの無い記録', 'on.astype("datetime64[D]") + np.timedelta64(1, "D"), off)', 'on, off)'),
     ('終わりが前でも止めない', 'if (off < on).any():', 'if False:'),
     ('期間の外も使う', 'return off, (on >= start) & (on < end)', 'return off, on < end'),
     ('期間の終わりより後も使う', '(on >= start) & (on < end)', '(on >= start)'),
     ('風車の始まりに、出来事の始まりを使う', 't = on[mine].min()', 't = on[e == g].min()'),
     ('風車の始まりに、最後の記録を使う', 't = on[mine].min()', 't = on[mine].max()'),
     ('前の時間を使わない', 'good(p - w, p)', 'good(p - 36, p)'),
     ('前の窓が 1 行ずれる', 'good(p - w, p)', 'good(p - w + 1, p + 1)'),
     ('基準：前の出来事を見ない', 'row(last[g - 1]) + 1 if g else 0)', '0)'),
     ('戻り：次の出来事を見ない', 'row(first[g + 1]) if g + 1 in first else n)', 'n)'),
     ('戻りの始まり', 'back = good(row(last[g]) + 1,', 'back = good(row(first[g]),'),
     ('全部の風車が使える時だけ', '"使える": any(v["使える"] for v in got)', '"使える": all(v["使える"] for v in got)'),
     ('半分以下の数', 'len(v["風車"]) <= N / 2', 'len(v["風車"]) <= 0'),
     ('使える（風車・出来事）の数', 'turn = [w for v in use for w in v["風車"] if w["使える"]]', 'turn = [w for v in use for w in v["風車"]][:5]'),
     ('風車の種類', 'len({w["風車"] for w in turn})', 'len(turn)'),
     ('年ごと', '"同・年ごと": tally(lambda v: v["始まり"][:4])', '"同・年ごと": tally(lambda v: v["始まり"][:3])'),
     ('境目の帯', '{s: 8 <= v[', '{s: 11 <= v['),
     ('6542 を始まりに数える', 'first_mark - set(o["除く番号"])', '(first_mark | CLEAR) - set(o["除く番号"])'),
     ('6542 を相手から外さない', 'ai, aon, aoff = i[k], on[k], off[k]', 'q_ = k[code[k] != 6542]; ai, aon, aoff = i[q_], on[q_], off[q_]'),
     ('除く番号を使わない', 'first_mark - set(o["除く番号"])', 'first_mark'),
     ('番号を出来事でまとめる', 'for c in code[mine]}', 'for c in code[e == g]}'),
     ('値の記録に運転の印を使う', 'int(has[max(p - w, 0):p, j].sum())', 'int(run[max(p - w, 0):p, j].sum())'),
     ('離れている：前だけ見る', ' and (g + 1 not in first or first[g + 1] - last[g] > 24 * WEEK * h)', ''),
     ('離れている：後ろだけ見る', '(g == 0 or first[g] - last[g - 1] > 24 * WEEK * h) and ', ''),
     ('離れている：端', 'last[g - 1] > 24 * WEEK * h)', 'last[g - 1] >= 24 * WEEK * h)'),
     ('冬の境', '(int(t[5:7]) < 7)', '(int(t[5:7]) < 6)'),
     ('出力の番号だけか：使えない風車も見る', 'any(w["使える"] and not set(w["番号"]) <= POWER', 'any(not set(w["番号"]) <= POWER'),
     ('出力の番号だけか：どれかが出力なら外す', 'not set(w["番号"]) <= POWER', 'not set(w["番号"]) & POWER'),
     ('2019 年から後', 'SEEN = "2019"', 'SEEN = "2020"'),
     ('1 基だけの数（使える側）', 'sum(len(v["風車"]) == 1 for v in use)', 'sum(len(v["風車"]) == 1 for v in E)'),
     ('値の記録が足りない数', 'w["前"] < half and w["前の値の記録"] < half', 'w["前の値の記録"] < 0'),
     ('ほかの数え方を減らす', '{**MAIN, "空き": 168}, ', ''),
     ('月ごと', 'v["始まり"][5:7])}', 'v["始まり"][6:7])}'),
     ('出力があっても上書き', 'if os.path.exists(out):\n        raise SystemExit(f"止める：出力が既にある {out}")\n    R = {}', 'if False:\n        pass\n    R = {}')]


def run(job):
    k, (name, a, b), src, test, folder = job
    if src.count(a) != 1:
        return name, f"書き換え先が {src.count(a)} か所"
    p = os.path.join(folder, f"m{k}.py")
    open(p, "w", encoding="utf-8").write(src.replace(a, b).replace("HERE = os.path.dirname(os.path.abspath(__file__))", f"HERE = {HERE!r}"))
    return name, "気づく" if subprocess.run([sys.executable, "-I", os.path.join(HERE, TEST), p], capture_output=True, text=True).returncode else "見逃す"


def main():
    folder = sys.argv[1]
    if os.listdir(folder):
        sys.exit(f"止める：フォルダが空でない {folder}")
    src, test = (open(os.path.join(HERE, f), encoding="utf-8").read() for f in (SRC, TEST))
    jobs = [(0, ("そのまま（落ちないはず）", "import zipfile\n", "import zipfile\n"), src, test, folder)] + [(k, v, src, test, folder) for k, v in enumerate(M, 1) if len(sys.argv) < 3 or v[0] in sys.argv[2:]]
    with ThreadPoolExecutor(6) as ex:
        R = list(ex.map(run, jobs))
    for name, r in R:
        print(r, name)
    ok = sum(r == "気づく" for _, r in R[1:])
    print(f"\n{ok}/{len(R) - 1}・そのまま＝{R[0][1]}")
    raise SystemExit(ok != len(R) - 1 or R[0][1] != "見逃す")


if __name__ == "__main__":
    main()
