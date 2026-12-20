"""段階 27：Princess Amalia の横長の CSV（1 ファイル＝1 変数・行＝時刻・列＝60 基）を配列にし、使う行の印を付ける。性能の良し悪しは計算しない。
決まりは `結果/段階27_洋上60基10年_下調べと取り決め_2026-12-17.md` の 2 節（データを見る前に書いたもの）。
- 時刻の印は区間の終わり（配布元の説明）→ 10 分引いて、区間の始まりにそろえる。配列は 2008-01-01 00:00 から 2018-01-01 00:00 の前まで
使い方（.venv/bin/python -I 実験/108_PrincessAmaliaの整理.py に続けて）：
  配列 <データのフォルダ> <出力フォルダ>        … 届いているファイルだけを .npy に（既にあれば飛ばす）
  印   <出力フォルダ> <出力の JSON（まだ無いもの）> <名前> [運転とみなす番号 …]   … ok_<名前>.npy と、外した行の数・風車と年ごとの使えた割合。
       番号を書かなければ、出力の大きい行が一番多い番号 1 つ（最初の決まり。2013 年がほぼ消えるので、番号 1・3 に直した＝取り決めの「直し」）
"""
import json
import os
import sys

import numpy as np
import pandas as pd

T = [f"G{k:03d}" for k in range(1, 61)]
FIRST, LAST, RATED = np.datetime64("2008-01-01T00:00"), np.datetime64("2018-01-01T00:00"), 2000.0
N = int((LAST - FIRST) / np.timedelta64(10, "m"))
VARS = {"power": "Power_mean", "wind": "WindSpeed_mean", "yaw": "NacelleDirection_mean", "temp": "AmbientTemperature_mean", "state": "OperatingState", "alarm": "FirstAlarm10min", "pitch": "PitchAngle_mean", "gen": "GeneratorSpeed_mean"}
LOAD, LOW, TILT, MOST = 100.0, 0.85, 3.0, 0.10                           # 運転の番号を決める出力・抑制を疑う出力の割合・翼の角度の余り（度）・外してよい割合


def read(path):
    """1 変数 → (N, 60) の float32。時刻の並び・列の名前・数でない値・同じ時刻の重なりを確かめる"""
    d = pd.read_csv(path, dtype={"TimeUTC": str}, na_values=["NaN"], low_memory=False)
    if list(d.columns) != ["TimeUTC"] + T:
        raise RuntimeError(f"列が違う：{os.path.basename(path)}")
    t = pd.to_datetime(d["TimeUTC"], format="%d-%b-%Y %H:%M:%S", errors="coerce")
    if t.isna().any():
        raise RuntimeError(f"時刻の読めない行が {int(t.isna().sum())} 行ある")
    x = d[T].to_numpy()
    if x.dtype == object:
        raise RuntimeError(f"数でない値がある：{[c for c in T if d[c].dtype == object][:5]}")
    k = (t.to_numpy("datetime64[s]") - np.timedelta64(600, "s") - FIRST.astype("datetime64[s]")).astype(np.int64)
    off = k % 600 != 0
    if off.any():
        raise RuntimeError(f"10 分に乗らない行が {int(off.sum())} 行ある")
    k //= 600
    if len(np.unique(k)) != len(k):
        raise RuntimeError("同じ時刻の行が 2 つある")
    out, inside = np.full((N, 60), np.nan, np.float32), (k >= 0) & (k < N)
    out[k[inside]] = x[inside]
    return out, {"行": len(d), "範囲の外": int((~inside).sum()), "無い時刻": int(N - inside.sum()), "値がある割合%": round(float(np.isfinite(out).mean() * 100), 2)}


def running_code(state, power):
    """出力が LOAD より大きい行が一番多い運転の番号（番号と出力の大きさの関係だけを見る）"""
    q = np.isfinite(state) & np.isfinite(power)
    codes, n = np.unique(state[q], return_counts=True)
    hot = {float(c): int(((state == c) & (power > LOAD)).sum()) for c in codes}
    return max(hot, key=hot.get), {f"{c:g}": [int(m), hot[float(c)]] for c, m in zip(codes, n)}


