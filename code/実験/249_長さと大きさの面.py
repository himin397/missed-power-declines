"""段階 80：急な低下の「続く長さ」と「大きさ」を変えた時の、拾えた割合と上限。決まり＝`結果/段階80_続く長さと大きさを変えると上限はどこまで言えるか_取り決め_2026-12-23.md`。
見張りの手順・閾値・警報・くじの日・比は段階 74 のまま（218・220・222 の部品）。変えるのは、入れる低下の長さ L 日と大きさ δ だけ。
- 影響を受ける窓＝6 か月の終わりが始まりの日 τ より後で、学ぶ 12 か月の初めが τ＋L より前の窓。途中＝窓の頭が τ 以前（見込みは元のまま）／前＝窓の頭が低下の中（学び直す）／後＝窓の頭が低下の終わり以後で、学ぶ月にだけ低下が残る
- 元から鳴る風車は、影響を受ける窓の全部。ほかの風車は、低下と重なる窓（途中・前）を早い順に見て、初めて鳴ったら終える。「後」の窓は計算せずに鳴らないとみなし、くじの 400 窓で確かめる
使い方（.venv/bin/python -I 実験/249_長さと大きさの面.py に続けて）：
  計算   <結果/生 のフォルダ> <段階 74 の出力フォルダ> <段階 80 の出力フォルダ>   … 途中/NNNN.csv → 窓.csv（止まっても、同じ命令で続きから）
  みなし <同じ 3 つ>                                                             … みなし.csv（「後」の窓をくじで 400 個）
  全部   <同じ 3 つ>                                                             … 後の窓.csv（みなしの窓が 1 つでも鳴った時だけ使う）
  まとめ <同じ 3 つ>                                                             … 面.json
"""
import importlib.util
import json
import os
import sys
import tempfile
import time
from functools import lru_cache
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


Z = load("m222", os.path.join(HERE, "222_段階74の直し.py"))
A, C = Z.A, Z.C
END, FAR = 0, 10 ** 12                                                      # 長さ 0＝記録の終わりまで続く
LENGTHS, SIZES = (91, 182, 365, END), (.02, .03, .05, .10)
KNOWN = {(L, d) for L in (365, END) for d in (.02, .03, .05)}               # 段階 74 で出ている升目
CHECK = (365, .03)                                                          # 新しいコードでもう一度計算して、公開した答えと照らす升目
CELLS = [c for c in ((L, d) for L in LENGTHS for d in SIZES) if c not in KNOWN] + [CHECK]
DRAW, SEED, CHUNK, WIDE = 400, 80, 5, 1.0
LINE, NEAR = .05, .06                                                      # 札の線と、境目の端
COLS = ["site", "i", "日", "年", "長さ", "低下", "x", "窓", "e", "鳴る"]


# ---------------------------------------------------------------- 窓
def touched(site, tau, L):
    """影響を受ける窓：[(窓の頭, 途中 か 前 か 後)]、早い順"""
    t, out = np.datetime64(tau, "D"), []
    z = t + L if L else np.datetime64("2999-01-01")
    for x in A.windows(site):
        m = np.datetime64(x, "M")
        if A.day(m + A.SPAN) > t and A.day(m - A.LEARN) < z:
            out.append((x, "途中" if A.day(m) <= t else "前" if A.day(m) < z else "後"))
    return out


used = lru_cache(maxsize=24)(A.used.__wrapped__)
WHOLE = {}                                                                  # 学ぶ行も比べる行も全部下がる窓は、始まりの日によらない


def shift(site, i, x, kind, tau, L, drop, f0):
    """低下を入れた時の、窓 x のずれ"""
    at = A.row(site, tau)
    until, rated = at + L * A.DAY if L else FAR, A.SITES[site]["rated"]
    (tl, xl, yl), (te, xe, ye) = used(site, i, x, "学ぶ"), used(site, i, x, "比べる")
    whole = not L and A.row(site, A.day(np.datetime64(x, "M") - A.LEARN)) >= at
    if whole and (site, i, x, drop) in WHOLE:
        return WHOLE[site, i, x, drop]
    f = f0
    if kind != "途中":
        if min(len(yl), len(ye)) < A.M.MIN_ROWS:
            return np.nan
        has = np.isfinite(xl).any(0)
        f = float(A.M.fit(xl[:, has], Z.lowered(yl, tl, at, until, rated, drop)).predict(xe[:, has]).sum())
    e = float(Z.lowered(ye, te, at, until, rated, drop).sum()) / f - 1.0 if f > 0 else np.nan
    if whole:
        WHOLE[site, i, x, drop] = e
    return e


