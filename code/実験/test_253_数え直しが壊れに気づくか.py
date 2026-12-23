"""253 の数え直しが、出力の壊れに気づくか：段階 80 の出力の写しを 1 か所ずつ壊して流し、「違う」で終わることを確かめる。学び直しの所だけは、壊す前の値を返す関数に替える（時間を省くため。学び直しそのものは 253 が本番で行う）。
使い方：.venv/bin/python -I 実験/test_253_数え直しが壊れに気づくか.py <結果/生 のフォルダ> <段階 74 の出力フォルダ> <段階 80 の出力フォルダ> <onset_found.csv> <写しを置く空のフォルダ>
"""
import contextlib
import csv
import importlib.util
import io
import json
import os
import shutil
import sys
from multiprocessing import get_context

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ("窓.csv", "みなし.csv", "面.json", "作り物_率の表.json")


def edit(path, f):
    with open(path, encoding="utf-8") as h:
        R = list(csv.DictReader(h))
    f(R)
    with open(path, "w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, R[0])
        w.writeheader()
        w.writerows(R)


def face(path, f):
    J = json.load(open(path, encoding="utf-8"))
    f(J)
    json.dump(J, open(path, "w", encoding="utf-8"), ensure_ascii=False)


def swap(R):
    """1 行を削って、別の行を写す（件数は変えない）"""
    R[1000] = dict(R[2000])


def ring(R):
    """元から鳴らない風車で、鳴った窓を鳴らないことにする（ずれは変えない）"""
    next(r for r in R if r["鳴る"] == "True")["鳴る"] = "False"


BREAK = {
    "そのまま": lambda d: None,
    "窓.csv：1 行を削って別の行を写す": lambda d: edit(os.path.join(d, "窓.csv"), swap),
    "窓.csv：鳴ったかの印を 1 つ替える": lambda d: edit(os.path.join(d, "窓.csv"), ring),
    "面.json：上限を 0.001 ずらす": lambda d: face(os.path.join(d, "面.json"), lambda J: J["升目"]["3%・91"]["上限"]["陸上 3 か所"].update({"上限（1 基 1 年あたり）": J["升目"]["3%・91"]["上限"]["陸上 3 か所"]["上限（1 基 1 年あたり）"] + .001})),
    "面.json：札を 1 つ替える": lambda d: face(os.path.join(d, "面.json"), lambda J: J["升目"]["3%・365"]["上限"]["4 か所"]["増えた分だけで数えた時の札"].update({"札": "上限"})),
    "面.json：例外を 1 つ消す": lambda d: face(os.path.join(d, "面.json"), lambda J: J["長いほど・大きいほど拾いやすい、の例外"].pop()),
}


def one(job):
    name, args, box = job
    raw, top, out, public = args
    os.makedirs(box)
    for f in FILES:
        shutil.copyfile(os.path.join(out, f), os.path.join(box, f))
    s = importlib.util.spec_from_file_location("m253", os.path.join(HERE, "253_長さと大きさの面の数え直し.py"))
    M = importlib.util.module_from_spec(s)
    s.loader.exec_module(M)
    good = {(r["site"], int(r["i"]), r["日"], int(r["長さ"]), round(100 * float(r["低下"])), r["x"]): float(r["e"]) for f in ("窓.csv", "みなし.csv") for r in M.rows(os.path.join(out, f))}
    M.many = lambda jobs: [good[j[1:]] for j in jobs]
    BREAK[name](box)
    sys.argv = ["253", raw, top, box, public]
    text = io.StringIO()
    try:
        with contextlib.redirect_stdout(text):
            M.main()
        end = 0
    except SystemExit as e:
        end = e.code
    return name, bool(end), text.getvalue().strip().splitlines()[-1:]


def main():
    *args, folder = sys.argv[1:]
    if os.listdir(folder):
        sys.exit("止める：フォルダが空でない")
    with get_context("spawn").Pool(6) as p:
        R = p.map(one, [(n, args, os.path.join(folder, str(k))) for k, n in enumerate(BREAK)], chunksize=1)
    for r in R:
        print(*r)
    ok = [end == (name != "そのまま") for name, end, _ in R]
    print(f"試験 {sum(ok)}/{len(ok)}")
    raise SystemExit(not all(ok))


if __name__ == "__main__":
    main()
