"""段階 75 の指紋の前の確かめ（見直し係の候補 1・4）。SCADA は切の時間（偶数の時間）だけを使う。
  1. 時計：制御の記録の SMV6 の風速と、SCADA の SMV6 の風速の、時間をずらした時の相関（−180〜180 分）。月ごと。夏時間の切り替え 2020-03-29 をまたぐ
  2. 時計：切の時間の、SMV6 の向き − 相手の風向き。命令 15 度以上の帯と、命令 0 の帯（本当に切なら差はほぼ 0）
  3. 命令の表を当てる風向きと風速のずれ：制御の記録 − 相手 4 基の平均（10 分値）
  4. 入の時間に、命令が出るはずの風なのに印の無い分（制御の記録だけ）
使い方：.venv/bin/python -I 実験/231_段階75_時計と命令の確かめ.py <データのフォルダ> <出力の JSON（まだ無いもの）>"""
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

s = importlib.util.spec_from_file_location("m228", os.path.join(os.path.dirname(os.path.abspath(__file__)), "228_向きをずらす試験.py"))
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)
wrap = lambda a: (a + 180) % 360 - 180
folder, out = sys.argv[1:]
R = {}

c = pd.read_csv(os.path.join(folder, M.LOG), parse_dates=["time"]).set_index("time")
c.columns = [k.replace("control_log_", "") for k in c.columns]
q = pd.read_csv(os.path.join(folder, M.SCADA), usecols=["time", "wind_speed_6_avg", "nacelle_position_6_avg"], parse_dates=["time"])
q = q[(M.hour(q["time"]) % 2 == 0) & (q["time"].dt.minute >= 10)].set_index("time")
R["1. ずらした分ごとの相関（いちばん高い所・0 分・その次に高い所）"] = {}
for name, a, b in (("全部", "2020-02-17", "2020-05-25"), ("2月", "2020-02-17", "2020-03-01"), ("3月（28 日まで）", "2020-03-01", "2020-03-29"), ("3 月 29 日〜4 月", "2020-03-29", "2020-05-01"), ("5月", "2020-05-01", "2020-05-25")):
    x = q.loc[(q.index >= a) & (q.index < b), "wind_speed_6_avg"].dropna()
    r = {k: float(np.corrcoef(*pd.DataFrame({"a": x.to_numpy(), "b": c["wind_speed_avg"].reindex(x.index + pd.Timedelta(minutes=k)).to_numpy()}).dropna().to_numpy().T)[0, 1]) for k in range(-180, 181)}
    o = sorted(r, key=r.get, reverse=True)
    R["1. ずらした分ごとの相関（いちばん高い所・0 分・その次に高い所）"][name] = {"最大": [o[0], r[o[0]]], "0 分": r[0], "次": [o[1], r[o[1]]], "行": len(x)}

X, T = M.tens(folder, True), M.table(folder)
d, v = M.farm(X)
o = M.command(T, d, v)
g, on6 = wrap(X["face"] - d), np.isfinite(d) & np.isfinite(X["face"])
R["2. 切の時間の、SMV6 の向き − 相手の風向き（度。中央値・5・95% 点・行）"] = {k: [*(float(z) for z in np.quantile(g[on6 & m], (.5, .05, .95))), int((on6 & m).sum())] for k, m in (("命令 15 度以上", o >= 15), ("命令 5 度以上", o >= 5), ("命令 0・風向き 240〜260 度", (o == 0) & (d >= 240) & (d < 260)), ("命令 0・風向き 180〜200 度", (o == 0) & (d >= 180) & (d < 200)))}

e = c.index.floor("10min")
sin, cos = (np.asarray(f(np.deg2rad(c["wind_direction_filt_60s_deg_avg"]))) for f in (np.sin, np.cos))
L = pd.DataFrame({"s": sin, "c": cos, "v": c["wind_speed_filt_60s_avg"].to_numpy()}, index=e).groupby(level=0).mean().reindex(X["time"])
dl, vl = np.rad2deg(np.arctan2(L["s"], L["c"])).to_numpy() % 360, L["v"].to_numpy()
near = np.isfinite(d) & np.isfinite(dl) & (d >= 195) & (d < 245)                       # d があるのは切の時間だけ
R["3. 制御の記録 − 相手 4 基（切の時間・風向き 195〜245 度。中央値・5・95% 点・行）"] = {"風向き（度）": [*(float(z) for z in np.quantile(wrap(dl - d)[near], (.5, .05, .95))), int(near.sum())], "風速（m/s）": [float(z) for z in np.quantile((vl - v)[near], (.5, .05, .95))]}
ol = M.command(T, dl, vl)
R["3b. 切の時間の 10 分を、2 つの風向きで命令 5 度以上かに分けた数（行＝制御の記録・列＝相手 4 基。［両方・記録だけ・相手だけ］）"] = [int(((ol >= 5) & (o >= 5) & near).sum()), int(((ol >= 5) & (o < 5) & near).sum()), int(((ol < 5) & (o >= 5) & near).sum())]
R["3c. 相手 4 基で命令 0 の 10 分のうち、記録では 5 度以上（切の時間・全部の風向き。数・分母）"] = [int(((ol >= 5) & (o == 0) & np.isfinite(d)).sum()), int(((o == 0) & np.isfinite(d)).sum())]
odd = (M.hour(c.index.to_series()) % 2 == 1) & (c.index.minute >= 10)
z = c[odd]
want = M.command(T, z["wind_direction_filt_60s_deg_avg"].to_numpy(), z["wind_speed_filt_60s_avg"].to_numpy()) >= 5
R["4. 入の時間に、命令 5 度以上のはずの分（分母・印が無い・実際の命令が 5 度に満たない）"] = [int(want.sum()), int((want & (z["offset_active_avg"] < 1).to_numpy()).sum()), int((want & (z["offset_avg"].abs() < 5).to_numpy()).sum())]
with open(out, "x", encoding="utf-8") as f:
    json.dump(R, f, ensure_ascii=False, indent=1)
print(json.dumps(R, ensure_ascii=False, indent=1))