def begin(folder):
    A.start(folder)
    used.cache_clear()
    WHOLE.clear()


def scan(job):
    """(番, 出力の CSV, site, i, [(くじの日, 年)], 升目, {窓: 元の見込み}, 閾値, 元から鳴るか) → 窓ごとのずれを書く"""
    if job is None:                                                         # 並列の確かめだけ
        return "scan"
    n, path, site, i, taus, cells, f0, lim, ring = job
    rows = []
    for tau, w in taus:
        for L, d in cells:
            for x, kind in touched(site, tau, L):
                if kind == "後" and not ring:
                    continue
                e = shift(site, i, x, kind, tau, L, d, f0[x])
                rows.append((site, i, tau, w, L, d, x, kind, e, bool(e < -lim)))
                if not ring and e < -lim:
                    break
    pd.DataFrame(rows, columns=COLS).to_csv(path + ".書きかけ", index=False)
    os.replace(path + ".書きかけ", path)
    return n


def single(job):
    """(site, i, くじの日, 長さ, 低下, 窓, 窓の種類, 元の見込み, 閾値) → 窓 1 つのずれ"""
    if job is None:
        return "single"
    site, i, tau, L, d, x, kind, f0, lim = job
    e = shift(site, i, x, kind, tau, L, d, f0)
    return (site, i, tau, L, d, x, kind, e, bool(e < -lim))


def pool(f, jobs, folder):
    out, t0 = [], time.time()
    with get_context("spawn").Pool(6, begin, (folder,)) as p:
        for k, v in enumerate(p.imap_unordered(f, jobs, chunksize=1), 1):
            out.append(v)
            if k % 25 == 0:
                print(f"{k}/{len(jobs)}・{(time.time() - t0) / 60:.0f} 分・残りの見込み {(time.time() - t0) / k * (len(jobs) - k) / 60:.0f} 分", flush=True)
    return out


# ---------------------------------------------------------------- 段階 74 の入力
def before(raw, top):
    """元.csv と、そこから作る閾値・鳴った窓・元の見込み"""
    B = pd.read_csv(os.path.join(top, "元.csv"), dtype={"x": str})
    A.check(B, raw)
    lims = {s: A.limits(s, raw)[0] for s in A.SITES}
    bell, f0 = {}, {}
    for s, i, x, e, f in B[["site", "i", "x", "e", "見込み"]].itertuples(index=False):
        bell.setdefault((s, i), set())
        f0.setdefault((s, i), {})[x] = f
        if e < -lims[s][i]:
            bell[s, i].add(x)
    return B, lims, bell, f0


def jobs_of(lims, bell, f0, folder, sites=None):
    out = []
    for site in reversed(list(sites or A.SITES)):                           # 重い洋上から先に配る
        by = {}
        for i, tau, w in A.days(site):
            by.setdefault(i, []).append((tau, w))
        out += [(site, i, v[k:k + CHUNK], CELLS, f0[site, i], float(lims[site][i]), bool(bell[site, i])) for i, v in by.items() for k in range(0, len(v), CHUNK)]
    return [(n, os.path.join(folder, f"{n:04d}.csv"), *j) for n, j in enumerate(out)]


