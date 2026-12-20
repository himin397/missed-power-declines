"""段階 74 の通し稽古と、221（数え直し）が壊れに気づくかの試験。作り物の洋上の発電所（5 基・2008-01〜2015-09）だけを使い、実データは読まない。
元 → いつ → 作る → 解く → 開ける → まとめ → 数え直し を最後まで通し、出力を 1 か所ずつ壊して、数え直しが止まるかを数える。見込みは軽い代わりの式。
使い方：.venv/bin/python -I 実験/test_221_数え直しが壊れに気づくか.py"""
import csv
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stdout

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


K, C, N = load("m219", "219_答えを隠した低下.py"), load("m220", "220_多くても何件か.py"), load("m221", "221_段階74の数え直し.py")
A = K.A
C.A = N.A = A
site = A.SITES["Ama"]
site.update(T=[f"G{k:03d}" for k in range(1, 6)])
for k in ("Hill", "Pen", "Kel"):
    del A.SITES[k], N.PLACE[k]
N.PLACE["Ama"] = (5, *N.PLACE["Ama"][1:])


class Line:
    def __init__(self, x, y):
        self.c = float((x[:, -1] * y).sum() / (x[:, -1] ** 2).sum())

    def predict(self, x):
        return self.c * x[:, -1]


A.M.fit = Line


def straight(f, jobs, folder):
    A.start(folder)
    r = [f(j) for j in jobs]
    return pd.DataFrame([x for v in r for x in (v if isinstance(v, list) else [v])])


