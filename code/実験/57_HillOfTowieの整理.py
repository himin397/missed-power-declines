"""段階 14-3：Hill of Towie の 10 分値を、年ごとの「時刻 × 21 基」の配列にまとめる（計算に使う列だけ）。
- 時刻は区間の始まり（元の印は区間の終わりなので 10 分引く）。月のファイルは 10 分重なるので、その月に始まる区間だけを使う
- ok＝その区間じゅう運転できて運転していた・出力の指令値が定格（抑制なし）・値が前の区間と丸ごと同じでない（止まった記録）・着氷の警報があった日でない
- 着氷の日＝どれか 1 基でも着氷に関わる警報が出ていた日（UTC・始まりの日から終わりの日まで全部。終わりの時刻が無い警報＝番号 102 は始まりの日だけ）。
  その日は全基を外す。前の年から続く警報も数える（2016〜2024 年の警報 974 件で、一番長いものは 79 時間）
使い方：.venv/bin/python -I 実験/57_HillOfTowieの整理.py <出力フォルダ> 2016 2017 …（出力がある年は飛ばす）
"""
import importlib.util
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "データ", "HillOfTowie")
ICE = {102, 8210, 8230, 8234, 8235, 8236}
STN = np.arange(2304510, 2304531)
RATED_REF = 2290.0           # 指令値の定格は 2300。これ未満は抑制とみなす
COLS = {"tblSCTurGrid": {"power": "wtc_ActPower_mean", "power_sd": "wtc_ActPower_stddev"},
        "tblSCTurbine": {"wind": "wtc_AcWindSp_mean", "rpm": "wtc_GenRpm_mean", "pa": "wtc_PitcPosA_mean", "pb": "wtc_PitcPosB_mean",
                         "pc": "wtc_PitcPosC_mean", "yaw": "wtc_NacelPos_mean", "ref": "wtc_PowerRef_endvalue"},
        "tblSCTurFlag": {"ready": "wtc_ScReToOp_timeon", "run": "wtc_ScInOper_timeon"}}


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def to_grid(d, cols, start, n):
    """縦長の表を、時刻（start から 10 分ごと n 個）× 21 基の配列に。範囲の外・知らない風車・10 分に乗らない行は捨てて数える。
    同じ時刻と風車の行が 2 つあり、値が違えば止める"""
    ts = pd.to_datetime(d["TimeStamp"], format="ISO8601") - pd.Timedelta(minutes=10)
    sec = (ts - start).dt.total_seconds().to_numpy()
    stn = d["StationId"].to_numpy()
    inside = (sec >= 0) & (sec < n * 600)
    known = np.isin(stn, STN)
    onbeat = sec % 600 == 0
    keep = inside & known & onbeat
    lost = int((inside & known & ~onbeat).sum())
    e = d[keep]
    key = pd.Series((sec[keep] // 600).astype(int) * 21 + (stn[keep] - STN[0]), index=e.index)
    dup = key.duplicated(keep=False)
    if dup.any():
        g = e.loc[dup, list(cols.values())].groupby(key[dup])
        if (g.nunique(dropna=False) > 1).to_numpy().any():
            raise RuntimeError("同じ時刻と風車の行が 2 つあり、値が違う")
    out = {}
    for k, c in cols.items():
        a = np.full(n * 21, np.nan, dtype=np.float32)
        a[key.to_numpy()] = pd.to_numeric(e[c], errors="coerce").to_numpy(dtype=np.float32)
        out[k] = a.reshape(n, 21)
    return out, lost


def make_ok(a, ice):
    """a＝配列の辞書・ice＝時刻ごとの着氷の日の印"""
    with np.errstate(invalid="ignore"):
        ok = (a["ready"] == 600) & (a["run"] == 600) & (a["ref"] >= RATED_REF)
    for k in ("power", "wind"):
        ok &= np.isfinite(a[k])
    same = np.ones_like(ok)
    same[0] = False
    for k in ("power", "power_sd", "wind", "rpm", "yaw"):
        same[1:] &= a[k][1:] == a[k][:-1]
    return ok & ~same & ~ice[:, None], same


def ice_days(on, off, start, n):
    """警報の始まりと終わり（終わりは NaT でもよい）→ 時刻ごとの着氷の日の印"""
    ice = np.zeros(n, bool)
    for a, b in zip(on, off):
        if not pd.isna(b) and b < a:
            raise RuntimeError(f"警報の終わりが始まりより前：{a}・{b}")
        first, last = (a.normalize() - start).days, ((a if pd.isna(b) else b).normalize() - start).days
        if last >= 0:
            ice[max(first, 0) * 144:(last + 1) * 144] = True
    return ice


def alarms(get, y):
    """その年の警報と、前の年の 12 月の警報（年をまたぐもののため。2016 年は前が無い）"""
    parts = [(y, m) for m in range(1, 13)] + ([(y - 1, 12)] if y > 2016 else [])
    return pd.concat([pd.read_csv(get.read_bytes(DATA, "tblAlarmLog", a, m), usecols=["TimeOn", "TimeOff", "StationNr", "Alarmcode"]) for a, m in parts])


def year(get, y):
    start = pd.Timestamp(f"{y}-01-01")
    n = int((pd.Timestamp(f"{y + 1}-01-01") - start) / pd.Timedelta(minutes=10))
    arr, lost = {}, 0
    for t, cols in COLS.items():
        parts = {k: [] for k in cols}
        for m in range(1, 13):
            s = pd.Timestamp(f"{y}-{m:02d}-01")
            d = pd.read_csv(get.read_bytes(DATA, t, y, m), usecols=["TimeStamp", "StationId", *cols.values()], low_memory=False)
            g, z = to_grid(d, cols, s, s.days_in_month * 144)
            lost += z
            for k in cols:
                parts[k].append(g[k])
        arr.update({k: np.concatenate(v) for k, v in parts.items()})
    al = alarms(get, y)
    al = al[al["Alarmcode"].isin(ICE) & al["StationNr"].isin(STN)]
    ice = ice_days(pd.to_datetime(al["TimeOn"], format="ISO8601"), pd.to_datetime(al["TimeOff"], format="ISO8601"), start, n)
    ok, same = make_ok(arr, ice)
    out = {k: arr[k] for k in ("power", "wind", "rpm", "yaw", "ref")}
    with np.errstate(invalid="ignore"):
        out["pitch"] = (arr["pa"] + arr["pb"] + arr["pc"]) / 3
    info = {"n": n, "lost": lost, "ice_days": int(ice.sum() // 144), "same": int((same & (arr["run"] == 600)).sum()),
            "curtailed": float(np.mean((arr["run"] == 600) & (arr["ref"] < RATED_REF))), "running": float(np.mean(arr["run"] == 600)), "ok": float(ok.mean())}
    return {**out, "ok": ok, "start": np.datetime64(start)}, info


def main():
    out, get = sys.argv[1], load("m55", "実験/55_HillOfTowieの取得.py")
    os.makedirs(out, exist_ok=True)
    for y in map(int, sys.argv[2:]):
        p = os.path.join(out, f"{y}.npz")
        if os.path.exists(p):
            print(y, "は既にある")
            continue
        a, info = year(get, y)
        np.savez_compressed(p + ".tmp.npz", **a)
        os.replace(p + ".tmp.npz", p)
        print(y, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in info.items()}, flush=True)


if __name__ == "__main__":
    main()