# ---------------------------------------------------------------- 拾えたか
def found(W, bell, extra=None):
    """{(site, i, 日, 長さ, 低下): 拾えたか}。計算した窓が、決まりのとおりに過不足なくあることも確かめる。extra＝「後」の窓を全部計算した時の表"""
    more = {}
    if extra is not None:
        for *k, x, e in extra[["site", "i", "日", "長さ", "低下", "x", "鳴る"]].itertuples(index=False):
            more.setdefault(tuple(k), {})[x] = e
    out = {}
    for key, v in W.groupby(["site", "i", "日", "長さ", "低下"], sort=False):
        s, i, tau, L, d = key
        want, got, hit = touched(s, tau, L), list(zip(v["x"], v["窓"])), v["鳴る"].tolist()
        if not np.isfinite(v["e"]).all():
            raise SystemExit(f"止める：値の無い窓がある {key}")
        if bell[s, i]:
            if got != want:
                raise SystemExit(f"止める：元から鳴る風車の窓が足りないか、余計にある {key}")
            out[key] = Z.grown(s, i, bell[s, i], {x for x, h in zip(v["x"], hit) if h} | (bell[s, i] - {x for x, _ in want}))
        else:
            near = [q for q in want if q[1] != "後"]
            if got != (near[:hit.index(True) + 1] if any(hit) else near):
                raise SystemExit(f"止める：窓が足りないか、余計にある {key}")
            tail = {x for x, k in want if k == "後"}
            if extra is not None and not any(hit) and (L, d) != CHECK and set(more.get(key, {})) != tail:
                raise SystemExit(f"止める：後の窓が足りないか、余計にある {key}")
            out[key] = any(hit) or any(more.get(key, {}).values())
    return out


def skipped(W, bell, F):
    """計算せずに「鳴らない」とみなした窓の全部（新しい升目で、まだ拾えていない組）"""
    return sorted((s, i, tau, L, d, x, k) for (s, i, tau, L, d), hit in F.items() if not hit and not bell[s, i] and (L, d) not in KNOWN for x, k in touched(s, tau, L) if k == "後")


def inside(W):
    """学ぶ 12 か月の途中で低下が終わる窓の数（段階 74 では 1 つも無かった形）"""
    q = W[(W["長さ"] > 0) & (W["窓"] != "途中")]
    end = q["日"].map(lambda v: np.datetime64(v, "D")).to_numpy("datetime64[D]") + q["長さ"].to_numpy("timedelta64[D]")
    return int((end < q["x"].map(lambda v: A.day(np.datetime64(v, "M"))).to_numpy("datetime64[D]")).sum())


def full_set(F, sites=None):
    """どの升目にも、くじの日の全部が 1 回ずつあるか"""
    want = {(s, i, tau, L, d) for s in (sites or A.SITES) for i, tau, _ in A.days(s) for L, d in CELLS}
    if set(F) != want:
        raise SystemExit(f"止める：組が足りないか、余計にある（足りない {len(want - set(F))}・余計 {len(set(F) - want)}）")


# ---------------------------------------------------------------- まとめ
def old_answers(raw, top, B, lims):
    """段階 74 の答え（222 の found）：{(長さ, 低下): {(site, i, 日): 拾えたか}}・くじの日の年数・窓ごとのずれ（3%・365 日）"""
    rd = lambda f: pd.read_csv(os.path.join(top, f), dtype={"x": str, "日": str})
    W, D, Q, T = rd("いつ.csv"), rd("直し_いつ.csv"), rd("直し_続いた窓.csv"), Z.after_table(top)
    out = {}
    for L, kind in ((365, "戻る"), (END, "続く")):
        for (s, i, tau, d), hit in Z.found(W, D, T, Q, B, lims, kind).items():
            out.setdefault((L, round(d, 4)), {})[s, i, tau] = hit
    year = {(s, i, tau): w for s, i, tau, w in W[["site", "i", "日", "年"]].drop_duplicates(["site", "i", "日"]).itertuples(index=False)}
    pick = lambda v: v[np.isclose(v["低下"], CHECK[1])]
    e = {(s, i, tau, x): q for s, i, tau, x, q in pick(W)[["site", "i", "日", "x", "e"]].itertuples(index=False) if not Z.late(x, tau)}
    e.update({(s, i, tau, x): q for v in (pick(D), pick(T)) for s, i, tau, x, q in v[["site", "i", "日", "x", "戻る"]].itertuples(index=False)})
    return out, year, e


