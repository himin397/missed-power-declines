"""216 の変異試験：コードを 1 か所ずつ壊した写しで test_216 を流し、試験が落ちるか（壊れに気づくか）を数える。作り物のデータだけ。元のファイルは変えない。
使い方：.venv/bin/python -I 実験/mutate_216.py <写しを置く空のフォルダ> [流す変異の名前だけ…]"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, TEST = "216_着氷の警報で出力は下がり戻ったか.py", "test_216_着氷の警報で出力は下がり戻ったか.py"
M = [('開けない年の、着氷の日の出力を残す', 'P[shut], run[shut] = np.nan, False', 'pass'),
     ('開けない年の印を残す', 'P[shut], run[shut] = np.nan, False', 'P[shut] = np.nan'),
     ('開いてよい年も消す', 'shut = ice & ~((year >= a) & (year <= b))', 'shut = ice'),
     ('使える行が着氷の日にあっても止めない', 'if (ok & (ice[:, None] | ~m["run"])).any() or ok.shape != run.shape:', 'if ok.shape != run.shape:'),
     ('冬の境', 'winter=year - (mon < 7)', 'winter=year - (mon < 6)'),
     ('寒い月', 'np.isin(mon, (11, 12, 1, 2, 3, 4))', 'np.isin(mon, (10, 11, 12, 1, 2, 3, 4))'),
     ('終わりの無い記録の着氷の日', 'b = a if np.isnat(q)', 'b = a + 1 if np.isnat(q)'),
     ('使えない出来事も使う', 'if not v["使える"] or not a <=', 'if not a <='),
     ('年で絞らない', 'or not a <= int(v["始まり"][:4]) <= b:', 'or False:'),
     ('使えない風車も使う', 'if not w["使える"] or only', 'if only'),
     ('風車で絞らない', 'or only not in (None, G["names"][w["風車"]]):', 'or False:'),
     ('記録のある風車も相手に', 'if p != j and p not in near]', 'if p != j]'),
     ('前の出来事の終わりを見ない', 'before = row(events[q - 1]["終わり"]) + 1 if q else 0', 'before = 0'),
     ('次の出来事の始まりを見ない', 'after = row(events[q + 1]["始まり"]) if q + 1 < len(events) else G["n"]', 'after = G["n"]'),
     ('帯に要る行', 'if q - p >= least else None, float', 'if q - p >= 1 else None, float'),
     ('①：着氷の日を使う', 'if G["ice"][a] or first', 'if first'),
     ('①：出来事のまわりを使う', 'or first - DAY < a + HOUR and a < back + 3 * DAY:', 'or False:'),
     ('①：見込みの大きさをそろえない', 'and abs(f[p:q].mean() / level - 1) <= LEVEL:', 'and True:'),
     ('①：行の数を見ない', 'if q - p >= LAST and abs', 'if q - p >= 1 and abs'),
     ('①：前後の日数', 'LEAST, LAST, NEAR, LEVEL, MANY, STOPS = 3, 4, 60,', 'LEAST, LAST, NEAR, LEVEL, MANY, STOPS = 3, 4, 50,'),
     ('②：着氷の日の停止も使う', 'or G["ice"][a:b + 3 * HOUR].any() or run', 'or run'),
     ('②：止まっていない切れ目も使う', 'or (P[a:b] < .01 * G["rated"]).sum() < HOUR:', 'or False:'),
     ('②：ほかの冬も使う', 'G["winter"][a] != w or not', 'False or not'),
     ('②：寒い月の外も使う', 'or not G["cold"][a] or G', 'or G'),
     ('②：長い停止も使う', 'if not HOUR <= b - a <= 6 * HOUR', 'if not HOUR <= b - a'),
     ('②：見込みの出力が近い順でなく、時刻の順', 'sorted(every, key=lambda x: x[0])', 'list(every)'),
     ('②：大きさの違いの上限を見ない', 'if x[0] <= np.log(TIMES)][:CLOSE]', 'if True][:CLOSE]'),
     ('出来事のある冬も学ぶ', 'np.isin(G["winter"], (w - 1, w + 1))', 'np.isin(G["winter"], (w - 1, w, w + 1))'),
     ('直前の帯が 1 行ずれる', 'B["前 1〜0"] = ratio(k, e, f, t - HOUR, t, LAST)', 'B["前 1〜0"] = ratio(k, e, f, t - HOUR - 3, t - 3, LAST)'),
     ('動き出した後を、警報の時から数える', 'ratio(k, e, f, back + a * HOUR, min(back + b * HOUR, after - CLEAR * HOUR))', 'ratio(k, e, f, t + a * HOUR, min(t + b * HOUR, after - CLEAR * HOUR))'),
     ('前の週を、前の出来事で切らない', 'max(first - 7 * DAY, before + CALM * HOUR if before else 0), first - DAY)', 'first - 7 * DAY, first - DAY)'),
     ('前の出来事の後を空けない', 'before + CALM * HOUR if before else 0', 'before'),
     ('次の出来事の前を空けない', 'min(back + b * HOUR, after - CLEAR * HOUR)', 'min(back + b * HOUR, after)'),
     ('低い 1 時間の後：下から 5% でなく半分', 'np.percentile(h[:, 1], 5)', 'np.percentile(h[:, 1], 50)'),
     ('低い 1 時間の後：止まっていた分を空けない', 'b = a + HOUR + wait', 'b = a + HOUR'),
     ('低い 1 時間の後：着氷の日も使う', 'if not G["ice"][a:b + q * HOUR].any() else None', 'if True else None'),
     ('d2 で、低い 1 時間の後を引かない', 'out["d2"] = B["後 0〜3"][1] - out["低い 1 時間の後"]["0〜3"][1]', 'out["d2"] = B["後 0〜3"][1]'),
     ('印の無い風車：記録の付いた風車も見る', 'rest = [p for p in job[1] if p not in marked[name]]', 'rest = list(job[1])'),
     ('印の無い風車：自分も相手に', '[q for q in rest if q != p], job[2]', 'rest, job[2]'),
     ('印の無い風車：止まっていた分を見ない', 'job[2] + r["止まっていた行"], *job[4:7]', 'job[2], *job[4:7]'),
     ('まとまり：使えない出来事を入れずにつなぐ', 'knots([(v["始まり"], v["終わり"]) for v in events], d)', 'knots([(v["始まり"], v["終わり"]) for v in events if v["使える"]], d)'),
     ('q の向き', '(h <= B["前 1〜0"][1]).sum()', '(h >= B["前 1〜0"][1]).sum()'),
     ('d で、停止の後の値を引かない', 'out["d"] = B["後 0〜3"][1] - out["②の中央値"]', 'out["d"] = B["後 0〜3"][1]'),
     ('r で、前の週を引かない', 'out["r"] = B["後 24〜72"][1] - B["前 7〜1 日"][1]', 'out["r"] = B["後 24〜72"][1] + 1'),
     ('q の線', 'LOW, HALF, EVENTS, KNOTS, BACK, DRAWS = .05,', 'LOW, HALF, EVENTS, KNOTS, BACK, DRAWS = .06,'),
     ('半分の線', 'BACK, DRAWS = .05, .5, 15', 'BACK, DRAWS = .05, .4, 15'),
     ('要る出来事', '.5, 15, 10, 2.0', '.5, 14, 10, 2.0'),
     ('要るまとまり', '.5, 15, 10, 2.0', '.5, 15, 9, 2.0'),
     ('戻りの幅', '15, 10, 2.0, 9999', '15, 10, 4.0, 9999'),
     ('q は、いちばん低い風車で', 'events(rows, "q", np.median)', 'events(rows, "q", np.min)'),
     ('足りなくても答える', 'enough = lambda E, k: k not in drop and len(E) >= EVENTS and len({e[1] for e in E}) >= KNOTS', 'enough = lambda E, k: k not in drop and len(E) > 0'),
     ('記述へ移した問いにも答える', 'enough = lambda E, k: k not in drop and', 'enough = lambda E, k:'),
     ('判定 2 の向き', 'tops = [v["95%"] for v in (d, low)]', 'tops = [v["5%"] for v in (d, low)]'),
     ('判定 2：停止の後との差だけ見る', '"答え": max(tops) < 0 if', '"答え": tops[0] < 0 if'),
     ('判定 2：低い 1 時間の後との差だけ見る', '"答え": max(tops) < 0 if', '"答え": tops[1] < 0 if'),
     ('判定 3：片側だけ見る', '-BACK <= r["5%"] and r["95%"] <= BACK', 'r["95%"] <= BACK'),
     ('まとまり：すぐ前の終わりだけ', 'late = max(late, np.datetime64(e)) if late is not None else np.datetime64(e)', 'late = np.datetime64(e)'),
     ('まとまり：端', 'np.datetime64(s) - late > np', 'np.datetime64(s) - late >= np'),
     ('幅：引き直しの端だけ', '"5%": min(a[0], b[0]) if b else a[0], "95%": max(a[1], b[1]) if b else a[1],', '"5%": a[0], "95%": a[1],'),
     ('幅：t の端だけ', '"5%": min(a[0], b[0]) if b else a[0], "95%": max(a[1], b[1]) if b else a[1],', '"5%": b[0] if b else a[0], "95%": b[1] if b else a[1],'),
     ('幅：14 日の番号を使わない', 'ids = sorted({e[1 + which] for e in E})', 'which = 0; ids = sorted({e[1 + which] for e in E})'),
     ('終え方：戻っていなくても「戻った」', 'else "低い" if not c else', 'else "低い" if c is None else'),
     ('終え方：動き出した後を見ない', 'else "全部" if b else "戻り"]', 'else "全部"]'),
     ('同じ組が 2 度あっても止めない', 'if len({(r["出来事"], r["風車"]) for r in rows}) != len(rows):', 'if False:'),
     ('5 基以下を分けない', 'if r["印の付いた風車"] <= 5', 'if r["印の付いた風車"] <= 50'),
     ('改修の冬を除かない', 'r.get("冬") != 2022', 'r.get("冬") != 1999'),
     ('合計どうし：停止の後の値を掛けない', 'r["帯"]["後 0〜3"][3] * (1 + r["②の中央値"])', 'r["帯"]["後 0〜3"][3]'),
     ('値の無かった理由：②', 'r["帯"]["後 0〜3"][1] is not None and r["d"] is None', 'r["d"] is None'),
     ('冬を抜かない', 'if r.get("冬") != c], k, np.mean)', 'if True], k, np.mean)'),
     ('深い割合の線', 'DEEP = (-.2, -.3, -.4)', 'DEEP = (-.2, -.3, -.9)')]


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
    jobs = [(0, ("そのまま（落ちないはず）", "import json\nimport sys\n", "import json\nimport sys\n"), src, test, folder)] + [(k, v, src, test, folder) for k, v in enumerate(M, 1) if len(sys.argv) < 3 or v[0] in sys.argv[2:]]
    with ThreadPoolExecutor(6) as ex:
        R = list(ex.map(run, jobs))
    for name, r in R:
        print(r, name)
    ok = sum(r == "気づく" for _, r in R[1:])
    print(f"\n{ok}/{len(R) - 1}・そのまま＝{R[0][1]}")
    raise SystemExit(ok != len(R) - 1 or R[0][1] != "見逃す")


if __name__ == "__main__":
    main()