A.run = K.run = straight                                           # 並列は使わない（本物の並列は test_218 と、下の「数え直し：並列」で見る）
N.many = lambda jobs: [N.refit(j) for j in jobs]
tmp = tempfile.TemporaryDirectory()
raw, out = os.path.join(tmp.name, "生"), os.path.join(tmp.name, "出力")
os.makedirs(os.path.join(raw, "段階27", "配列"))
n = int((np.datetime64("2015-10-01") - np.datetime64("2008-01-01")).astype(int)) * 144
rg = np.random.default_rng(5)
base = np.clip(1000 + 950 * np.sin(np.arange(n) / 250.0) + rg.normal(0, 120, n), 5, 2000)
drift = 1 + .012 * np.repeat(rg.normal(0, 1, (n // 4320 + 1, 5)), 4320, 0)[:n]          # 30 日ごとに少し動く（閾値とずれを作る）
P = np.clip(base[:, None] * drift * (1 + rg.normal(0, .01, (n, 5))), 5, 2000).astype(np.float32)
USE = rg.random((n, 5)) > .03
for k, v in (("power", P), ("wind", P / 200), ("yaw", np.full((n, 5), 210.0, np.float32)), ("ok_主", USE)):
    np.save(os.path.join(raw, "段階27", "配列", k + ".npy"), v)

# 前の段階の表を、見張りの道具の部品で作る
p, ok, d = A.arrays("Ama", raw)
A.M.G.update(ok=ok, power=p, dir=d, first=np.datetime64("2009-01", "M"), rated=2000.0)
X = [str(np.datetime64("2010-01", "M") + k) for k in range(64)]
pd.DataFrame([{"x": x, "e": r[0], "n": r[1], "turbine": site["T"][i]} for x in X for i in range(5) for r in [A.M.shift(i, [j for j in range(5) if j != i], A.M.rows(x, 6), A.M.rows(np.datetime64(x, "M") - 12, 12))]]).to_csv(os.path.join(raw, "段階27", "急.csv"), index=False)
Y = [(str(np.datetime64("2009-01", "M") + b), g) for g in range(1, 6) for b in range(0, 81 - 12 * (g + 1) + 1, 3)]
pd.DataFrame([{"b": b, "g": g, "e": r[0], "n": r[1], "turbine": site["T"][i]} for b, g in Y for i in range(5) for r in [A.M.shift(i, [j for j in range(5) if j != i], A.M.rows(np.datetime64(b, "M") + 12 * g, 12), A.M.rows(b, 12))]]).to_csv(os.path.join(raw, "段階27", "ゆっくり.csv"), index=False)
M114 = C.load("m114", os.path.join(HERE, "114_定格より下だけの低下.py"))
B = M114.Below({"power": P, "wind": P / 200, "yaw": np.full((n, 5), 210.0, np.float32), "ok": USE}, "2008-01-01", 2000.0)
rd = lambda f: pd.read_csv(os.path.join(raw, "段階27", f)).assign(i=lambda v: v["turbine"].map(site["T"].index))
json.dump({site["name"]: {"1 基の急な低下": M114.quick(rd("急.csv"), 5, site["design"], site["watch"], B), "1 基のゆっくりした低下（g ごと。全部の行・定格より下だけ・その%）": M114.slow(rd("ゆっくり.csv"), "2009-01", B)}}, open(os.path.join(raw, "段階27", "定格より下だけ_直し.json"), "w", encoding="utf-8"), ensure_ascii=False)

box, key, ans = (os.path.join(tmp.name, f) for f in ("問題", "答え.json", "解答.csv"))


def call(main, *a):
    sys.argv = ["x", *a]
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            main()
    except SystemExit as e:
        return (e.code if e.code else 0), buf.getvalue()
    return 0, buf.getvalue()


steps = [("元", lambda: call(A.main, "元", raw, out)), ("いつ", lambda: call(A.main, "いつ", raw, out)), ("作る", lambda: call(K.main, "作る", raw, box, key)), ("解く", lambda: call(K.main, "解く", raw, box, ans)),
         ("開ける", lambda: call(K.main, "開ける", raw, box, out, key, K.digest(key), ans, K.digest(ans), os.path.join(out, "目隠し.json"))), ("まとめ", lambda: call(C.main, raw, out, os.path.join(out, "まとめ.json"))), ("数え直し", lambda: call(N.main, raw, out, key, ans))]
if K.SETS != 4:
    sys.exit("止める：組の数が 4 でない")
import subprocess
R = [("数え直し：並列の子に、関数が渡る", subprocess.run([sys.executable, "-I", os.path.join(HERE, "221_段階74の数え直し.py"), "並列"], capture_output=True, text=True).stdout.strip() == "並列 [1, 4, 9]")]
for name, f in steps:
    code, text = f()
    R.append((f"通し稽古：{name}", code == 0))
    if code:
        print(name, code, text[-3000:])
        break
else:
    print(text.strip().splitlines()[-1])

    def broken(name, path, change):
        """出力を 1 か所壊して数え直しを流し、止まれば「気づく」。終わったら元に戻す"""
        shutil.copy(path, path + ".元")
        if path.endswith(".json"):
            J = json.load(open(path, encoding="utf-8"))
            change(J)
            json.dump(J, open(path, "w", encoding="utf-8"), ensure_ascii=False)
        else:
            with open(path, encoding="utf-8") as f:
                v = list(csv.DictReader(f))
            v = change(v) or v
            with open(path, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, v[0].keys())
                w.writeheader()
                w.writerows(v)
        R.append((name, call(N.main, raw, out, key, ans)[0] != 0))
        shutil.move(path + ".元", path)
    f = {k: os.path.join(out, k) for k in ("元.csv", "いつ.csv", "年どうし.csv", "目隠し.json", "まとめ.json")}
    E1, E2, MAIN_ = "見積もり 1：急な低下", "見積もり 2：ゆっくりした低下", "3 年離れ・いちばん新しい組"
    half = lambda v: next(r for r in v if r["窓"] == "途中")
    late = lambda v: [r for r in v if r["窓"] == "前"]

    def flip(v):
        r = next(r for r in v if r["新しく"] == "True")
        r["新しく"] = "False"

    def add(r, k, x):
        r[k] = str(float(r[k]) + x)
    broken("元：組が欠ける", f["元.csv"], lambda v: v[1:])
    broken("元：1 行を削って別の行を写す", f["元.csv"], lambda v: v[1:] + [v[5]])
    broken("元：見込みがずれる", f["元.csv"], lambda v: [add(r, "見込み", 5000) for r in v] and None)
    broken("いつ：途中の窓のずれ", f["いつ.csv"], lambda v: add(half(v), "e", 1e-6))
    broken("いつ：学び直したずれ（全部）", f["いつ.csv"], lambda v: [add(r, "e", 1e-6) for r in late(v)] and None)
    broken("いつ：拾えた印", f["いつ.csv"], flip)
    broken("いつ：閾値", f["いつ.csv"], lambda v: add(v[0], "閾値", 1e-6))
    broken("いつ：1 行が欠ける", f["いつ.csv"], lambda v: v[:-1])
    broken("いつ：くじの日が 1 つ足りない", f["いつ.csv"], lambda v: [r for r in v if (r["i"], r["日"]) != (v[0]["i"], v[0]["日"])])
    broken("年どうし：閾値", f["年どうし.csv"], lambda v: add(next(r for r in v if r["g"] == "3"), "閾値", 1e-6))
    broken("年どうし：定格より下の割合", f["年どうし.csv"], lambda v: add(next(r for r in v if r["g"] == "3"), "s", 1e-6))
    broken("年どうし：組が欠ける", f["年どうし.csv"], lambda v: [r for k, r in enumerate(v) if k != next(j for j, q in enumerate(v) if q["g"] == "3")])
    broken("目隠し：拾えた数", f["目隠し.json"], lambda J: J.update(拾えた数=J["拾えた数"] + 1))
    broken("目隠し：答え", f["目隠し.json"], lambda J: J.update(答え="いいえ" if J["答え"] == "はい" else "はい"))
    broken("目隠し：1 基だけなら拾えた数", f["目隠し.json"], lambda J: J.update({"1 基だけなら拾えた数": J["1 基だけなら拾えた数"] - 1}))
    broken("目隠し：比", f["目隠し.json"], lambda J: J.update({"比（拾えた ÷ 1 基だけなら拾えた）": J["比（拾えた ÷ 1 基だけなら拾えた）"] * 1.0001}))
    broken("目隠し：一覧の 1 つ", f["目隠し.json"], lambda J: J["一覧"][0].update({"1 基だけなら拾えた": not J["一覧"][0]["1 基だけなら拾えた"]}))
    broken("目隠し：道の照合の違い", f["目隠し.json"], lambda J: J["道の照合（比べた窓・いちばん大きい違い）"].__setitem__(1, 1e-3))
    broken("目隠し：新しく鳴った窓", f["目隠し.json"], lambda J: J.update({"低下を入れていない風車で、新しく鳴った窓": J["低下を入れていない風車で、新しく鳴った窓"] + 1}))
    broken("まとめ：主", f["まとめ.json"], lambda J: J.update({"見積もり 1 の主（1 基 1 年あたりの上限）": J["見積もり 1 の主（1 基 1 年あたりの上限）"] * 1.001}))
    broken("まとめ：見積もり 2 の主", f["まとめ.json"], lambda J: J.update({"見積もり 2 の主（風車の割合の上限・新しい組と古い組の大きい方）": .01}))
    broken("まとめ：警報の数", f["まとめ.json"], lambda J: J[E1]["警報の数（まとめた後）"].update(Ama=99))
    for size in ("2%", "3%", "5%"):
        for c in ("見張れた年数", "①同じ率", "②ばらつく率"):
            broken(f"まとめ：{size} の {c}", f["まとめ.json"], lambda J: J[E1]["低下の大きさごと"][size]["4 か所"].update({c: J[E1]["低下の大きさごと"][size]["4 か所"][c] + 1e-6}))
    broken("まとめ：発電所ごとの欄が欠ける", f["まとめ.json"], lambda J: J[E1]["低下の大きさごと"]["3%"]["発電所ごと"].clear())
    broken("まとめ：見積もり 2 の上限", f["まとめ.json"], lambda J: J[E2][MAIN_]["低下の速さごと"]["年 1%"]["4 か所"].update({"上限（割合）": J[E2][MAIN_]["低下の速さごと"]["年 1%"]["4 か所"]["上限（割合）"] - 1e-6}))
    broken("まとめ：見積もり 2 の見張れている風車", f["まとめ.json"], lambda J: J[E2][MAIN_]["低下の速さごと"]["年 1%"]["見張れている風車"].update(Ama=77))
    broken("まとめ：見積もり 2 の風車の名前", f["まとめ.json"], lambda J: J[E2][MAIN_]["鳴った風車の名前"].append("Ama G999"))
    R.append(("壊していなければ、もう一度通る", call(N.main, raw, out, key, ans)[0] == 0))

for name, v in R:
    print("通過" if v else "失敗", name)
print(f"\n{sum(v for _, v in R)}/{len(R)}")
raise SystemExit(not all(v for _, v in R))