def cut_off(L):
    """見張りの終わりで切れるくじの日（低下の終わりが、最後の窓の終わりを越える）の割合。年数の重みで、発電所ごと"""
    out = {}
    for s in A.SITES:
        end = A.day(np.datetime64(A.windows(s)[-1], "M") + A.SPAN)
        d = [(w, not L or np.datetime64(tau, "D") + L > end) for _, tau, w in A.days(s)]
        out[s] = sum(w for w, c in d if c) / sum(w for w, _ in d)
    return out


def cell(hits, year, k, ringing, loose, pairs):
    """升目 1 つ：拾えた割合・有効年数・上限（①同じ率・②ばらつく率・大きい方）・何回でも 1 件・比を掛けない時・検出率と比の揺れを入れた感度"""
    S = {s: [0.0] * len(v["T"]) for s, v in A.SITES.items()}
    total = dict.fromkeys(A.SITES, 0.0)
    for (s, i, tau), hit in hits.items():
        S[s][i] += year[s, i, tau] * hit
        total[s] += year[s, i, tau]
    places = {"陸上 3 か所": [s for s in Z.LAND if s in A.SITES], "4 か所": list(A.SITES), **{s: [s] for s in A.SITES}}
    R = {"拾えた割合": {p: sum(sum(S[s]) for s in keep) / sum(total[s] for s in keep) for p, keep in places.items()}, "1 日も拾えない風車": {s: sum(y == 0 for y in S[s]) for s in A.SITES}, "上限": {}}
    for p, keep in places.items():
        b = C.bound(sum(k[s] for s in keep), [y for s in keep for y in S[s]], loose)
        b["1 基に何回起きても警報は 1 件"] = Z.once(sum(ringing[s] for s in keep), [y * loose for s in keep for y in S[s]])
        b["比を掛けない時の上限"] = C.bound(sum(k[s] for s in keep), [y for s in keep for y in S[s]])["上限（1 基 1 年あたり）"]
        if len(keep) > 1:
            b["検出率と比の揺れを入れた感度"] = Z.shaky(sum(k[s] for s in keep), [S[s] for s in keep], pairs) if any(any(S[s]) for s in keep) else None
        top = b["上限（1 基 1 年あたり）"]
        b["ほとんど何も言えない"] = top is None or top > WIDE
        R["上限"][p] = b
    return R


def chance(V, L, d, place, how):
    """作り物の世界の表（255）から：[(率, 警報が実際の数以下になる割合)]、率の低い順。率の形 2 つの大きい方。how＝全部 か 増えた分"""
    out = {}
    for v in V["場合"]:
        if (v["長さ"], v["低下"]) == (L, d):
            out[v["率"]] = max(out.get(v["率"], 0.0), v[place][how])
    return sorted(out.items())


def world_limit(P):
    """その率から上の全部で、割合が 5% 以下になる、いちばん低い率（表の率のどれか）。無ければ値なし"""
    good = None
    for r, p in reversed(P):
        if p > LINE:
            break
        good = r
    return good


def tag(P, top):
    """升目の札（取り決め 5c 節）：上限 top と、それより高い率の全部で、割合が 5% 以下なら「上限」・6% 以下なら「上限」で境目・越えれば「参考」。top での割合は、表の両隣の率から、率の対数で間を取る"""
    if top is None or top > P[-1][0]:
        return {"札": "値なし", "境目": False, "いちばん高い割合": None}
    at = float(np.interp(np.log(top), np.log([r for r, _ in P]), [p for _, p in P]))
    worst = max([at] + [p for r, p in P if r >= top])
    return {"札": "上限" if worst <= NEAR else "参考", "境目": bool(LINE < worst <= NEAR), "いちばん高い割合": worst}


def order(R):
    """隣の升目と比べて、長い方・大きい方が拾いにくい組（例外）の全部：[(発電所, 短い方か小さい方の升目, 長い方か大きい方の升目, 差 ポイント)]"""
    name = lambda L, d: f"{d * 100:g}%・{L or '終わりまで'}"
    near = [(name(a, d), name(b, d)) for d in SIZES for a, b in zip(LENGTHS, LENGTHS[1:])] + [(name(L, a), name(L, b)) for L in LENGTHS for a, b in zip(SIZES, SIZES[1:])]
    return [[s, p, q, 100 * (R[q]["拾えた割合"][s] - R[p]["拾えた割合"][s])] for s in A.SITES for p, q in near if R[q]["拾えた割合"][s] < R[p]["拾えた割合"][s] - 1e-12]


