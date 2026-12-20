"""段階 74 の、結果を見た後の直し（Codex round-94〜97）。先に決めた数（まとめ.json）は変えずに、直した数を並べる。
- 拾えた＝低下を入れて、同じ風車の、3 か月違いをまとめた後の警報の数が増えた時だけ（警報の数 k と同じ単位。前は、元からの警報につながって鳴った分も入れていた）
- 主の低下は、始まりから 365 日で元に戻る 3% の急な低下（前は記録の終わりまで続いていた。続く低下の値も並べる）。低下が終わった後も学ぶ 12 か月に低下が残る窓では、元からの警報が消えうるので、元から鳴る風車はその窓も計算し直す。元から鳴らない風車も、関わる窓でまだ拾えていない組は計算する（鳴れば拾えた）
- 記録の終わりまで続く低下でも、学ぶ 12 か月の全部が低下の後になる窓では、ずれが元と少し違う（定格の近くの行は下げないため）。全部の風車で、その窓も計算する
- 隠した試験の拾えた＝同じ組で、その風車の低下だけを外した時より、まとめた警報の数が増えた時だけ（低下の始まりより後に終わる窓の全部で比べる）
- 感度：拾える割合と比の揺れ・1 基の低下は何回でも 1 件・見逃した低下の後の 12 か月（近似式）
- 見積もり 2：見張れている風車に、本物の低下を見逃した風車が混じりうる。混じる数の揺れも入れた、2 段の上限（参考値）
使い方（.venv/bin/python -I 実験/222_段階74の直し.py に続けて）：
  計算   <結果/生 のフォルダ> <段階 74 の出力フォルダ>                                    … 直し_いつ.csv
  後     <結果/生 のフォルダ> <段階 74 の出力フォルダ>                                    … 直し_後の窓.csv（元から鳴る風車）
  後の残り <結果/生 のフォルダ> <段階 74 の出力フォルダ>                                  … 直し_後の窓_残り.csv（元から鳴らない風車で、関わる窓ではまだ拾えていない組）
  続き   <結果/生 のフォルダ> <段階 74 の出力フォルダ>                                    … 直し_続いた窓.csv
  隠した <結果/生 のフォルダ> <段階 74 の出力フォルダ> <問題のフォルダ> <答えの JSON>   … 直し_隠した低下.csv
  外した <結果/生 のフォルダ> <段階 74 の出力フォルダ> <問題のフォルダ> <答えの JSON>   … 直し_自分だけ外した.csv
  まとめ <結果/生 のフォルダ> <段階 74 の出力フォルダ>                                  … 直し.json（答え.json・解答.csv も、同じフォルダに要る）
"""
import importlib.util
import json
import os
import sys
import tempfile
from multiprocessing import get_context

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import beta, binom, poisson

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


K, C = load("m219", os.path.join(HERE, "219_答えを隠した低下.py")), load("m220", os.path.join(HERE, "220_多くても何件か.py"))
A = K.A
YEAR, MAIN, DRAWS, SEED, HALF = 365, .03, 2000, 742, .5
LAND = ("Hill", "Pen", "Kel")


# ---------------------------------------------------------------- 計算（当てはめ）
def begin(folder):
    A.start(folder)


def lowered(v, t, at, until, rated, drop):
    return np.where((t >= at) & (t < until) & (v < A.TOP * rated), v * (1.0 - drop), v)


def both_ends(job):
    """(site, i, くじの日, 低下, [(窓, 途中か前, 元の見込み)]) → 窓ごとの、続く低下と、365 日で戻る低下のずれ（見込みは 1 回だけ学ぶ）"""
    if job is None:                                                         # 並列の確かめだけ
        return [{"名前": "both_ends"}]
    site, i, tau, drop, W = job
    rated, at = A.SITES[site]["rated"], A.row(site, tau)
    until, out = at + YEAR * A.DAY, []
    for x, kind, f0 in W:
        if kind == "前" and until < A.row(site, A.day(x)):                  # 学ぶ行の途中で低下が終わるなら、この計算は使えない
            raise SystemExit("止める：学ぶ期間の途中で低下が終わる")
        t, _, v = A.used(site, i, x, "比べる")
        f = f0 if kind == "途中" else A.expected(site, i, x, at, drop)
        out.append({"site": site, "i": i, "日": tau, "低下": drop, "x": x, "窓": kind, "続く": float(A.fall(v, t, at, rated, drop).sum()) / f - 1.0, "戻る": float(lowered(v, t, at, until, rated, drop).sum()) / f - 1.0})
    return out


