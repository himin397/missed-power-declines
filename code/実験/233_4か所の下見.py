"""案 2 の 4 か所の下見：列の名前・単位・形・時刻の範囲・空の割合だけを出す。値の大きさ・分布は出さない（docs/進め方.md の区分）。
使い方：uv run --no-project --isolated --with netCDF4 --with pandas --with pyarrow python -I 実験/233_4か所の下見.py <データのフォルダ>"""
import os
import sys

import netCDF4
import numpy as np
import pandas as pd

D = sys.argv[1]
for f in ("Norrekaer/norre_m2_all.nc", "Norrekaer/norre_m2_concurent.nc", "Brazil/UEPS_v1.nc", "Brazil/UEBB_v1.nc"):
    print("=====", f)
    with netCDF4.Dataset(os.path.join(D, f)) as z:
        stack = [("", z)]
        while stack:
            path, g = stack.pop()
            stack += [(f"{path}/{k}", v) for k, v in g.groups.items()]
            print("--", path or "/", {k: len(v) for k, v in g.dimensions.items()}, {k: str(getattr(g, k))[:300] for k in g.ncattrs()})
            for n, v in g.variables.items():
                note = {k: str(getattr(v, k))[:120] for k in v.ncattrs() if k not in ("_FillValue", "valid_range", "actual_range", "valid_min", "valid_max", "scale_factor", "add_offset")}
                x, extra = None, ""
                if v.dtype != str and v.size < 3e7:
                    x = np.ma.filled(v[...].astype(float), np.nan) if np.issubdtype(v.dtype, np.number) else None
                if x is not None:
                    extra = f" 空 {np.isnan(x).mean():.3f}"
                    if "time" in n.lower() and "since" in str(getattr(v, "units", "")):
                        t = netCDF4.num2date(x[np.isfinite(x)][[0, -1]], v.units, only_use_cftime_datetimes=False)
                        s = np.diff(x[np.isfinite(x)])
                        extra += f" 時刻 {t[0]}〜{t[1]} 間隔の中央値 {np.median(s)} 単位 {v.units} 並び {'昇順' if (s > 0).all() else '乱れ'}"
                print("  ", n, v.dimensions, v.shape, v.dtype, note, extra)
print("===== SDWPF README")
print(open(os.path.join(D, "SDWPF/README"), encoding="utf-8").read())
q = pd.read_parquet(os.path.join(D, "SDWPF/sdwpf_2001_2112_full.parquet"))
print(q.shape, dict(q.dtypes.astype(str)))
print("空の割合", q.isna().mean().round(4).to_dict())
t = pd.to_datetime(q["Tmstamp"]) if "Tmstamp" in q else None
if t is not None:
    print("時刻", t.min(), t.max(), "風車", q["TurbID"].nunique(), "重なり", int(q.duplicated(["TurbID", "Tmstamp"]).sum()), "1 基あたりの行", q.groupby("TurbID").size().agg(["min", "max"]).to_dict())
print(pd.read_csv(os.path.join(D, "SDWPF/sdwpf_turb_location_elevation.csv"), nrows=0).columns.tolist())