def summary(raw, top, out):
    B, lims, bell, _ = before(raw, top)
    rd = lambda f: pd.read_csv(os.path.join(out, f), dtype={"x": str, "日": str})
    W, S = rd("窓.csv"), rd("みなし.csv")
    extra = rd("後の窓.csv") if os.path.exists(os.path.join(out, "後の窓.csv")) else None
    F = found(W, bell, extra)
    full_set(F)
    rest = skipped(W, bell, found(W, bell))
    if len(S) != min(DRAW, len(rest)) or S.duplicated(["site", "i", "日", "長さ", "低下", "x"]).any() or not set(S[["site", "i", "日", "長さ", "低下", "x", "窓"]].itertuples(index=False, name=None)) <= set(rest):
        raise SystemExit("止める：みなしの確かめの窓が、決まりのとおりでない")
    if S["鳴る"].any() and extra is None:
        raise SystemExit("止める：みなした窓が鳴った。「全部」を流してから、もう一度")
    old, year, e74 = old_answers(raw, top, B, lims)
    # 照合：3%・365 日
    mine = {k[:3]: v for k, v in F.items() if k[3:] == CHECK}
    if mine != old[CHECK]:
        raise SystemExit(f"止める：公開した升目の答えが違う {sum(mine.get(k) != v for k, v in old[CHECK].items())}")
    q = W[(W["長さ"] == CHECK[0]) & np.isclose(W["低下"], CHECK[1])]
    same = [(e, e74[k]) for *k, e in q[["site", "i", "日", "x", "e"]].itertuples(index=False) for k in [tuple(k)] if k in e74]
    if not same or not np.allclose(*map(np.array, zip(*same)), rtol=0, atol=1e-9):
        raise SystemExit("止める：公開した升目の、窓のずれが違う")
    J, J2 = (json.load(open(os.path.join(top, f), encoding="utf-8")) for f in ("まとめ.json", "直し.json"))
    pairs, tags = J2["隠した試験（直した定義）"]["両方で拾えた・一緒だと失った・一緒だと増えた"], json.load(open(os.path.join(out, "作り物.json"), encoding="utf-8"))["札"]
    V = json.load(open(os.path.join(out, "作り物_率の表.json"), encoding="utf-8"))
    if {p: sum(J["見積もり 1：急な低下"]["警報の数（まとめた後）"][s] for s in keep) for p, keep in (("陸上 3 か所", Z.LAND), ("4 か所", A.SITES))} != V["警報"]:
        raise SystemExit("止める：作り物の世界で使った警報の数が、実際と違う")
    k, loose, ringing = J["見積もり 1：急な低下"]["警報の数（まとめた後）"], min(1.0, J2["隠した試験（直した定義）"]["比"]), {s: sum(bool(bell[s, i]) for i in range(len(v["T"]))) for s, v in A.SITES.items()}
    R = {}
    for L in LENGTHS:
        for d in SIZES:
            hits = old[L, d] if (L, d) in KNOWN else {g[:3]: v for g, v in F.items() if g[3:] == (L, d)}
            t = f"{d * 100:g}%・{L or '終わりまで'}"
            R[t] = {"段階 74 の値": (L, d) in KNOWN, "前の決め方の札": tags[t], "見張りの終わりで切れた割合": cut_off(L), **cell(hits, year, k, ringing, loose, pairs)}
            for p in V["警報"]:
                u = R[t]["上限"][p]
                u["札"] = tag(chance(V, L, d, p, "全部"), u["上限（1 基 1 年あたり）"])
                u["世界から読んだ上限［全部・増えた分］"] = [world_limit(chance(V, L, d, p, w)) for w in ("全部", "増えた分")]
                u["増えた分だけで数えた時の札"] = tag(chance(V, L, d, p, "増えた分"), u["上限（1 基 1 年あたり）"])
    for d in (.02, .03, .05):                                               # 段階 74 の上限に戻るか（6 つの升目 × 2 つのまとめ方）
        for L, name in ((365, "365 日で戻る低下"), (END, "記録の終わりまで続く低下")):
            for p in ("4 か所", "陸上 3 か所"):
                a, b = (v["上限（1 基 1 年あたり）"] for v in (J2["急な低下"][f"{d * 100:g}%"][name]["上限"][p], R[f"{d * 100:g}%・{L or '終わりまで'}"]["上限"][p]))
                if abs(a - b) > 1e-12:
                    raise SystemExit(f"止める：段階 74 の上限に戻らない {d} {L} {p} {a} {b}")
    return {"照合": {"3%・365 日の答え［同じ・全部］": [len(mine), len(old[CHECK])], "3%・365 日の、窓のずれを照らした数": len(same), "計算した窓": len(W), "学び直した窓": int((W["窓"] != "途中").sum()), "うち、学ぶ 12 か月の途中で低下が終わる窓": inside(W)},
            "みなし": {"みなした窓": len(rest), "くじで計算した窓": len(S), "鳴った窓": int(S["鳴る"].sum()), "ずれが元より下がった窓": int((S["e"] < S["元のずれ"]).sum()), "全部を計算したか": extra is not None},
            "警報": k, "元から鳴る風車": ringing, "比": loose, "升目": R, "長いほど・大きいほど拾いやすい、の例外": order(R)}


