"""228 の変異試験：コードを 1 か所ずつ壊した写しで test_228 を流し、試験が落ちるか（壊れに気づくか）を数える。作り物のデータだけ。元のファイルは変えない。
使い方：.venv/bin/python -I 実験/mutate_228.py <写しを置く空のフォルダ> [名前に含む字 …（その変異だけ）]"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, TEST = "228_向きをずらす試験.py", "test_228_向きをずらす試験.py"
M = [("封をしない", "    if seal:\n", "    if False:\n"),
     ("封：入の時間を消さない", "(h % 2 == 1) | (s", "(s"),
     ("封：直後の 10 分を消さない", ' | (s["time"].dt.minute < 10).to_numpy(), cols', ", cols"),
     ("入と切を逆に学ぶ", "off = (h[use] % 2 == 0) & good", "off = (h[use] % 2 == 1) & good"),
     ("入の時間も学ぶ", "off = (h[use] % 2 == 0) & good", "off = good"),
     ("使えない行も学ぶ", "off = (h[use] % 2 == 0) & good", "off = h[use] % 2 == 0"),
     ("自分のまとまりも学ぶ", "off & (fold != k)", "off"),
     ("直後の 10 分を使う", ' X["time"].minute >= 10\n', ' X["time"].minute >= 0\n'),
     ("相手に SMV4 を入れる", "REF = (1, 2, 3, 7)", "REF = (1, 2, 3, 4, 7)"),
     ("相手に自分を入れる", "for j in REF if j != i]", "for j in REF]"),
     ("ずらす風車と助けられる風車を逆に", "STEER, HELPED = 6, 5", "STEER, HELPED = 5, 6"),
     ("命令の線", "LIMIT, LEAST = 5.0", "LIMIT, LEAST = 1.0"),
     ("見込みの下限", "LEAST = 5.0, 100.0", "LEAST = 5.0, 0.0"),
     ("220 度の線", "WAKE = 220.0", "WAKE = 225.0"),
     ("助けられる側を切らない", ' & (a["風向き"] < WAKE)]', "]"),
     ("分の数の線", "FULL, DAYS, FOLDS = 8,", "FULL, DAYS, FOLDS = 9,"),
     ("分の数の線（緩い）", "FULL, DAYS, FOLDS = 8,", "FULL, DAYS, FOLDS = 7,"),
     ("抑制の印を見ない", "& (low == 0)", ""),
     ("出力 0 以下を使う", "& (p > 0) ", ""),
     ("風向きを普通に平均", '"dir": np.rad2deg(np.arctan2(sin, cos)) % 360', '"dir": mean(W)'),
     ("時刻の重なりを見ない", 's["time"].duplicated().any() or ', ""),
     ("相手の風向き：2 基でも出す", "(np.isfinite(d).sum(1) < 3)", "(np.isfinite(d).sum(1) < 2)"),
     ("相手の風向き：使えない風車も使う", 'np.where(X["ok"][:, j], X["dir"][:, j], np.nan)', 'X["dir"][:, j]'),
     ("命令の表：印の無い分も使う", '    c = c[c["control_log_offset_active_avg"] == 1]\n', ""),
     ("命令：風速を見ない", "np.clip(np.floor(v[ok]), 0, 39)", "np.clip(0 * v[ok] + 7, 0, 39)"),
     ("p：行ごとに入れ替える", 'np.unique(x["時間"].to_numpy() // 2, return', "np.unique(np.arange(len(x)), return"),
     ("p：片側を逆に", "sign * D\n", "-sign * D\n"),
     ("p：両側にする", "np.abs(D) if sign == 0 else", "np.abs(D) if True else"),
     ("D：見込みで割らない", "return S[0] / S[1] / (S[2] / S[3]) - 1", "return S[0] / S[2] - 1"),
     ("足りる行：合計で見る", 'min(main[k]["行（入・切）"]) >= ENOUGH[k][0]', 'sum(main[k]["行（入・切）"]) >= 2 * ENOUGH[k][0]'),
     ("足りる行の線（1）", '"ずらす側": (200, 15)', '"ずらす側": (199, 15)'),
     ("足りる行の線（2）", '"助けられる側": (75, 15)', '"助けられる側": (74, 15)'),
     ("足りる日：見ない", ' and min(main[k]["日（入・切）"]) >= ENOUGH[k][1]', ""),
     ("足りなくても答える（1）", "sure(main[two[0]]) if able[0] else None", "sure(main[two[0]])"),
     ("足りなくても答える（2）", "sure(main[two[1]]) if able[1] else None", "sure(main[two[1]])"),
     ("札 ①：見ない", '[sure(main["向きを変えない相手"]), *', "[False, *"),
     ("札 ④⑤：風向きで絞らない", "zero[~inside].groupby", "zero.groupby"),
     ("札 ④⑤：中と外を逆に", "zero[~inside].groupby", "zero[inside].groupby"),
     ("札 ④⑤：風車を逆に", "for t in (STEER, HELPED))]", "for t in (HELPED, STEER))]"),
     ("使えない行も判定に入れる", '((q["使える"] == 1) | every)', "True"),
     ("補助：使えない行を戻さない", "pick(q, True)[k]", "pick(q)[k]"),
     ("向きが動いたか：見ない", "abs(share) >= MOVED", "True"),
     ("動いた大きさ：割合を使わない損", '["入"] == 1], n, share)', '["入"] == 1], n)'),
     ("見込む損：重みを付けない", "    f = x[\"見込み\"].to_numpy(float)\n    return 100", "    f = np.ones(len(x))\n    return 100"),
     ("届く割合：線", "z / sd - 1.645", "z / sd - 1.96"),
     ("漏れの照合をしない", "if not q[q[\"入\"] == 0]", "if False and not q[q[\"入\"] == 0]"),
     ("指紋を見ない", "if not os.path.isfile(mark):", "if False:"),
     ("出力の上書き", "    if os.path.exists(out):\n        raise SystemExit(f\"止める：出力が既にある {out}\")\n", ""),
     ("行の重なりを見ない", 'q.duplicated(["時", "風車"]).any() or ', ""),
     ("補助：大きさ別の線", 'v[v["命令"] < 15]', 'v[v["命令"] < 12]'),
     ("落とした数：入と切を逆に", '(("入", 1), ("切", 0))} for t, v in a', '(("入", 0), ("切", 1))} for t, v in a')]


def run(job):
    k, (name, a, b), src, folder = job
    if src.count(a) != 1:
        return name, f"書き換え先が {src.count(a)} か所"
    p = os.path.join(folder, f"m{k}.py")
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
