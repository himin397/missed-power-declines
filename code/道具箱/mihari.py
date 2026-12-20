"""見張りの道具：風車の 10 分値から、性能の低下の候補と、風速計との関係が変わった日を拾い、報告にまとめる。
完了の条件＝`結果/段階26_見張りの道具_完了の条件_2026-12-17.md`（版 1.3 で足した試算＝`結果/段階35_道具に前縁の荒れの見込みを足す_完了の条件_2026-12-18.md`）・使い方＝`道具箱/README_mihari.md`。
計算の形と既定の値は、段階 14〜25 で成績を測った時のまま（設定では変えられない）。版 1.3 の試算は、判定と閾値を変えずに、段階 32〜34 と同じ数え方で数えるだけ。
版 1.4 で足した「過去の窓で、その風車に 1 つでも警報が出た割合」（完了の条件＝`結果/段階40_道具に過去の窓で1つでも警報が出た割合を足す_完了の条件_2026-12-18.md`）も、判定と閾値を変えずに数えるだけ（段階 38 と同じ数え方）。
版 1.5 で、試算の形に「実測の群どうしの差の形（Panthi）」を足した（完了の条件＝`結果/段階55_道具に実測の侵食の形の試算を足す_完了の条件_2026-12-19.md`。段階 51・52 と同じ数え方）。

この道具は、低下の原因も、異常が無いことも決めない。入力は変えず、外へ送らず、既にある出力先には書かない。報告に 10 分値は写さない。

使い方：.venv/bin/python -I 道具箱/mihari.py <設定.json> <10 分値の CSV のフォルダ> <出力フォルダ（まだ無いもの）>
"""
import glob
import hashlib
import json
import os
import sys
import tempfile
from multiprocessing import get_context

import numpy as np
import pandas as pd

VERSION = "1.5.0"
NEED, MAY = ("time", "turbine", "power", "wind", "direction"), ("use", "setpoint", "rpm", "temperature", "pressure")
KEYS = {"name", "columns", "time_is", "time_format", "rated_kw", "exclude", "works", "run", "processes"}
PARTS = ("急な低下", "ゆっくりした低下", "段差と傾き")
TEN, DAY = np.timedelta64(10, "m"), 144
# --- 研究の時の値（段階 14〜25）。変えると、成績を測っていない形になる
LEARN, DESIGN, SPAN, STEP = 12, 24, 6, 3                              # 学ぶ月・閾値を作る月・比べる月・判定の間隔（月）
Q_FAST, Q_SLOW, SHRINK, MIN_ROWS, MATES = 0.01, 0.05, 10.0, 400, 3
LESS = 0.5                                                            # 使えた割合がこれより少ない相手は「抜けている」とみなす
LONG, SHIFT, BLOCK, FOLDS, LEAST, FIT_ROWS = 36, 6, 10, 5, 200, 6000  # 窓の月・ずらす月・まとまりの日数・分け方・要る行・見込みを学ぶのに要る行
BIG, CUT, MOST, EDGE, HAVE = 0.02, 0.20, 2, 9, 0.6                    # 段差の大きさ・ばらつきの減り・最大の数・離すまとまり・値のあるまとまりの割合
CAP_ROWS, CAP_SHARE, ITER = 6, 0.995, 200
TOP = 0.97                                                            # 定格のこの割合以上を「定格で回っていた」とみなす（報告に書くだけ。計算には使わない）
# --- 翼の前縁が荒れた時の形（Malik・Bak 2025・Wind Energ. Sci. 10, 227–243 のシミュレーション・乱れ 6%。図 8・9・12 と本文 3.2.1 から読んだ概数・
#     段階 32 の取り決め 2 節）。出力の水準 r（＝出力 ÷ 定格）ごとの低下の割合。点の間は直線・最初の点より左は最初の値・1.0 より右は 0
#     版 1.5 で足した Panthi は、Panthi & Iungo 2023（Wind Energy 26:266–282）の、1 か所の陸上の発電所で目視点検の画像で分けた LE 損傷の群と損傷なしの群の
#     出力曲線の比（気象塔の風速・3 年の平均。図 6 A〜C と図 5 D を画素から機械的に読んだ 20 点＝段階 51 の取り決め 2 節・`実験/150` の PANTHI と同じ）。群どうしの差で、1 基の時間の変化ではない
ROUGH = {"P40": ((0.42, 0.60, 0.81, 0.97, 1.00), (0.042, 0.040, 0.034, 0.013, 0.0)), "P400": ((0.55, 0.97, 1.00), (0.027, 0.009, 0.0)),
         "Panthi": ((0.0582, 0.0844, 0.1219, 0.1637, 0.2183, 0.2785, 0.3467, 0.4245, 0.5237, 0.6049, 0.6714, 0.7349, 0.8057, 0.8623, 0.9066, 0.9422, 0.9644, 0.9853, 0.9945, 1.0),
                    (0.0582, 0.0990, 0.1105, 0.1192, 0.1274, 0.1307, 0.1264, 0.0939, 0.0853, 0.0856, 0.0929, 0.0693, 0.0621, 0.0519, 0.0484, 0.0471, 0.0426, 0.0345, 0.0260, 0.0))}
ROUGH_NAME = {"P40": "重い形（P40）", "P400": "軽い形（P400）", "Panthi": "実測の群どうしの差の形（Panthi）"}
# 試算の形の出典と仮定（報告の 3 節に書き、3 節が無い時は 4 節に書く。【足した 2026-12-19・Codex 段階 55・1 回目の推奨 2・3】）
SHAPE_NOTE = ("重い形と軽い形は Malik・Bak 2025 のシミュレーション（乱れ 6%）、実測の群どうしの差の形は Panthi & Iungo 2023 の、1 か所の発電所で目視点検で分けた群どうしの出力曲線の比"
              "（1 基の時間の変化ではない。定格の近くの損失は 0 と置いた近似）。形は論文の図から読んだ概数で、機種の違いは出力の水準で移した仮定。")
YEARS, LATER = (3, 5, 10), (1, 2, 3)                                  # ゆっくりした低下の試算：その形に達する年数・何年後の 12 か月か
ISO = r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}"
G = {}


class Stop(Exception):
    """入力か設定がおかしくて続けられない"""


P = lambda v, n=2: None if v is None or not np.isfinite(v) else round(float(v) * 100, n)
month = lambda v: np.datetime64(v, "M")
day = lambda v: np.datetime64(v, "D")


# ---------------------------------------------------------------- 設定と入力
def settings(path):
    try:
        s = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Stop(f"設定が読めない：{e}")
    if not isinstance(s, dict) or set(s) - KEYS:
        raise Stop(f"設定に知らない名前がある：{sorted(set(s) - KEYS) if isinstance(s, dict) else '形が違う'}")
    c = s.get("columns")
    if not isinstance(c, dict) or set(NEED) - set(c) or set(c) - set(NEED) - set(MAY):
        raise Stop(f"columns には {NEED} が要る（{MAY} は任意）。足りない：{sorted(set(NEED) - set(c or {}))}・知らない：{sorted(set(c or {}) - set(NEED) - set(MAY))}")
    if len(set(c.values())) != len(c):
        raise Stop("columns で、同じ列を 2 つの役に使っている")
    if s.get("time_is") not in ("start", "end"):
        raise Stop('time_is に "start"（時刻は 10 分の始まり）か "end"（終わり）を書く')
    r = s.get("rated_kw")
    if isinstance(r, bool) or not isinstance(r, (int, float)) or not np.isfinite(r) or r <= 0:
        raise Stop("rated_kw（定格・kW）が要る")
    run = s.get("run", list(PARTS))
    if not isinstance(run, list) or not run or set(run) - set(PARTS):
        raise Stop(f"run は {PARTS} の中から")
    n = s.get("processes", 6)
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 6:
        raise Stop("processes は 1〜6")
    for x in s.get("exclude", []):
        if not isinstance(x, dict) or set(x) != {"turbine", "from", "to"}:
            raise Stop("exclude は {turbine, from, to} の並び（to の日も使わない）")
    w = s.get("works")
    if w is not None and (not isinstance(w, dict) or {"file", "turbine", "start", "end"} - set(w) or set(w) - {"file", "turbine", "start", "end", "kind", "time_format"}):
        raise Stop("works は {file, turbine, start, end}（kind・time_format は任意）")
    for f in (s.get("time_format"), (w or {}).get("time_format")):
        if f is not None and (not isinstance(f, str) or "%z" in f.lower()):
            raise Stop("time_format に時差の印（%z）は使えない。10 分値と作業の記録を、同じ 1 つの時刻にそろえて、印を外す")
    return s


