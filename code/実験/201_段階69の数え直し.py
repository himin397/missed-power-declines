"""段階 69 の数え直し：200 を使わず、行の表の CSV から、判定の JSON と同じ形の値を全部作り直し、共通の部品 `kurabe.py` で構造ごと比べる。2 通り行う：
  同じ乱数：200 と同じ決まり（乱数の種 69・4,999 回の入れ替え・4,000 回の日の引き直し）で札と日を引き、別の式で出す。**答え・境目・札・p・SD・幅の全部を 1e-9 で比べる**
  別の乱数：別の種・別の式。片側 p は、その p の時の 5,000 回どうしの差の 5 倍の幅・SD は 0.15 ポイントか 6%・幅は 0.6 ポイントか 8% までを乱数の違いとする。**答え 1・2 が変わった時は、線の近くでも「違う」と数える**（取り決めの 6 節）。境目・札が変わった時は、JSON に合わせずに書き出し、線から遠ければ「違う」と数える
組・しきい・役割・足りる行と日の線は、設定表と取り決めから別に書く
「表だけ」でなければ、配列と設定表から、入・切、切り替わった直後の印、続きの番号、命令、風向き、助ける相手、離れ、記録の印を**全部の時刻**で別に作って照らし、見込みを 21 基の全部（主の相手と、補助の 3 基の相手の両方）でやり直す
使い方：.venv/bin/python -I 実験/201_段階69の数え直し.py <行の CSV> <判定の JSON> 表だけ ／ … <行の CSV> <判定の JSON> <配列2 のフォルダ> <2026 年の配列のフォルダ>（本番か 1 月。どちらかは行の日付で見分ける）
【2026-12-20・Codex round-82 の重大 2 件の後に書き直した。前は、直後の印と続きの番号を表のまま使い、札の違いを JSON の側にそろえていた】"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import csv
import importlib.util
import json
import math
import re
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def part(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


C = part("kurabe", "kurabe.py")
SET = os.path.join(HERE, "..", "参考", "段階14_HillOfTowie", "入り切りの設定")
ALL = [f"T{k:02d}" for k in range(1, 22)]
PUSH, HELP, CALM, REST = SIDE = ("ずらす側", "助けられる側", "制御を受けない相手", "組に出ないが制御を受ける")
NEVER = ["T01", "T06", "T09", "T13", "T17", "T18", "T20"]                 # 制御を受けない相手（本番）。1 月は T17・T18 を入れない
PLAIN = ["T01", "T13", "T18"]                                             # 公開元が相手に使っている 3 基
OWN = ("風車", "学んだ行", "実際", "見込み", "相手か", "見込み3", "同じ")                    # 風車ごとの列（残りは、同じ時刻なら同じ）
ASK = ("1. 向きをずらした風車は、出力が下がったと見えるか（片側 p 0.05 以下）", "2. 助けられる側の風車は、出力が上がったと見えるか（同）", "_判定に足りる行と日があるか（1・2）", "_境目（1・2。p 0.03〜0.10）",
       "札（①1 を、風車 1 基抜きで失う・②2 を、同・③制御を受けない相手でも入と切が違う〔両側 p 0.05 以下〕・④1 の p は 0.05 以下なのに日の幅が 0 をまたぐ・⑤2 で、同）", "_行の無い組")
BAND = "95% の幅 %（日の引き直し）"


cell = lambda s: float(s) if s else math.nan                              # 空欄（値の無い 10 分）は NaN。大小の比べは、どれも偽になる
plain = lambda x: float(x) if math.isfinite(x) else None


def plan():
    """{(a, b): [命令が 5 度以上になる風向き]}"""
    out = defaultdict(list)
    for r in csv.DictReader(open(os.path.join(SET, "wake-steering-lookup.csv"), encoding="utf-8")):
        if abs(float(r["yaw_offset_degrees"])) >= 5:
            out[r["device_name"], r["dependent_device_name"]].append(int(r["wind_direction_degrees"]))
    return dict(sorted(out.items()))


def january(com):
    return min(v["時"] for v in com.values()).startswith("2026-01")


def steady(com):
    """その表の期間の相手。1 月の表は T17・T18 だけを除いて作った（T20 も 1 月は制御を受けていたのに残っていた＝Codex round-82。T20 も除いた 1 月は `実験/205`）"""
    return [t for t in NEVER if t not in ("T17", "T18")] if january(com) else NEVER


def table(path):
    """{(番号, 風車): (実際, 見込み, 見込み3 か None, 自分の入・切の記録が発電所と同じか)}・{番号: 共通の列}・{風車: 学んだ行}"""
    R, com, learnt, mark = {}, {}, {}, {}
    for r in csv.DictReader(open(path, encoding="utf-8")):
        k = int(r["番号"]), r["風車"]
        if k in R:
            raise SystemExit(f"止める：行が重なっている {k}")
        v = float(r["実際"]), float(r["見込み"]), float(r["見込み3"]) if r["見込み3"] else None, int(r["同じ"])
        if not all(x is None or math.isfinite(x) for x in v):
            raise SystemExit(f"止める：値の無い行 {k}")
        R[k] = v
        same = {c: r[c] for c in r if c not in OWN}
        if com.setdefault(k[0], same) != same or learnt.setdefault(k[1], r["学んだ行"]) != r["学んだ行"] or mark.setdefault(k[1], r["相手か"]) != r["相手か"]:
            raise SystemExit(f"止める：同じ時刻か同じ風車の、共通の列が違う {k}")
    if {t for t, v in mark.items() if v == "1"} != set(steady(com)):
        raise SystemExit("止める：相手の印が、制御を受けない風車と合わない")
    return R, com, learnt


def sums(rows):
    """[(入か, 100 分の組, 日, 実際, 見込み)…] → (組ごと, 日ごと) の 4 つの合計"""
    out = []
    for col in (1, 2):
        d = defaultdict(lambda: [0.0] * 4)
        for r in rows:
            j = 0 if r[0] else 2
            d[r[col]][j] += r[3]
            d[r[col]][j + 1] += r[4]
        out.append(np.array([d[k] for k in sorted(d)]))
    return out


quot = lambda s: s[..., 0] / s[..., 1] * s[..., 3] / s[..., 2] - 1


class Same:
    """200 と同じ決まりで引く札と日：札は種 69 の 0・1 の表（行＝回・列＝100 分の組の番号）を全部の比べで共通に使い、日は比べるたびに種 69 から引き直す"""
    def __init__(self, n):
        self.table = np.random.default_rng(69).integers(0, 2, (4999, n))

    def signs(self, groups):
        return 1 - 2 * self.table[:, groups]

    def days(self):
        return np.random.default_rng(69)


class Other:
    """別の種・別の引き方"""
    def __init__(self, seed):
        self.g = np.random.default_rng(seed)

    def signs(self, groups):
        return self.g.choice([-1, 1], (4999, len(groups)))

    def days(self):
        return self.g


def look(rows, sign, g, wide=False):
    if not rows:
        return {"行（入・切）": [0, 0], "100 分の組": 0, "日": 0, "D %": None, "片側 p": None, "入れ替えた時の SD %": None, **({BAND: None} if wide else {})}
    U, days = sums(rows)
    on = sum(r[0] for r in rows)
    with np.errstate(divide="ignore", invalid="ignore"):
        d0 = float(quot(U.sum(0)))
        s = g.signs(sorted({r[1] for r in rows}))                         # ＋1 はそのまま・−1 は入れ替え。合計＝(和 ± 差) ÷ 2
        both, diff = U[:, :2] + U[:, 2:], U[:, :2] - U[:, 2:]
        a = (both.sum(0) + s @ diff) / 2
        D = quot(np.concatenate([a, both.sum(0) - a], 1))
        D = D[np.isfinite(D)]
        e = g.days()
        w = quot(np.array([days[e.integers(0, len(days), len(days))].sum(0) for _ in range(4000)])) if wide else None
    ok = math.isfinite(d0)
    hit = (np.abs(D) >= abs(d0) - 1e-12) if sign == 0 else sign * D >= sign * d0 - 1e-12
    out = {"行（入・切）": [on, len(rows) - on], "100 分の組": len(U), "日": len(days), "D %": 100 * d0 if ok else None, "片側 p": (1 + float(hit.sum())) / (1 + len(D)) if ok else None, "入れ替えた時の SD %": 100 * float(D.std())}
    if wide:
        w = np.sort(w[np.isfinite(w)])
        out[BAND] = [100 * float(np.interp(q * (len(w) - 1), np.arange(len(w)), w)) for q in (.025, .975)]
    return out


def rebuild(R, com, g):
    every = plan()
    P = {p: w for p, w in every.items() if any(abs(cell(v[f"命令_{p[0]}"])) >= 5 for v in com.values())}
    pushed, helped, calm = {a for a, _ in P}, {b for _, b in P}, steady(com)
    neither = [t for t in ALL if t not in pushed | helped]
    raw, solo, by = {s: [] for s in SIDE}, {s: defaultdict(list) for s in SIDE}, {s: defaultdict(list) for s in SIDE}
    angle, when = [], set()
    make = lambda n, t: (float(com[n]["入"]) == 1, int(com[n]["続き"]) // 2, com[n]["時"][:10], *R[n, t])                  # 最後の 2 つ（見込み3・記録の印）は、合計には使わない
    good = lambda n, t: (n, t) in R and R[n, t][1] >= 100 and R[n, t][3] == 1
    live = [n for n, v in com.items() if v["直後"] == "0" and v["入"] and float(v["入"]) in (0, 1)]
    for a, b in P:
        for n in live:
            if not abs(cell(com[n][f"命令_{a}"])) >= 5 or com[n][f"助け_{a}"] != b or com[n][f"同じ_{a}"] != "1" or not cell(com[n][f"離れ_{a}"]) <= 10:
                continue
            for s, t in ((PUSH, a), (HELP, b)):
                if good(n, t):
                    r = make(n, t)
                    raw[s].append(r)
                    by[s][f"{a}→{b}"].append(r)
                    solo[s][t].append(r)
                    if s == PUSH and r[0]:
                        angle.append((t, float(com[n][f"命令_{a}"]), r[4]))
            if any(good(n, t) for t in ALL):
                when.add(n)
    for s, who in ((CALM, [t for t in neither if t in calm]), (REST, [t for t in neither if t not in calm])):
        raw[s] = [make(n, t) for n in sorted(when) for t in who if good(n, t)]
    sign = dict(zip(SIDE, (-1, 1, 0, 0)))
    main = {s: look(raw[s], sign[s], g, True) for s in SIDE}
    less = lambda v: v["片側 p"] is not None and v["片側 p"] <= .05
    over = lambda v: less(v) and v[BAND][0] <= 0 <= v[BAND][1]
    enough = [sum(main[s]["行（入・切）"]) >= 400 and main[s]["日"] >= 15 for s in (PUSH, HELP)]
    without = {s: {t: look([r for u in solo[s] if u != t for r in solo[s][u]], sign[s], g) for t in sorted(solo[s])} for s in (PUSH, HELP)}
    other = {"見込みを使わない（実際の出力だけ）": lambda rows: [(*r[:4], 1.0) for r in rows], "公開元の相手 3 基": lambda rows: [(*r[:4], r[5]) for r in rows if r[5] is not None and r[5] >= 100], "定格より下だけ（見込みが定格の 97% より低い）": lambda rows: [r for r in rows if r[4] < 2231]}

    def hurt(t, k, part=1):
        v = [x for x in angle if t in (None, x[0])]
        return 100 * math.fsum(f * (math.cos(math.radians(part * o)) ** k - 1) for _, o, f in v) / math.fsum(f for *_, f in v) if v else None
    still = defaultdict(list)
    for n in live:
        if all(abs(cell(com[n][f"命令_{t}"])) < 1e-9 for t in ALL if t not in calm and t != "T07"):
            for t in ALL:
                if good(n, t):
                    still[t].append(make(n, t))
    S = {t: (lambda u: [100 * (u[2] / u[3] - 1), 100 * (u[0] / u[1] * u[3] / u[2] - 1)])(sums(v)[0].sum(0)) for t, v in sorted(still.items())}
    odd = defaultdict(int)
    for (_, t), v in R.items():
        odd[t] += v[3] == 0
    fled = {a: sum(abs(cell(v[f"命令_{a}"])) >= 5 and cell(v[f"離れ_{a}"]) > 10 for v in com.values()) for a in pushed}
    strange = {t: sum(abs(cell(v[f"命令_{t}"])) > 1e-9 for v in com.values()) for t in {*calm, "T07"}}
    quiet = lambda who: look([r for t in who for r in still.get(t, [])], 0, g)
    return {"判定": dict(zip(ASK, (*(less(main[s]) if e else None for s, e in zip((PUSH, HELP), enough)), enough, [main[s]["片側 p"] is not None and .03 <= main[s]["片側 p"] <= .10 for s in (PUSH, HELP)],
                              [not all(less(v) for v in without[PUSH].values()), not all(less(v) for v in without[HELP].values()), less(main[CALM]), over(main[PUSH]), over(main[HELP])], [f"{a}→{b}" for a, b in every if not by[PUSH].get(f"{a}→{b}") and not by[HELP].get(f"{a}→{b}")]), strict=True)),
            "側ごと": main, "組ごと": {s: {p: look(v, sign[s], g) for p, v in by[s].items()} for s in (PUSH, HELP)}, "ずらす風車ごと": {t: look(v, -1, g) for t, v in solo[PUSH].items()}, "1 基抜き": without,
            "補助（先に決めた）": {n: {s: look(f(raw[s]), sign[s], g) for s in (PUSH, HELP)} for n, f in other.items()},
            "命令の無い時の入と切の差（向きの自動の合わせだけ・両側 p）": {"ずらす側の風車": quiet(sorted(pushed)), "助けられる側の風車": quiet(sorted(helped)), "制御を受けない相手": quiet(calm), "組に出ないが制御を受ける": quiet([t for t in neither if t not in calm])},
            "ずらした角度から見込む損 %（cos の 1・1.9・3 乗）": {"全部": [hurt(None, k) for k in (1, 1.9, 3)], "全部・命令の 8 割だけ動いた時": [hurt(None, k, .8) for k in (1, 1.9, 3)], **{t: [hurt(t, k) for k in (1, 1.9, 3)] for t in solo[PUSH]}},
            "季節をまたぐ比べ方の揺れ（記述）": {"風車ごと［切だけの、学んだ期間からの動き %・入と切の差 %］": S, "二乗平均の根 %［同］": [math.sqrt(math.fsum(v[k] ** 2 for v in S.values()) / len(S)) for k in (0, 1)]},
            "守りで落とした数": {"入・切の記録が発電所と違った行": {t: v for t, v in odd.items() if v}, "命令が、設定表の風向きから 10 度より離れていた 10 分": fled, "制御を受けないはずの風車に、命令の出ていた 10 分": strange}}


def chance(where, a, b):
    """乱数の違いとして許すか"""
    if not (isinstance(a, float) and isinstance(b, float)):
        return False
    last = where.split("／")[-1]
    if last == "片側 p":                                                 # 別の乱数の時だけ使う
        return 0 <= a <= 1 and abs(a - b) <= 5 * math.sqrt(2 * max(b * (1 - b), 1e-4) / 5000) + .001
    return abs(a - b) <= (max(.15, .06 * abs(a)) if last == "入れ替えた時の SD %" else max(.6, .08 * abs(a)) if last.startswith(BAND) else 0)


def moved(J, other):
    """別の乱数で、答え・境目・札が変わった所。答え 1・2 は、いつも違いに数える。境目と札は、線の近く（p が線から 0.01 の中・幅の端が 0 から 0.3 ポイントの中）なら書き出すだけ、遠ければ違いに数える"""
    near = lambda v, lines: v["片側 p"] is not None and min(abs(v["片側 p"] - x) for x in lines) < .01
    M, note, bad = J["側ごと"], [], []
    edge = lambda s: near(M[s], (.05,)) or (M[s][BAND] is not None and min(map(abs, M[s][BAND])) < .3)
    out = lambda s: any(near(v, (.05,)) for v in J["1 基抜き"][s].values())
    can = {(0, None): False, (1, None): False, (3, 0): near(M[PUSH], (.03, .10)), (3, 1): near(M[HELP], (.03, .10)), (4, 0): out(PUSH), (4, 1): out(HELP), (4, 2): near(M[CALM], (.05,)), (4, 3): edge(PUSH), (4, 4): edge(HELP)}
    for (q, k), ok in can.items():
        a, b = J["判定"][ASK[q]], other["判定"][ASK[q]]
        a, b = (a, b) if k is None else (a[k], b[k])
        if a != b:
            (note if ok else bad).append((f"別の乱数／{ASK[q][:12]}" + ("" if k is None else f"［{k}］"), a, b))
    return note, bad


def refit(R, com, learnt, old, new):
    """見込みを 21 基の全部についてやり直す。使う行・入り切り・命令・風向き・助ける相手も、配列と設定表から別に作って、表と比べる"""
    from sklearn.ensemble import HistGradientBoostingRegressor
    calm = steady(com)
    first, files = (np.datetime64("2026-01-07T13:00"), ["01"]) if january(com) else (np.datetime64("2026-02-04T00:00"), ["02", "03", "04"])
    z = [np.load(os.path.join(old, "2025.npz"))] + [np.load(os.path.join(new, f"2026-{m}.npz")) for m in files]
    p, ok, yaw = (np.concatenate([v[k] for v in z]) for k in ("power", "ok", "yaw"))
    n25, step = len(z[0]["ok"]), np.timedelta64(10, "m")
    t = np.concatenate([np.datetime64("2025-01-01T00:00") + np.arange(n25) * step, np.datetime64(f"2026-{files[0]}-01T00:00") + np.arange(len(ok) - n25) * step])
    fix = defaultdict(list)
    for w, a, c in re.findall(r"'(T\d\d)', (\S+ \S+), (-?[\d.]+)\]", open(os.path.join(SET, "HOT_DY_Design_northing.yaml"), encoding="utf-8").read()):
        fix[w].append((a.replace(" ", "T"), float(c)))
    eight = [ALL.index(w) for w in sorted({*calm, "T07"})]                # 風向きを作る風車：制御を受けない相手と T07
    ang = np.array(yaw, float)
    for k, w in enumerate(ALL):
        for a, c in sorted(fix[w]):
            m = t >= np.datetime64(a)
            ang[m, k] = np.mod(yaw[m, k] + c, 360)
    d = part("hs", "hot_suitei.py").farm_direction(ang[:, eight], ok[:, eight]).round(6)
    a, b = np.searchsorted(t, first), len(t)
    learn = np.arange(np.searchsorted(t, np.datetime64("2025-10-28T00:00")))
    raw_on, off = (np.concatenate([v[k] for v in z[1:]])[a - n25:] for k in ("on", "offset"))
    mid = {q: math.degrees(math.atan2(math.fsum(math.sin(math.radians(x)) for x in w), math.fsum(math.cos(math.radians(x)) for x in w))) % 360 for q, w in plan().items()}
    bad, n, starts, wide = [], 0, {u for u, _ in mid}, defaultdict(set)
    for (q, _), w in plan().items():
        wide[q] |= set(w)
    c = np.where(raw_on >= .99, 1, np.where(raw_on <= .01, 0, -1))        # 1＝入・0＝切・−1＝分からない
    state = [1 if list(v).count(1) >= 14 else 0 if list(v).count(0) >= 14 else None for v in c]
    run, first, before, k = [], [], None, -1                              # 続きの番号と、切り替わった直後の印を、発電所の入・切の並びから作る
    for v in state:
        fresh = v is not None and v != before
        k += fresh
        run.append(-1 if v is None else k)
        first.append(int(v is None or fresh))
        before = v
    if max(com) >= len(state):
        raise SystemExit("止める：表の時刻が、配列の外に出ている")
    for k, v in com.items():                                              # 共通の列を、全部の時刻で
        there = math.isfinite(d[a + k])
        near = lambda q: min((abs((d[a + k] - m + 180) % 360 - 180), u[1]) for u, m in mid.items() if u[0] == q)[1]
        gone = lambda q: float(np.abs((d[a + k] - np.array(sorted(wide[q])) + 180) % 360 - 180).min())
        x, m = C.compare([v["時"], plain(cell(v["入"])), int(v["続き"]), int(v["直後"]), plain(cell(v["風向き"])), [plain(cell(v[f"命令_{w}"])) for w in ALL], {q: [v[f"助け_{q}"], plain(cell(v[f"離れ_{q}"])), int(v[f"同じ_{q}"])] for q in starts}],
                         [str(t[a + k])[:16], None if state[k] is None else float(state[k]), run[k], first[k], plain(d[a + k]), [plain(x) for x in off[k]], {q: [near(q) if there else "", plain(gone(q)), int(state[k] is not None and c[k][ALL.index(q)] == state[k])] for q in starts}], 1e-6, f"共通の列 {k}")
        bad, n = bad + x, n + m
    off_by = [(f"記録の印 {k} {w}", v[3], int(state[k] is not None and c[k][ALL.index(w)] == state[k])) for (k, w), v in R.items()]
    bad, n = bad + [x for x in off_by if x[1] != x[2]], n + len(R)
    seen = np.where(ok, p, np.nan)

    def fit(w, refs):
        i, J = ALL.index(w), [ALL.index(j) for j in refs if j != w]
        src = seen[:, J]
        use = ok[:, i] & np.isfinite(d) & (2 * np.isfinite(src).sum(1) >= len(J))
        form = lambda k: np.column_stack([src[k], np.sin(np.deg2rad(d[k])), np.cos(np.deg2rad(d[k])), np.nanmedian(src[k], 1)])
        L, W = learn[use[learn]], np.arange(a, b)[use[a:b]]
        f = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0).fit(form(L), p[L, i].astype(float)).predict(form(W))
        return len(L), {int(k - a): (float(p[k, i]), float(v)) for k, v in zip(W, f)}
    for w in ALL:
        (m, big), (_, few) = fit(w, calm), fit(w, PLAIN)
        x, c = C.compare([int(learnt[w]), {str(k): list(v[:3]) for (k, u), v in R.items() if u == w}], [m, {str(k): [*v, few[k][1] if k in few else None] for k, v in big.items()}], 1e-6, f"見込み {w}")
        bad, n = bad + x, n + c
    return bad, n


def main():
    path, out, *rest = sys.argv[1:]
    R, com, learnt = table(path)
    J = json.load(open(out, encoding="utf-8"))
    bad, n = C.compare(J, rebuild(R, com, Same(max(int(v["続き"]) for v in com.values()) // 2 + 1)))
    other, note = rebuild(R, com, Other(1)), []
    if not bad:                                                           # 同じ乱数で全部そろった時だけ、別の乱数でも見る
        x, m = C.compare({k: v for k, v in J.items() if k != "判定"}, {k: v for k, v in other.items() if k != "判定"}, where="別の乱数")
        note, y = moved(J, other)
        bad, n = [v for v in x if not chance(*v)] + y, n + m
    if rest != ["表だけ"]:
        x, c = refit(R, com, learnt, *rest)
        bad, n = bad + x, n + c
    print(f"数え直し：{n - len(bad)}/{n} が同じ" + (f"・別の乱数では変わる所 {note}" if note else ""), bad[:6])
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main()
