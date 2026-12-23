"""段階 68 の数え直し：193 を使わず、m の表の CSV から、標準ライブラリの繰り返しだけで、判定の JSON と同じ形の値を全部（見分けられる割合・1 基抜き・東なし・物差しの確かめ・参考も）作り直し、共通の部品 `kurabe.py` で構造ごと比べる。
群の顔ぶれ・始まっていない相手は、取り付け日の一覧から別に作る。分け方は、表の「相手」の列から読み、2 つの側が過不足なく分かれているか・全部違うか・0 番が実際の分け方かを見る
「表だけ」でなければ、当てはめを配列から別の書き方でやり直す：**主の判定に使う、本番の実際の分け方の 18 基 × 2 つの窓の全部**・T13 の改修の後の 4 つ・変化の無い年の実際の分け方を基準の年ごとに 2 つ・ほかは種類と窓を変えて 10 個（全部ではない）【直し・Codex round-81。前は 12 個の抜き取りに、主の判定の値が 1 つも入っていなかった】
使い方：.venv/bin/python -I 実験/194_段階68の数え直し.py <変化の無い年の CSV> <本番の CSV> <判定の JSON> <配列2 のフォルダ|表だけ>"""
import csv
import datetime as dt
import importlib.util
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
s_ = importlib.util.spec_from_file_location("kurabe", os.path.join(HERE, "kurabe.py"))
C = importlib.util.module_from_spec(s_)
s_.loader.exec_module(C)
WORKS = {r["Turbine"]: (r["First date of AeroUp works"], r["Last date of AeroUp works"]) for r in csv.DictReader(open(os.path.join(HERE, "..", "参考", "段階14_HillOfTowie", "Hill_of_Towie_AeroUp_install_dates.csv"), encoding="utf-8"))}
DONE = [t for t, (a, b) in sorted(WORKS.items()) if a[:4] == "2022" and b[:4] == "2022"]                      # 2022 年のうちに終わった風車
HALF = [t for t, (a, b) in sorted(WORKS.items()) if b[:4] == "2023" and t not in ("T06", "T16")]
WEST = [[t for t in s if int(t[1:]) < 17] for s in (DONE, HALF)]
WINS = {"2016": ["2017-10", "2018-10"], "2017": ["2018-10", "2019-10"], "2018": ["2019-10", "2020-10"], "2019": ["2020-10", "2021-10"], "2020": ["2021-10"], "2021": ["2022-10", "2023-10"]}
THREE = {"T05": "07-23", "T02": "07-29", "T01": "08-02"}
GAP = "窓 1 − 窓 2"
mean = lambda v: math.fsum(v) / len(v)


def stop(*a):
    raise SystemExit("止める：" + " ".join(map(str, a)))


def book(path, years, threes, many):
    """{(種類, 分け方, 組, 窓, i): (相手の集まり, 基準の行, 窓の行, m, 相手の並び)}。期待する行と過不足なく 1 つずつか・分け方が正しいかを見る"""
    out = {}
    for r in csv.DictReader(open(path, encoding="utf-8")):
        k = (r["種類"], r["分け方"], r["組"], r["窓"], r["i"])
        m = float(r["m"]) if r["m"] else None
        if k in out or (m is None and k[0] != "早い 3 基") or (m is not None and not math.isfinite(m)):
            stop("行が重なっているか、値が無い", k)
        out[k] = (frozenset(r["相手"].split()), int(r["基準の行"]), int(r["窓の行"]), m, r["相手"].split())      # 最後＝当てはめの列の並び（木の分かれ方が変わりうるので、やり直す時に使う）
    want, S = {}, {}
    for kind, (a, b) in (("群", (DONE, HALF)), ("東なし", WEST)):
        for y in years:
            found = []
            for n in range(many):
                big = {t for t in a + b if len(out.get((kind, str(n), y, WINS[y][0], t), (()),)[0]) == len(b)}
                found.append((frozenset(big), frozenset(set(a + b) - big)))
                for w in WINS[y]:
                    want |= {(kind, str(n), y, w, t): found[-1][1] if t in big else found[-1][0] for t in a + b}
            if found[0] != (frozenset(a), frozenset(b)) or len(set(found)) != many or any(len(x) != len(a) for x, _ in found) or S.setdefault(kind, found) != found:
                stop("分け方が違う", kind, y)
    for y in years:
        for w in WINS[y] if y == "2021" else ():
            for t in DONE + HALF:
                a, b = (frozenset(set(s) - {t}) for s in (DONE, HALF))
                want |= {("抜き", t, y, w, u): b if u in a else a for u in a | b}
    if "2020" in years:
        want |= {("T13", k, y, w, "T13"): frozenset(s) for y in years for w in WINS[y] for k, s in (("A", DONE), ("B", HALF))}
    for t, d in THREE.items():
        end = dt.date.fromisoformat("2022-" + d) + dt.timedelta(30)
        far = frozenset(j for j, (a, _) in WORKS.items() if j not in (t, "T13") and dt.date.fromisoformat(a) >= end)
        want |= {("早い 3 基", "0", str(y - 1), str(y), t): far for y in threes}
    bad = [k for k in set(out) | set(want) if k not in out or k not in want or out[k][0] != want[k]]
    if bad:
        stop("行か相手の顔ぶれが期待と違う", len(bad), bad[:2])
    return out, S


