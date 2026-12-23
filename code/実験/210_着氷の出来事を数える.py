"""段階 71（確かめ）：着氷のように、自然に起きて元に戻る変化で、相手の風車と比べる物差しに使える出来事が、手元の公開データに何件あるか。
取り決め＝`結果/段階71_自然に起きる入り切りが何件あるか_取り決め_2026-12-20.md`
**出力の値は見ない。** 使うのは、着氷の記録（始まり・終わり・風車・番号）と、運転の印（その 10 分じゅう運転していて、抑制が無く、値の記録がある。出力は「値があるか」だけ）
  始まりの印＝着氷の検知・停止の番号（START）。解除の知らせ（6542）は、始まりには使わず、相手から外す時だけに使う
  発電所の出来事：どれかの風車の始まりの印を時刻の順につなぎ、前の記録の終わりから 24 時間を越えて空いたら、別の出来事とする
  使える（風車の）出来事：その出来事で風車 i に初めて印が付いた時刻 t について、
    前＝t の前の 6 時間（36 行）のうち、「i が運転していて、相手が半分以上（i を除く全部の風車の数の半分）運転している」行が 18 以上。相手＝t の 24 時間前から 6 時間後までに着氷の記録（全部の番号）が重ならない風車
    基準＝出来事の始まりの前の 7 日（前の出来事の終わりより後だけ）に、同じ条件の行が 144 以上
    戻り＝出来事の終わりの後の 7 日（次の出来事の始まりより前だけ）に、同じ条件の行が 144 以上
  発電所の出来事は、使える風車が 1 基でもあれば「使える」
使い方（.venv/bin/python -I 実験/210_着氷の出来事を数える.py に続けて）：
  印 <結果/生> <発電所> <出力の npz（まだ無いもの）>      … 着氷の記録と運転の印だけを取り出す（発電所＝Hill・Pen・Kel）
  数える <印の npz…> <出力の JSON（まだ無いもの）>"""
import glob
import importlib.util
import json
import os
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "データ")


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


TEN = pd.Timedelta(minutes=10)
SITES = {"Hill": ("2016-01-01", "2026-01-01"), "Pen": ("2018-06-01", "2024-01-01"), "Kel": ("2018-01-01", "2025-01-01")}
FOLDER = {"Pen": "Penmanshiel", "Kel": "Kelmarsh"}
OLD = {"Hill": "段階14/配列2", "Pen": "段階17/配列_Pen2", "Kel": "段階17/配列_Kel2"}                            # 値があるか・回転数・頭打ちの印を読む所
START = {"Hill": {102, 8210, 8230, 8234, 8235, 8236}, "Pen": {6690, 6540, 6682}, "Kel": {6690, 6540, 6682}}   # 着氷の検知・停止
CLEAR = {6542}                                                            # 解除の知らせ（Reset of icing）。始まりには使わない
POWER = {8230, 6682}                                                      # 名前が「低いトルク」「電気出力のずれ」＝出力から作ると読める番号（仮説。説明書では確かめていない）
MAIN = {"前の時間": 6, "相手の割合": .5, "空き": 24, "除く番号": ()}
OTHERS = [{**MAIN, "前の時間": 3}, {**MAIN, "前の時間": 12}, {**MAIN, "相手の割合": .25}, {**MAIN, "空き": 48}, {**MAIN, "空き": 168}, {**MAIN, "除く番号": (8230, 6682)}, {**MAIN, "除く番号": (6540, 6682)}]
SEEN = "2019"                                                             # 定義を決める時に記録を開いた年（Hill 2016〜2018）より後
CALM_BEFORE, CALM_AFTER, WEEK, DAY, ENOUGH = 24, 6, 7, 144, 10            # 相手に記録が無い時間（前・後）・基準と戻りを見る日数・要る行・次へ進む件数


