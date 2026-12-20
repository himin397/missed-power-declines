"""段階 16-3：Penmanshiel の 10 分値を、年ごとの「時刻 × 14 基」の配列にまとめる（段階 14 の `57` と同じ形・同じ考え方）。段階 17 で、同じ書式の Kelmarsh（6 基）も渡せるようにした（どちらかは zip の名前で決まる）。
- 時刻は区間の始まり（元の印がもう始まり。2018-07〜12 の 5 基で、運転の段階の記録と合うことを確かめた）
- ok＝その区間じゅう「運転」の段階（100210）・停止の記録が重ならない・出力を下げる記録（9000・3220・245・Curtailment）が重ならない・値が前の区間と丸ごと同じでない・着氷の記録があった日でない・発電機の回転数が 900 以上（段階の記録が途切れた所の守り。2022-11-28〜29 など）
  - 運転の段階（100000 番台）は始まりの時刻だけなので、次の段階が始まるまで続くとみなす。最初の記録より前は「分からない」＝使わない
  - 指令値（Turbine Power setpoint）は、普段は風と一緒に動く値で、大きさは抑制の印にならない。**ただし、定格より低い値のまま 1 時間（6 行）以上まったく変わらない所と、その前後 1 行ずつは、頭打ちとみなして外す**（段階 17 で足した。記録に無い抑制が 2 つ見つかったため：Penmanshiel 2020-12-02〜07 に全基 206 kW・Kelmarsh 2022-09-16〜10-10 に全基 1,666 kW。使う行でこの条件に当たるのは、この 2 つだけ）
- 着氷の日＝どれか 1 基でも着氷の記録があった日（始まりの日から終わりの日まで）。その日は全基を外す
使い方：.venv/bin/python -I 実験/68_Penmanshielの整理.py <データのフォルダ> <出力フォルダ> 2018 2019 …（出力がある年は飛ばす） [--まで 2021-07]
  --まで＝この月の始まりから後の 10 分値を読まない（設計用の配列。最後の年の配列は、その月の前で終わる）
"""
import glob
import importlib.util
import os
import re
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
WT = [1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]                  # WT03 は無い
FARMS = {"Penmanshiel": WT, "Kelmarsh": [1, 2, 3, 4, 5, 6]}
RUN, REDUCED = 100210, {9000, 3220, 245}                               # P output externally reduced・Reduced power converter・Parameterized P red.（245 は Kelmarsh の T04 の 2023-02-15〜07-23 の 1 件だけ。Penmanshiel には無い）。ほかに Status が Curtailment の行
ICE = {6690, 6542, 6540, 6682}                                         # Icing (stop)・Reset of icing・(anemometer)・(dev. electr. power)
TURNING = 900.0                                                        # 発電機の回転数。正常な運転は 1,137 以上（2018〜2023 年の ok の 0.1% 点）。段階の記録が途切れて「運転」のまま止まっている所を外す守り
CAP_ROWS, CAP_KW = 6, 2040.0                                            # 指令値がこの行数以上まったく同じ値で、この大きさより低ければ、頭打ちとみなす
TEN = np.timedelta64(10, "m")
COLS = {"power": "Power (kW)", "power_sd": "Power, Standard deviation (kW)", "wind": "Wind speed (m/s)", "rpm": "Generator RPM (RPM)", "yaw": "Nacelle position (°)",
        "pa": "Blade angle (pitch position) A (°)", "pb": "Blade angle (pitch position) B (°)", "pc": "Blade angle (pitch position) C (°)", "ref": "Turbine Power setpoint (kW)"}
NAME = re.compile(r"(Turbine_Data|Status)_[A-Za-z]+_(\d+)_(\d{4}-\d\d-\d\d)_-_(\d{4}-\d\d-\d\d)_\d+\.csv$")


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


M66, M67 = load("m66", "66_Penmanshielの下見.py"), load("m67", "67_Penmanshielの信号の有無.py")