def tilted(pitch, power, run):
    """抑えて回っている行：出力が定格の LOW より低いのに、翼の角度が、運転の行の出力 30〜80% での中央値 ＋ TILT 度より大きい。中央値は風車ごと"""
    out, mid = np.zeros_like(run), np.full(run.shape[1], np.nan)
    for i in range(run.shape[1]):
        q = run[:, i] & (power[:, i] >= .3 * RATED) & (power[:, i] <= .8 * RATED) & np.isfinite(pitch[:, i])
        if q.any():
            mid[i] = np.median(pitch[q, i])
            with np.errstate(invalid="ignore"):
                out[:, i] = run[:, i] & (power[:, i] < LOW * RATED) & (pitch[:, i] > mid[i] + TILT)
    return out, mid


def mark(D, codes=None):
    """使う行の印と、順に外した行の数"""
    has = np.isfinite(D["power"]) & np.isfinite(D["wind"])
    code, table = running_code(D["state"], D["power"])
    R = {"値がある": int(has.sum()), "運転の状態の番号ごと（行・出力 100 kW より大きい行）": table, "運転とみなした番号": code}
    codes = list(codes or [code])
    R["使った運転の番号"] = codes
    ok = has & np.isin(D["state"], codes)
    R["運転でないので外した"] = int((has & ~ok).sum())
    bad = ok & ~(D["alarm"] == 0)
    R["警報があるか、警報の値が無いので外した"], R["うち、警報の値が無い"] = int(bad.sum()), int((ok & ~np.isfinite(D["alarm"])).sum())
    ok &= ~bad
    bad = ok & ~(D["power"] > 0)
    R["出力が 0 以下で外した"] = int(bad.sum())
    ok &= ~bad
    same = np.zeros_like(ok)
    same[1:] = np.logical_and.reduce([D[k][1:] == D[k][:-1] for k in ("power", "wind", "yaw", "gen")])
    R["前の行と丸ごと同じで外した"] = int((ok & same).sum())
    ok &= ~same
    cut, mid = tilted(D["pitch"], D["power"], ok)
    R["抑えて回っているとみなして外した"], R["同・使う行のうち%"] = int(cut.sum()), round(float(cut.sum() / ok.sum() * 100), 2)
    R["翼の角度の中央値（出力 30〜80%・度・最小〜最大）"] = [round(float(np.nanmin(mid)), 2), round(float(np.nanmax(mid)), 2)]
    R["抑制の外し方を見直す（10% を超えた）"] = bool(cut.sum() > MOST * ok.sum())
    ok &= ~cut
    R["使う行"] = int(ok.sum())
    return ok, R


def main():
    what, *a = sys.argv[1:]
    if what == "配列" and len(a) == 2:
        src, out = a
        os.makedirs(out, exist_ok=True)
        for k, v in VARS.items():
            p, q = os.path.join(src, f"PAWP_{v}.csv"), os.path.join(out, k + ".npy")
            if os.path.exists(q) or not os.path.exists(p):
                print(k, "は既にある" if os.path.exists(q) else "は未着", flush=True)
                continue
            x, r = read(p)
            np.save(q + ".tmp.npy", x)
            os.replace(q + ".tmp.npy", q)
            print(k, r, flush=True)
    elif what == "印" and len(a) >= 3:
        out, js, name, codes = *a[:3], [float(v) for v in a[3:]]
        ok_file = os.path.join(out, f"ok_{name}.npy")
        if os.path.exists(js) or os.path.exists(ok_file):
            sys.exit("止める：出力が既にある")
        D = {k: np.load(os.path.join(out, k + ".npy"), mmap_mode="r") for k in VARS}
        ok, R = mark(D, codes)
        R["運転の状態の番号ごと（行・出力 100 kW より大きい行）"] = {k: v for k, v in R["運転の状態の番号ごと（行・出力 100 kW より大きい行）"].items() if v[0] > 100000}
        y = (FIRST + np.arange(N) * np.timedelta64(10, "m")).astype("datetime64[Y]").astype(int) + 1970
        R["使えた割合%（年ごと・風車の最小・中央値・最大）"] = {int(v): [round(float(f(ok[y == v].mean(0)) * 100), 1) for f in (np.min, np.median, np.max)] for v in np.unique(y)}
        R["使えた割合%（風車ごと・2009-01〜2015-09）"] = dict(zip(T, (ok[(FIRST + np.arange(N) * np.timedelta64(10, "m") >= np.datetime64("2009-01-01")) & (FIRST + np.arange(N) * np.timedelta64(10, "m") < np.datetime64("2015-10-01"))].mean(0) * 100).round(1).tolist()))
        np.save(ok_file, ok)
        json.dump(R, open(js, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(json.dumps(R, ensure_ascii=False, indent=1))
    else:
        sys.exit("止める：使い方が違う")


if __name__ == "__main__":
    main()