# ---------- 着氷の記録と運転の印だけを取り出す ----------
def hill_month(job):
    """その月の、運転の印（月に始まる 10 分 × 21 基）と、着氷の記録"""
    y, m = job
    G, H = load("m55", "55_HillOfTowieの取得.py"), load("m57", "57_HillOfTowieの整理.py")
    s = pd.Timestamp(f"{y}-{m:02d}-01")
    n, got = s.days_in_month * 144, {}
    for t, cols in (("tblSCTurFlag", {"ready": "wtc_ScReToOp_timeon", "run": "wtc_ScInOper_timeon"}), ("tblSCTurbine", {"ref": "wtc_PowerRef_endvalue"})):
        d = pd.read_csv(G.read_bytes(H.DATA, t, y, m), usecols=["TimeStamp", "StationId", *cols.values()], low_memory=False)
        got.update(H.to_grid(d, cols, s, n)[0])
    with np.errstate(invalid="ignore"):
        run = (got["ready"] == 600) & (got["run"] == 600) & (got["ref"] >= H.RATED_REF)
    a = pd.read_csv(G.read_bytes(H.DATA, "tblAlarmLog", y, m), usecols=["TimeOn", "TimeOff", "StationNr", "Alarmcode"])
    a = a[a["Alarmcode"].isin(H.ICE) & a["StationNr"].isin(H.STN)]
    return run, pd.DataFrame({"i": a["StationNr"] - H.STN[0], "on": pd.to_datetime(a["TimeOn"], format="ISO8601"), "off": pd.to_datetime(a["TimeOff"], format="ISO8601"), "code": a["Alarmcode"]})


def older(raw, site, keys):
    """前の段階の配列から、期間の分をつなぐ"""
    a, b = (pd.Timestamp(v) for v in SITES[site])
    z = [np.load(os.path.join(raw, OLD[site], f"{y}.npz")) for y in range(a.year, (b - TEN).year + 1)]
    k, n = int((a - pd.Timestamp(f"{a.year}-01-01")) / TEN), int((b - a) / TEN)
    return [np.concatenate([v[q] for v in z])[k:k + n] for q in keys]


def marks_hill(raw):
    a, b = (pd.Timestamp(v) for v in SITES["Hill"])
    with ProcessPoolExecutor(4) as ex:
        got = list(ex.map(hill_month, [(y, m) for y in range(a.year, b.year) for m in range(1, 13)]))
    has = np.logical_and(*(np.isfinite(v) for v in older(raw, "Hill", ("power", "wind"))))
    return np.concatenate([g[0] for g in got]) & has, has, pd.concat([g[1] for g in got], ignore_index=True)


def marks_senvion(raw, site):
    """Pen・Kel：状態の記録（Status）と、前の段階の配列の「値があるか・回転数 900 以上・指令値の頭打ち」"""
    P = load("m68", next(f for f in sorted(os.listdir(HERE)) if f.startswith("68_") and f.endswith(".py")))
    folder = os.path.join(DATA, FOLDER[site])
    J = P.members(folder)
    WT = P.turbines(folder, J)
    a, b = (pd.Timestamp(v) for v in SITES[site])
    n, run, ice = int((b - a) / TEN), [], []
    for k, w in enumerate(WT):
        s = P.tidy(pd.concat([P.M66.read_status(zipfile.ZipFile(p).read(q)) for kind, t, _, p, q in J if kind == "Status" and t == w], ignore_index=True))
        cut = s[s["Code"].isin(P.REDUCED) | (s["Status"] == "Curtailment")]
        run.append(P.running(s, a, n) & ~P.touched(s[s["Status"] == "Stop"], a, n) & ~P.touched(cut, a, n))
        q = s[s["Code"].isin(START[site] | CLEAR)]
        ice.append(pd.DataFrame({"i": k, "on": q["on"], "off": q["off"], "code": q["Code"]}))
    power, wind, rpm, cap = older(raw, site, ("power", "wind", "rpm", "cap"))
    has = np.isfinite(power) & np.isfinite(wind)
    with np.errstate(invalid="ignore"):
        return np.column_stack(run) & has & (rpm >= P.TURNING) & ~cap, has, pd.concat(ice, ignore_index=True)