def point(v, q):
    v = sorted(v)
    k = q * (len(v) - 1)
    f = int(math.floor(k))
    return v[f] + (v[min(f + 1, len(v) - 1)] - v[f]) * (k - f)


def ds(R, S, kind, y):
    """{窓: 分け方ごとの D}"""
    W = {w: [(mean([R[kind, str(n), y, w, t][3] for t in a]) - mean([R[kind, str(n), y, w, t][3] for t in b])) / 2 for n, (a, b) in enumerate(S[kind])] for w in WINS[y]}
    if len(WINS[y]) == 2:
        W[GAP] = [p - q for p, q in zip(*W.values())]
    return W


def tell(D):
    return {"D %": 100 * D[0], "片側 p": sum(x >= D[0] - 1e-12 for x in D) / len(D), "入れ替えた時の 95% 点 %": 100 * point(D, .95)}


def reach(S, *Ds):
    """本当に差 d がある時に、Ds の全部で片側 p が 0.05 以下になる割合。t を本当の A とすると、e の D に d ×（e の 2 つの側にいる本当の A の割合の差）が足される"""
    out = {}
    for name, d in (("1%", .01), ("1.5%", .015), ("2%", .02), ("3%", .03)):
        hit = 0
        for t, (a, _) in enumerate(S):
            add = [d * (len(a & p) / len(p) - len(a & q) / len(q)) for p, q in S]
            hit += all(sum(x + u >= D[t] + d - 1e-12 for x, u in zip(D, add)) <= .05 * len(S) + 1e-9 for D in Ds)
        out[name] = hit / len(S)
    return out


yes = lambda v: (lambda x, y: [x, y, x and y])(v[0]["片側 p"] <= .05, v[2]["片側 p"] <= .05)


def three(R):
    out = {}
    for t in sorted(THREE):
        for k in sorted(k for k in R if k[0] == "早い 3 基" and k[4] == t):
            r = R[k]
            out.setdefault(t, {})[k[3]] = {"上がり %": None if r[3] is None else 100 * r[3], "相手": " ".join(sorted(r[0])), "窓の行": r[2]}
    return out


def refit(books, folder):
    """当てはめを、配列からやり直す"""
    import numpy as np
    from sklearn.ensemble import HistGradientBoostingRegressor
    z = [np.load(os.path.join(folder, f"{y}.npz")) for y in range(2016, 2025)]
    ok, p, yaw = (np.concatenate([v[k] for v in z]) for k in ("ok", "power", "yaw"))
    s = importlib.util.spec_from_file_location("hs", os.path.join(HERE, "hot_suitei.py"))
    H = importlib.util.module_from_spec(s)
    s.loader.exec_module(H)
    d = H.farm_direction(yaw, ok)
    day = np.datetime64("2016-01-01") + np.arange(len(ok)) // 144
    for t in DONE:                                                        # 済んだ群の、作業の最初の日から最後の日まで
        ok[(day >= np.datetime64(WORKS[t][0])) & (day <= np.datetime64(WORKS[t][1])), int(t[1:]) - 1] = False
    month = lambda a, n: (day >= np.datetime64(a, "D")) & (day < (np.datetime64(a[:7], "M") + n).astype("datetime64[D]"))
    bad, n = [], 0
    for R, picks in books:
        for k in picks:
            kind, _, y, w, i = k
            J = [int(t[1:]) - 1 for t in R[k][4]]
            base = month(f"{y}-07-01", 12)
            win = month(w + "-01", 5) if kind != "早い 3 基" else (day >= np.datetime64(f"{w}-{THREE[i]}")) & (day < np.datetime64(f"{w}-{THREE[i]}") + 30)
            src = np.where(ok, p, np.nan)[:, J]
            use = ok[:, int(i[1:]) - 1] & np.isfinite(d) & (2 * np.isfinite(src).sum(1) >= len(J))
            f = lambda m: (np.column_stack([src[m], np.sin(np.deg2rad(d[m])), np.cos(np.deg2rad(d[m])), np.nanmedian(src[m], 1)]), p[m, int(i[1:]) - 1].astype(float))
            (x, v), (u, e) = f(use & base), f(use & win)
            g = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0).fit(x, v).predict(u)
            b, c = C.compare(list(R[k][1:4]), [len(v), len(e), float(e.sum() / g.sum() - 1) if len(e) >= 400 else None], 1e-7, f"当てはめ {k}")
            bad, n = bad + b, n + c
    return bad, n