def after(site, tau):
    """低下が終わった後も、学ぶ 12 か月に低下が残る窓（始まり ≤ 窓の頭の 12 か月前 ＜ 始まり＋365 日）"""
    t = np.datetime64(tau, "D")
    return [x for x in A.windows(site) if t <= A.day(np.datetime64(x, "M") - A.LEARN) < t + YEAR]


def healed(job):
    """(site, i, くじの日, 低下) → 低下が終わった後の窓の、365 日で戻る低下のずれ（学ぶ行にも、365 日ぶんだけ低下を入れて学び直す）"""
    if job is None:
        return [{"名前": "healed"}]
    site, i, tau, drop = job
    rated, at, out = A.SITES[site]["rated"], A.row(site, tau), []
    for x in after(site, tau):
        (tl, xl, yl), (te, xe, ye) = A.used(site, i, x, "学ぶ"), A.used(site, i, x, "比べる")
        has = np.isfinite(xl).any(0)
        f = float(A.M.fit(xl[:, has], lowered(yl, tl, at, at + YEAR * A.DAY, rated, drop)).predict(xe[:, has]).sum())
        out.append({"site": site, "i": i, "日": tau, "低下": drop, "x": x, "戻る": float(lowered(ye, te, at, at + YEAR * A.DAY, rated, drop).sum()) / f - 1.0})
    return out


def rest(site, tau):
    """記録の終わりまで続く低下で、学ぶ 12 か月の全部が低下の後になる窓（始まり ≤ 窓の頭の 12 か月前）。ここでは、始まりの日によらず同じ値になる"""
    return [x for x in A.windows(site) if A.day(np.datetime64(x, "M") - A.LEARN) >= np.datetime64(tau, "D")]


def lasting(job):
    """(site, i, 窓) → 学ぶ行も比べる行も全部下げた時のずれ（低下の大きさごと）"""
    if job is None:
        return [{"名前": "lasting"}]
    site, i, x = job
    (tl, xl, yl), (te, xe, ye) = A.used(site, i, x, "学ぶ"), A.used(site, i, x, "比べる")
    has, out = np.isfinite(xl).any(0), []
    for drop in A.DROPS:
        low = lambda t, y: A.fall(y, t, 0, A.SITES[site]["rated"], drop)
        out.append({"site": site, "i": i, "低下": drop, "x": x, "続く": float(low(te, ye).sum()) / float(A.M.fit(xl[:, has], low(tl, yl)).predict(xe[:, has]).sum()) - 1.0})
    return out


def follow(job):
    return [{"名前": "follow"}] if job is None else K.follow(job)


def without(job):
    """隠した低下の組の記録で、その風車の低下だけを外した時のずれ（219 の both が、自分の出力だけを元に戻した配列を置く）"""
    if job is None:
        return [{"名前": "without"}]
    n, e = job
    return [{"番": n, "x": x, "e": A.plain((e["site"], e["i"], x))["e"]} for x in [w for w, _ in A.near(e["site"], e["日"])] + rest(e["site"], e["日"])]


def run(f, jobs, folder):
    r = []
    with get_context("spawn").Pool(6, begin, (folder,)) as pool:
        for k, v in enumerate(pool.imap(f, jobs, chunksize=1), 1):
            r += v
            if k % 200 == 0:
                print(k, "/", len(jobs), flush=True)
    return pd.DataFrame(r)


def late(x, tau):
    """窓 x の終わりが、低下の始まりから 365 日を越えるか（越えなければ、戻る低下でも同じずれ）"""
    return A.day(np.datetime64(x, "M") + A.SPAN) > np.datetime64(tau, "D") + YEAR


