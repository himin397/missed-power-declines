"""段階 74：急な低下が、見張った期間のいつ始まっても、見張りの手順（段階 17・27 の「厳しく」）が拾えるかを数える。上限は `220` で出す。
決まり＝`結果/段階74_見つからなかった低下は多くても何件か_取り決め_2026-12-20.md` の 4 節。見込みの計算は `道具箱/mihari.py` の部品（段階 14 からと同じ形）。
- 低下＝くじの日 τ から後の、出力が定格の 97% より低い行を (1 − δ) 倍する
- 窓の途中で始まる（窓の頭 ≤ τ ＜ 窓の終わり）：見込みは元のまま。窓より前に始まる（窓の頭の 12 か月前 ＜ τ ＜ 窓の頭）：学ぶ行にも低下を入れて、学び直す
- 拾えた＝低下を入れる前は鳴っていなかった窓が、どれか 1 つでも鳴った。早い窓で拾えたら、残りの窓は計算しない
使い方（.venv/bin/python -I 実験/218_急な低下はいつ始まっても拾えるか.py に続けて）：
  元   <結果/生 のフォルダ> <出力フォルダ>   … 低下を入れない時のずれ（判定する窓の全部）→ 元.csv。前の段階の表・閾値・警報の数と照らし、違えば止まる
  いつ <結果/生 のフォルダ> <出力フォルダ>   … くじの日ごと・低下の大きさごと・窓ごと → いつ.csv
"""
import importlib.util
import json
import os
import sys
import tempfile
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


M = load("mihari", os.path.join(os.path.dirname(HERE), "道具箱", "mihari.py"))
TOP, DROPS, SEED, SPAN, LEARN, STEP, DAY = .97, (.03, .02, .05), 20261274, 6, 12, 3, 144
G = {}
# 名前: 風車・定格・配列の最初の日・閾値を作る期間・見張る期間（終わりの月は含まない）・くじの間隔（月）・前の段階の表・段階 27 の名前
SITES = {
    "Hill": {"T": [f"T{k:02d}" for k in range(1, 22)], "rated": 2300.0, "first": "2016-01-01", "design": ("2017-01", "2019-01"), "watch": ("2019-01", "2021-09"), "every": 1, "table": "段階17/Hill.csv", "name": "Hill of Towie", "folder": "段階14/配列2", "key": "HillOfTowie"},
    "Pen": {"T": [f"T{k:02d}" for k in (1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15)], "rated": 2050.0, "first": "2018-01-01", "design": ("2019-07", "2021-07"), "watch": ("2021-07", "2024-01"), "every": 1, "table": "段階17/Pen_2.csv", "name": "Penmanshiel", "folder": "段階17/配列_Pen2", "key": "Penmanshiel"},
    "Kel": {"T": [f"T{k:02d}" for k in range(1, 7)], "rated": 2050.0, "first": "2018-01-01", "design": ("2019-01", "2021-01"), "watch": ("2021-01", "2025-01"), "every": 1, "table": "段階17/Kel.csv", "name": "Kelmarsh", "folder": "段階17/配列_Kel3", "key": "Kelmarsh"},
    "Ama": {"T": [f"G{k:03d}" for k in range(1, 61)], "rated": 2000.0, "first": "2009-01-01", "design": ("2010-01", "2012-01"), "watch": ("2012-01", "2015-10"), "every": 3, "table": "段階27/急.csv", "name": "Princess Amalia（洋上）", "folder": "段階27/配列", "key": None}}
day = lambda m: np.datetime64(m, "M").astype("datetime64[D]")


def windows(site):
    """判定する窓の頭（3 か月ごと。窓の 6 か月が、見張る期間を越えない所まで）"""
    a, z = (np.datetime64(v, "M") for v in SITES[site]["watch"])
    return [str(a + k) for k in range(0, int((z - SPAN - a).astype(int)) + 1, STEP)]


def arrays(site, raw):
    """(出力, 使う行の印, 風向き)。段階 17・27 と同じ配列・同じ期間"""
    s = SITES[site]
    if s["key"] is None:
        F, (a, z) = np.datetime64("2008-01-01"), (np.datetime64(s["first"]), day(s["watch"][1]))
        cut = slice(int((a - F).astype(int)) * DAY, int((z - F).astype(int)) * DAY)
        p, yaw, ok = (np.array(np.load(os.path.join(raw, s["folder"], k + ".npy"), mmap_mode="r")[cut]) for k in ("power", "yaw", "ok_主"))
        return p, ok, M.farm_direction(yaw, ok)
    N = load("m69", os.path.join(HERE, "69_二つの発電所.py"))
    years = range(int(s["first"][:4]), int(str(np.datetime64(s["watch"][1], "M") - 1)[:4]) + 1)
    if site == "Hill":
        h = N.suitei(s["key"])
        D = h.load(os.path.join(raw, s["folder"]), list(years))
        D["ok"] = h.mask_works(D["ok"], N.M63.M59.off_periods())
    else:
        y = [dict(np.load(os.path.join(raw, s["folder"], f"{v}.npz"))) for v in years]
        D = {k: np.concatenate([a[k] for a in y]) for k in ("power", "yaw", "ok")}
    return D["power"], D["ok"], M.farm_direction(D["yaw"], D["ok"])