def members(folder):
    """(種類, 風車の番号, 始まりの日, zip, 中の名前) の並び"""
    out = []
    for p in sorted(glob.glob(os.path.join(folder, "*_SCADA_*.zip"))):
        for n in zipfile.ZipFile(p).namelist():
            m = NAME.search(n)
            if m:
                out.append((m[1], int(m[2]), m[3], p, n))
            elif n.lower().endswith(".csv"):
                raise RuntimeError(f"読み方の決まっていない CSV：{n}")
    return out


def turbines(folder, J):
    """フォルダの zip の名前から発電所を決め、その風車の番号の並びを返す。2 つの発電所が混じる・知らない発電所・風車が足りない時は止める"""
    farm = {os.path.basename(p).split("_SCADA_")[0] for p in glob.glob(os.path.join(folder, "*_SCADA_*.zip"))}
    if len(farm) != 1 or not farm <= set(FARMS):
        raise RuntimeError(f"発電所が 1 つに決まらない：{farm}")
    wt = FARMS[farm.pop()]
    if {t for k, t, *_ in J if k == "Status"} != set(wt) or not {t for _, t, *_ in J} <= set(wt):
        raise RuntimeError("風車の番号が、決めた並びと合わない")
    return wt


def grid(d, cols, start, n):
    """1 基の表 → 時刻（start から 10 分ごと n 個）の配列。10 分に乗らない行は捨てて数える。同じ時刻で値が違う行が 2 つあれば止める"""
    sec = (d["t"] - start).dt.total_seconds().to_numpy()
    inside, beat = (sec >= 0) & (sec < n * 600), sec % 600 == 0
    e = d[inside & beat]
    k = (sec[inside & beat] // 600).astype(int)
    dup = pd.Series(k).duplicated(keep=False).to_numpy()
    if dup.any() and (e.loc[dup, cols].groupby(k[dup]).nunique(dropna=False) > 1).to_numpy().any():
        raise RuntimeError("同じ時刻の行が 2 つあり、値が違う")
    out = {}
    for c in cols:
        a = np.full(n, np.nan, np.float32)
        a[k] = pd.to_numeric(e[c], errors="coerce").to_numpy(np.float32) if c in e else np.nan
        out[c] = a
    return out, int((inside & ~beat).sum())


def tidy(st):
    """つないだ Status の表：丸ごと同じ記録は 1 つに。同じ始まりと番号で、終わりのある記録と無い記録があれば、無い方を捨てる。
    **終わりの違う記録が 2 つあれば両方残す**（重なりを調べる時に、長い方まで外れる。2019-07-11 の WT05・06・07 に実例。Codex 段階 16・1 回目の重大）。時刻の順に並べる"""
    st = st[st["on"].notna() & st["Code"].notna()]
    st = st.sort_values(["on", "Code", "off"], kind="stable", na_position="last").drop_duplicates(["on", "off", "Code", "Status"])
    has_end = st["off"].notna().groupby([st["on"], st["Code"], st["Status"]], dropna=False).transform("any")
    return st[st["off"].notna() | ~has_end].reset_index(drop=True)


def running(st, start, n):
    """その 10 分が、丸ごと「運転」の段階に入っているか"""
    q = st[st["Code"] >= 100000]
    on, code = q["on"].to_numpy().astype("datetime64[ns]"), q["Code"].to_numpy()
    a = np.datetime64(start, "ns") + np.arange(n) * TEN
    i, j = np.searchsorted(on, a, "right") - 1, np.searchsorted(on, a + TEN, "left") - 1
    return (i == j) & (i >= 0) & (np.append(code, 0)[i] == RUN)


def touched(st, start, n):
    """記録（始まり〜終わり）が少しでも重なる 10 分の印。終わりが無ければ、始まりの日の終わりまで。終わりが始まりより前なら止める"""
    out = np.zeros(n, bool)
    for a, b in zip(st["on"], st["off"]):
        b = a.normalize() + pd.Timedelta(days=1) if pd.isna(b) else b
        if b < a:
            raise RuntimeError(f"記録の終わりが始まりより前：{a}・{b}")
        i, j = (a - start) // pd.Timedelta(minutes=10), -((start - b) // pd.Timedelta(minutes=10))
        if j > 0 or (i == 0 and j == 0):
            out[max(i, 0):max(j, i + 1)] = True
    return out


def ice_days(st, start, n):
    """着氷の記録の、始まりの日から終わりの日まで全部（終わりが無ければ始まりの日だけ）"""
    ice = np.zeros(n, bool)
    for a, b in zip(st["on"], st["off"]):
        i, j = (a.normalize() - start).days, ((a if pd.isna(b) else b).normalize() - start).days
        if j >= 0:
            ice[max(i, 0) * 144:(j + 1) * 144] = True
    return ice


def same_as_before(a):
    """出力・その標準偏差・風速・回転数・向きが、前の 10 分と丸ごと同じ（止まった記録）"""
    s = np.ones_like(a["power"], bool)
    s[0] = False
    for k in ("power", "power_sd", "wind", "rpm", "yaw"):
        s[1:] &= a[k][1:] == a[k][:-1]
    return s


def capped(ref, turning):
    """指令値が、定格より低い同じ値（丸めずに比べる）のまま CAP_ROWS 行以上続く所の印。値の無い所で途切れる。
    その間に風車が回っていた行（turning）が 1 つでもあれば、前後の、値のある 1 行ずつまで印をつける（始まりと終わりの 10 分は、途中から頭打ちが混じるため。Codex 段階 17・1 回目）。
    止まっている間の一定の指令値（Penmanshiel 206・Kelmarsh 412 など）は、前後に広げない"""
    out, have = np.zeros(len(ref), bool), np.flatnonzero(np.isfinite(ref))
    first = np.flatnonzero(np.append(True, ~(ref[1:] == ref[:-1])))
    for a, b in zip(first, np.append(first[1:], len(ref))):
        if b - a >= CAP_ROWS and ref[a] < CAP_KW:
            if turning[a:b].any():                             # 隣が値の無い行なら、次に値のある行まで
                a, b = (have[have < a][-1] if (have < a).any() else 0), (have[have >= b][0] + 1 if (have >= b).any() else len(ref))
            out[a:b] = True
    return out


def seams(out):
    """年の境をまたぐ頭打ち：フォルダの、続いた 2 つの年の指令値をつないで数え直し、印が増えた行を ok から外して書き直す。印が減ることは無い"""
    ys = sorted(int(f[:4]) for f in os.listdir(out) if re.fullmatch(r"\d{4}\.npz", f))
    for y in ys:
        if y + 1 not in ys:
            continue
        z = [dict(np.load(os.path.join(out, f"{k}.npz"))) for k in (y, y + 1)]
        n, ref = len(z[0]["ref"]), np.concatenate([a["ref"] for a in z])
        with np.errstate(invalid="ignore"):
            turning = np.concatenate([a["run"] & (a["rpm"] >= TURNING) for a in z])
        cap = np.column_stack([capped(ref[:, i], turning[:, i]) for i in range(ref.shape[1])])
        for k, a, c in ((y, z[0], cap[:n]), (y + 1, z[1], cap[n:])):
            if (a["cap"] & ~c).any():
                raise RuntimeError(f"{k}：年をつなぐと頭打ちの印が減った")
            if (c & ~a["cap"]).any():
                print(f"{k}：年をまたぐ頭打ちで、使う行を {int((a['ok'] & c).sum())} 行外した", flush=True)
                a["cap"], a["ok"] = c, a["ok"] & ~c
                path = os.path.join(out, f"{k}.npz")
                np.savez_compressed(path + ".tmp.npz", **a)
                os.replace(path + ".tmp.npz", path)


def read_one(job):
    """1 基の、その年の 10 分値"""
    y, names, start, n, until = job
    parts = [M67.read(p, m, COLS, until) for p, m in names]
    if not parts:
        return {c: np.full(n, np.nan, np.float32) for c in COLS}, 0
    return grid(pd.concat(parts, ignore_index=True), list(COLS), start, n)


def main():
    folder, out = sys.argv[1:3]
    rest = sys.argv[3:]
    until = pd.Timestamp(rest[rest.index("--まで") + 1]) if "--まで" in rest else None
    years = [int(a) for a in (rest[:rest.index("--まで")] if until is not None else rest)]
    if until is not None and (until.day != 1 or max(years) > until.year):
        sys.exit("止める：--まで は月の始まりで、年はそれより前だけ")
    os.makedirs(out, exist_ok=True)
    J = members(folder)
    WT = turbines(folder, J)
    # 年をまたぐ記録のために、Status は全部の年をつないでから使う
    st = {w: tidy(pd.concat([M66.read_status(zipfile.ZipFile(p).read(n)) for k, t, _, p, n in J if k == "Status" and t == w], ignore_index=True)) for w in WT}
    for y in years:
        path = os.path.join(out, f"{y}.npz")
        if os.path.exists(path):
            print(y, "は既にある")
            continue
        end = min(pd.Timestamp(f"{y + 1}-01-01"), until) if until is not None else pd.Timestamp(f"{y + 1}-01-01")
        start, n = pd.Timestamp(f"{y}-01-01"), int((end - pd.Timestamp(f"{y}-01-01")) / pd.Timedelta(minutes=10))
        work = [(y, [(p, m) for k, t, a, p, m in J if k == "Turbine_Data" and t == w and a[:4] == str(y)], start, n, until) for w in WT]
        with ProcessPoolExecutor(3) as ex:
            got = list(ex.map(read_one, work))
        arr = {c: np.column_stack([g[0][c] for g in got]) for c in COLS}
        run = np.column_stack([running(st[w], start, n) for w in WT])
        stop = np.column_stack([touched(s[s["Status"] == "Stop"], start, n) for s in (st[w] for w in WT)])
        cut = np.column_stack([touched(s[s["Code"].isin(REDUCED) | (s["Status"] == "Curtailment")], start, n) for s in (st[w] for w in WT)])
        ice = np.any([ice_days(s[s["Code"].isin(ICE)], start, n) for s in st.values()], axis=0)
        same = np.column_stack([same_as_before({c: arr[c][:, i] for c in arr}) for i in range(len(WT))])
        has = np.isfinite(arr["power"]) & np.isfinite(arr["wind"])
        with np.errstate(invalid="ignore"):
            slow = ~(arr["rpm"] >= TURNING)
            cap = np.column_stack([capped(arr["ref"][:, i], (run & ~slow)[:, i]) for i in range(len(WT))])
            before = run & ~stop & ~cut & has & ~same & ~ice[:, None] & ~slow
            ok = before & ~cap
            pitch = (arr["pa"] + arr["pb"] + arr["pc"]) / 3
        info = {"値がある": has.mean(), "運転": run.mean(), "運転中の停止の記録": (run & stop).mean(), "運転中の抑制": (run & cut).mean(), "運転の記録なのに回っていない行": int((run & slow & has).sum()), "止まった記録": int((run & same).sum()), "指令値の頭打ちで外した行（風車ごと）": [int(v) for v in (before & cap).sum(0)],
                "着氷の日": int(ice.sum() // 144), "ok": ok.mean(), "10 分に乗らない行": sum(g[1] for g in got)}
        np.savez_compressed(path + ".tmp.npz", **{k: arr[k] for k in ("power", "wind", "rpm", "yaw", "ref")}, pitch=pitch, ok=ok, run=run, cut=cut, cap=cap, start=np.datetime64(start))
        os.replace(path + ".tmp.npz", path)
        print(y, {k: (round(float(v), 4) if isinstance(v, float) else v) for k, v in info.items()}, "ok の割合（月ごと）",
              {m: round(float(ok[(pd.date_range(start, periods=n, freq="10min").month == m)].mean()), 2) for m in range(1, (end - pd.Timedelta(minutes=10)).month + 1)}, flush=True)
    seams(out)


if __name__ == "__main__":
    main()