def plan(B, W, lims):
    """計算し直す組。元から鳴っている窓のある風車は、くじの日の全部・関わる窓の全部。ほかの風車は、初めて鳴った窓が 365 日を越える組だけ、その窓から後"""
    f0 = {(s, i, x): f for s, i, x, f in B[["site", "i", "x", "見込み"]].itertuples(index=False)}
    ring = {(s, i) for s, i, e in B[["site", "i", "e"]].itertuples(index=False) if e < -lims[s][i]}
    out = []
    for (s, i, tau, drop), v in W.groupby(["site", "i", "日", "低下"], sort=False):
        near = [(x, k, f0[s, i, x]) for x, k in A.near(s, tau)]
        if (s, i) in ring:
            out.append((s, i, tau, drop, near))
        elif v["新しく"].any():
            x = v[v["新しく"]]["x"].iloc[0]
            if late(x, tau):
                out.append((s, i, tau, drop, near[[w[0] for w in near].index(x):]))
    return out


# ---------------------------------------------------------------- 拾えたの数え方
def grown(site, i, before, after):
    """まとめた後の警報の数が増えたか。before・after＝鳴った窓の集まり"""
    return C.merge([(i, x) for x in after]) > C.merge([(i, x) for x in before])


def after_table(top):
    """直し_後の窓.csv と 直し_後の窓_残り.csv を合わせた表"""
    rd = lambda f: pd.read_csv(os.path.join(top, f), dtype={"x": str, "日": str})
    return pd.concat([rd("直し_後の窓.csv"), rd("直し_後の窓_残り.csv")], ignore_index=True)


def early(W, D, B, lims):
    """365 日で戻る低下で、関わる窓（と、計算し直した窓）だけで、どれかの窓が鳴った組の集まり（元から鳴る風車も入る。呼ぶ側が、元から鳴らない風車だけに使う）。B は使わない"""
    again = {k: dict(zip(v["x"], v["戻る"])) for k, v in D.groupby(["site", "i", "日", "低下"])}
    return {k for k, v in W.groupby(["site", "i", "日", "低下"], sort=False) if any(e < -lims[k[0]][k[1]] for e in {**dict(zip(v["x"], v["e"])), **again.get(k, {})}.values())}


def found(W, D, L, Q, B, lims, kind):
    """{(site, i, 日, 低下): 拾えたか}。kind＝続く か 戻る。W＝いつ.csv・D＝直し_いつ.csv・L＝直し_後の窓.csv（戻る低下だけが使う）・Q＝直し_続いた窓.csv（続く低下だけが使う）"""
    bell = {}
    for s, i, x, e in B[["site", "i", "x", "e"]].itertuples(index=False):
        bell.setdefault((s, i), set())
        if e < -lims[s][i]:
            bell[s, i].add(x)
    again = {k: dict(zip(v["x"], v[kind])) for k, v in D.groupby(["site", "i", "日", "低下"])}
    gone = {k: dict(zip(v["x"], v["戻る"])) for k, v in L.groupby(["site", "i", "日", "低下"])} if kind == "戻る" else {}
    long = {k: dict(zip(v["x"], v["続く"])) for k, v in Q.groupby(["site", "i", "低下"])} if kind == "続く" else {}
    out = {}
    for key, v in W.groupby(["site", "i", "日", "低下"], sort=False):
        s, i, tau, d = key
        t, new = -lims[s][i], again.get(key, {})
        more = gone.get(key, {}) if kind == "戻る" else {x: long[s, i, d][x] for x in rest(s, tau)}
        near = [x for x, _ in A.near(s, tau)]
        if bell[s, i]:
            if set(new) != set(near) or kind == "戻る" and set(more) != set(after(s, tau)):
                raise SystemExit(f"止める：計算し直した窓が足りない {key}")
            out[key] = grown(s, i, bell[s, i], {x for x, e in {**new, **more}.items() if e < t} | (bell[s, i] - set(new) - set(more)))
        else:
            x = next((x for x, e in zip(v["x"], v["e"]) if e < t), None)            # 初めて鳴った窓
            if list(new) != (near[near.index(x):] if x and late(x, tau) else []):
                raise SystemExit(f"止める：計算し直した窓が足りない {key}")
            hit = any(e < t for e in {**dict(zip(v["x"], v["e"])), **new}.values())
            if kind == "戻る" and set(more) != (set() if hit else set(after(s, tau))):          # まだ拾えていない組だけ、終わった後の窓が要る
                raise SystemExit(f"止める：終わった後の窓が足りないか、余計にある {key}")
            out[key] = hit or any(e < t for e in more.values())
    return out


