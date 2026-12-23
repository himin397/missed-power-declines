"""段階 69：Hill of Towie の 2026 年の 10 分値を、57 と同じ決まりで配列にし、入り切りの状態と、向きのずらしの命令（10 分の中の平均と、最大と最小の差）を付ける。月ごとに 1 つのファイル。
調整に使う 2026-01 と、最後の確かめに残す 2026-02〜04 を、別々に作る（指紋の前は 01 だけ）。
使い方：.venv/bin/python -I 実験/199_2026年の10分値の整理.py <入り切りの記録のフォルダ> <出力フォルダ> 01 [02 03 04]（ある月は飛ばす）"""
import importlib.util
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


S = load("m57", "57_HillOfTowieの整理.py")
TEN = np.timedelta64(10, "m").astype("timedelta64[us]").astype("int64")


def held(t, v, start, n):
    """変わった時だけ書かれる記録（時刻 t〔マイクロ秒の整数〕・値 v）→ 10 分ごとの（時間で重みを付けた平均, 最小, 最大）。前の値が続くとみなす。最初の記録より前を含む 10 分は NaN"""
    o = np.argsort(t, kind="stable")
    t, v = np.asarray(t, "int64")[o], np.asarray(v, float)[o]
    edge = start + TEN * np.arange(n + 1)
    mean, low, high = (np.full(n, np.nan) for _ in range(3))
    for k in range(n):
        a, b = np.searchsorted(t, edge[k], "right") - 1, np.searchsorted(t, edge[k + 1], "left")
        if a < 0:
            continue
        x, w = v[a:b], np.diff(np.r_[edge[k], t[a + 1:b], edge[k + 1]])
        mean[k], low[k], high[k] = (x * w).sum() / TEN, x[w > 0].min(), x[w > 0].max()
    return mean, low, high


def tag(folder, i, y, m, name, start, n):
    """風車 i の 1 か月分の記録（日ごとのファイル）を 10 分ごとに"""
    days = pd.Timestamp(f"{y}-{m:02d}-01").days_in_month
    d = pd.concat([pd.read_parquet(os.path.join(folder, str(S.STN[0] + i), f"{y}-{m:02d}-{k:02d}_{name}.prq")) for k in range(1, days + 1)])
    return held(d.index.to_numpy().astype("datetime64[us]").astype("int64"), d.iloc[:, 0].to_numpy(), start, n)


def month(get, folder, y, m):
    s = pd.Timestamp(f"{y}-{m:02d}-01")
    n = s.days_in_month * 144
    arr = {}
    for t, cols in S.COLS.items():
        d = pd.read_csv(get.read_bytes(S.DATA, t, y, m), usecols=["TimeStamp", "StationId", *cols.values()], low_memory=False)
        g, _ = S.to_grid(d, cols, s, n)
        arr.update(g)
    al = pd.concat([pd.read_csv(get.read_bytes(S.DATA, "tblAlarmLog", a, b), usecols=["TimeOn", "TimeOff", "StationNr", "Alarmcode"]) for a, b in ((y, m), (y, m - 1) if m > 1 else (y - 1, 12))])
    al = al[al["Alarmcode"].isin(S.ICE) & al["StationNr"].isin(S.STN)]
    ice = S.ice_days(pd.to_datetime(al["TimeOn"], format="ISO8601"), pd.to_datetime(al["TimeOff"], format="ISO8601"), s, n)
    ok, _ = S.make_ok(arr, ice)
    start = int(np.datetime64(s, "us").astype("int64"))
    T = [tag(folder, i, y, m, "toggle", start, n) for i in range(21)]
    O = [tag(folder, i, y, m, "offset", start, n) for i in range(21)]
    col = lambda X, k: np.column_stack([x[k] for x in X])
    return {"power": arr["power"], "yaw": arr["yaw"], "wind": arr["wind"], "ok": ok, "on": col(T, 0), "offset": col(O, 0), "offset_range": col(O, 2) - col(O, 1), "start": np.datetime64(s)}, int(ice.sum() // 144)


if __name__ == "__main__":
    folder, out = sys.argv[1:3]
    os.makedirs(out, exist_ok=True)
    get = load("m55", "55_HillOfTowieの取得.py")
    for m in sys.argv[3:]:
        p = os.path.join(out, f"2026-{m}.npz")
        if os.path.exists(p):
            print(m, "は既にある")
            continue
        a, ice = month(get, folder, 2026, int(m))
        np.savez_compressed(p + ".tmp.npz", **a)
        os.replace(p + ".tmp.npz", p)
        print(m, "行", len(a["ok"]), "・使える割合", round(float(a["ok"].mean()), 3), "・着氷の日", ice, "・入り切りが 0 か 1 だけの 10 分", round(float(np.isin(a["on"], (0, 1)).mean()), 4), flush=True)
