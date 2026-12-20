"""段階 16-2：Penmanshiel の下見（段階 17 で、同じ書式の Kelmarsh のフォルダも渡せるようにした）。運転の状態の記録（Status）と、指令値・データのある割合だけを数える。出力や e の良し悪しは見ない。
使い方：.venv/bin/python -I 実験/66_Penmanshielの下見.py <データのフォルダ> <出力の CSV（まだ無いもの）> <年…>
出力＝年 × 風車 × 番号ごとの、回数と合計時間（時間）
"""
import glob
import io
import os
import re
import sys
import zipfile

import pandas as pd

NAME = re.compile(r"Status_[A-Za-z]+_(\d+)_(\d{4})-\d\d-\d\d_-_(\d{4})-\d\d-\d\d_\d+\.csv$")


def read_status(raw):
    """Greenbyte の Status の CSV（先頭に # の説明）→ 表。「-」と空は NaT"""
    t = raw.decode("utf-8-sig")
    k = t.index("Timestamp start")
    d = pd.read_csv(io.StringIO(t[k:]), dtype=str)
    for k, c in (("on", "Timestamp start"), ("off", "Timestamp end")):
        v = d[c].str.strip()
        d[k] = pd.to_datetime(v.where(~v.isin(["-", ""])), format="ISO8601")          # 「-」と空だけを「無し」とし、ほかに読めないものがあれば止まる
    d["Code"] = pd.to_numeric(d["Code"], errors="coerce")
    return d


def files(folder, years):
    """(年, 風車の番号, zip のパス, 中の名前) の並び"""
    out = []
    for p in sorted(glob.glob(os.path.join(folder, "*_SCADA_*.zip"))):
        if int(re.search(r"SCADA_(\d{4})", p)[1]) not in years:
            continue
        for n in zipfile.ZipFile(p).namelist():
            m = NAME.search(n)
            if m:
                out.append((int(m[2]), int(m[1]), p, n))
    return sorted(out)


def main():
    folder, out = sys.argv[1:3]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    rows = []
    J = files(folder, {int(a) for a in sys.argv[3:]})
    for y, t, p, n in J:
        d = read_status(zipfile.ZipFile(p).read(n))
        d["h"] = (d["off"] - d["on"]).dt.total_seconds() / 3600
        g = d.groupby(["Status", "Code", "Message", "IEC category"], dropna=False)
        rows.append(g.agg(n=("on", "size"), h=("h", "sum"), no_end=("off", lambda s: int(s.isna().sum()))).reset_index().assign(year=y, turbine=t))
    a = pd.concat(rows, ignore_index=True)
    a.to_csv(out, index=False)
    print("年と風車の数", a.groupby("year")["turbine"].nunique().to_dict())
    pd.set_option("display.width", 200, "display.max_rows", 400, "display.max_colwidth", 60)
    b = a.groupby(["Status", "Code", "Message"], dropna=False)[["n", "h", "no_end"]].sum()
    b["年の数"] = a.groupby(["Status", "Code", "Message"], dropna=False)["year"].nunique()
    print(b.sort_values("h", ascending=False).head(60).round(0).to_string())
    print("\n氷・寒さに関わる名前")
    print(b[b.index.get_level_values("Message").str.contains("ice|icing|iced|temp.*low|cold|frost", case=False, na=False)].round(1).to_string())
    print("\n抑制・外からの指令に関わる名前")
    print(b[b.index.get_level_values("Message").str.contains("reduc|extern|curtail|setpoint|limit|noise|sector|shadow|bat", case=False, na=False)].round(1).to_string())


if __name__ == "__main__":
    main()