def years(F, W):
    """{(site, 低下): 風車ごとの見張れた年数}"""
    w = {k: y for *k, y in W[["site", "i", "日", "低下", "年"]].drop_duplicates(["site", "i", "日", "低下"]).itertuples(index=False) for k in [tuple(k)]}
    out = {(s, d): [0.0] * len(A.SITES[s]["T"]) for s in A.SITES for d in A.DROPS}
    for (s, i, tau, d), hit in F.items():
        out[s, d][i] += w[s, i, tau, d] * hit
    return out


def hidden(H, S, U, Q, B, lims, events):
    """隠した低下を、同じ定義で：[(一緒に下がる時に拾えたか, 1 基だけの時に拾えたか, その風車の低下を外しても、元の記録より警報が増えるか)]。H＝直し_隠した低下.csv・S＝解答・U＝直し_自分だけ外した.csv・Q＝直し_続いた窓.csv"""
    if not (np.isfinite(H["道"]).all() and np.isfinite(H["1 基だけ"]).all() and np.isfinite(S["e"]).all() and np.isfinite(U["e"]).all()):
        raise SystemExit("止める：隠した試験に、値の無い窓がある")
    base, solved, out = {}, {}, []
    for s, i, x, e in B[["site", "i", "x", "e"]].itertuples(index=False):
        base.setdefault((s, i), {})[x] = e
    for k, s, i, x, e in S[["組", "site", "i", "x", "e"]].itertuples(index=False):
        solved.setdefault((k, s, i), {})[x] = e
    long = {k: dict(zip(v["x"], v["続く"])) for k, v in Q[np.isclose(Q["低下"], K.DROP)].groupby(["site", "i"])}
    alone, off = ({n: dict(zip(v["x"], v[c])) for n, v in q.groupby("番")} for q, c in ((H, "1 基だけ"), (U, "e")))
    for n, v in enumerate(events):
        s, i = v["site"], v["i"]
        near, far = {x for x, _ in A.near(s, v["日"])}, set(rest(s, v["日"]))
        if set(alone[n]) != near or set(off[n]) != near | far:
            raise SystemExit(f"止める：隠した試験の窓が足りない {n}")
        t = -lims[s][i]
        ring = lambda q: {x for x, e in q.items() if e < t}
        was, now, left = ring(base[s, i]), ring(solved[v["組"], s, i]), ring({**solved[v["組"], s, i], **off[n]})
        out.append((grown(s, i, left, now), grown(s, i, was, ring({**base[s, i], **alone[n], **{x: long[s, i][x] for x in far}})), grown(s, i, was, left)))
    return out


# ---------------------------------------------------------------- 上限
def tails(k, S, lam):
    """S＝[くじ × 風車] の見張れた年数。くじごとの、k 件以下になる確率：(①同じ率, ②風車ごとに指数分布でばらつく率)"""
    u = lam * S / (1 + lam * S)
    c = [np.exp(np.log1p(-u).sum(1))]
    P = [(u ** j).sum(1) for j in range(1, k + 1)]
    for n in range(1, k + 1):
        c.append(sum(P[j - 1] * c[n - j] for j in range(1, n + 1)) / n)
    return poisson.cdf(k, lam * S.sum(1)), sum(c)


def crossing(f, lo):
    """f が 0 を下に越える、いちばん小さい λ（lo から 2% ずつ進んでから挟む）。10 回／基・年まで越えなければ値なし。
    lo は、年数を減らさない時の①の上限の半分（減らすほど上限は大きくなるので、答えより必ず小さい）。lo でもう越えていれば止める"""
    if f(lo) < 0:
        raise SystemExit("止める：上限を探し始める所が、答えより大きい")
    while lo < 10:
        hi = lo * 1.02
        if f(hi) < 0:
            return float(brentq(f, lo, hi, xtol=1e-13))
        lo = hi
    return None