def numbers(v, name):
    """数の列。空は値無し。数でない文字があれば止まる"""
    x = pd.to_numeric(v, errors="coerce")
    bad = x.isna() & v.notna() & (v.astype(str).str.strip() != "")
    if bad.any():
        raise Stop(f"{name} の列に、数でない値が {int(bad.sum())} 行ある")
    if np.isinf(x).any():
        raise Stop(f"{name} の列に、無限大がある")
    return x.astype("float64" if name in ("temperature", "pressure") else "float32")      # 密度の計算に使う列は桁を保つ


def table_of(path, **k):
    """CSV を読む。文字コードは UTF-8（印つきも）か Shift_JIS"""
    for code in ("utf-8-sig", "cp932"):
        try:
            return pd.read_csv(path, encoding=code, low_memory=False, **k)
        except UnicodeDecodeError:
            continue
        except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError) as e:
            raise Stop(f"CSV が読めない：{os.path.basename(path)}（{str(e).strip()[:120]}）")
    raise Stop(f"文字コードが UTF-8 でも Shift_JIS でもない：{os.path.basename(path)}")


def columns_of(path, want):
    """見出しに、使う列が 1 つずつあるか。同じ名前の列が 2 つあると、どちらのことか決められないので止まる（pandas は黙って先頭を使う）"""
    h = list(table_of(path, header=None, nrows=1, dtype=str, keep_default_na=False).iloc[0])
    lost, twice = [v for v in want if v not in h], [v for v in want if h.count(v) > 1]
    if lost:
        raise Stop(f"{os.path.basename(path)} に列が無い：{lost}")
    if twice:
        raise Stop(f"{os.path.basename(path)} に、同じ名前の列が 2 つ以上ある：{twice}（どちらを使うか決められない）")


def dates(v, form, what):
    """日付の列。書式の指定が無い時は YYYY-MM-DD だけ（日と月の並びを推測で読まない）"""
    if not form and not v.fillna("").str.strip().str.fullmatch(r"\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}(:\d{2})?)?").all():
        raise Stop(f"{what}に、YYYY-MM-DD の形でない日付がある（works の time_format を書く。例 %Y/%m/%d）")
    t = pd.to_datetime(v.str.strip(), format=form or "ISO8601", errors="coerce")
    if t.isna().any():
        raise Stop(f"{what}に、読めない日付が {int(t.isna().sum())} 行ある")
    return t


def read(s, folder):
    """フォルダの CSV を全部読み、(表, ファイルのハッシュ) を返す"""
    c, skip = s["columns"], os.path.realpath(s["works"]["file"]) if s.get("works") else None
    files = [p for p in sorted(glob.glob(os.path.join(folder, "*.csv"))) if os.path.realpath(p) != skip]
    if not files:
        raise Stop(f"CSV が無い：{folder}")
    out, sums = [], {}
    for p in files:
        sums[os.path.basename(p)] = digest(p)
        columns_of(p, list(c.values()))
        d = table_of(p, usecols=list(c.values()), dtype={c["turbine"]: str, c["time"]: str}).rename(columns={v: k for k, v in c.items()})
        if not len(d):
            raise Stop(f"行の無い CSV がある：{os.path.basename(p)}")
        d["turbine"] = d["turbine"].str.strip()
        if d["turbine"].isna().any() or (d["turbine"] == "").any() or d["time"].isna().any():
            raise Stop(f"{os.path.basename(p)} に、風車の名前か時刻の無い行がある（空白だけの名前も含む）")
        if not s.get("time_format") and not d["time"].str.match(ISO).all():       # 日と月の並びを推測で読まない
            raise Stop(f"{os.path.basename(p)}：「2020-01-31 23:50」の形でない時刻がある。time_format（例 %d/%m/%Y %H:%M）を書く")
        try:
            t = pd.to_datetime(d["time"], format=s.get("time_format") or "ISO8601", errors="coerce")
        except (ValueError, TypeError) as e:
            raise Stop(f"時刻が読めない：{e}")
        if t.isna().any():
            raise Stop(f"{os.path.basename(p)}：時刻の読めない行が {int(t.isna().sum())} 行ある（time_format を書く）")
        if getattr(t.dt, "tz", None) is not None:
            raise Stop("時刻に時差の印が付いている。1 つの時刻（UTC など。夏時間で飛ばないもの）にそろえて、印を外す")
        e = pd.DataFrame({"time": t.to_numpy("datetime64[s]"), "turbine": d["turbine"]})
        for k in c:
            if k not in ("time", "turbine"):
                v = d[k].astype(str).str.strip().str.lower().map(lambda q: {"true": "1", "false": "0", "nan": ""}.get(q, q)) if k == "use" else d[k]
                e[k] = numbers(v, k)
        out.append(e)
    d = pd.concat(out, ignore_index=True)
    if s["time_is"] == "end":
        d["time"] -= np.timedelta64(600, "s")
    return d, sums


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sane(d, rated):
    """単位と定格の取り違えを止める"""
    top = float(d["power"].quantile(.999))
    if not .5 * rated <= top <= 1.3 * rated:
        raise Stop(f"出力の上の方の値が、定格 {rated:g} kW と合わない（出力 ÷ 定格 ＝ {top / rated:.3g}）。単位（kW か MW か）と定格を確かめる")
    for k, lo, hi, what in (("wind", -.5, 75, "風速（m/s）"), ("direction", -360, 720, "向き（度）"), ("temperature", -60, 60, "気温（度。K ではない）"), ("pressure", 600, 1100, "気圧（hPa。Pa ではない）"), ("rpm", -50, 5000, "回転数")):
        if k in d and d[k].notna().any():
            a, b = float(d[k].quantile(.001)), float(d[k].quantile(.999))
            if a < lo or b > hi:
                raise Stop(f"{what}の値が、ありうる範囲 {lo}〜{hi} を外れている。単位と列を確かめる")
    if "use" in d and not d["use"].dropna().isin([0, 1]).all():
        raise Stop("use の列は 1（使う）か 0（使わない）")


