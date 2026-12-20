"""段階 27：決めた方法（道具箱/mihari.py の計算の部品をそのまま使う）を、Princess Amalia の 60 基に当てる。判定は `110`。
決まり＝`結果/段階27_洋上60基10年_下調べと取り決め_2026-12-17.md`（データを見る前に書いたもの）。
使い方（.venv/bin/python -I 実験/109_洋上60基の計算.py に続けて）：
  急な低下       <108 の出力フォルダ> <出力の CSV（まだ無いもの）>   … 2009-01〜2015-09・1 か月ごとの e（閾値を作るのに全部の月が要る）
  ゆっくり       <108 の出力フォルダ> <出力の CSV>                   … 同じ期間・g 年離れた 12 か月どうしの e
  並び <主|全部> <108 の出力フォルダ> <出力の CSV>                   … 自分の風速計との、10 日ごとのずれ（主＝2009-01〜2015-09 の窓・全部＝2009-01〜2017-12 の窓）
"""
import importlib.util
import os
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


M = load("mihari", os.path.join(os.path.dirname(HERE), "道具箱", "mihari.py"))
F108 = np.datetime64("2008-01-01", "D")
T = [f"G{k:03d}" for k in range(1, 61)]
MAIN, ALL = ("2009-01", "2015-10"), ("2009-01", "2018-01")                # 終わりの月は含まない


def start(folder, meta):
    M.start(folder, meta)


def call(a):
    return a[0](a[1])


def fast(j):
    return M.task_fast(j)


def slow(j):
    return M.task_slow(j)


def series(j):
    """mihari.task_blocks と同じ計算で、傾きではなく 10 日ごとのずれそのものを返す（低下を後から入れて数えるため）"""
    got = {}
    keep = M.slope
    M.slope = lambda E, w: (got.update(E=np.array(E), w=np.array(w)), keep(E, w))[1]
    try:
        r = M.task_blocks(j)
    finally:
        M.slope = keep
    b, i = j
    if not got:
        return [{"b": b, "turbine": T[i], "まとまり": -1, "n": 0, "E": np.nan, "理由": r["理由"]}]
    return [{"b": b, "turbine": T[i], "まとまり": k, "n": int(n), "E": e, "理由": ""} for k, (e, n) in enumerate(zip(got["E"], got["w"]))]


def prepare(src, span, tmp):
    """span の期間だけを切り出し、mihari が読む形（power・wind・ok・dir・cube）に書く"""
    a, z = (int((np.datetime64(v, "M").astype("datetime64[D]") - F108).astype(int)) * 144 for v in span)
    mark = "ok_主" if tuple(span) == MAIN else "ok_全部"                    # 主＝運転の番号 1・3／全部＝1・2・3（取り決めの「直し」）
    D = {k: np.load(os.path.join(src, (mark if k == "ok" else k) + ".npy"), mmap_mode="r")[a:z] for k in ("power", "wind", "yaw", "temp", "ok")}
    ok = np.array(D["ok"])
    # 気圧は無いので一定。気温は 1 度きざみで、風車ごとに欠けうるので、発電所の中央値を使う（1 基の温度計の狂いを避ける）
    with np.errstate(invalid="ignore"):
        t = pd.DataFrame(np.array(D["temp"])).median(axis=1).to_numpy(float)
    rho = 1013.25 * 100.0 / (287.05 * (t + 273.15)) / 1.225
    wind = np.where(np.isfinite(rho)[:, None], D["wind"], np.nan).astype(np.float32)
    for k, v in {"power": np.array(D["power"]), "wind": wind, "ok": ok, "dir": M.farm_direction(np.array(D["yaw"]), ok), "cube": np.repeat(np.cbrt(rho)[:, None], 60, 1)}.items():
        np.save(os.path.join(tmp, k + ".npy"), v)
    print("期間", span, "・使う行", int(ok.sum()), "・気温の無い時刻", int((~np.isfinite(rho)).sum()), flush=True)


def jobs(what, span):
    f, z = (np.datetime64(v, "M") for v in span)
    n = range(60)
    if what == "急な低下":
        a = f + M.LEARN
        return fast, [(str(a + k), i) for k in range(int((z - M.SPAN - a).astype(int)) + 1) for i in n]
    if what == "ゆっくり":
        return slow, [(str(f + b), g, i) for g in range(1, 20) for b in range(0, 240, M.STEP) if f + b + 12 * (g + 1) <= z for i in n]
    W = [str(f + k) for k in range(0, int((z - M.LONG - f).astype(int)) + 1, M.SHIFT)]
    return series, [(b, i) for b in W + ([str(z - M.LONG)] if str(z - M.LONG) not in W else []) for i in n]


def main():
    what, *a = sys.argv[1:]
    span = MAIN
    if what == "並び":
        span = {"主": MAIN, "全部": ALL}[a[0]]
        a = a[1:]
    src, out = a
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    f, J = jobs(what, span)
    with tempfile.TemporaryDirectory() as tmp:
        prepare(src, span, tmp)
        print(what, len(J), "個の仕事", flush=True)
        with get_context("spawn").Pool(6, start, (tmp, {"first": span[0], "rated": 2000.0})) as pool:
            r = []
            for k, x in enumerate(pool.imap(call, [(f, j) for j in J], chunksize=4)):
                r += x if isinstance(x, list) else [x]
                if k % 300 == 299:
                    print(k + 1, flush=True)
    d = pd.DataFrame(r)
    if "i" in d:
        d["turbine"] = [T[i] for i in d.pop("i")]
    d.to_csv(out, index=False)
    print(out, len(d), "行")


if __name__ == "__main__":
    main()