def larger(v):
    return None if None in v else max(v)


def shaky(k, S, pairs, draws=DRAWS):
    """感度：見張れた年数と比の揺れも入れた時。発電所ごとに風車を引き直し、比は、対応のある組（両方で拾えた・一緒だと失った・一緒だと増えた の数＝pairs）をディリクレ分布から引いて作り、
    k 件以下になる確率の平均が 5% になる λ。①と②の大きい方。S＝[発電所ごとの、風車ごとの年数]"""
    rg = np.random.default_rng(SEED)
    pick = np.concatenate([np.asarray(v, float)[rg.integers(len(v), size=(draws, len(v)))] for v in S], 1)
    both, lost, more = rg.dirichlet(np.asarray(pairs, float) + .5, draws).T
    pick *= np.minimum(1.0, (both + more) / (both + lost))[:, None]
    lo = C.same(k, [max(sum(map(sum, S)), 1e-9)]) / 2
    return larger([crossing(lambda lam: tails(k, pick, lam)[w].mean() - C.MISS, lo) for w in (0, 1)])


def blinded_by_real(k, S, share):
    """感度：本物の見逃した低下があると、その後の 12 か月は、重ねた低下が見つけやすく出る。その間（λ × 見逃す割合）を見張れていないとみなした近似式で、k 件以下になる確率が [初めて 5% を下回る λ, また 5% を上回る λ]。
    λ が大きいと見張れた年数が 0 に戻る式なので、上限ではない。S＝[発電所ごとの、風車ごとの年数（比を掛けた後）]・share＝発電所ごとの拾える割合（比を掛けた後）"""
    def high(lam):
        return max(v[0] for v in tails(k, np.concatenate([np.asarray(y, float) * max(0.0, 1 - lam * (1 - p)) for y, p in zip(S, share)])[None], lam)) - C.MISS
    a = crossing(high, C.same(k, [max(sum(map(sum, S)), 1e-9)]) / 2)
    if a is None:
        return None
    z = a * 1.02
    while z < 1e3 and high(z) < 0:
        z *= 1.02
    return [a, float(brentq(high, z / 1.02, z, xtol=1e-13)) if z < 1e3 else None]


def once(k, S):
    """感度：1 基の低下は、見張った期間に何回起きても警報 1 件とみなした上限（警報がまとまる時の、いちばん悪い側）。k＝警報の鳴った風車の数・S＝風車ごとの年数。①と②の大きい方"""
    S = [s for s in S if s > 0]
    if len(S) <= k:
        return None

    def few(p):                                                             # 鳴る風車が k 基以下の確率
        c = np.eye(1, k + 1)[0]
        for q in p:
            c = c * (1 - q) + np.append(0.0, c[:-1]) * q
        return c.sum() - C.MISS
    return max(float(brentq(lambda v: few([hit(v * s) for s in S]), 0, 1e6, xtol=1e-13)) for hit in (lambda m: -np.expm1(-m), lambda m: m / (1 + m)))


def two_step(m, N, total):
    """見積もり 2 の上限（割合 q は半分まで・風車ごとに独立と仮定）。見張れている数 N には、本物の低下を見逃した風車が混じりうるので、2 段に分ける：
    ①低下が無くて見張れていない風車は total − N より多くない → (1 − q)(1 − 見張れる割合) の上の端（2.5%）→ 見張れる割合の下の端
    ②低下があって見張れている風車は必ず鳴るので、m より多くない → その下の端で、m 基以下になる確率が 2.5% になる q。半分でも捨てられなければ、値なし"""
    end = 1.0 if N <= 0 else float(beta.ppf(1 - C.MISS / 2, total - N + 1, N))
    left = lambda q: float(binom.cdf(m, total, q * max(0.0, 1 - end / (1 - q)))) - C.MISS / 2
    if left(HALF) > 0:
        return None
    q = HALF
    while left(q) <= 0:                                                     # 半分から下へ、捨てられなくなる所まで
        q -= 1e-3
    return float(brentq(left, q, q + 1e-3, xtol=1e-13))


