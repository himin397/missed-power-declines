"""201 の試験：1 月（調整用）の表と JSON で、①数え直しが通るか ②行の表と JSON を壊した写しに、どれも気づくか。確かめに残した 2〜4 月は使わない。
③計算の側と JSON を同時に間違えた写し（切り替わった直後の印・続きの番号・命令・入と切）に、配列からの照合が気づくか【Codex round-82 の重大 1 の壊し方】
使い方：.venv/bin/python -I 実験/test_201_判定の壊れに気づくか.py <1 月の行の CSV> <1 月の JSON> <写しを置く空のフォルダ> <配列2 のフォルダ> <2026 年の配列のフォルダ>"""
import csv
import importlib.util
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
table, answer, work, *arrays = sys.argv[1:6]
OK = [0, 0]


def check(name, ok):
    OK[0] += bool(ok)
    OK[1] += 1
    print("○" if ok else "×", name, flush=True)


def recount(a, b, full=False):
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "201_段階69の数え直し.py"), a, b, *(arrays if full else ["表だけ"])], capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()[-200:]


rows = list(csv.DictReader(open(table, encoding="utf-8")))
J = json.load(open(answer, encoding="utf-8"))
code, line = recount(table, answer)
check("壊していない表：数え直しが同じ", code == 0)
print("   ", line.split("[")[0])


def spoil(job):
    n, (name, kind, change) = job
    a, b = (os.path.join(work, f"{n}.{k}") for k in ("csv", "json"))
    if kind == "表":
        q = change([dict(r) for r in rows])
        with open(a, "w", encoding="utf-8", newline="") as h:
            w = csv.DictWriter(h, list(rows[0]))
            w.writeheader()
            w.writerows(q)
        b = answer
    else:
        x = json.loads(json.dumps(J))
        change(x)
        json.dump(x, open(b, "w", encoding="utf-8"), ensure_ascii=False)
        a = table
    code, line = recount(a, b)
    return name, code != 0 and "Traceback" not in line


blank = {r["番号"] for r in rows if r["風向き"]}
blank = {min(blank, key=int), max(blank, key=int), next(r["番号"] for r in rows if r["風車"] == "T11" and r["直後"] == "0" and r["入"] == "1.0" and abs(float(r["命令_T11"] or 0)) >= 5)}
gap = os.path.join(work, "空欄.csv")
with open(gap, "w", encoding="utf-8", newline="") as h:
    w = csv.DictWriter(h, list(rows[0]))
    w.writeheader()
    w.writerows({**r, **{c: "" for c in r if c.startswith("命令_")}} if r["番号"] in blank else r for r in rows)
