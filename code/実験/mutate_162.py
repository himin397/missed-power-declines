"""162 の変異試験：コードを 1 か所ずつ壊した写しで test_162 を流し、試験が落ちるか（壊れに気づくか）を数える。作り物のデータだけ。元のファイルは変えない。
使い方：.venv/bin/python -I 実験/mutate_162.py <写しを置く空のフォルダ>
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, TEST = "162_読みが動いた時の感度.py", "test_162_読みが動いた時の感度.py"
M = [("読みの動きを足し算に", "G[\"wind\"][t, i] * (1 + d) if d else", "G[\"wind\"][t, i] + d if d else"),
     ("読みの動きの向きを逆に", "G[\"wind\"][t, i] * (1 + d) if d else", "G[\"wind\"][t, i] * (1 - d) if d else"),
     ("学ぶ行の読みも動かす", "m, v = A.fit(x(tb, 0.0), y(tb)), y(te)", "m, v = A.fit(x(tb, 0.01), y(tb)), y(te)"),
     ("線を 1.0 に", "v[v < TOP * float(G[\"h\"].RATED)]", "v[v < float(G[\"h\"].RATED)]"),
     ("行が足りない時も進む", "len(tb) >= C.LEAST and len(te) >= C.LEAST", "len(tb) >= C.LEAST and len(te) >= 10"),
     ("組を g2 にする", "after[0][0] == \"g1\"]", "after[0][0] == \"g2\"]"),
     ("段階 22 との照合をゆるめる", "rtol=1e-12, atol=0, equal_nan=True)", "rtol=1e-6, atol=0, equal_nan=True)"),
     ("組の照合を外す", "if not x.index.equals(o.index):", "if False:"),
     ("s を抜く", "d[\"実際\"] * (1 - k * d[\"s\"])", "d[\"実際\"] * (1 - k)"),
     ("中央値を平均に", "d[\"a\"]]).median()", "d[\"a\"]]).mean()"),
     ("閾値の倍率", "t, n = -1.645 * S, len(E0)", "t, n = -1.96 * S, len(E0)"),
     ("S を平均からのずれに", "np.sqrt((E0 ** 2).mean())", "E0.std()"),
     ("換算で s を抜く", "(1 - d[\"見込み_0\"] / d[f\"見込み_{x:g}\"]) / d[\"s\"]", "(1 - d[\"見込み_0\"] / d[f\"見込み_{x:g}\"])"),
     ("換算の分母を逆に", "(1 - d[\"見込み_0\"] / d[f\"見込み_{x:g}\"]) / d[\"s\"]", "(d[f\"見込み_{x:g}\"] / d[\"見込み_0\"] - 1) / d[\"s\"]"),
     ("端の組もまたぐに", "bool(b < c < b + 24)", "bool(b <= c <= b + 24)"),
     ("判定 1 を 1 か所でよいに", "bool(sum(j1.values()) >= 2)", "bool(sum(j1.values()) >= 1)"),
     ("判定 1 の半分ちょうどを認めない", "bool(2 * w(s, \"+1%\", \"0%\") >=", "bool(2 * w(s, \"+1%\", \"0%\") >"),
     ("判定 2 を「どちらか」に", "j2[\"Penmanshiel\"] and j2[\"Kelmarsh\"]", "j2[\"Penmanshiel\"] or j2[\"Kelmarsh\"]"),
     ("判定 2 に Hill も入れる", "bool(j2[\"Penmanshiel\"] and j2[\"Kelmarsh\"])", "bool(all(j2.values()))"),
     ("帯の少ない行も使う", "ok = n >= least", "ok = n >= 1"),
     ("平均曲線の換算で s を抜く", "(1 - 1 / d[f\"曲線_{x:g}\"]) / d[\"s\"]", "(1 - 1 / d[f\"曲線_{x:g}\"])"),
     ("平均曲線の風速を動かさない", "np.interp(w * (1 + d), cv, cp)", "np.interp(w, cv, cp)"),
     ("比例の確かめの倍を抜く", "round(2 * c[\"+0.5%\"] / c[\"+1%\"], 2)", "round(c[\"+0.5%\"] / c[\"+1%\"], 2)"),
     ("またぐ組の閾値を、その組から作る", "np.sqrt((shift(d, 0.0, 0.0) ** 2).mean()))\n    x =", "np.sqrt((shift(d[d[\"b\"].map(crossing)], 0.0, 0.0) ** 2).mean()))\n    x ="),
     ("境目の幅", "1.65 <= c[s] <= 2.05", "1.64 <= c[s] <= 2.05"),
     ("2 割の線を 3 割に", "bool(bent_by(R[s][\"_換算の丸め前%\"]) >= .2)", "bool(bent_by(R[s][\"_換算の丸め前%\"]) >= .3)"),
     ("平均曲線との違いを見ない", "if any(bent.values()) or any(far.values()) else", "if any(bent.values()) else"),
     ("判定 3 を「どれか」に", "bool(all(j3.values()))", "bool(any(j3.values()))"),
     ("判定 3 の線", ">= 50 * HEAVY)", ">= 25 * HEAVY)"),
     ("判定 3 を丸めた値で見る", "bool(R[s][\"_換算の丸め前%\"][\"+1%\"] >=", "bool(round(R[s][\"_換算の丸め前%\"][\"+1%\"], 2) >=")]


def run(job):
    k, (name, a, b), src, test, folder = job
    if src.count(a) != 1:
        return name, f"書き換え先が {src.count(a)} か所"
    p, t = os.path.join(folder, f"m{k}.py"), os.path.join(folder, f"t{k}.py")
    fix = lambda s: s.replace("HERE = os.path.dirname(os.path.abspath(__file__))", f"HERE = {HERE!r}")
    open(p, "w", encoding="utf-8").write(fix(src.replace(a, b)))
    open(t, "w", encoding="utf-8").write(fix(test).replace(f'os.path.join(HERE, "{SRC}")', repr(p)))
    return name, "気づく" if subprocess.run([sys.executable, "-I", t], capture_output=True, text=True).returncode else "見逃す"


def main():
    folder = sys.argv[1]
    if os.listdir(folder):
        sys.exit(f"止める：フォルダが空でない {folder}")
    src, test = (open(os.path.join(HERE, f), encoding="utf-8").read() for f in (SRC, TEST))
    jobs = [(0, ("そのまま（落ちないはず）", "HEAVY, SWITCH = .037", "HEAVY, SWITCH = .037"), src, test, folder)] + [(k, m, src, test, folder) for k, m in enumerate(M, 1)]
    with ThreadPoolExecutor(4) as ex:
        R = list(ex.map(run, jobs))
    for name, r in R:
        print(r, name)
    ok = sum(r == "気づく" for _, r in R[1:])
    print(f"\n{ok}/{len(M)}・そのまま＝{R[0][1]}")
    raise SystemExit(ok != len(M) or R[0][1] != "見逃す")


if __name__ == "__main__":
    main()
