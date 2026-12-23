"""段階 45（記述だけ・判定はしない）：Kelmarsh と Penmanshiel の主の風速（Wind speed）が、週ごとにセンサー 1・2 のどちらに沿っているかを、研究で使った全部の年で数える。
段階 43 は Kelmarsh の 2018 年だけを見た。ほかの年・Penmanshiel に、別の切り替えが無いかを見る。
週の状態：位置＝中央値(主−2)÷中央値(1−2) が 0.25 未満＝「2」、0.75 より上＝「1」、あいだ＝「中」、|中央値(1−2)| < 0.1 m/s＝「近い」（`weekly` の説明。1 回目の版の「差の絶対値どうしの比」は使っていない）。
【足し 2026-12-19・Codex round-46 の重大】中央値どうしの比は、符号の打ち消し合いで行ごとの様子と食い違うことがあるので、行ごとの指標も出す：
行ごとの位置の中央値（|1−2| ≥ 0.1 m/s の行だけ）・その行の数・主が 2 に近い行の割合・1 が 2 より大きい行の割合と、行ごとの位置による状態（「状態_行」。差のある行が 50 未満の週は「近い」）。
使い方：.venv/bin/python -I 実験/142_主の風速が沿うセンサーの年ごとの確かめ.py <データのフォルダ（Kelmarsh か Penmanshiel）> <最初の年> <最後の年> <出力の JSON（まだ無いもの）>
"""
import glob
import importlib.util
import json
import os
import re
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
COLS = {"wind": "Wind speed (m/s)", "s1": "Wind speed Sensor 1 (m/s)", "s2": "Wind speed Sensor 2 (m/s)", "power": "Power (kW)"}
ROW_GAP, ROW_MIN = 0.1, 50        # 行ごとの位置を出す行の差の下限（m/s）・状態_行を決める差のある行の下限
NAME = re.compile(r"Turbine_Data_([A-Za-z]+)_(\d+)_(\d{4})-\d\d-\d\d_-_(\d{4})-\d\d-\d\d_\d+\.csv$")


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def jobs(folder, y0, y1):
    out = []
    for p in sorted(glob.glob(os.path.join(folder, "*_SCADA_*.zip"))):
        for n in zipfile.ZipFile(p).namelist():
            m = NAME.search(n)
            if m and y0 <= int(m[3]) <= y1:
                out.append((p, n, int(m[2])))
    return out


def one(job):
    p, n, wt = job
    M67 = load("m67", "67_Penmanshielの信号の有無.py")
    d = M67.read(p, n, COLS)
    keep = np.isfinite(d[["wind", "s1", "s2", "power"]]).all(axis=1) & (d["power"] > 0) & d["s1"].between(3, 15)
    return wt, d.loc[keep, ["t", "wind", "s1", "s2"]]


def weekly(d):
    """【直し 2026-12-19・1 回目の版の後】1 回目は差の絶対値の中央値で状態を決めたが、冬はセンサーの間の差が小さく、主が 2 に沿ったままでも「中」になった。
    位置＝中央値(主−2) ÷ 中央値(1−2)（0＝2 に沿う・0.5＝真ん中・1＝1 に沿う）で状態を決める。1−2 の中央値が 0.1 m/s 未満の週は「近い」（決めない）"""
    d = d.assign(d1=(d["wind"] - d["s1"]).abs(), d2=(d["wind"] - d["s2"]).abs(), r=d["s2"] / d["s1"] - 1, m2=d["wind"] - d["s2"], g12=d["s1"] - d["s2"])
    g = d.groupby(d["t"].dt.to_period("W-SUN"))
    w = pd.DataFrame({"行": g.size(), "主と1の差": g["d1"].median(), "主と2の差": g["d2"].median(), "2÷1−1": g["r"].median(),
                      "主−2": g["m2"].median(), "1−2": g["g12"].median()})
    w["位置"] = w["主−2"] / w["1−2"]
    w["状態"] = np.where(w["1−2"].abs() < 0.1, "近い", np.where(w["位置"] < 0.25, "2", np.where(w["位置"] > 0.75, "1", "中")))
    # 行ごとの指標（Codex round-46 の重大で足した）
    big = d["g12"].abs() >= ROW_GAP
    dd = d.assign(p=np.where(big, d["m2"] / d["g12"].where(big), np.nan), near2=(d["d2"] < d["d1"]).astype(float), s1big=(d["g12"] > 0).astype(float), big=big.astype(int))
    g2 = dd.groupby(dd["t"].dt.to_period("W-SUN"))
    w["差のある行"] = g2["big"].sum()
    w["行ごとの位置の中央値"] = g2["p"].median()
    w["2に近い行の割合"] = g2["near2"].mean()
    w["1が大きい行の割合"] = g2["s1big"].mean()
    p = w["行ごとの位置の中央値"]
    w["状態_行"] = np.where(w["差のある行"] < ROW_MIN, "近い", np.where(p < 0.25, "2", np.where(p > 0.75, "1", "中")))
    w.index = [str(p.start_time.date()) for p in w.index]
    return w


