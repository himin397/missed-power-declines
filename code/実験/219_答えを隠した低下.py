"""段階 74 の判定：答えを隠して入れた低下を、元の手順のまま拾えるか。決まり＝取り決めの 6 節。
使い方（.venv/bin/python -I 実験/219_答えを隠した低下.py に続けて）：
  作る   <結果/生 のフォルダ> <問題のフォルダ（まだ無いもの）> <答えの JSON（まだ無いもの・問題のフォルダの外）>   … 画面には指紋だけを出す
  解く   <結果/生 のフォルダ> <問題のフォルダ> <解答の CSV（まだ無いもの）>                                         … 答えの場所は受け取らない
  開ける <結果/生 のフォルダ> <問題のフォルダ> <段階 74 の出力フォルダ（元.csv・いつ.csv がある）> <答えの JSON> <答えの指紋> <解答の CSV> <解答の指紋> <出力の JSON（まだ無いもの）>
      … ①道の照合：調べる風車だけ元の出力に戻した配列で、218 の数え方で低下を入れ直し、解答のずれと 1e-9 まで同じか（違えば止まる）
         ②同じ低下を、元の配列の 1 基だけに入れた時に拾えるか（相手も一緒に下がる効き目を分ける） ③発電所ごとの検出率の平均からの予想との差＝判定
"""
import hashlib
import importlib.util
import json
import os
import secrets
import sys
import tempfile
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


A = load("m218", os.path.join(HERE, "218_急な低下はいつ始まっても拾えるか.py"))
SETS, CHANCE, DROP, LINE, EDGE = 4, .25, .03, .10, (.07, .13)


# 並列の子に渡す関数は、このファイルに置く（別のファイルから読み込んだ関数は、子が見つけられない。中身は 218 のまま）
def begin(folder):
    A.start(folder)


def plain(job):
    return A.plain(job)


def ping(job):
    return {"番": job, "フォルダ": A.G["folder"]}


def run(f, jobs, folder):
    r = []
    with get_context("spawn").Pool(6, begin, (folder,)) as pool:
        for k, v in enumerate(pool.imap(f, jobs, chunksize=1), 1):
            r += v if isinstance(v, list) else [v]
            if k % 100 == 0:
                print(k, "/", len(jobs), flush=True)
    return pd.DataFrame(r)