subprocess.run([sys.executable, "-I", os.path.join(HERE, "200_入り切りの試験で見えるか.py"), "判定", gap, gap[:-3] + "json"], capture_output=True, check=True)
code, line = recount(gap, gap[:-3] + "json")
check("命令の値の無い 10 分（3 か所・1 つは組の時）がある表でも、止まらずに数え直しが同じ", code == 0 and json.load(open(gap[:-3] + "json", encoding="utf-8"))["側ごと"]["ずらす側"]["行（入・切）"] != J["側ごと"]["ずらす側"]["行（入・切）"])
used = next(k for k, r in enumerate(rows) if r["風車"] == "T11" and r["直後"] == "0" and r["入"] == "1.0" and abs(float(r["命令_T11"])) >= 5 and float(r["見込み"]) >= 100)
one = lambda c, f: lambda q: [*q[:used], {**q[used], c: f(q[used][c])}, *q[used + 1:]]
every = lambda c, f: lambda q: [{**r, c: f(r[c])} for r in q]
S, Q = "側ごと", list(J["判定"])
few = next(k for k, r in enumerate(rows) if k > used and r["風車"] == "T11" and r["見込み3"] and r["直後"] == "0" and r["入"] in ("1.0", "0.0") and abs(float(r["命令_T11"])) >= 5 and float(r["見込み"]) >= 100)
turn = lambda q, k: lambda j: j["判定"][Q[q]].__setitem__(k, not j["判定"][Q[q]][k])
HURT, QUIET, SUB = "ずらした角度から見込む損 %（cos の 1・1.9・3 乗）", "命令の無い時の入と切の差（向きの自動の合わせだけ・両側 p）", "補助（先に決めた）"
JOBS = [("組の時の 1 行を削る", "表", lambda q: q[:used] + q[used + 1:]), ("1 行を重ねる", "表", lambda q: [*q, q[0]]), ("値の無い行", "表", one("見込み", lambda v: "nan")), ("組の時の 1 行の実際を 1 割上げる", "表", one("実際", lambda v: str(float(v) * 1.1))),
        ("入と切を全部逆に", "表", every("入", lambda v: {"1.0": "0.0", "0.0": "1.0"}.get(v, v))), ("切り替わった直後の印を全部消す", "表", every("直後", lambda v: "0")), ("T11 の命令を全部 0 に", "表", every("命令_T11", lambda v: "0.0")), ("助ける相手を全部替える", "表", every("助け_T11", lambda v: "T12")),
        ("ずらす側の D を 0.01 ずらす", "JSON", lambda j: j[S]["ずらす側"].update({"D %": j[S]["ずらす側"]["D %"] + .01})), ("片側 p を 0.05 ずらす", "JSON", lambda j: j[S]["ずらす側"].update({"片側 p": j[S]["ずらす側"]["片側 p"] + .05})), ("答え 2 を変える", "JSON", lambda j: j["判定"].update({Q[1]: None if j["判定"][Q[1]] else True})),
        *((f"札 {'①②③④⑤'[k]} を逆に", "JSON", turn(4, k)) for k in range(5)), ("行と日が足りる印を逆に", "JSON", turn(2, 0)), ("行の無い組を 1 つ足す", "JSON", lambda j: j["判定"][Q[5]].append("T99→T98")),
        *((f"補助「{n}」の D を 0.01 ずらす", "JSON", lambda j, n=n: j[SUB][n]["ずらす側"].update({"D %": j[SUB][n]["ずらす側"]["D %"] + .01})) for n in J[SUB]), *((f"命令の無い時「{n}」の D を 0.01 ずらす", "JSON", lambda j, n=n: j[QUIET][n].update({"D %": j[QUIET][n]["D %"] + .01})) for n in J[QUIET]),
        ("8 割の時の損をずらす", "JSON", lambda j: j[HURT]["全部・命令の 8 割だけ動いた時"].__setitem__(1, j[HURT]["全部"][1])), ("補助の見込みを 1 行だけ 1 割上げる", "表", lambda q: [*q[:few], {**q[few], "見込み3": str(float(q[few]["見込み3"]) * 1.1)}, *q[few + 1:]]), ("記録の印を、組の時の 1 行だけ消す", "表", lambda q: [*q[:used], {**q[used], "同じ": "0"}, *q[used + 1:]]), ("ずらす風車の記録の印を全部消す", "表", every("同じ_T11", lambda v: "0")), ("命令と風向きの離れを全部 11 度に", "表", every("離れ_T11", lambda v: "11.0")), ("落とした数を 1 つずらす", "JSON", lambda j: j["守りで落とした数"]["制御を受けないはずの風車に、命令の出ていた 10 分"].update({"T01": 5})),
        ("相手の印を 1 基ぶん替える", "表", lambda q: [{**r, "相手か": "1"} if r["風車"] == "T02" else r for r in q]),
        ("幅の端を 0.3 ポイントずらす", "JSON", lambda j: j[S]["ずらす側"]["95% の幅 %（日の引き直し）"].__setitem__(1, j[S]["ずらす側"]["95% の幅 %（日の引き直し）"][1] + .3)), ("片側 p を 0.001 ずらす", "JSON", lambda j: j[S]["助けられる側"].update({"片側 p": j[S]["助けられる側"]["片側 p"] + .001})), ("組を 1 つ落とす", "JSON", lambda j: j["組ごと"]["ずらす側"].popitem()), ("1 基抜きを 1 つ落とす", "JSON", lambda j: j["1 基抜き"]["助けられる側"].popitem()), ("見込む損をずらす", "JSON", lambda j: j["ずらした角度から見込む損 %（cos の 1・1.9・3 乗）"]["全部"].__setitem__(1, -9.0)),
        ("季節の揺れを 1 つずらす", "JSON", lambda j: j["季節をまたぐ比べ方の揺れ（記述）"]["風車ごと［切だけの、学んだ期間からの動き %・入と切の差 %］"]["T01"].__setitem__(0, 9.0)), ("SD を 2 割ずらす", "JSON", lambda j: j[S]["助けられる側"].update({"入れ替えた時の SD %": 1.2 * j[S]["助けられる側"]["入れ替えた時の SD %"]})), ("95% の幅を 2 割ずらす", "JSON", lambda j: j[S]["助けられる側"]["95% の幅 %（日の引き直し）"].__setitem__(1, 1.2 * j[S]["助けられる側"]["95% の幅 %（日の引き直し）"][1]))]


