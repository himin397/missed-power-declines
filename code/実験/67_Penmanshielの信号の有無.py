"""段階 16-2：Penmanshiel の 10 分値で、どの信号がいつ・どの風車にあるかだけを数える（値の良し悪しは見ない。段階 17 で、同じ書式の Kelmarsh のフォルダも渡せるようにした）。
使い方：.venv/bin/python -I 実験/67_Penmanshielの信号の有無.py <データのフォルダ> <出力の CSV（まだ無いもの）> <年…>
出力＝月 × 風車 × 信号ごとの、値のある行の割合と、指令値が定格（2,050 kW）未満の割合・停止の記録の割合
"""
import csv
import glob
import os
import re
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

NAME = re.compile(r"Turbine_Data_[A-Za-z]+_(\d+)_(\d{4})-\d\d-\d\d_-_(\d{4})-\d\d-\d\d_\d+\.csv$")
COLS = {"wind": "Wind speed (m/s)", "power": "Power (kW)", "power_min": "Power, Minimum (kW)", "power_sd": "Power, Standard deviation (kW)",
        "ref": "Turbine Power setpoint (kW)", "ref_min": "Turbine Power setpoint, Min (kW)", "rpm": "Generator RPM (RPM)", "rpm_min": "Generator RPM, Min (RPM)",
        "rotor": "Rotor speed (RPM)", "rotor_min": "Rotor speed, Min (RPM)", "yaw": "Nacelle position (°)", "pa": "Blade angle (pitch position) A (°)",
        "pb": "Blade angle (pitch position) B (°)", "pc": "Blade angle (pitch position) C (°)", "cut": "Lost Production to Curtailment (Total) (kWh)",
        "down": "Lost Production to Downtime (kWh)", "temp": "Nacelle ambient temperature (°C)", "wdir": "Wind direction (°)", "avail": "Time-based System Avail."}


def read(p, n, cols, until=None):
    """1 基ぶんの CSV → 列の名前を短くした表（t＝印の時刻）。無い列は作らない。流し読みで、メモリは使う列の分だけ。
    2023 年の CSV には、期間の初めからの行が何十回も繰り返し入っている（1 基 3.6 GB・92 回）。繰り返しの中で値が入っているのは 1 つの行だけで、ほかは NaN。
    そこで、同じ時刻の行は「値のある方」を使う。同じ時刻に違う値が 2 つあれば止まる。時刻が戻るのは、もう読んだ時刻への時だけ許す。
    until＝この時刻（含む）から後の行は、時刻だけを見て値を読まずに捨てる"""
    stop = None if until is None else str(until).encode()
    rows, head, last, repeat = {}, None, b"", 0
    with zipfile.ZipFile(p) as z, z.open(n) as f:
        for l in f:
            if head is None:
                if l.startswith(b"# Date and time"):
                    head = [c.strip("# ") for c in next(csv.reader([l.decode("utf-8-sig")]))]
                    have = {k: head.index(c) for k, c in cols.items() if c in head}
                    ix = list(have.values())
                continue
            if stop is not None and l[:19] >= stop:
                continue
            v = l.rstrip(b"\r\n").split(b",")
            if v == [b""]:
                continue
            if len(v) != len(head):
                raise RuntimeError(f"{n}：列の数が見出しと違う行がある（{v[0].decode()}）")
            t, x = v[0], [float(v[i] or b"nan") for i in ix]
            old = rows.get(t)
            if old is None:
                if t < last:
                    raise RuntimeError(f"{n}：まだ読んでいない時刻へ戻った {last.decode()} → {t.decode()}")
                rows[t], last = x, t
                continue
            repeat += 1
            for i, (a, b) in enumerate(zip(old, x)):
                if a != a:
                    old[i] = b
                elif b == b and a != b:
                    raise RuntimeError(f"{n}：同じ時刻 {t.decode()} に違う値が 2 つある（{list(have)[i]}：{a}・{b}）")
    if head is None:
        raise RuntimeError(f"{n}：見出しの行が無い")
    d = pd.DataFrame(list(rows.values()), columns=list(have), dtype=float)
    d["t"] = pd.to_datetime([t.decode() for t in rows], format="ISO8601")
    if repeat:
        print(f"{n}：繰り返しの行 {repeat:,} をまとめて {len(d):,} 行にした", flush=True)
    return d


def files(folder, years):
    out = []
    for p in sorted(glob.glob(os.path.join(folder, "*_SCADA_*.zip"))):
        if int(re.search(r"SCADA_(\d{4})", p)[1]) not in years:
            continue
        for n in zipfile.ZipFile(p).namelist():
            m = NAME.search(n)
            if m:
                out.append((int(m[2]), int(m[1]), p, n))
    return sorted(out)


def one(job):
    y, t, p, n = job
    d = read(p, n, COLS)
    g = d.groupby(d["t"].dt.strftime("%Y-%m"))
    r = g.agg(**{k: (k, lambda s: s.notna().mean()) for k in COLS if k in d})
    for k in COLS:
        if k not in r:
            r[k] = float("nan")
    r["行"] = g.size()
    r["最初"], r["最後"] = g["t"].min(), g["t"].max()
    if "ref_min" in d:
        r["指令値が定格未満"] = g["ref_min"].apply(lambda s: (s < 2045).mean())
    if "cut" in d:
        r["抑制の損失あり"] = g["cut"].apply(lambda s: (s > 0).mean())
    if "down" in d:
        r["停止の損失あり"] = g["down"].apply(lambda s: (s > 0).mean())
    return r.reset_index(names="month").assign(turbine=t)


def main():
    folder, out = sys.argv[1:3]
    years = {int(a) for a in sys.argv[3:]}
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    J = files(folder, years)
    if {y for y, *_ in J} != years:
        sys.exit("止める：そろっていない年がある")
    with ProcessPoolExecutor(3) as ex:
        a = pd.concat(list(ex.map(one, J)), ignore_index=True)
    a.to_csv(out, index=False)
    pd.set_option("display.width", 260, "display.max_rows", 400, "display.max_columns", 60)
    print("年ごとの風車の数", pd.DataFrame(J).groupby(0)[1].nunique().to_dict())
    print(a.groupby("month").mean(numeric_only=True).drop(columns="turbine").round(2).to_string())


if __name__ == "__main__":
    main()