def digest(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def span(site):
    a = A.day(A.windows(site)[0])
    return a, A.day(np.datetime64(A.windows(site)[-1], "M") + A.SPAN)


def draw(seed):
    """[{組, site, i, 日}]。風車ごとに CHANCE の確率で、見張った期間のどこか 1 日から"""
    rg, out = np.random.default_rng(seed), []
    for k in range(SETS):
        for site, s in A.SITES.items():
            a, z = span(site)
            for i in range(len(s["T"])):
                u, d = rg.random(), int(rg.integers(int((z - a).astype(int))))
                if u < CHANCE:
                    out.append({"組": k, "site": site, "i": i, "日": str(a + d)})
    return out


def make(raw, folder, key):
    if os.path.exists(folder) or os.path.exists(key) or os.path.commonpath([os.path.abspath(folder), os.path.abspath(key)]) == os.path.abspath(folder):
        raise SystemExit("止める：出力が既にあるか、答えが問題のフォルダの中")
    events = draw(secrets.randbits(128))
    for site, s in A.SITES.items():
        p, ok, d = A.arrays(site, raw)
        for k in range(SETS):
            q = np.array(p, float)                                          # 64 ビットのまま置く（道の照合で、218 の数え方と同じ値になるように）
            for e in events:
                if (e["組"], e["site"]) == (k, site):
                    q[:, e["i"]] = A.fall(q[:, e["i"]], np.arange(len(q)), A.row(site, e["日"]), s["rated"], DROP)
            A.write(os.path.join(folder, str(k)), site, q, ok, d)
    json.dump(events, open(key, "w", encoding="utf-8"), ensure_ascii=False)
    print("答えの指紋", digest(key))


def solve(raw, folder, out):
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    got = []
    for k in range(SETS):
        d = run(plain, [(site, i, x) for site, s in A.SITES.items() for i in range(len(s["T"])) for x in A.windows(site)], os.path.join(folder, str(k)))
        got.append(d.assign(組=k))
    d = pd.concat(got)
    d["閾値"] = 0.0
    for site in A.SITES:
        m = d["site"] == site
        d.loc[m, "閾値"] = d.loc[m, "i"].map(A.limits(site, raw)[0])
    d["警報"] = d["e"] < -d["閾値"]
    d.to_csv(out, index=False)
    print("解答の指紋", digest(out))


def rates(W, drop):
    """発電所ごとの、拾える割合（くじの日の代表する長さで重みを付けたもの）"""
    q = W[np.isclose(W["低下"], drop)].groupby(["site", "i", "日"]).agg(年=("年", "first"), 拾えた=("新しく", "any")).reset_index()
    return {s: float((v["年"] * v["拾えた"]).sum() / v["年"].sum()) for s, v in q.groupby("site")}


def follow(job):
    """1 つの低下について、関わる窓の全部のずれ（218 の数え方。見込みも、この配列で学ぶ）"""
    n, e = job
    return [{"番": n, "x": x, "e": A.shifted(e["site"], e["i"], x, kind, e["日"], DROP, A.expected(e["site"], e["i"], x) if kind == "途中" else None)} for x, kind in A.near(e["site"], e["日"])]


def both(events, raw, box):
    """(道の照合のずれ, 1 基だけに入れた時のずれ)：{(番, 窓): ずれ}"""
    path, alone = {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        for site in A.SITES:
            p, ok, d = A.arrays(site, raw)
            A.write(os.path.join(tmp, "元"), site, np.array(p, float), ok, d)
            for k in range(SETS):
                os.makedirs(os.path.join(tmp, str(k), site))
                for f in ("power", "ok", "dir"):
                    os.symlink(os.path.abspath(os.path.join(box, str(k), site, f + ".npy")), os.path.join(tmp, str(k), site, f + ".npy"))
                os.symlink(os.path.join(tmp, "元", site, "power.npy"), os.path.join(tmp, str(k), site, "own.npy"))
        for k in range(SETS):
            jobs = [(n, e) for n, e in enumerate(events) if e["組"] == k]
            if jobs:
                path.update({(n, x): e for n, x, e in run(follow, jobs, os.path.join(tmp, str(k))).itertuples(index=False)})
        alone.update({(n, x): e for n, x, e in run(follow, list(enumerate(events)), os.path.join(tmp, "元")).itertuples(index=False)})
    return path, alone


def open_(events, S, B, W, path, alone):
    """events＝答え・S＝解答・B＝低下を入れない時の表・W＝いつ.csv・path と alone＝both の値"""
    r = rates(W, DROP)
    was = {(s, i, x): e < -t for s, i, x, e, t in S.merge(B[["site", "i", "x", "e"]], on=["site", "i", "x"], suffixes=("_後", ""))[["site", "i", "x", "e", "閾値"]].itertuples(index=False)}
    new = {(k, s, i, x) for k, s, i, x, h in S[["組", "site", "i", "x", "警報"]].itertuples(index=False) if h and not was[s, i, x]}
    rows, mine, solved = [], set(), {(k, s, i, x): (e, t) for k, s, i, x, e, t in S[["組", "site", "i", "x", "e", "閾値"]].itertuples(index=False)}
    if not np.isfinite([*path.values(), *alone.values(), *S["e"], *B["e"]]).all():      # 足した守り（Codex round-94 の推奨 3・本番の後）。max と NaN の比べは、途中の値の無い窓を見逃す
        raise SystemExit("止める：値の無い窓がある")
    off = max((abs(solved[events[n]["組"], events[n]["site"], events[n]["i"], x][0] - v) for (n, x), v in path.items()), default=np.nan)
    if not off <= 1e-9 or set(path) != {(n, x) for n, e in enumerate(events) for x, _ in A.near(e["site"], e["日"])} or set(path) != set(alone):
        raise SystemExit(f"止める：道の照合が合わない（いちばん大きい違い {off}）")
    for n, e in enumerate(events):
        w = [x for x, _ in A.near(e["site"], e["日"]) if (e["組"], e["site"], e["i"], x) in new]
        mine |= {(e["組"], e["site"], e["i"], x) for x in A.windows(e["site"])}
        one = [x for x, _ in A.near(e["site"], e["日"]) if alone[n, x] < -solved[e["組"], e["site"], e["i"], x][1] and not was[e["site"], e["i"], x]]
        rows.append({**e, "拾えた": bool(w), "初めに鳴った窓": w[0] if w else None, "1 基だけなら拾えた": bool(one), "予想": r[e["site"]]})
    n, got, want, solo = len(rows), *(sum(v[k] for v in rows) for k in ("拾えた", "予想", "1 基だけなら拾えた"))
    diff = (got - want) / n
    return {"低下の数": n, "拾えた数": got, "予想の数": want, "拾えた割合": got / n, "予想の割合": want / n, "差": diff,
            "答え": "はい" if abs(diff) <= LINE else "いいえ", "境目": bool(EDGE[0] <= abs(diff) <= EDGE[1]), "道の照合（比べた窓・いちばん大きい違い）": [len(path), off],
            "1 基だけなら拾えた数": solo, "比（拾えた ÷ 1 基だけなら拾えた）": got / solo if solo else None, "1 基だけなら拾えて、一緒だと拾えない": sum(v["1 基だけなら拾えた"] and not v["拾えた"] for v in rows), "一緒だと拾えて、1 基だけなら拾えない": sum(v["拾えた"] and not v["1 基だけなら拾えた"] for v in rows),
            "発電所ごと［拾えた・1 基だけなら拾えた・低下・予想の割合］": {s: [sum(v["拾えた"] for v in rows if v["site"] == s), sum(v["1 基だけなら拾えた"] for v in rows if v["site"] == s), sum(v["site"] == s for v in rows), r[s]] for s in A.SITES},
            "低下を入れていない風車で、新しく鳴った窓": len(new - mine), "低下を入れていない風車の窓": int(len(S) - len(mine)),
            "元は鳴っていて、鳴らなくなった窓": sum(1 for k, s, i, x, h in S[["組", "site", "i", "x", "警報"]].itertuples(index=False) if was[s, i, x] and not h), "一覧": rows}


def main():
    what, *a = sys.argv[1:]
    if what == "作る" and len(a) == 3:
        make(*a)
    elif what == "解く" and len(a) == 3:
        solve(*a)
    elif what == "開ける" and len(a) == 8:
        raw, box, folder, key, h1, ans, h2, out = a
        if os.path.exists(out) or digest(key) != h1 or digest(ans) != h2:
            sys.exit("止める：出力が既にあるか、指紋が違う")
        rd = lambda p: pd.read_csv(p, dtype={"x": str, "日": str})
        events = json.load(open(key, encoding="utf-8"))
        R = open_(events, rd(ans), rd(os.path.join(folder, "元.csv")), rd(os.path.join(folder, "いつ.csv")), *both(events, raw, box))
        json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(json.dumps({k: v for k, v in R.items() if k != "一覧"}, ensure_ascii=False, indent=1))
    elif what == "並列" and len(a) == 1:                                    # 本物の並列で、3 種類の関数が子に渡るかの確かめ（計算はしない）
        import pickle
        for f in (begin, plain, follow):
            pickle.dumps(f)
        d = run(ping, [1, 2, 3], a[0])
        print("並列", d["番"].tolist(), set(d["フォルダ"]) == {a[0]})
    else:
        sys.exit("止める：使い方が違う")


if __name__ == "__main__":
    main()