def grid(d):
    """時刻 × 風車の配列。使うのは、丸ごとある最初の月の始まりから最後の月の終わりまで"""
    off = d["time"].to_numpy().astype("datetime64[s]").astype(np.int64) % 600 != 0
    if off.mean() > .01:
        raise Stop(f"10 分に乗らない時刻が {off.mean() * 100:.1f}% ある（10 分値か・時刻のずれを確かめる）")
    d = d[~off]
    T = sorted(d["turbine"].unique())
    a, z = d["time"].min(), d["time"].max() + pd.Timedelta(minutes=10)
    first = month(a) if day(month(a)) == np.datetime64(a, "s") else month(a) + 1
    last = month(z)
    if last <= first:
        raise Stop("丸ごとある月が 1 つも無い")
    n = int((day(last) - day(first)).astype(int)) * DAY
    k = ((d["time"].to_numpy().astype("datetime64[m]") - day(first).astype("datetime64[m]")) // TEN).astype(np.int64)
    d, k = d[(k >= 0) & (k < n)], k[(k >= 0) & (k < n)]
    i = d["turbine"].map({t: j for j, t in enumerate(T)}).to_numpy()
    key, cols = k * len(T) + i, [c for c in d.columns if c not in ("time", "turbine")]
    dup = pd.Series(key).duplicated(keep=False).to_numpy()
    if dup.any() and (d.loc[dup, cols].groupby(key[dup]).nunique(dropna=False) > 1).to_numpy().any():
        raise Stop("同じ風車・同じ時刻の行が 2 つあり、値が違う")
    D = {}
    for c in cols:
        v = np.full(n * len(T), np.nan, d[c].dtype)
        v[key] = d[c].to_numpy()
        D[c] = v.reshape(n, len(T))
    return D, T, first, last, {"10 分に乗らず捨てた行": int(off.sum()), "同じ行の重なり": int(dup.sum() - len(set(key[dup]))), "丸ごとでない月の行": int(len(off) - off.sum() - len(d))}


def capped(ref, turning):
    """指令値が、定格より低い同じ値のまま CAP_ROWS 行以上続く所の印。その間に使う行があれば、前後の値のある 1 行ずつまで（段階 17 と同じ）"""
    out, have = np.zeros(len(ref), bool), np.flatnonzero(np.isfinite(ref))
    start = np.flatnonzero(np.append(True, ~(ref[1:] == ref[:-1])))
    for a, b in zip(start, np.append(start[1:], len(ref))):
        if b - a >= CAP_ROWS and ref[a] < G["rated"] * CAP_SHARE:
            if turning[a:b].any():
                a, b = (have[have < a][-1] if (have < a).any() else 0), (have[have >= b][0] + 1 if (have >= b).any() else len(ref))
            out[a:b] = True
    return out


def clean(D, T, first, s):
    """使う行の印 ok と、外した行の数"""
    with np.errstate(invalid="ignore"):
        ok = np.isfinite(D["power"]) & np.isfinite(D["wind"])
        has = ok.copy()
        flag = D["use"] == 1 if "use" in D else D["power"] > 0
    ok &= flag
    N = {"値がある": int(has.sum()), "使う行の印で外した" if "use" in D else "出力が 0 以下で外した": int((has & ~flag).sum())}
    same = np.zeros_like(ok)
    same[1:] = np.logical_and.reduce([D[k][1:] == D[k][:-1] for k in ("power", "wind", "direction") + (("rpm",) if "rpm" in D else ())])
    N["前の行と丸ごと同じで外した"] = int((ok & same).sum())
    ok &= ~same
    out = np.zeros_like(ok)
    for x in s.get("exclude", []):
        if str(x["turbine"]) not in T:
            raise Stop(f"exclude の風車が、データに無い：{x['turbine']}")
        try:
            if any(len(str(x[k])) != 10 for k in ("from", "to")):
                raise ValueError
            a, b = (int((day(v) - day(first)).astype(int)) * DAY for v in (x["from"], x["to"]))
        except ValueError:
            raise Stop("exclude の日付は YYYY-MM-DD")
        if b < a:
            raise Stop("exclude の終わりが、始まりより前")
        out[max(a, 0):max(b + DAY, 0), T.index(str(x["turbine"]))] = True
    N["設定の期間で外した"] = int((ok & out).sum())
    ok &= ~out
    if "setpoint" in D:
        cap = np.column_stack([capped(D["setpoint"][:, i], ok[:, i]) for i in range(len(T))])
        N["指令値の頭打ちで外した"] = int((ok & cap).sum())
        if (ok & cap).sum() > .5 * ok.sum():
            raise Stop(f"指令値が定格より低いまま動かない行が、使う行の {(ok & cap).sum() / ok.sum() * 100:.0f}% ある。普段の指令値が rated_kw より低いなら、rated_kw を普段の上限に合わせるか、setpoint の列を外す")
        runs = [(i, a, b) for i in range(len(T)) for a, b in spells(ok[:, i] & cap[:, i])]
        ok &= ~cap
    else:
        runs = []
    N["使う行"] = int(ok.sum())
    return ok, N, runs


def spells(x, least=DAY):
    """印が続く所（間が 1 日までなら、つなげる）のうち、使う行が least 行以上あった所"""
    ix = np.flatnonzero(x)
    if not len(ix):
        return []
    cut = np.flatnonzero(np.diff(ix) > DAY)
    return [(int(g[0]), int(g[-1])) for g in np.split(ix, cut + 1) if len(g) >= least]


# ---------------------------------------------------------------- 計算の部品（段階 14〜25 と同じ）
def farm_direction(yaw, ok):
    """発電所の風向き＝動いている風車の向きの、円の上の中央値に近い値。3 基（風車が 3 基より少ない時は全部）より少ない時刻は値無し"""
    y = np.where(ok, yaw, np.nan)
    r = np.deg2rad(y)
    with np.errstate(invalid="ignore", divide="ignore"):
        s, c, n = np.nansum(np.sin(r), 1), np.nansum(np.cos(r), 1), np.isfinite(y).sum(1)
        base = np.rad2deg(np.arctan2(s, c))
        dev = (y - base[:, None] + 180.0) % 360.0 - 180.0
        dev[n == 0] = 0.0
        d = (base + np.nanmedian(dev, 1)) % 360.0
    return np.where(n >= min(3, yaw.shape[1]), d, np.nan)


def fit(x, y):
    from sklearn.ensemble import HistGradientBoostingRegressor
    return HistGradientBoostingRegressor(max_iter=ITER, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0).fit(x, y)


def rows(m, W):
    """月 m から W か月の、行の番号"""
    f = lambda q: int((day(q) - day(G["first"])).astype(int)) * DAY
    return np.arange(max(f(month(m)), 0), min(f(month(m) + W), len(G["ok"])))


def rough(v):
    """使った行の出力 v に、前縁の荒れの形を入れた時に、その期間の発電量が減る割合 L（形ごと）＝Σ(出力×形(出力÷定格)) ÷ Σ 出力。
    低下を入れる前の出力で水準を決める（段階 32〜34 の 125・126・127 と同じ）。発電量が 0 以下なら値無し"""
    v = np.asarray(v, float)
    tot = v.sum()
    return {k: float((v * np.interp(v / G["rated"], *ROUGH[k])).sum() / tot) if tot > 0 else np.nan for k in ROUGH}


def shift(i, refs, E, B):
    """風車 i の、期間 E の出力が、期間 B で学んだ相手からの見込みより何割ずれたか。
    [ずれ, 使った行の数, その行での前縁の荒れの L（形ごと）] を返す（版 1.3 で L を足した）"""
    ok, p, d = G["ok"], G["power"], G["dir"]

    def use(t):
        x = np.where(ok[np.ix_(t, refs)], p[np.ix_(t, refs)], np.nan)
        good = ok[t, i] & (np.isfinite(x).sum(1) >= max(1, (len(refs) + 1) // 2)) & np.isfinite(d[t])
        t, x = t[good], x[good]
        r = np.deg2rad(d[t])
        return (np.column_stack([x, np.sin(r), np.cos(r), np.nanmedian(x, 1)]) if len(t) else None), p[t, i].astype(float)

    (x, y), (u, v) = use(B), use(E)
    if min(len(y), len(v)) < MIN_ROWS:
        return np.nan, len(v), {k: np.nan for k in ROUGH}
    has = np.isfinite(x).any(0)                                            # 学ぶ行に値が 1 つも無い相手（長い停止で一度も重ならない）は、何も教えないので列ごと外す
    f = fit(x[:, has], y).predict(u[:, has]).sum()
    ok_ = f > 0 and v.sum() > 0
    return (float(v.sum() / f - 1.0) if ok_ else np.nan), len(v), (rough(v) if ok_ else {k: np.nan for k in ROUGH})


def task_fast(job):
    x, i = job
    e, n, L = shift(i, [j for j in range(G["ok"].shape[1]) if j != i], rows(x, SPAN), rows(month(x) - LEARN, LEARN))
    return {"x": x, "i": i, "e": e, "n": n, **{"L_" + k: v for k, v in L.items()}}


def task_slow(job):
    b, g, i = job
    e, n, L = shift(i, [j for j in range(G["ok"].shape[1]) if j != i], rows(month(b) + 12 * g, 12), rows(b, 12))
    return {"b": b, "g": g, "i": i, "e": e, "n": n, **{"L_" + k: v for k, v in L.items()}}


def task_hint(job):
    """警報の手がかり：使えた割合が半分より少ない相手と、それを外した時の値"""
    x, i = job
    E, others = rows(x, SPAN), [j for j in range(G["ok"].shape[1]) if j != i]
    t = E[G["ok"][E, i]]
    share = G["ok"][np.ix_(t, others)].mean(0) if len(t) else np.zeros(len(others))
    keep = [j for j, v in zip(others, share) if v >= LESS]
    e = shift(i, keep, E, rows(month(x) - LEARN, LEARN))[0] if MATES <= len(keep) < len(others) else np.nan
    return {"x": x, "i": i, "抜けた相手": [j for j in others if j not in keep], "外した時": e}


def task_blocks(job):
    """自分の風速計と風向きから見込んだ出力との、10 日ごとのずれ（36 か月の窓・自分のまとまりを使わない見込み）"""
    b, i = job
    t = rows(b, LONG)
    s, n = t[0], -(-len(t) // (DAY * BLOCK))
    t = t[G["ok"][t, i] & np.isfinite(G["dir"][t]) & np.isfinite(G["wind"][t, i])]
    r = np.deg2rad(G["dir"][t])
    x, y = np.column_stack([G["wind"][t, i] * G["cube"][t, i], np.sin(r), np.cos(r)]), G["power"][t, i].astype(float)
    k, f = (t - s) // (DAY * BLOCK), np.full(len(t), np.nan)
    for q in range(FOLDS):
        o = k % FOLDS == q
        if o.any() and (~o).sum() >= FIT_ROWS:
            f[o] = fit(x[~o], y[~o]).predict(x[o])
    c = np.bincount(k, minlength=n) if len(k) else np.zeros(n, int)
    with np.errstate(invalid="ignore", divide="ignore"):
        E = np.bincount(k, y, n) / np.bincount(k, f, n) - 1
    E = np.where(c >= LEAST, E, np.nan)
    if np.isfinite(E).mean() < HAVE:
        why = "見込みを学ぶ行が足りない" if not np.isfinite(f).any() else "値のある 10 日が 6 割より少ない"
        return {"b": b, "i": i, "傾き": np.nan, "段差": [], "値": [], "理由": why}
    v, steps = slope(E, c)
    return {"b": b, "i": i, "傾き": v, "段差": steps, "値": np.isfinite(E).tolist(), "理由": ""}


def least(E, w, cuts):
    t = (np.arange(len(E)) + .5) * BLOCK / 365.25
    X = np.column_stack([np.ones_like(t), t, np.sin(2 * np.pi * t), np.cos(2 * np.pi * t), *[(np.arange(len(E)) >= c).astype(float) for c in cuts]])
    ok = np.isfinite(E)
    r = np.sqrt(w[ok])
    c = np.linalg.lstsq(X[ok] * r[:, None], E[ok] * r, rcond=None)[0]
    return c, float((w[ok] * (E[ok] - X[ok] @ c) ** 2).sum())


def slope(E, w):
    """傾き（年あたり）と、段差 [(まとまりの番号, 大きさ)]"""
    w, cuts = np.asarray(w, float), []
    c, sse = least(E, w, cuts)
    while len(cuts) < MOST:
        tries = [(least(E, w, cuts + [k]), k) for k in range(EDGE, len(E) - EDGE + 1) if not any(abs(k - q) < EDGE for q in cuts)]
        (c2, s2), k = min(tries, key=lambda q: q[0][1])
        if abs(c2[-1]) < BIG or s2 > (1 - CUT) * sse:
            break
        cuts, c, sse = cuts + [k], c2, s2
    return float(c[1]), [(int(k), float(v)) for k, v in zip(cuts, c[4:])]


# ---------------------------------------------------------------- 閾値
def scale(d, names):
    """風車ごとの、0 からのずれの大きさ。全体の値に SHRINK 個ぶん寄せる"""
    g, pool = d.groupby("i")["e"], float((d["e"] ** 2).mean())
    s2, n = g.agg(lambda s: (s ** 2).sum()).reindex(names).fillna(0.0), g.size().reindex(names).fillna(0)
    return np.sqrt((s2 + SHRINK * pool) / (n + SHRINK))


def limits(d, names, first, last):
    """急な低下の閾値（正の数）。比べる期間が last までに終わった値だけから作る"""
    d = d[d["e"].notna()].assign(cut=lambda q: q["x"].map(lambda v: month(v).astype(int)))
    a, z = month(first).astype(int), month(last).astype(int)
    half, d = a + (z - a) // 2, d[d["cut"] + SPAN <= z]
    u, v = d[d["cut"] + SPAN <= half], d[d["cut"] >= half]
    if min(u["cut"].nunique(), v["cut"].nunique()) < 3:
        return None
    q = pd.concat([v["e"] / v["i"].map(scale(u, names)), u["e"] / u["i"].map(scale(v, names))]).quantile(Q_FAST)
    lim = scale(d, names) * -q
    return lim if np.isfinite(lim).all() and (lim > 0).all() else None


def past_limit(past, i, g):
    """ゆっくりした低下の閾値（負の数）：風車 i 以外の、判定する年より前に終わった組の e ÷ √離れた年数 の 5% 点 × √g"""
    p = past[past["i"] != i]
    v = float((p["e"] / np.sqrt(p["g"])).quantile(Q_SLOW)) if len(p) else np.nan
    return v * np.sqrt(g) if v < 0 else np.nan


# ---------------------------------------------------------------- 3 つの見方
def none_of(q, T):
    """風車ごとの、判定できない数と全部の数（1 つでもあるものだけ）"""
    return {T[i]: [int(v["e"].isna().sum()), len(v)] for i, v in q.groupby("i") if v["e"].isna().any()}


def guess_fast(q):
    """試算（版 1.3）：判定した窓のそれぞれで、前縁の荒れの形が 1 基に急に入ったとすると（λ＝1）、この発電所の閾値で警報になる数。
    低下後のずれ＝(1＋e)(1−L)−1（段階 32・33 と同じ数え方）。判定と閾値は変えない"""
    v = q[q["e"].notna()]
    e, t = v["e"].to_numpy(float), v["閾値"].to_numpy(float)
    out = {}
    for k in ROUGH:
        L = v["L_" + k].to_numpy(float)
        if not (np.isfinite(L).all() and np.isfinite(t).all()):
            raise Stop("試算：値のあるずれに、前縁の荒れの L か閾値の値が無い（道具の計算の食い違い）")
        h = int((((1 + e) * (1 - L)) - 1 < t).sum())
        out[k] = {"警報": h, "判定した数": len(v), "割合%": P(h / len(v), 1), "L%（中央値）": P(float(np.median(L)))}
    return out


def guess_slow(q):
    """試算（版 1.3）：過去の全部の年の比べで、前縁の荒れの形に T 年で達する速さなら、g 年後の 12 か月で警報になる数。
    低下の割合＝(1/T)×g×L（段階 34 と同じ数え方）。判定と閾値は変えない。「低下なし」は道具の警報と同じ e＜閾値"""
    v = q[q["判定"]]
    e, t, g = (v[c].to_numpy(float) for c in ("e", "閾値", "g"))
    out = {"低下なし": {}, **{k: {} for k in ROUGH}}
    for gg in LATER:
        m = g == gg
        n = int(m.sum())
        if not n:
            continue
        out["低下なし"][gg] = [int((e[m] < t[m]).sum()), n]
        for k in ROUGH:
            L = v["L_" + k].to_numpy(float)
            if not np.isfinite(L[m]).all():
                raise Stop("試算：判定した比べに、前縁の荒れの L の値が無い（道具の計算の食い違い）")
            out[k][gg] = {y: [int((((1 + e[m]) * (1 - (1 / y) * g[m] * L[m])) - 1 < t[m]).sum()), n] for y in YEARS}
    return out


def fast(run, T, first, last):
    z = month(last)
    a, c = month(first) + LEARN, month(first) + LEARN + DESIGN
    if len(T) < MATES + 1:
        return None, f"風車が {len(T)} 基しか無い（4 基以上要る）"
    if c + SPAN > z:
        return None, f"記録が {int((z - month(first)).astype(int))} か月しか無い（{LEARN + DESIGN + SPAN} か月以上要る）"
    X = [str(a + k) for k in range(int((z - SPAN - a).astype(int)) + 1)]
    d = pd.DataFrame(run(task_fast, [(x, i) for x in X for i in range(len(T))]))
    lim = limits(d, range(len(T)), a, c)
    if lim is None:
        return None, "閾値を作る 2 年の中に、使える値が足りない"
    J = [str(c + k) for k in range(0, int((z - SPAN - c).astype(int)) + 1, STEP)]
    q = d[d["x"].isin(J)].assign(閾値=lambda v: -v["i"].map(lim))
    hit = q[q["e"] < q["閾値"]]
    if not q["e"].notna().any():
        return None, "判定できた風車が 1 基も無い（使う行か、相手の使う行が足りない）"
    hint = {(h["x"], h["i"]): h for h in run(task_hint, list(zip(hit["x"], hit["i"])))}
    rows_ = [{"見方": "急な低下", "風車": T[r.i], "比べた期間": f"{r.x} から {SPAN} か月", "基準": f"{month(r.x) - LEARN} から {LEARN} か月", "ずれ%": P(r.e), "閾値%": P(r.閾値), "使った行": int(r.n),
              "半分より抜けた相手": " ".join(T[j] for j in hint[r.x, r.i]["抜けた相手"]), "外した時のずれ%": P(hint[r.x, r.i]["外した時"])} for r in hit.itertuples()]
    return {"判定の時期": [J[0], J[-1], len(J)], "判定した数": int(q["e"].notna().sum()), "値が足りず判定できない数": int(q["e"].isna().sum()), "判定できない時期のある風車": none_of(q, T), "閾値%（最小・中央値・最大）": [P(lim.min()), P(lim.median()), P(lim.max())], "警報": rows_,
            "前縁の荒れの試算": guess_fast(q), "e": d}, None


def anyone(q, T, f):
    """版 1.4：過去の窓（比べる 12 か月の始まり a）ごと・風車ごとに、判定した比べのどれか 1 つでも警報（e＜閾値）なら 1。
    判定した比べが 1 つも無い (a, 風車) は分母に入れない。f＝記録の初めの月の通し番号。年＝窓の始まりが記録の初めから何年目か（窓は 12 か月なので、判定できるのはその年の次の年）"""
    j = q[q["判定"]]
    if not len(j):
        return {"全体（警報の出た窓・判定した窓）": [0, 0], "風車ごと": {}, "窓の始まりの年ごと（記録の初めから何年目）": {}}
    h = (j["e"] < j["閾値"]).groupby([j["a"], j["i"]]).any()
    a, i = (h.index.get_level_values(k).to_numpy(int) for k in (0, 1))
    y = (a - int(f)) // 12 + 1
    return {"全体（警報の出た窓・判定した窓）": [int(h.sum()), len(h)],
            "風車ごと": {T[k]: [int(h[i == k].sum()), int((i == k).sum())] for k in sorted(set(i.tolist()))},
            "窓の始まりの年ごと（記録の初めから何年目）": {int(v): [int(h[y == v].sum()), int((y == v).sum())] for v in sorted(set(y.tolist()))}}


def slow(run, T, first, last):
    z, f = month(last), month(first)
    if len(T) < MATES + 1:
        return None, f"風車が {len(T)} 基しか無い（4 基以上要る）"
    if f + LONG + 12 > z:
        return None, f"記録が {int((z - f).astype(int))} か月しか無い（{LONG + 12} か月以上要る）"
    J = [(str(f + b), g, i) for g in range(1, 40) for b in range(0, 480, STEP) if f + b + 12 * (g + 1) <= z for i in range(len(T))]
    d = pd.DataFrame(run(task_slow, J))
    d["a"] = [month(b).astype(int) + 12 * g for b, g in zip(d["b"], d["g"])]
    flat, out = d[d["e"].notna()], []
    for (a, g, i), v in d[d["a"] >= (f + LONG).astype(int)].groupby(["a", "g", "i"]):
        out.append(v.assign(閾値=past_limit(flat[flat["a"] + 12 <= a], i, g)))
    q = pd.concat(out, ignore_index=True)
    q["判定"] = q["e"].notna() & q["閾値"].notna()
    new = q[q["a"] == q["a"].max()]
    if not new["判定"].any():
        return None, "一番新しい年に、判定できた風車が 1 基も無い"
    hit = new[new["判定"] & (new["e"] < new["閾値"])]
    show = lambda a: str(np.datetime64(int(a), "M"))
    rows_ = [{"見方": "ゆっくりした低下", "風車": T[r.i], "比べた期間": f"{show(r.a)} から 12 か月", "基準": f"{r.b} から 12 か月", "ずれ%": P(r.e), "閾値%": P(r.閾値), "使った行": int(r.n), "半分より抜けた相手": "", "外した時のずれ%": None} for r in hit.itertuples()]
    count = {T[i]: [int((v["判定"] & (v["e"] < v["閾値"])).sum()), int(v["判定"].sum())] for i, v in q.groupby("i")}
    return {"一番新しい判定の年": show(new["a"].max()), "判定した数": int(new["判定"].sum()), "判定できない数": int((~new["判定"]).sum()), "判定できない比べのある風車": none_of(new.assign(e=new["e"].where(new["判定"])), T), "警報": rows_, "過去の全部の年での警報（風車ごと・警報・判定した数）": count,
            "前縁の荒れの試算": guess_slow(q), "過去の窓で 1 つでも警報（その風車に）": anyone(q, T, f.astype(int)), "e": d}, None


def merge_steps(S, T, first):
    """窓ごとの段差を、同じ風車・同じ向き・30 日以内でまとめる"""
    d = pd.DataFrame([{"i": r["i"], "窓": r["b"], "日": day(month(r["b"])) + BLOCK * k, "大きさ": v} for r in S for k, v in r["段差"]])
    out = []
    if len(d):
        for (i, _), g in d.assign(向き=np.sign(d["大きさ"])).groupby(["i", "向き"]):
            g = g.sort_values("日")
            part = (g["日"].diff() > np.timedelta64(30, "D")).cumsum()
            for _, v in g.groupby(part):
                at = v["日"].sort_values().iloc[(len(v) - 1) // 2].to_datetime64().astype("datetime64[D]")
                inside = sum(1 for r in S if r["i"] == i and np.isfinite(r["傾き"]) and day(month(r["b"])) + EDGE * BLOCK <= at <= day(month(r["b"]) + LONG) - EDGE * BLOCK)
                out.append({"風車": T[int(i)], "日": str(at), "段差%": P(v["大きさ"].median()), "見つかった窓": int(v["窓"].nunique()), "その日を含む窓": max(inside, int(v["窓"].nunique()))})
    out.sort(key=lambda r: (r["日"], r["風車"]))
    for r in out:                                                         # 前後 60 日に、同じ向きの段差がある風車の数（自分を含む）
        r["前後 60 日に同じ向きの段差が出た風車"] = len({q["風車"] for q in out if abs((day(q["日"]) - day(r["日"])).astype(int)) <= 60 and np.sign(q["段差%"]) == np.sign(r["段差%"])})
    return out


def steps_and_slope(run, T, first, last):
    z, f = month(last), month(first)
    if f + LONG > z:
        return None, f"記録が {int((z - f).astype(int))} か月しか無い（{LONG} か月以上要る）"
    W = [str(f + k) for k in range(0, int((z - LONG - f).astype(int)) + 1, SHIFT)]
    if str(z - LONG) not in W:
        W.append(str(z - LONG))
    S = run(task_blocks, [(b, i) for b in W for i in range(len(T))])
    done = {t: sum(np.isfinite(r["傾き"]) for r in S if r["i"] == i) for i, t in enumerate(T)}
    if not any(done.values()):
        return None, f"どの風車・どの窓も計算できない（{S[0]['理由']}。向き・風速・気温の欠測と、使う行の数を見る）"
    table = []
    for b in W:
        use = [r for r in S if r["b"] == b and np.isfinite(r["傾き"])]
        v = np.array([r["傾き"] for r in use])
        table.append({"窓": f"{b} から {LONG} か月", "風車": len(v), "段差のあった風車": sum(bool(r["段差"]) for r in use), "傾きの中央値%（年あたり）": P(np.median(v)) if len(v) else None, "一番小さい%": P(v.min()) if len(v) else None, "一番大きい%": P(v.max()) if len(v) else None})
    lost = {t: sorted({r["理由"] for r in S if r["i"] == i and r["理由"]}) for i, t in enumerate(T)}
    return {"段差": merge_steps(S, T, first), "傾き": table, "計算できた窓（風車ごと・できた数・全部の窓）": {t: [int(n), len(W)] for t, n in done.items()}, "計算できなかった理由": {t: v for t, v in lost.items() if v},
            "値のある 10 日の割合%（風車ごと・計算できた窓の中）": {t: round(100 * float(np.mean([v for r in S if r["i"] == i for v in r["値"]])), 1) for i, t in enumerate(T) if done[t]}, "S": S}, None


def seen(w, S, T):
    """作業の 15 日前〜15 日後のうち、段差を探せた日の割合（計算できた窓の中で、一番大きいもの）。
    探せた日＝窓の両端 90 日の外で、その 10 日に値があり、見つかった別の段差から 90 日以上離れた日。段差の数が上限に達した窓は、それ以上探していないので数えない"""
    t, a, b, _ = w
    d, best = np.arange(a - 15, b + 16), 0.0
    for r in S:
        if T[r["i"]] == t and np.isfinite(r["傾き"]) and len(r["段差"]) < MOST:
            x, n = (d - day(month(r["b"]))).astype(int), len(r["値"])
            ok = (x >= EDGE * BLOCK) & (x <= (n - EDGE) * BLOCK)
            ok[ok] = np.asarray(r["値"], bool)[x[ok] // BLOCK]
            for c, _ in r["段差"]:
                ok &= np.abs(x - c * BLOCK) >= EDGE * BLOCK
            best = max(best, float(ok.mean()))
    return best


def works(s, T):
    """作業の記録：[(風車, 始まり, 終わり, 中身)]"""
    w = s.get("works")
    if not w:
        return None
    columns_of(w["file"], [w[k] for k in ("turbine", "start", "end", "kind") if k in w])
    d = table_of(w["file"], dtype=str)
    a, b = (dates(d[w[k]], w.get("time_format"), "作業の記録") for k in ("start", "end"))
    if (b < a).any():
        raise Stop("作業の記録に、終わりが始まりより前の行がある")
    if (d[w["turbine"]].fillna("").str.strip() == "").any():
        raise Stop("作業の記録に、風車の名前の無い行がある")
    unknown = sorted(set(d[w["turbine"]].str.strip()) - set(T))
    if unknown:
        raise Stop(f"作業の記録の風車が、データに無い：{unknown[:5]}")
    kind = d[w["kind"]].fillna("") if w.get("kind") else pd.Series([""] * len(d))
    return [(t.strip(), x.to_datetime64().astype("datetime64[D]"), y.to_datetime64().astype("datetime64[D]"), k) for t, x, y, k in zip(d[w["turbine"]], a, b, kind)]


def near(r, W):
    """段差の日が、作業の 15 日前〜15 日後に入る記録"""
    return [f"{k or '作業'} {a}〜{b}" + ("（長い作業なので、偶然でも合いやすい）" if (b - a).astype(int) > 60 else "") for t, a, b, k in W if t == r["風車"] and a - 15 <= day(r["日"]) <= b + 15]


# ---------------------------------------------------------------- 並列
def start(folder, meta):
    os.environ["OMP_NUM_THREADS"] = "1"
    for k in ("power", "wind", "ok", "dir", "cube"):
        G[k] = np.load(os.path.join(folder, k + ".npy"), mmap_mode="r")
    G.update(first=np.datetime64(meta["first"], "M"), rated=meta["rated"])


def call(a):
    return a[0](a[1])


# ---------------------------------------------------------------- 報告
def table(rows_, cols):
    show = lambda c, v: "—" if v is None or v == "" else (f"{v:+.2f}" if isinstance(v, float) and "%" in c else str(v))
    return ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] + ["| " + " | ".join(show(c, r.get(c)).replace("|", "／") for c in cols) + " |" for r in rows_]


def shaky(v):
    """半分以上の風車に段差があった窓の傾きは、段差の取り除き方しだいで大きく動く（Hill の改修の時期では、風車ごとに −7〜+16% に散らばった）"""
    return "。**この窓では、半分以上の風車に段差があった。傾きは当てにしない**" if v["段差のあった風車"] * 2 >= v["風車"] > 0 else ""


def report(s, info, R, why, W):
    L = [f"# 見張りの報告：{s.get('name', '名前なし')}", "", f"道具＝mihari.py 版 {VERSION}。大きさは全部、**使った行（正常に運転していた時間）の発電量に対する割合**で、年間発電量の割合ではない。", ""]
    A, B, C = (R.get(k) for k in PARTS)
    L += ["## 1. 先に見るもの", ""]
    if A:
        L.append(f"- **急な低下の警報：{len(A['警報'])} 件**（判定した {A['判定した数']} 件のうち。値が足りず判定できないもの {A['値が足りず判定できない数']} 件）")
    if B:
        L.append(f"- **ゆっくりした低下の警報：{len({r['風車'] for r in B['警報']})} 基・{len(B['警報'])} 件**（一番新しい年＝{B['一番新しい判定の年']} から 12 か月。判定した {B['判定した数']} 件のうち）")
    if C:
        n = len(C["段差"])
        a, z = (sum(v[k] for v in C["計算できた窓（風車ごと・できた数・全部の窓）"].values()) for k in (0, 1))
        L.append(f"- **自分の風速計との関係の段差：{n} か所**（風車 × 窓の {z} 個のうち、計算できた {a} 個から）" + (f"（うち、作業の記録と日付が合うもの {sum(bool(r['合う作業']) for r in C['段差'])} か所）" if W is not None else "（作業の記録は渡されていない）"))
        v = C["傾き"][-1]
        L.append(f"- 発電所全体の傾き（一番新しい 3 年・{v['窓']}）：" + (f"年 {v['傾きの中央値%（年あたり）']:+.2f}%（風車 {v['風車']} 基の中央値）" + shaky(v) if v["傾きの中央値%（年あたり）"] is not None else "値が足りない"))
    L += [f"- **できなかったもの：{k}** — {v}" for k, v in why.items()]
    L += ["", "**この報告から言えないこと**", "",
          "- 警報が無いことは、異常が無いことの証拠ではない。1 基の急な低下は、公開データ 4 か所の試しで、定格より下の出力の 1% の低下なら 2〜24%・3% なら 65〜90% しか警報にならなかった（低下が無い時の警報は 0.1〜2.4%）",
          "- 1 基のゆっくりした低下は、低下が無くても 5〜17% が警報になった（同じ 4 か所・その時までのデータだけの判定）。年 1% の低下が 8 割見えるまで、3 か所では 2 年、残りの 1 か所では 4 年でも足りなかった",
          "- 翼の前縁が荒れた時の重い形（Malik・Bak 2025 のシミュレーションの P40）は、同じ 4 か所で、1 基に急に入れると 78〜96% が警報になった。その形に 4 年で達する速さなら、3 か所で 2〜3 年後に 8 割が警報（残りの 1 か所は 4 年後でも 73%）、10 年で達する速さでは、記録のある 4〜5 年後まで 8 割に届かなかった。**荒れが実際にどの速さで進むかは分からない**",
          "- 実際の発電所で、目視点検で前縁の傷みが見えた群と見えない群の出力曲線の比（Panthi & Iungo 2023・1 か所の陸上の発電所）を公開データの陸上 3 か所に移すと、定格より下で一律に換えた大きさの中央値は重い形の約 2.4〜2.5 倍で、1 基に急に入れると 98.9〜100% が警報になった。その大きさに 10 年で達する速さなら、公開データ 4 か所のうち 3 か所で 2〜3 年後に 8 割が警報（残りの 1 か所は 4 年後でも 73%）。数は公開データでの研究の試算で、この発電所の結果ではない（この発電所での試算は 3・4 節）。**群どうしの差で、1 基の傷みが時間とともに進んだ記録ではない**",
          "- **低下の原因は分からない。** 翼の傷み・設定・隣の風車の停止・計器のずれを、この道具は見分けない",
          "- **全部の風車が一緒に下がると、1 基ずつの見方（2・3 節）ではほとんど見えない。近所の数基が一緒に下がる時も見えにくい**（見込みの合計は、相手が多くても近い数基の変化に強く反応する。洋上の 1 か所の計算では、近い 5 基が一緒だと 20% の低下でも 8 割の警報に届かず、近所の 2 基でも 8 割に要る低下が約 2 倍になった）",
          "- 段差は、風速計の交換や設定の変更でも、翼の作業でも出る。翼の改修の例では、出力が増える作業なのに「低下」の向きに出た",
          "- 発電所全体の傾きは、風速計がゆっくりずれた時と見分けられない。急な低下は「段差」として傾きから消える", ""]
    L += ["## 2. 入力と掃除", "", f"- 風車 {info['風車']} 基・{info['期間'][0]}〜{info['期間'][1]}（{info['月']} か月）・CSV {info['ファイル']} 個", *[f"- {k}：{v:,} 行" for k, v in {**info["読み込み"], **info["掃除"]}.items()]]
    if info["頭打ち"]:
        L += ["", "**指令値が、定格より低い同じ値のまま続いた所**（使う行が 1 日ぶん以上あったものだけ。抑制の記録と照らす）", "", *table(info["頭打ち"], ["風車", "始まり", "終わり", "指令値 ÷ 定格"])]
    q = info["定格で回っていた発電量の割合%（風車の中央値・最小・最大）"]
    L += ["", f"**定格（の 97% 以上）で回っていた時間の発電量：使った行の {q[0]:.0f}%**（風車の中央値。{q[1]:.0f}〜{q[2]:.0f}%）。翼の傷みは、定格では出力を減らさない。定格より下の出力が 3% 減った時の、ずれの変化の目安は、約 −{3 * (1 - q[0] / 100):.1f} ポイント（全部の期間の行から出した参考の換算。判定ごとに使う行と期間が違うので、そのままは当てはまらない）。"]
    L += ["", "使えた割合が少ない風車（半分未満）：" + ("、".join(f"{t} {v:.0f}%" for t, v in info["使えた割合%"].items() if v < 50) or "無し")]
    L += ["", "## 3. 1 基の急な低下（直近 6 か月 対 直前の 12 か月・相手の風車から見込む）", ""]
    if A:
        L += [f"判定は {A['判定の時期'][0]}〜{A['判定の時期'][1]} の {A['判定の時期'][2]} 回。閾値は、この発電所の記録の 2 年から作った：{A['閾値%（最小・中央値・最大）'][0]}〜{A['閾値%（最小・中央値・最大）'][2]}%。", ""]
        L += table(A["警報"], ["風車", "比べた期間", "ずれ%", "閾値%", "使った行", "半分より抜けた相手", "外した時のずれ%"]) if A["警報"] else ["警報は無い。"]
        L += ["", "「半分より抜けた相手」がある時は、その風車の停止や抑制で見込みがずれた疑いがある。「外した時のずれ」は手がかりで、警報を取り消す根拠にはしない（試しでは、取り消すと本物の低下も消えた）。"]
        g_ = A["前縁の荒れの試算"]
        L += ["", "**試算（計算で入れた低下）：翼の前縁が荒れた時の形を、判定した窓の 1 基に急に入れると**、"
              + "・".join(f"{ROUGH_NAME[k]}なら {v['判定した数']} 件のうち {v['警報']} 件（{v['割合%']:.1f}%）" for k, v in g_.items())
              + "が、この発電所の閾値で警報になる。" + SHAPE_NOTE + "**実際の荒れを見つけたのではなく、警報が無いことの裏づけでもない**。"]
    else:
        L.append(f"できない：{why.get(PARTS[0], '設定の run に無い')}")
    if A and A["判定できない時期のある風車"]:
        L += ["", "**判定できない時期のある風車**（できない数／全部の数。この時期は、警報が無いのではなく、調べられていない）：" + "・".join(f"{t} {a}/{n}" for t, (a, n) in A["判定できない時期のある風車"].items())]
    L += ["", "## 4. 1 基のゆっくりした低下（何年か離れた 12 か月どうし）", ""]
    if B:
        L += table(B["警報"], ["風車", "比べた期間", "基準", "ずれ%", "閾値%"]) if B["警報"] else ["一番新しい年では、警報は無い。"]
        L += ["", "過去の全部の年で数えた警報（警報／判定した数）：" + "・".join(f"{t} {a}/{n}" for t, (a, n) in B["過去の全部の年での警報（風車ごと・警報・判定した数）"].items()),
              "", "**1 基に偏る時は、その風車の低下か、比べる相手の側の変化かを、別の記録で確かめる**（公開データでは、ほかの 2 つの物差しで裏づけられない偏りがあった）。"]
        o_ = B["過去の窓で 1 つでも警報（その風車に）"]
        h_, n_ = o_["全体（警報の出た窓・判定した窓）"]
        if n_:
            L += ["", f"**過去の窓（3 か月ごと）で、その風車に 1 つでも警報が出た割合：{h_}/{n_}（{100 * h_ / n_:.1f}%）**（判定した比べが 1 つ以上ある（窓・風車）のうち）。風車ごと："
                  + "・".join(f"{t} {a}/{n}" for t, (a, n) in o_["風車ごと"].items()),
                  "", "この道具は、過去の全部の年と比べて、どれか 1 つでも閾値を下回れば警報にするので、比べる年が増えるほど、低下が無くても鳴りやすい。公開データ 4 か所で、低下を入れずに同じ数え方をすると 9.5〜29.5% だった。この割合には実際の変化（修理・設定・計器）も入るので、誤報の割合ではない。**一番新しい年の警報は、この割合と並べて読む。**"]
        g_ = B["前縁の荒れの試算"]
        if g_["低下なし"]:
            cell = lambda h, n: f"{h}/{n}（{100 * h / n:.0f}%）"
            gs = sorted(g_["低下なし"])
            body = [{"形": "低下なし（道具の警報）", "その形に達する年数": "—", **{f"{gg} 年後": cell(*g_["低下なし"][gg]) for gg in gs}}]
            body += [{"形": ROUGH_NAME[k], "その形に達する年数": f"{y} 年", **{f"{gg} 年後": cell(*g_[k][gg][y]) for gg in gs}} for k in ROUGH for y in YEARS]
            L += ["", "**試算（計算で入れた低下）：過去の全部の年の比べに、翼の前縁が荒れた時の形（" + ("3 節と同じ 3 つ" if A else "重い形・軽い形・実測の群どうしの差の形") + "）へ「その形に達する年数」の速さで進む低下を、1 基だけに入れると**、何年後の 12 か月で警報になるか（警報／判定した数）：", "",
                  *table(body, ["形", "その形に達する年数", *[f"{gg} 年後" for gg in gs]]),
                  "", ("" if A else SHAPE_NOTE) + "低下が無い時の警報（1 行目）と並べて読む。形の大きさだけが年に比例して増える仮定。**荒れが実際にどの速さで進むかは、この道具には分からない**。"]
    else:
        L.append(f"できない：{why.get(PARTS[1], '設定の run に無い')}")
    if B and B["判定できない比べのある風車"]:
        L += ["", "**一番新しい年に、判定できない比べのある風車**（できない数／全部の数）：" + "・".join(f"{t} {a}/{n}" for t, (a, n) in B["判定できない比べのある風車"].items())]
    L += ["", "## 5. 自分の風速計との関係が、急に変わった日", ""]
    if C:
        L += table(C["段差"], ["日", "風車", "段差%", "見つかった窓", "その日を含む窓", "前後 60 日に同じ向きの段差が出た風車"] + (["合う作業"] if W is not None else [])) if C["段差"] else ["計算できた風車と窓の中では、2% 以上の段差は見つからなかった。"]
        part = {t: v for t, v in C["計算できた窓（風車ごと・できた数・全部の窓）"].items() if v[0] < v[1]}
        if part:
            L += ["", "**計算できない窓のある風車**（できた数／全部の窓。段差が無いのではなく、調べられていない）：" + "・".join(f"{t} {a}/{n}（{'・'.join(C['計算できなかった理由'][t])}）" for t, (a, n) in part.items())]
        few = {t: v for t, v in C["値のある 10 日の割合%（風車ごと・計算できた窓の中）"].items() if v < 90}
        if few:
            L += ["", "**計算できた窓の中にも、使える行の足りない時期がある風車**（値のある 10 日の割合。残りの時期の段差は、探せていない）：" + "・".join(f"{t} {v:.0f}%" for t, v in few.items())]
        L += ["", "マイナス＝同じ風速の読みに対して、出力が低く見えるようになった（風速計の読みが上がった時も、この向き）。日は 10 日きざみ。「見つかった窓」が「その日を含む窓」よりずっと少ないものは、あやふや。**風速計の交換・設定の変更・翼の作業の記録と照らす。**"]
        if W is not None and C["合わない作業"]:
            L += ["", "調べたが、段差が見つからなかった作業：" + "、".join(C["合わない作業"])]
        if W is not None and C["調べられない作業"]:
            L += ["", "**調べられない作業**（記録の外・窓の端の 90 日・使える行の少ない時期・別の段差から 90 日以内・段差が既に 2 つある窓・計算できない風車）：" + "、".join(C["調べられない作業"])]
        if W is not None and C["一部だけ調べた作業"]:
            L += ["", "**作業の前後 15 日のうち、一部の日しか調べられなかった作業**（段差は見つかっていないが、無いとは言えない。理由は上の「調べられない作業」と同じ）：" + "、".join(C["一部だけ調べた作業"])]
        L += ["", "## 6. 発電所全体のゆっくりした変化（段差を除いた傾き）", "", *table(C["傾き"], ["窓", "風車", "段差のあった風車", "傾きの中央値%（年あたり）", "一番小さい%", "一番大きい%"]),
              "", "**半分以上の風車に段差があった窓は、傾きを当てにしない**（段差の取り除き方しだいで大きく動く）。", "公開データ 4 か所の、低下を入れていない窓での中央値の揺れは、年 0.23〜0.42%（0 からの二乗平均の平方根）だった。定格より下の出力が年 1% ずつ下がる形を入れると、8 割以上の窓で警報の線を超えたのは、4 か所のうち 3 か所だった（残りの 1 か所は 9 窓のうち 6 窓）。この発電所での揺れは分からないので、**警報は出さない**。", "風速計の点検と較正の記録が無いと、低下とは言えない。"]
    else:
        L.append(f"できない：{why.get(PARTS[2], '設定の run に無い')}")
    L += ["", "## 7. 確かめていないこと", "", *[f"- {v}" for v in info["確かめていない"]], "- 気象データとの比べ（この道具には入れていない）", "- 警報を 2 つ目の物差しで確かめる規則（成績を数えていないので、入れていない）", ""]
    return "\n".join(L)


# ---------------------------------------------------------------- 本体
def prepare(s, folder):
    d, sums = read(s, folder)
    G["rated"] = float(s["rated_kw"])
    sane(d, G["rated"])
    D, T, first, last, lost = grid(d)
    ok, N, runs = clean(D, T, first, s)
    if not ok.any():
        raise Stop("使える行が 1 つも無い（use の列・出力・風速を確かめる）")
    if not np.isfinite(D["direction"][ok]).any():
        raise Stop("使う行の、ナセルの向きが全部空")
    unknown = []
    if "use" in D and np.isnan(D["use"]).any():
        n = int((np.isnan(D["use"]) & np.isfinite(D["power"])).sum())
        if n:
            unknown.append(f"使う行の印が空だった {n:,} 行（使わない行として扱った）")
    if "use" not in D:
        unknown.append("**停止・着氷・抑制の記録を使っていない**（use の列が無い）。止まりかけや抑制の行が混じり、警報の成績は、上に書いた公開データの数字と同じにはならない")
    gap = {t: float(np.isnan(D["setpoint"][ok[:, i], i]).mean()) for i, t in enumerate(T) if ok[:, i].any()} if "setpoint" in D else {}
    if "setpoint" not in D or min(gap.values()) == 1:
        unknown.append("記録に無い出力の抑制（指令値の列が無いか、全部空なので、探していない）")
    elif max(gap.values()) > .01:
        unknown.append("記録に無い出力の抑制のうち、指令値の無い行：" + "・".join(f"{t} {v * 100:.0f}%" for t, v in gap.items() if v > .01) + "（使う行のうち。この行では探していない）")
    rho = np.ones_like(D["wind"])
    if "temperature" in D:
        p = D["pressure"] if "pressure" in D else np.full_like(D["wind"], 1013.25)
        rho = p.astype(float) * 100.0 / (287.05 * (D["temperature"].astype(float) + 273.15)) / 1.225
        lack = float((~np.isfinite(rho) & ok).sum() / ok.sum())
        if lack > 0:
            unknown.append(f"気温か気圧の無い使う行 {lack * 100:.1f}%（風速計との関係の節では使っていない）")
        if "pressure" not in D:
            unknown.append("気圧の変化（気圧の列が無いので、1013.25 hPa で一定とみなした）")
    else:
        unknown.append("空気の密度の直し（気温の列が無いので、していない。季節の揺れが大きく出る）")
    at = lambda k: str(day(first) + k // DAY)
    made = np.where(ok, D["power"], 0.0).astype(float)                      # 単精度のまま足すと、行が多い時に誤差がたまる
    with np.errstate(invalid="ignore", divide="ignore"):
        top = 100 * np.where(D["power"] >= TOP * G["rated"], made, 0.0).sum(0) / made.sum(0)
    info = {"風車": len(T), "定格で回っていた発電量の割合%（風車の中央値・最小・最大）": [round(float(f(top)), 1) for f in (np.nanmedian, np.nanmin, np.nanmax)], "期間": [str(first), str(last - 1)], "月": int((last - first).astype(int)), "ファイル": len(sums), "読み込み": lost, "掃除": N, "使えた割合%": {t: round(float(ok[:, i].mean() * 100), 1) for i, t in enumerate(T)},
            "頭打ち": [{"風車": T[i], "始まり": at(a), "終わり": at(b), "指令値 ÷ 定格": round(float(np.nanmedian(D["setpoint"][a:b + 1, i]) / G["rated"]), 3)} for i, a, b in runs], "確かめていない": unknown, "入力の SHA-256": sums}
    A = {"power": D["power"], "wind": np.where(np.isfinite(rho), D["wind"], np.nan).astype(np.float32), "ok": ok, "dir": farm_direction(D["direction"], ok), "cube": np.cbrt(rho)}
    return A, T, first, last, info


def main(argv):
    if len(argv) != 3:
        raise Stop("使い方：mihari.py <設定.json> <10 分値の CSV のフォルダ> <出力フォルダ（まだ無いもの）>")
    path, folder, out = argv
    if os.path.exists(out):
        raise Stop(f"出力先が既にある：{out}")
    s = settings(path)
    if s.get("works"):
        s["works"]["file"] = os.path.join(os.path.dirname(os.path.abspath(path)), s["works"]["file"])
    A, T, first, last, info = prepare(s, folder)
    W, want = works(s, T), s.get("run", list(PARTS))
    R, why = {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        for k, v in A.items():
            np.save(os.path.join(tmp, k + ".npy"), v)
        meta = {"first": str(first), "rated": G["rated"]}
        n = s.get("processes", 6)
        pool = get_context("spawn").Pool(n, start, (tmp, meta)) if n > 1 else None
        if pool is None:
            start(tmp, meta)
        run = lambda f, jobs: list(pool.imap(call, [(f, j) for j in jobs], chunksize=2)) if pool else [f(j) for j in jobs]
        try:
            for name, f in zip(PARTS, (fast, slow, steps_and_slope)):
                if name in want:
                    r, no = f(run, T, first, last)
                    if r is None:
                        why[name] = no
                    else:
                        R[name] = r
        finally:
            if pool:
                pool.terminate()
                pool.join()
            for k in A:
                G.pop(k, None)
    if R.get(PARTS[2]) and W is not None:
        c = R[PARTS[2]]
        for r in c["段差"]:
            r["合う作業"] = "、".join(near(r, W))
        miss = [(f"{w[0]} {w[3] or '作業'} {w[1]}〜{w[2]}", seen(w, c["S"], T)) for w in W if not any(near(r, [w]) for r in c["段差"])]
        c["合わない作業"], c["調べられない作業"] = ([k for k, v in miss if v == x] for x in (1, 0))
        c["一部だけ調べた作業"] = [f"{k}（{v * 100:.0f}% の日）" for k, v in miss if 0 < v < 1]
    if {p: digest(os.path.join(folder, p)) for p in info["入力の SHA-256"]} != info["入力の SHA-256"]:
        raise Stop("計算の間に、入力のファイルが変わった")
    os.makedirs(out)
    E = {k: R[k].pop("e") for k in PARTS[:2] if k in R}
    raw = R[PARTS[2]].pop("S") if PARTS[2] in R else []
    put = lambda name, text: open(os.path.join(out, name), "x", encoding="utf-8").write(text)
    put("報告.md", report(s, info, R, why, W))
    put("数字.json", json.dumps({"版": VERSION, "入力": info, "できなかったもの": why, **R}, ensure_ascii=False, indent=1))
    alarm = [r for k in PARTS[:2] if k in R for r in R[k]["警報"]]
    pd.DataFrame(alarm, columns=["見方", "風車", "比べた期間", "基準", "ずれ%", "閾値%", "使った行", "半分より抜けた相手", "外した時のずれ%"]).to_csv(os.path.join(out, "警報.csv"), index=False)
    for k, name in zip(PARTS[:2], ("ずれ_急な低下.csv", "ずれ_ゆっくり.csv")):
        if k in E:
            E[k].assign(風車=E[k]["i"].map(lambda i: T[i])).drop(columns=["i", "a"], errors="ignore").to_csv(os.path.join(out, name), index=False)
    if PARTS[2] in R:
        pd.DataFrame(R[PARTS[2]]["段差"]).to_csv(os.path.join(out, "段差.csv"), index=False)
        pd.DataFrame([{"窓": r["b"], "風車": T[r["i"]], "傾き": r["傾き"], "段差の数": len(r["段差"])} for r in raw]).to_csv(os.path.join(out, "傾き.csv"), index=False)
    print(os.path.join(out, "報告.md"))
    return R, why, info


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Stop as e:
        sys.exit(f"止める：{e}")
