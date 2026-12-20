"""数え直しの共通の部品：判定の JSON と、別の書き方で作り直した同じ形の値を、構造ごと全部比べる。
段階 61〜65 の数え直しは、段階ごとに比べる項目を 1 つずつ書いていて、「見ていない項目」「並びの欠け」「NaN」を見逃す穴が毎回出た（Codex round-72・74〜77）。
ここでは、両側の鍵・並びの長さ・型・値の全部を見る。片方にしか無い鍵・長さの違い・NaN・無限大は、どれも「違う」と数える。
  compare(J, mine, tol)：違いの一覧と、比べた値の数を返す。tol＝許す差（数 1 つか、場所の文字列を受け取って差を返す関数）
  table(path, key, value, want)：CSV を {鍵: 値} に読む。重なり・期待する組との過不足・有限でない値で止まる
"""
import csv
import math


def kind(x):
    if x is None or isinstance(x, (bool, str)):
        return type(x).__name__
    if isinstance(x, dict):
        return "dict"
    if isinstance(x, (list, tuple)):
        return "list"
    if isinstance(x, (int, float)):
        return "number"
    raise TypeError(f"比べられない型：{type(x)}")


def compare(J, mine, tol=1e-9, where="JSON"):
    """[(場所, JSON の値, 作り直した値)…], 比べた値（葉）の数"""
    a, b = kind(J), kind(mine)
    if a != b:
        return [(where, J, mine)], 1
    if a == "dict":
        bad, n = [(f"{where}／{k}", "ある" if k in J else "無い", "ある" if k in mine else "無い") for k in sorted(set(J) ^ set(mine), key=str)], len(set(J) ^ set(mine))
        for k in J:
            if k in mine:
                x, m = compare(J[k], mine[k], tol, f"{where}／{k}")
                bad, n = bad + x, n + m
        return bad, n
    if a == "list":
        if len(J) != len(mine):
            return [(where, f"長さ {len(J)}", f"長さ {len(mine)}")], 1
        bad, n = [], 0
        for k, (x, y) in enumerate(zip(J, mine)):
            v, m = compare(x, y, tol, f"{where}［{k}］")
            bad, n = bad + v, n + m
        return bad, n
    if a == "number":
        ok = math.isfinite(J) and math.isfinite(mine) and abs(J - mine) <= (tol(where) if callable(tol) else tol)
        return ([] if ok else [(where, J, mine)]), 1
    return ([] if J == mine else [(where, J, mine)]), 1


def table(path, key, value, want, limit=None):
    """limit(鍵, 値) が偽の行でも止まる（負の行の数・ありえない大きさなど）"""
    out = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            k, v = key(r), value(r)
            if k in out:
                raise SystemExit(f"止める：{path} の組が重なっている {k}")
            if not all(x is None or math.isfinite(x) for x in (v if isinstance(v, tuple) else (v,))) or (limit and not limit(k, v)):
                raise SystemExit(f"止める：{path} に、ありえない値がある {k} {v}")
            out[k] = v
    if set(out) != set(want):
        raise SystemExit(f"止める：{path} の組が期待と違う（違う組 {len(set(out) ^ set(want))}）")
    return out