def main():
    null, real, out, folder = sys.argv[1:5]
    (N, SN), (R, SR) = book(null, ["2016", "2017", "2018", "2019", "2020"], range(2017, 2022), 100), book(real, ["2021"], [2022], 200)
    mine = {"変化の無い年": {y: {kind: {w: {**tell(D), "見分けられる割合": reach(SN[kind], D)} for w, D in ds(N, SN, kind, y).items()} for kind in ("群", "東なし")} for y in ("2016", "2017", "2018", "2019", "2020")}}
    mine["変化の無い年：判定 1・2 が両方「はい」になる割合"] = {y: {kind: (lambda W: reach(SN[kind], W[WINS[y][0]], W[GAP]))(ds(N, SN, kind, y)) for kind in ("群", "東なし")} for y in ("2016", "2017", "2018", "2019")}
    mine["物差しの確かめ：T13 の上がり %（窓 2021-10 が改修の後・ほかは変化の無い年）"] = {f"基準 {y}-07・窓 {w}": {f"相手が群 {k}": 100 * N["T13", k, y, w, "T13"][3] for k in "AB"} for y in WINS if y != "2021" for w in WINS[y]}
    W, E = ds(R, SR, "群", "2021"), [tell(D) for D in ds(R, SR, "東なし", "2021").values()]
    v, pair = [tell(D) for D in W.values()], WINS["2021"]
    drop = {}
    for t in DONE + HALF:
        x = [(mean([R["抜き", t, "2021", w, u][3] for u in DONE if u != t]) - mean([R["抜き", t, "2021", w, u][3] for u in HALF if u != t])) / 2 for w in pair]
        x.append(x[0] - x[1])
        drop[t] = {"D %": [100 * q for q in x], "片側 p": [(1 + sum(q >= u - 1e-12 for q in D[1:])) / len(D) for u, D in zip(x, W.values())]}
    mine["本番"] = {**dict(zip(W, v)), "風車ごとの m %（相手はもう片方の群）": {w: {t: 100 * R["群", "0", "2021", w, t][3] for t in DONE + HALF} for w in pair}, "風車ごとの窓の行": {w: {t: R["群", "0", "2021", w, t][2] for t in DONE + HALF} for w in pair}, "1 基抜き（窓 1・窓 2・差）": drop}
    a = yes(v)
    flips = [[t for t in sorted(drop) if (drop[t]["片側 p"][k] <= .05) != (v[k]["片側 p"] <= .05)] for k in (0, 2)]
    was = mine["変化の無い年"]
    line = [max(was[y]["群"][WINS[y][0]]["D %"] for y in was), max(was[y]["群"][GAP]["D %"] for y in was if GAP in was[y]["群"])]
    tag = [bool(flips[0] or flips[1]), not yes(E)[2], v[0]["D %"] <= line[0] or v[2]["D %"] <= line[1]]
    mine["判定"] = {"見えた（1・2 とも「はい」で、札が 1 つも付かない）": a[2] and tag == [False, False, False], "札が付くか（①1 基・②東なし・③変化の無い年の幅）": tag, "_札 ③ の線（窓 1・差の D %）": line, "1. 2022 年の冬、済んだ群 A は、途中の群 B に比べて上がったか（片側 p 0.05 以下）": a[0], "2. B も済んだ 2023 年の冬に、その差は縮んだか（同）": a[1], "_両方（改修の時期と合う形）": a[2], "_境目（1・2）": [.03 <= v[k]["片側 p"] <= .10 for k in (0, 2)],
                    "_1 基抜きで答えが変わる風車（1・2）": flips, "_東の 5 基を数えない時": {"答え（1・2・両方）": yes(E), **dict(zip(W, E))}}
    mine["参考：作業が始まっていない相手だけで見込んだ 3 基（30 日）"] = {"変化の無い年": three(N), "本番": three(R)}
    bad, n = C.compare(json.load(open(out, encoding="utf-8")), mine, 1e-9)
    if folder != "表だけ":
        some = lambda Q, kind, m: (lambda v: [v[(2 * t + 1) * len(v) // (2 * m)] for t in range(m)])(sorted(k for k in Q if k[0] == kind and Q[k][3] is not None))
        real0 = sorted(k for k in R if k[:2] == ("群", "0"))
        null0 = [k for y in ("2016", "2017", "2018", "2019", "2020") for k in (lambda v: [v[len(v) // 5], v[-1 - len(v) // 7]])(sorted(k for k in N if k[:3] == ("群", "0", y)))]
        x, c = refit([(N, null0 + [k for k in sorted(N) if k[0] == "T13" and k[3] == "2021-10"] + some(N, "群", 2) + some(N, "東なし", 2) + some(N, "早い 3 基", 1)), (R, real0 + some(R, "東なし", 2) + some(R, "抜き", 2) + some(R, "早い 3 基", 1))], folder)
        bad, n = bad + x, n + c
    print(f"数え直し：{n - len(bad)}/{n} が同じ", bad[:6])
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main()