def runs_row(w, least=100):
    """行ごとの位置による状態の並びを、続いた区間にまとめる（runs と同じ形）"""
    v = w[w["行"] >= least]
    out = []
    for k, s in zip(v.index, v["状態_行"]):
        if out and out[-1][2] == s:
            out[-1][1], out[-1][3] = k, out[-1][3] + 1
        else:
            out.append([k, k, s, 1])
    return out


def runs(w, least=100):
    """行が least 以上の週の状態の並びを、続いた区間にまとめる [(最初の週, 最後の週, 状態, 週の数)]"""
    v = w[w["行"] >= least]
    out = []
    for k, s in zip(v.index, v["状態"]):
        if out and out[-1][2] == s:
            out[-1][1], out[-1][3] = k, out[-1][3] + 1
        else:
            out.append([k, k, s, 1])
    return out


def candidates(weeks, start, end, least=100, min_len=4):
    """3b 節の「持続的な切り替えの候補」：行 least 以上で状態_行が「1」か「中」の週が、暦の上で続いて（隣の週との差がちょうど 7 日）
    min_len 週以上。weeks＝{週の月曜: {"行":…, "状態_行":…}}。返り値：[(最初の週, 最後の週, 週の数)]
    【足し 2026-12-19・Codex round-48 の推奨】前は本文の数を別の書き捨ての集計で出し、行の足りない週を飛ばしてつないでいた"""
    import datetime as dt
    ks = sorted(k for k in weeks if start <= k <= end and weeks[k]["行"] >= least and weeks[k]["状態_行"] in ("1", "中"))
    out, cur = [], []
    for k in ks:
        if cur and (dt.date.fromisoformat(k) - dt.date.fromisoformat(cur[-1])).days == 7:
            cur.append(k)
        else:
            if len(cur) >= min_len:
                out.append((cur[0], cur[-1], len(cur)))
            cur = [k]
    if len(cur) >= min_len:
        out.append((cur[0], cur[-1], len(cur)))
    return out


def main_candidates(src, start, end, out):
    """保存した出力（行ごとの JSON）から、候補の連なりを作って書く"""
    if os.path.exists(out):
        raise SystemExit(f"出力が既にある：{out}")
    d = json.load(open(src, encoding="utf-8"))
    res = {t: candidates(v["週ごと"], start, end) for t, v in d.items()}
    with open(out, "x", encoding="utf-8") as f:
        json.dump({"期間": [start, end], "候補": res, "数": sum(len(v) for v in res.values())}, f, ensure_ascii=False, indent=1)
    print("候補の数", sum(len(v) for v in res.values()), {t: v for t, v in res.items() if v})


def main():
    if sys.argv[1] == "候補":                      # .venv/bin/python -I 実験/142_… 候補 <行ごとの JSON> <最初の日> <最後の日> <出力>
        return main_candidates(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    folder, y0, y1, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    if os.path.exists(out):
        raise SystemExit(f"出力が既にある：{out}")
    J = jobs(folder, y0, y1)
    print(len(J), "個の CSV", flush=True)
    parts = {}
    with ProcessPoolExecutor(3) as ex:
        for wt, d in ex.map(one, J):
            parts.setdefault(wt, []).append(d)
            print("済み", wt, len(d), flush=True)
    res = {}
    for wt in sorted(parts):
        w = weekly(pd.concat(parts[wt], ignore_index=True).sort_values("t"))
        res[f"T{wt:02d}"] = {"続いた状態（行 100 以上の週）": runs(w), "続いた状態_行（行 100 以上の週）": runs_row(w), "週ごと": w.round(4).to_dict(orient="index")}
    with open(out, "x", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    for t, v in res.items():
        print(t, [r for r in v["続いた状態（行 100 以上の週）"] if r[3] >= 4])


if __name__ == "__main__":
    main()