def both(job):
    """表を壊し、その表から 200 で JSON も作り直す（表と JSON は合っている）→ 表だけの照合は通り、配列からの照合が止める"""
    name, change = job
    a = os.path.join(work, f"両方_{name}.csv")
    with open(a, "w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, list(rows[0]))
        w.writeheader()
        w.writerows(change([dict(r) for r in rows]))
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "200_入り切りの試験で見えるか.py"), "判定", a, a[:-3] + "json"], capture_output=True, check=True)
    (c1, _), (c2, line) = recount(a, a[:-3] + "json"), recount(a, a[:-3] + "json", True)
    return name, c1 == 0 and c2 != 0 and "Traceback" not in line


TOGETHER = [("直後の印を全部 0・続きの番号を 10 分ごとに", lambda q: [{**r, "直後": "0", "続き": r["番号"]} for r in q]), ("続きの番号を 1 つずらす", lambda q: [{**r, "続き": str(int(r["続き"]) + 1)} if r["続き"] != "-1" else r for r in q]), ("入と切を逆に", every("入", lambda v: {"1.0": "0.0", "0.0": "1.0"}.get(v, v))), ("T11 の命令を 1 割大きく", every("命令_T11", lambda v: str(1.1 * float(v)) if v else v)),
            ("記録の印を全部 1 に", every("同じ", lambda v: "1")), ("見込みを全部 1% 上げる", every("見込み", lambda v: str(1.01 * float(v))))]
s_ = importlib.util.spec_from_file_location("m201", os.path.join(HERE, "201_段階69の数え直し.py"))
N = importlib.util.module_from_spec(s_)
s_.loader.exec_module(N)
cases = []
for yes, p in ((True, .049), (False, .051)):
    x = json.loads(json.dumps(J))
    x["判定"][Q[0]], x["側ごと"]["ずらす側"]["片側 p"] = yes, p
    x["側ごと"]["ずらす側"]["95% の幅 %（日の引き直し）"] = [-5.0, -1.0]
    cases.append(x)
note, bad = N.moved(*cases)
check("別の乱数で答え 1 が変わった時は、線のすぐ近く（p 0.049 と 0.051）でも「違う」と数える", len(bad) == 1 and "1. " in bad[0][0])
with ThreadPoolExecutor(4) as ex:
    for name, ok in ex.map(spoil, enumerate(JOBS)):
        check("壊れ：" + name, ok)
    if arrays:
        check("壊していない表：配列からの照合と見込みのやり直しまで同じ", recount(table, answer, True)[0] == 0)
        for name, ok in ex.map(both, TOGETHER):
            check("表と JSON を同時に壊す（表だけの照合は通る）：" + name, ok)
print(f"\n{OK[0]}/{OK[1]}")
raise SystemExit(OK[0] != OK[1])
