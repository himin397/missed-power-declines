"""200 の変異試験：コードを 1 か所ずつ壊した写しで test_200 を流し、試験が落ちるか（壊れに気づくか）を数える。作り物のデータだけ。元のファイルは変えない。
使い方：.venv/bin/python -I 実験/mutate_200.py <写しを置く空のフォルダ> [流す変異の名前だけ…]
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, TEST = "200_入り切りの試験で見えるか.py", "test_200_入り切りの試験で見えるか.py"
M = [('命令のしきい', 'LIMIT, LEAST, DRAWS, SEED = 5.0,', 'LIMIT, LEAST, DRAWS, SEED = 4.0,'),
     ('見込みの下限', '= 5.0, 100.0, 4999, 69', '= 5.0, 90.0, 4999, 69'),
     ('入れ替えの回数', '100.0, 4999, 69', '100.0, 999, 69'),
     ('相手に T07 を入れる', 'REF = ("T01", "T06",', 'REF = ("T01", "T06", "T07",'),
     ('本番の始まり', '"本番": ("2026-02-04T00:00"', '"本番": ("2026-02-01T00:00"'),
     ('1 月が 2 月に入る', '"2026-02-01T00:00", "2025-01-01", "2025-10-28"),\n', '"2026-02-05T00:00", "2025-01-01", "2025-10-28"),\n'),
     ('学ぶ期間が前試しに入る', '"本番": ("2026-02-04T00:00", "2026-05-01T00:00", "2025-01-01", "2025-10-28")', '"本番": ("2026-02-04T00:00", "2026-05-01T00:00", "2025-01-01", "2025-12-28")'),
     ('組：しきいの向き', 'if abs(v) >= LIMIT}', 'if v >= LIMIT}'),
     ('風向きの真ん中：ただの平均', 'float(np.rad2deg(np.arctan2(np.sin(w).mean(), np.cos(w).mean())) % 360)', 'float(np.rad2deg(w).mean() + 5)'),
     ('方位の補正を引く', '(yaw[time >= a, i] + c) % 360', '(yaw[time >= a, i] - c) % 360'),
     ('方位の補正の始まりを見ない', 'out[time >= a, i] = (yaw[time >= a, i] + c) % 360', 'out[:, i] = (yaw[:, i] + c) % 360'),
     ('助ける相手：遠い方', 'np.argmin(far, 1)', 'np.argmax(far, 1)'),
     ('続き：分からない所をまたぐ', 'not ok[i - 1] or on[i] != on[i - 1]', 'on[i] != on[i - 1] and ok[i - 1]'),
     ('入のしきい', 'np.where(on >= .99, 1.0', 'np.where(on >= .4, 1.0'),
     ('切のしきい', 'np.where(on <= .01, 0.0', 'np.where(on < .01, 0.0'),
     ('相手に自分を入れる', 'for j in refs if j != t]', 'for j in refs]'),
     ('使えない相手の値も入れる', 'np.where(G["ok"][np.ix_(k, J)], G["power"][np.ix_(k, J)], np.nan)', 'G["power"][np.ix_(k, J)].astype(float)'),
     ('相手の半分の線', '>= (len(J) + 1) // 2)', '>= 1)'),
     ('自分の使えない行を落とさない', 'use = G["ok"][k, i] & (np', 'use = (np'),
     ('風向きの無い行を落とさない', ' & np.isfinite(G["dir"][k])\n', '\n'),
     ('直後の 10 分も使う', 'return q[(q["直後"] == 0) & q["入"]', 'return q[q["入"]'),
     ('見込みの下限を見ない', ' & (q["見込み"] >= LEAST) & (q["同じ"] == 1)]', ' & (q["同じ"] == 1)]'),
     ('命令の向き：正だけ', '(q[f"命令_{p[0]}"].abs() >= LIMIT)', '(q[f"命令_{p[0]}"] >= LIMIT)'),
     ('助ける相手を見ない', ' & (q[f"助け_{p[0]}"] == p[1]) & (q[f"離れ', ' & (q[f"離れ'),
     ('ずらす側と助けられる側を逆に', '"ずらす側": side(0), "助けられる側": side(1)', '"ずらす側": side(1), "助けられる側": side(0)'),
     ('関わらない：組の風車も入れる', 'calm = [t for t in T if t not in {t for p in pairs for t in p}]', 'calm = list(T)'),
     ('関わらない：組の時でなくても', 'any_ = q[q["番号"].isin(set().union(*(set(v["番号"]) for v in at.values()))) & q', 'any_ = q[q'),
     ('0 番も入れ替える', 'np.vstack([np.zeros(n, bool),', 'np.vstack([np.ones(n, bool),'),
     ('入れ替え：見込みを入れ替えない', '[np.where(W, S[2 + j], S[j]).sum(1) for j in (0, 1)]', '[np.where(W, S[2 + j], S[j]).sum(1) if j == 0 else np.where(W, S[j], S[j]).sum(1) for j in (0, 1)]'),
     ('p：反対の側', 'else sign * v\n', 'else -sign * v\n'),
     ('p：両側にしない', '(abs(D[0]) if sign == 0 else', '(D[0] if sign == 0 else'),
     ('100 分の組でなく 50 分ごと', 'x["続き"].to_numpy(int) // 2\n', 'x["続き"].to_numpy(int)\n'),
     ('差の割り算', 'D = a[0] / a[1] / (a[2] / a[3]) - 1\n    v = D', 'D = a[0] / a[1] / (a[2] / a[1]) - 1\n    v = D'),
     ('幅：日ごとに引き直さない', 'S[:, g.integers(0, len(u), len(u))]', 'S'),
     ('損：切の行も入れる', 'v = x[x["入"] == 1]\n    return 100', 'v = x\n    return 100'),
     ('損：重みを付けない', '(v["見込み"] * (np.cos(np.deg2rad(part * v["命令"])) ** n - 1)).sum() / v["見込み"].sum()', '(np.cos(np.deg2rad(part * v["命令"])) ** n - 1).mean()'),
     ('季節：入で見る', 'e[~on].sum() / f[~on].sum() - 1), 100 * gap', 'e[on].sum() / f[on].sum() - 1), 100 * gap'),
     ('重なりを見ない', 'if q.duplicated(["番号", "風車"]).any() or not', 'if not'),
     ('値の無い行を見ない', ' or not np.isfinite(q[["実際", "見込み"]].to_numpy(float)).all()', ''),
     ('判定 1 の線', 'sure = lambda v: bool(v["片側 p"] is not None and v["片側 p"] <= .05)', 'sure = lambda v: bool(v["片側 p"] is not None and v["片側 p"] <= .5)'),
     ('向きを見ない', 'sign = {"ずらす側": -1, "助けられる側": 1,', 'sign = {"ずらす側": 0, "助けられる側": 0,'),
     ('1 基抜きをしない', 'X[k][X[k]["風車"] != t], F, sign[k])', 'X[k], F, sign[k])'),
     ('札 ③ を見ない', 'sure(main["制御を受けない相手"]), *(cross', 'False, *(cross'),
     ('風向き：21 基の全部から', '[:, calm], X["ok"][:, calm]), 6)', ', X["ok"]), 6)'),
     ('風向き：丸めない', '[:, calm]), 6)', '[:, calm]), 12)'),
     ('風向き：T07 を入れない', 'for t in (*X["ref"], *STILL)]', 'for t in X["ref"]]'),
     ('1 月の相手を本番と同じに', 'X["ref"] = REF1 if kind == "1月" else REF', 'X["ref"] = REF'),
     ('1 月の相手に T17 を入れる', 'REF1 = ("T01", "T06", "T09", "T13", "T20")', 'REF1 = ("T01", "T06", "T09", "T13", "T17", "T20")'),
     ('公開元の相手を替える', 'FEW = ("T01", "T13", "T18")', 'FEW = ("T01", "T13", "T17")'),
     ('補助の見込みに主の相手を使う', 'guess(t, FEW)', 'guess(t, G["ref"])'),
     ('相手の印を付けない', '"相手か": int(t in G["ref"])', '"相手か": 0'),
     ('足りる行の線', 'ENOUGH = (400, 15)', 'ENOUGH = (40, 15)'),
     ('足りる日の線', 'ENOUGH = (400, 15)', 'ENOUGH = (400, 5)'),
     ('足りなくても答える', 'ans = [sure(main[k]) if a else None', 'ans = [sure(main[k]) if True else None'),
     ('8 割の損に、全部の角度を使う', 'n, MOVED) for n in POWER]', 'n) for n in POWER]'),
     ('定格より下の線', 'MOVED, NEAR = .8, .97', 'MOVED, NEAR = .8, 1.2'),
     ('見込みを使わない：使ってしまう', 'lambda v: v.assign(見込み=1.0)', 'lambda v: v'),
     ('公開元の 3 基：主の見込みのまま', '.assign(見込み=lambda u: u["見込み3"])', ''),
     ('札 ④⑤ を見ない', '*(cross(main[k]) for k in two)]', 'False, False]'),
     ('札 ④：幅の向き', '[0] <= 0 <= v["95% の幅 %（日の引き直し）"][1])', '[0] <= 0)'),
     ('行の無い組を出さない', 'if f"{a}→{b}" not in set(X["ずらす側"]["組"]) | set(X["助けられる側"]["組"])]', 'if False]'),
     ('発電所の入・切：1 基で決める', 'SAME, AWAY = 14, 10.0', 'SAME, AWAY = 1, 10.0'),
     ('発電所の入・切：全部そろわないと決めない', 'SAME, AWAY = 14, 10.0', 'SAME, AWAY = 21, 10.0'),
     ('命令と風向きの離れの線', 'SAME, AWAY = 14, 10.0', 'SAME, AWAY = 14, 20.0'),
     ('離れ：遠い端から測る', '[None, :])).min(1)', '[None, :])).max(1)'),
     ('離れ：しきいに満たない風向きも範囲に入れる', 'np.flatnonzero(np.abs(offsets) >= LIMIT)[None, :]', 'np.flatnonzero(np.abs(offsets) > 0)[None, :]'),
     ('離れを見ない', ' & (q[f"離れ_{p[0]}"] <= AWAY)', ''),
     ('ずらす風車の記録の違いを見ない', ' & (q[f"同じ_{p[0]}"] == 1)]', ']'),
     ('自分の記録の違いを見ない', ' & (q["見込み"] >= LEAST) & (q["同じ"] == 1)]', ' & (q["見込み"] >= LEAST)]'),
     ('命令の無い時：相手の命令も見る', 'for t in T if t not in out]].abs()', 'for t in T]].abs()'),
     ('命令の無い時：命令があっても使う', '.abs() < 1e-9).all(axis=1)]', '.abs() < 1e9).all(axis=1)]'),
     ('命令の無い時：側を取り違える', '{"ずらす側の風車": x[x["風車"].isin(a)]', '{"ずらす側の風車": x[x["風車"].isin(b)]'),
     ('相手と、制御を受ける風車を混ぜる', '"制御を受けない相手": any_[any_["相手か"] == 1]', '"制御を受けない相手": any_'),
     ('落とした数：離れの線', '& (u[f"離れ_{a}"] > AWAY)).sum())', '& (u[f"離れ_{a}"] > 99)).sum())'),
     ('落とした数：相手の命令を数えない', '(u[f"命令_{t}"].abs() > 1e-9).sum()', '(u[f"命令_{t}"].abs() > 1e9).sum()')]


def run(job):
    k, (name, a, b), src, test, folder = job
    if src.count(a) != 1:
        return name, f"書き換え先が {src.count(a)} か所"
    p, t = os.path.join(folder, f"m{k}.py"), os.path.join(folder, f"t{k}.py")
    fix = lambda s: s.replace("HERE = os.path.dirname(os.path.abspath(__file__))", f"HERE = {HERE!r}")
    open(p, "w", encoding="utf-8").write(fix(src.replace(a, b)))
    here = f'load("m200", "{SRC}")'
    if test.count(here) != 1:
        return name, "試験が、壊した写しを読む形になっていない"
    open(t, "w", encoding="utf-8").write(fix(test).replace(here, f'load("m200", {p!r})'))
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