def slow(J):
    out = {}
    for name, v in J["見積もり 2：ゆっくりした低下"].items():
        tot, m, out[name] = v["風車"], v["鳴った風車"], {}
        for r, w in v["低下の速さごと"].items():
            N, pool = w["見張れている風車"], lambda keep: [two_step(sum(m[s] for s in keep), sum(N[s] for s in keep), sum(tot[s] for s in keep)), C.share(sum(m[s] for s in keep), sum(N[s] for s in keep))]
            out[name][r] = {"4 か所［直した・前］": pool(list(A.SITES)), "陸上 3 か所［直した・前］": pool([s for s in LAND if s in A.SITES])}
    return out


def summary(raw, top):
    rd = lambda f: pd.read_csv(os.path.join(top, f), dtype={"x": str, "日": str})
    B, W, D, Q, H, U, S = (rd(f) for f in ("元.csv", "いつ.csv", "直し_いつ.csv", "直し_続いた窓.csv", "直し_隠した低下.csv", "直し_自分だけ外した.csv", "解答.csv"))
    L = after_table(top)
    J, events = (json.load(open(os.path.join(top, f), encoding="utf-8")) for f in ("まとめ.json", "答え.json"))
    lims = {s: A.limits(s, raw)[0] for s in A.SITES}
    if not (np.isfinite(D["続く"]).all() and np.isfinite(D["戻る"]).all() and np.isfinite(L["戻る"]).all() and np.isfinite(Q["続く"]).all()):
        raise SystemExit("止める：値の無い窓がある")
    # 続く低下の値は、前に計算した窓では同じはず
    q = D.merge(W, on=["site", "i", "日", "低下", "x"])
    if not len(q) or not np.allclose(q["続く"], q["e"], rtol=0, atol=1e-9):
        raise SystemExit("止める：計算し直した値が、前の値に戻らない")
    up, far = (q.merge(B[["site", "i", "x", "e"]], on=["site", "i", "x"]) for q in (L, Q))
    rang = lambda v, c: [bool(e < -lims[s][i]) for s, i, e in zip(v["site"], v["i"], v[c])]
    k, watched = J["見積もり 1：急な低下"]["警報の数（まとめた後）"], J["見積もり 1：急な低下"]["見張った年数（風車 × 年）"]
    bells = {s: len({i for i, e in zip(v["i"], v["e"]) if e < -lims[s][i]}) for s, v in B.groupby("site")}
    Y = {kind: years(found(W, D, L, Q, B, lims, kind), W) for kind in ("続く", "戻る")}
    P = hidden(H, S, U, Q, B, lims, events)
    got, solo, n = sum(a for a, _, _ in P), sum(b for _, b, _ in P), len(P)
    pairs = [sum(a and b for a, b, _ in P), sum(b and not a for a, b, _ in P), sum(a and not b for a, b, _ in P)]
    rate = {s: sum(Y["続く"][s, MAIN]) / watched[s] for s in A.SITES}             # 隠した低下は、記録の終わりまで続く形
    want = sum(rate[v["site"]] for v in events)
    diff, ratio = (got - want) / n, got / solo
    R = {"照合：前の値に戻った窓": len(q), "低下が終わった後の窓［計算した数・ずれが元より上がった数・元からの警報が消えた数］": [len(L), int((up["戻る"] > up["e"]).sum()), int(sum(e < -lims[s][i] <= v for s, i, e, v in zip(up["site"], up["i"], up["e"], up["戻る"])))],
         "学ぶ 12 か月の全部が低下の後になる窓［計算した数・元とのずれの違いの、いちばん大きい絶対値・新しく鳴った数・元からの警報が消えた数］": [len(Q), float((far["続く"] - far["e"]).abs().max()), sum(b and not a for a, b in zip(rang(far, "e"), rang(far, "続く"))), sum(a and not b for a, b in zip(rang(far, "e"), rang(far, "続く")))],
         "隠した試験（直した定義）": {"低下の数": n, "拾えた数": got, "予想の数": want, "差": diff, "答え": "はい" if abs(diff) <= K.LINE else "いいえ", "境目": bool(K.EDGE[0] <= abs(diff) <= K.EDGE[1]), "1 基だけなら拾えた数": solo, "比": ratio,
                                "両方で拾えた・一緒だと失った・一緒だと増えた": pairs, "その風車の低下を外しても、元の記録より警報が増えた数": sum(c for _, _, c in P),
                                "発電所ごと［拾えた・1 基だけ・低下］": {s: [sum(v[0] for v, e in zip(P, events) if e["site"] == s), sum(v[1] for v, e in zip(P, events) if e["site"] == s), sum(e["site"] == s for e in events)] for s in A.SITES}},
         "警報の鳴った風車": bells, "急な低下": {}}
    loose = min(1.0, ratio)
    places = {"4 か所": list(A.SITES), "陸上 3 か所": [s for s in LAND if s in A.SITES], **{s: [s] for s in A.SITES}}
    for d in sorted(A.DROPS):
        R["急な低下"][f"{d * 100:g}%"] = v = {}
        for kind, name in (("続く", "記録の終わりまで続く低下"), ("戻る", "365 日で戻る低下")):
            v[name] = {"拾える割合": {s: sum(Y[kind][s, d]) / watched[s] for s in A.SITES}, "1 日も拾えない風車": {s: sum(y == 0 for y in Y[kind][s, d]) for s in A.SITES}, "上限": {p: C.bound(sum(k[s] for s in keep), [y for s in keep for y in Y[kind][s, d]], loose) for p, keep in places.items()}}
        back = Y["戻る"]
        v["365 日で戻る低下・感度"] = {p: {"拾える割合と比の揺れも入れる": shaky(sum(k[s] for s in keep), [back[s, d] for s in keep], pairs),
                                     "1 基の低下は何回でも 1 件": once(sum(bells[s] for s in keep), [y * loose for s in keep for y in back[s, d]]),
                                     "見逃した低下の後の 12 か月を除く近似式［初めて 5% を下回る・また上回る］": blinded_by_real(sum(k[s] for s in keep), [[y * loose for y in back[s, d]] for s in keep], [loose * sum(back[s, d]) / watched[s] for s in keep])} for p, keep in list(places.items())[:2]}
    sizes = [R["急な低下"][f"{d * 100:g}%"]["365 日で戻る低下"]["拾える割合"] for d in sorted(A.DROPS)]
    R["低下が大きいほど、どこでも拾える割合が下がらない（365 日で戻る低下）"] = all(a[s] <= b[s] for a, b in zip(sizes, sizes[1:]) for s in A.SITES)
    R["主（直した後・3%・365 日で戻る低下）"] = {p: R["急な低下"]["3%"]["365 日で戻る低下"]["上限"][p]["上限（1 基 1 年あたり）"] for p in ("4 か所", "陸上 3 か所")}
    R["先に決めた数（直す前）"] = {"4 か所": J["見積もり 1 の主（1 基 1 年あたりの上限）"], "陸上 3 か所": J["見積もり 1：急な低下"]["低下の大きさごと"]["3%"]["1 か所ずつ抜いた"]["Ama"]["上限（1 基 1 年あたり）"]}
    R["ゆっくりした低下（参考値）"] = slow(J)
    return R