def main():
    if sys.argv[1:2] == ["並列"]:                                            # 本物の関数を、本物の並列に通す（計算はしない）
        print("並列", sorted(v for f in (scan, single) for v in pool(f, [None, None], sys.argv[2])))
        return
    what, raw, top, out = sys.argv[1:]
    part = os.path.join(out, "途中")
    os.makedirs(part, exist_ok=True)
    name = os.path.join(out, {"計算": "窓.csv", "みなし": "みなし.csv", "全部": "後の窓.csv", "まとめ": "面.json"}[what])
    if os.path.exists(name):
        sys.exit("止める：出力が既にある")
    if what == "まとめ":
        text = json.dumps(summary(raw, top, out), ensure_ascii=False, indent=1)
        open(name, "w", encoding="utf-8").write(text)
        print(text)
        return
    B, lims, bell, f0 = before(raw, top)
    if what != "計算":
        W = pd.read_csv(os.path.join(out, "窓.csv"), dtype={"x": str, "日": str})
        rest = skipped(W, bell, found(W, bell))
        if what == "みなし":
            rest = [rest[n] for n in sorted(np.random.default_rng(SEED).choice(len(rest), min(DRAW, len(rest)), replace=False))]
        jobs = [(s, i, tau, L, d, x, k, f0[s, i][x], float(lims[s][i])) for s, i, tau, L, d, x, k in rest]
        print("計算する窓", len(jobs), flush=True)
    else:
        jobs = [j for j in jobs_of(lims, bell, f0, part) if not os.path.exists(j[1])]
        print("組", len(jobs), flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        for site in A.SITES:
            A.write(tmp, site, *A.arrays(site, raw))
        got = pool(scan if what == "計算" else single, jobs, tmp)
    if what == "計算":
        files = [j[1] for j in jobs_of(lims, bell, f0, part)]
        if sorted(os.listdir(part)) != sorted(map(os.path.basename, files)):
            sys.exit("止める：途中のファイルが足りないか、余計にある")
        pd.concat([pd.read_csv(f, dtype={"x": str, "日": str}) for f in files], ignore_index=True).to_csv(name, index=False)
    else:
        e0 = {(s, i, x): e for s, i, x, e in B[["site", "i", "x", "e"]].itertuples(index=False)}
        d = pd.DataFrame(sorted(got), columns=["site", "i", "日", "長さ", "低下", "x", "窓", "e", "鳴る"])
        d.assign(元のずれ=[e0[k] for k in zip(d["site"], d["i"], d["x"])]).to_csv(name, index=False)
        print("鳴った窓", int(d["鳴る"].sum()), "/", len(d))
    print("書いた", name)


if __name__ == "__main__":
    main()