def marks(raw, site, out):
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    run, has, ice = marks_hill(raw) if site == "Hill" else marks_senvion(raw, site)
    ice = ice.drop_duplicates().sort_values(["on", "i", "code", "off"], kind="stable")
    np.savez_compressed(out, site=site, start=np.datetime64(SITES[site][0], "s"), run=run, has=has, i=ice["i"].to_numpy(int), code=ice["code"].to_numpy(int), on=ice["on"].to_numpy("datetime64[s]"), off=ice["off"].to_numpy("datetime64[s]"))
    print(site, "行", run.shape, "・運転の割合", round(float(run.mean()), 3), "・値のある割合", round(float(has.mean()), 3), "・着氷の記録（期間の外も）", len(ice), "・終わりの無い記録", int(ice["off"].isna().sum()), flush=True)


# ---------- 数える ----------
def tidy(on, off, start, end):
    """終わりの無い記録は、始まりの日の終わりまで（段階 14 と同じ）。終わりが始まりより前なら止める。期間の外に始まる記録は使わない"""
    off = np.where(np.isnat(off), on.astype("datetime64[D]") + np.timedelta64(1, "D"), off).astype("datetime64[s]")
    if (off < on).any():
        raise SystemExit("止める：終わりが始まりより前の記録がある")
    return off, (on >= start) & (on < end)


def chain(on, off, hours):
    """記録を時刻の順につなぎ、出来事の番号を付ける（前の記録までのいちばん遅い終わりから、hours 時間を越えて空いたら次の出来事）"""
    late = np.maximum.accumulate(off)
    return np.r_[0, np.cumsum(on[1:] > late[:-1] + np.timedelta64(hours, "h"))] if len(on) else np.zeros(0, int)