def back_to(alone, events, B, lims):
    """低下を何も入れない時の値が、元.csv に戻るか。219 は配列を 64 ビットで置き、218 は 32 ビットのままなので、丸めの違いで学び方がわずかに変わる窓がある。違いが 0.1 ポイントを超えるか、鳴ったかが変われば止まる"""
    was, gap = {(s, i, x): e for s, i, x, e in B[["site", "i", "x", "e"]].itertuples(index=False)}, 0.0
    for (n, x), e in alone.items():
        s, i = events[n]["site"], events[n]["i"]
        gap = max(gap, abs(e - was[s, i, x])) if np.isfinite(e) else np.inf
        if gap > 1e-3 or (e < -lims[s][i]) != (was[s, i, x] < -lims[s][i]):
            raise SystemExit("止める：何も入れない時の値が、前の値に戻らない")
    return gap


def ours(f, jobs, folder):
    """219 の both が渡してくる 219 の follow を、このファイルの follow に替える（別のファイルから読み込んだ関数は、並列の子が見つけられない）"""
    if f is not K.follow:
        raise SystemExit("止める：知らない関数")
    return run(follow, jobs, folder)


def main():
    if sys.argv[1:2] == ["並列"]:                                            # 本物の関数を、本物の並列に通す（計算はしない）
        print("並列", [v for f in (both_ends, healed, lasting, follow, without) for v in run(f, [None, None], sys.argv[2])["名前"]] + ours(K.follow, [None], sys.argv[2])["名前"].tolist())
        return
    what, raw, top, *a = sys.argv[1:]
    name = {"計算": "直し_いつ.csv", "後": "直し_後の窓.csv", "後の残り": "直し_後の窓_残り.csv", "続き": "直し_続いた窓.csv", "隠した": "直し_隠した低下.csv", "外した": "直し_自分だけ外した.csv", "まとめ": "直し.json"}.get(what)
    if not name or len(a) != (2 if what in ("隠した", "外した") else 0):
        sys.exit("止める：使い方が違う")
    out, rd = os.path.join(top, name), lambda f: pd.read_csv(os.path.join(top, f), dtype={"x": str, "日": str})
    if os.path.exists(out):
        sys.exit("止める：出力が既にある")
    if what == "続き":                                                        # いちばん早いくじの日（見張る期間の初め）から見て、学ぶ 12 か月の全部が後になりうる窓。全部の風車
        with tempfile.TemporaryDirectory() as tmp:
            for site in A.SITES:
                A.write(tmp, site, *A.arrays(site, raw))
            run(lasting, [(site, i, x) for site, s in reversed(A.SITES.items()) for i in range(len(s["T"])) for x in rest(site, A.day(np.datetime64(s["watch"][0], "M")))], tmp).to_csv(out, index=False)
    elif what in ("計算", "後", "後の残り"):
        B, W, lims = rd("元.csv"), rd("いつ.csv"), {s: A.limits(s, raw)[0] for s in A.SITES}
        ring = {(s, i) for s, i, e in B[["site", "i", "e"]].itertuples(index=False) if e < -lims[s][i]}
        combos = list(W[["site", "i", "日", "低下"]].drop_duplicates().itertuples(index=False, name=None))
        if what == "計算":
            jobs = plan(B, W, lims)
        elif what == "後":
            jobs = [q for q in combos if q[:2] in ring and after(q[0], q[2])]
        else:
            done = early(W, rd("直し_いつ.csv"), B, lims)
            jobs = [q for q in combos if q[:2] not in ring and q not in done and after(q[0], q[2])]
        print("計算し直す組", len(jobs), "・窓", sum(len(j[4]) if what == "計算" else len(after(j[0], j[2])) for j in jobs), flush=True)
        with tempfile.TemporaryDirectory() as tmp:
            for site in A.SITES:
                A.write(tmp, site, *A.arrays(site, raw))
            d = run(both_ends if what == "計算" else healed, jobs, tmp)
            (d if len(d) else pd.DataFrame(columns=["site", "i", "日", "低下", "x", "戻る"])).to_csv(out, index=False)
    elif what == "まとめ":
        text = json.dumps(summary(raw, top), ensure_ascii=False, indent=1)     # 文字にできてから書く（書きかけのファイルを残さない）
        open(out, "w", encoding="utf-8").write(text)
        print(text)
    else:
        box, key = a
        events = json.load(open(key, encoding="utf-8"))
        K.run = ours if what == "隠した" else lambda f, jobs, folder: run(without, jobs, folder)
        path, alone = K.both(events, raw, box)
        if what == "隠した":
            pd.DataFrame([{"番": n, "x": x, "道": path[n, x], "1 基だけ": alone[n, x]} for n, x in sorted(path)]).to_csv(out, index=False)
        else:                                                               # alone は、低下を何も入れない時＝元.csv に戻るはず
            print("何も入れない時の、前の値との違い（いちばん大きいもの）", back_to(alone, events, rd("元.csv"), {s: A.limits(s, raw)[0] for s in A.SITES}))
            pd.DataFrame([{"番": n, "x": x, "e": path[n, x]} for n, x in sorted(path)]).to_csv(out, index=False)
        print("書いた", len(path))


if __name__ == "__main__":
    main()