def write(folder, site, p, ok, d):
    os.makedirs(os.path.join(folder, site), exist_ok=True)
    for k, v in (("power", p), ("ok", ok), ("dir", d)):
        np.save(os.path.join(folder, site, k + ".npy"), v)


def start(folder):
    os.environ["OMP_NUM_THREADS"] = "1"
    G.clear()
    G["folder"] = folder
    used.cache_clear()


def array(site, k):
    """k＝power・ok・dir・own。own（調べる風車の自分の出力）のファイルが無ければ、power と同じ。219 の道の照合だけが own を置く"""
    if (site, k) not in G:
        path = os.path.join(G["folder"], site, k + ".npy")
        G[site, k] = np.load(path, mmap_mode="r") if k != "own" or os.path.exists(path) else array(site, "power")
    return G[site, k]


def row(site, d):
    """日 → 行の番号"""
    return int((np.datetime64(d, "D") - np.datetime64(SITES[site]["first"])).astype(int)) * DAY


def choose(p, ok, d, own, i, a, z):
    """風車 i の、行 a〜z のうち使う行（番号）・相手の出力と風向きの表・自分の出力。mihari.shift と同じ条件"""
    t = np.arange(max(a, 0), min(z, len(ok)))
    refs = [j for j in range(ok.shape[1]) if j != i]
    use = np.array(ok[a:z] if a >= 0 else ok[:z])
    x = np.where(use[:, refs], np.array(p[t[0]:t[-1] + 1])[:, refs], np.nan) if len(t) else np.zeros((0, len(refs)))
    q = np.array(d[t[0]:t[-1] + 1]) if len(t) else np.zeros(0)
    good = use[:, i] & (np.isfinite(x).sum(1) >= max(1, (len(refs) + 1) // 2)) & np.isfinite(q)
    t, x, r = t[good], x[good], np.deg2rad(q[good])
    return t, (np.column_stack([x, np.sin(r), np.cos(r), np.nanmedian(x, 1)]) if len(t) else None), np.array(own[t, i], float)


@lru_cache(maxsize=8)
def used(site, i, x, what):
    """what＝「比べる」なら窓 x の 6 か月、「学ぶ」ならその直前の 12 か月"""
    m = np.datetime64(x, "M")
    a, z = (m, m + SPAN) if what == "比べる" else (m - LEARN, m)
    return choose(*(array(site, k) for k in ("power", "ok", "dir", "own")), i, row(site, day(a)), row(site, day(z)))


def fall(v, t, at, rated, drop):
    """行 at から後の、定格の 97% より低い出力を (1 − drop) 倍する"""
    return np.where((t >= at) & (v < TOP * rated), v * (1.0 - drop), v)


def expected(site, i, x, at=None, drop=0.0):
    """窓 x の、見込みの合計。at があれば、学ぶ行にも低下を入れてから学ぶ"""
    (tl, xl, yl), (te, xe, ye) = used(site, i, x, "学ぶ"), used(site, i, x, "比べる")
    if min(len(yl), len(ye)) < M.MIN_ROWS:
        return np.nan
    has = np.isfinite(xl).any(0)
    y = yl if at is None else fall(yl, tl, at, SITES[site]["rated"], drop)
    f = float(M.fit(xl[:, has], y).predict(xe[:, has]).sum())
    return f if f > 0 else np.nan


def plain(job):
    """低下を入れない時の、窓 1 つのずれ"""
    site, i, x = job
    t, _, v = used(site, i, x, "比べる")
    f = expected(site, i, x)
    tot = float(v.sum())
    low = float(v[v < TOP * SITES[site]["rated"]].sum())
    return {"site": site, "i": i, "x": x, "e": tot / f - 1.0 if tot > 0 else np.nan, "n": len(v), "見込み": f, "s": low / tot if tot > 0 else np.nan}


def days(site):
    """[(風車, くじの日, その日が代表する長さ（年）)]"""
    s = SITES[site]
    a, z = np.datetime64(s["watch"][0], "M"), np.datetime64(windows(site)[-1], "M") + SPAN
    out = []
    for k in range(0, int((z - a).astype(int)), s["every"]):
        n = int((day(min(a + k + s["every"], z)) - day(a + k)).astype(int))
        for i in range(len(s["T"])):
            r = np.random.default_rng([SEED, list(SITES).index(site), i, k]).integers(n)
            out.append((i, str(day(a + k) + int(r)), n / 365.25))
    return sorted(out)


def near(site, tau):
    """低下の始まりの日 τ に関わる窓：[(窓の頭, 途中 か 前)]。窓の途中で始まる窓が先"""
    t, out = np.datetime64(tau, "D"), []
    for x in windows(site):
        m = np.datetime64(x, "M")
        if day(m) <= t < day(m + SPAN):
            out.append((x, "途中"))
        elif day(m - LEARN) < t < day(m):
            out.append((x, "前"))
    return out


def shifted(site, i, x, kind, tau, drop, f0):
    """低下を入れた時の、窓 x のずれ"""
    at, (t, _, v) = row(site, tau), used(site, i, x, "比べる")
    f = f0 if kind == "途中" else expected(site, i, x, at, drop)
    return float(fall(v, t, at, SITES[site]["rated"], drop).sum()) / f - 1.0


def when(job):
    """風車 1 基ぶんの、くじの日 × 低下の大きさ"""
    site, i, taus, base = job                                      # base＝{窓: (ずれ, 見込み, 閾値)}
    out = []
    for tau, w in taus:
        for drop in DROPS:
            for x, kind in near(site, tau):
                e0, f0, lim = base[x]
                e = shifted(site, i, x, kind, tau, drop, f0) if np.isfinite(e0) else np.nan
                before, hit = bool(e0 < -lim), bool(e < -lim)
                out.append({"site": site, "i": i, "日": tau, "年": w, "低下": drop, "x": x, "窓": kind, "e": e, "閾値": lim, "元から": before, "新しく": hit and not before})
                if hit and not before:
                    break
    return out


def limits(site, raw):
    """風車の番号 → 閾値（正の数）。前の段階の表の、閾値を作る 2 年の値から（段階 17・27 と同じ）"""
    s = SITES[site]
    d = pd.read_csv(os.path.join(raw, s["table"]))
    if "kind" in d:
        d = d[(d["kind"] == "e6") & (d["k"] == 0)]
    d = d.assign(i=d["turbine"].map(s["T"].index))
    return M.limits(d, range(len(s["T"])), *s["design"]), d


def check(B, raw):
    """元のずれ・行の数・閾値・警報・窓の頭から入れた低下の警報の数が、前の段階と同じか"""
    J = json.load(open(os.path.join(raw, "段階27", "定格より下だけ_直し.json"), encoding="utf-8"))
    out = {}
    for site, s in SITES.items():
        lim, d = limits(site, raw)
        b = B[B["site"] == site]
        want = d[d["x"].isin(windows(site))].rename(columns={"n_e": "n"})
        if len(b) != len(windows(site)) * len(s["T"]) or b.duplicated(["i", "x"]).any() or want.duplicated(["i", "x"]).any():
            raise SystemExit(f"止める：{site} の組がそろっていない")
        q = b.merge(want[["i", "x", "e", "n"]], on=["i", "x"], how="outer", suffixes=("", "_前"), indicator=True)
        if (q["_merge"] != "both").any() or (q["n"] != q["n_前"]).any() or not np.allclose(q["e"], q["e_前"], rtol=0, atol=1e-9):
            raise SystemExit(f"止める：{site} のずれか行の数が、前の段階と違う")
        t = -b["i"].map(lim)
        got = {f"{k}%": int(((1 + b["e"]) * (1 - k / 100 * b["s"]) - 1 < t).sum()) for k in (0, 1, 2, 3, 5)}
        old = {k: v[1] for k, v in J[s["name"]]["1 基の急な低下"]["全部の行 → 定格より下だけ（警報の数）"].items()}
        if got != old:
            raise SystemExit(f"止める：{site} の警報の数が、段階 27 と違う {got} {old}")
        out[site] = got
    return out


def run(f, jobs, folder):
    r = []
    with get_context("spawn").Pool(6, start, (folder,)) as pool:
        for k, v in enumerate(pool.imap(f, jobs, chunksize=1), 1):
            r += v if isinstance(v, list) else [v]
            if k % 100 == 0:
                print(k, "/", len(jobs), flush=True)
    return pd.DataFrame(r)


def base_of(B, site, i, lim):
    q = B[(B["site"] == site) & (B["i"] == i)]
    return {x: (e, f, float(lim[i])) for x, e, f in zip(q["x"], q["e"], q["見込み"])}


def main():
    what, raw, out = sys.argv[1:]
    name = os.path.join(out, what + ".csv")
    if os.path.exists(name):
        sys.exit(f"止める：出力が既にある {name}")
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for site in SITES:
            write(tmp, site, *arrays(site, raw))
        if what == "元":
            d = run(plain, [(site, i, x) for site, s in SITES.items() for i in range(len(s["T"])) for x in windows(site)], tmp)
            print("前の段階と同じ（警報の数）", check(d, raw))
        elif what == "いつ":
            B, jobs = pd.read_csv(os.path.join(out, "元.csv"), dtype={"x": str}), []
            check(B, raw)
            for site, s in reversed(SITES.items()):                        # 重い洋上から先に配る
                lim, by = limits(site, raw)[0], {}
                for i, tau, w in days(site):
                    by.setdefault(i, []).append((tau, w))
                jobs += [(site, i, v[k:k + 5], base_of(B, site, i, lim)) for i, v in by.items() for k in range(0, len(v), 5)]
            d = run(when, jobs, tmp)
        else:
            sys.exit("止める：使い方が違う")
    d.to_csv(name, index=False)
    print(name, len(d), "行")


if __name__ == "__main__":
    main()