def count(run, has, start, i, on, off, code, first_mark, o):
    """出来事ごとの辞書の並び。first_mark＝始まりに使う番号・o＝前の時間・相手の割合・空き・除く番号"""
    n, N = run.shape
    end = start + np.timedelta64(600 * n, "s")
    off, keep = tidy(on, off, start, end)
    k = np.flatnonzero(keep)[np.argsort(on[keep], kind="stable")]
    ai, aon, aoff = i[k], on[k], off[k]                                         # 相手から外す時は、全部の番号
    k = k[np.isin(code[k], list(first_mark - set(o["除く番号"])))]
    i, on, off, code = i[k], on[k], off[k], code[k]
    e, row = chain(on, off, o["空き"]), lambda t: int((t - start) // np.timedelta64(600, "s"))
    h, need, out = np.timedelta64(1, "h"), o["相手の割合"] * (N - 1), []
    first = {g: on[e == g].min() for g in np.unique(e)}
    last = {g: off[e == g].max() for g in np.unique(e)}
    for g in np.unique(e):
        got = []
        for j in np.unique(i[e == g]):
            mine = (e == g) & (i == j)
            t = on[mine].min()
            near = np.unique(ai[(aon <= t + CALM_AFTER * h) & (aoff >= t - CALM_BEFORE * h)])
            peers = [q for q in range(N) if q != j and q not in near]

            def good(a, b):
                a, b = max(a, 0), min(b, n)
                return int((run[a:b, j] & (run[a:b][:, peers].sum(1) >= need)).sum()) if a < b and peers else 0
            p, w = row(t), 6 * o["前の時間"]
            before = good(p - w, p)
            base = good(max(row(first[g]) - WEEK * DAY, row(last[g - 1]) + 1 if g else 0), row(first[g]))
            back = good(row(last[g]) + 1, min(row(last[g]) + 1 + WEEK * DAY, row(first[g + 1]) if g + 1 in first else n))
            got.append({"風車": int(j), "始まり": str(t), "番号": sorted({int(c) for c in code[mine]}), "相手": len(peers), "前": before, "基準": base, "戻り": back, "前の値の記録": int(has[max(p - w, 0):p, j].sum()), "使える": bool(before >= w / 2 and base >= DAY and back >= DAY)})
        far = (g == 0 or first[g] - last[g - 1] > 24 * WEEK * h) and (g + 1 not in first or first[g + 1] - last[g] > 24 * WEEK * h)
        out.append({"始まり": str(first[g]), "終わり": str(last[g]), "前後 7 日に別の出来事が無い": bool(far), "風車": got, "使える": any(v["使える"] for v in got)})
    return out


def winter(t):
    """冬の名前（7 月から翌年の 6 月まで）"""
    y = int(t[:4]) - (int(t[5:7]) < 7)
    return f"{y}/{(y + 1) % 100:02d}"


def tell(E, N):
    use = [v for v in E if v["使える"]]
    every = [w for v in E for w in v["風車"]]
    turn = [w for v in use for w in v["風車"] if w["使える"]]
    tally = lambda f: {k: sum(f(v) == k for v in use) for k in sorted({f(v) for v in E})}
    half = 3 * MAIN["前の時間"]
    return {"発電所の出来事": len(E), "うち、印の付いた風車が半分以下": sum(len(v["風車"]) <= N / 2 for v in E), "うち、印の付いた風車が 1 基だけ": sum(len(v["風車"]) == 1 for v in E), "使える発電所の出来事": len(use), "使える（風車・出来事）": len(turn), "使える風車の種類": len({w["風車"] for w in turn}),
            "使える発電所の出来事のうち": {"印の付いた風車が 1 基だけ": sum(len(v["風車"]) == 1 for v in use), "前後 7 日に別の出来事が無い": sum(v["前後 7 日に別の出来事が無い"] for v in use), "出力から作る番号（8230・6682）だけでない風車で使える": sum(any(w["使える"] and not set(w["番号"]) <= POWER for w in v["風車"]) for v in use), "2019 年から後": sum(v["始まり"] >= SEEN for v in use)},
            "足りない理由（風車・出来事の数。重なりあり）": {"前": sum(w["前"] < half for w in every), "前のうち、値の記録が足りない": sum(w["前"] < half and w["前の値の記録"] < half for w in every), "基準": sum(w["基準"] < DAY for w in every), "戻り": sum(w["戻り"] < DAY for w in every), "（風車・出来事）の全部": len(every)},
            "使える発電所の出来事・冬ごと": tally(lambda v: winter(v["始まり"])), "同・年ごと": tally(lambda v: v["始まり"][:4]), "同・月ごと": tally(lambda v: v["始まり"][5:7])}


def main_count(*a):
    *paths, out = a
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    R = {}
    for p in paths:
        z = np.load(p)
        site, run, start = str(z["site"]), z["run"], z["start"].astype("datetime64[s]")
        if site in R or run.shape != (int((np.datetime64(SITES[site][1], "s") - start) / np.timedelta64(600, "s")), {"Hill": 21, "Pen": 14, "Kel": 6}[site]):
            raise SystemExit(f"止める：{site} が 2 度あるか、印の形が違う {run.shape}")
        f = lambda o: count(run, z["has"], start, z["i"], z["on"], z["off"], z["code"], START[site], o)
        E, live = f(MAIN), (z["on"] >= start) & (z["on"] < np.datetime64(SITES[site][1], "s"))
        R[site] = {"着氷の記録（番号ごと）": {str(c): int((z["code"][live] == c).sum()) for c in sorted(START[site] | CLEAR if site != "Hill" else START[site])}, **tell(E, run.shape[1]), "ほかの数え方での、使える発電所の出来事": {"・".join(f"{k} {list(v) if k == '除く番号' else v}" for k, v in o.items()): sum(v["使える"] for v in f(o)) for o in OTHERS}, "出来事の一覧": E}
    J = {"次へ進む（使える発電所の出来事が 10 件以上）": {s: v["使える発電所の出来事"] >= ENOUGH for s, v in R.items()}, "_境目（8〜12 件）": {s: 8 <= v["使える発電所の出来事"] <= 12 for s, v in R.items()}, "発電所ごと": R}
    with open(out, "x", encoding="utf-8") as g:
        json.dump(J, g, ensure_ascii=False, indent=1, allow_nan=False)
    print(json.dumps({**J, "発電所ごと": {s: {k: v for k, v in q.items() if k != "出来事の一覧"} for s, q in R.items()}}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"印": marks, "数える": main_count}[sys.argv[1]](*sys.argv[2:])
