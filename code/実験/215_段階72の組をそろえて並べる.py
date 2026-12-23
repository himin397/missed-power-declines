"""段階 72（探索）：帯ごとに、本物とにせの両方が使える（風車・出来事）だけにそろえて並べる（当てはめはやり直さない）。
  前の版（2 回目の一覧に当てたもの）は、組を選んだ後に本物とにせを別々に落としていて、帯ごとにはそろっていなかった・にせの日の使い回しを幅に入れていなかった（Codex round-90 の重大 2 件）。前の版の出力 `組をそろえて.json` は使わない
  そろえ方：帯ごとに、①にせが 10 行以上の中から選べた ②その帯で、本物にも、にせの反復の少なくとも 1 つにも 3 行以上ある、の両方を満たす（風車・出来事）だけを、両側に使う
  幅：出来事でなく「まとまり」を引き直す。まとまり＝その帯で使ったにせの日時が 7 日以内で重なる出来事どうし・本物の始まりが 7 日以内の出来事どうしを、つないだもの
使い方：.venv/bin/python -I 実験/215_段階72の組をそろえて並べる.py <結果/生/段階72/3回目.json> <出力の JSON（まだ無いもの）>"""
import importlib.util
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m214", os.path.join(HERE, "214_着氷の警報の前後の出力.py"))
m = importlib.util.module_from_spec(s)
s.loader.exec_module(m)
WEEK = np.timedelta64(7, "D")


def knots(names, days):
    """出来事 → まとまりの番号。days＝出来事ごとの日時の並び（本物の始まりと、使ったにせの日時）。どれかが 7 日以内なら同じまとまり"""
    up = {e: e for e in names}

    def top(e):
        while up[e] != e:
            e = up[e]
        return e
    L = sorted((d, kind, e) for e in names for kind, v in days[e].items() for d in v)
    for kind in ("本物", "にせ"):
        K = [(d, e) for d, k, e in L if k == kind]
        for (a, p), (b, q) in zip(K, K[1:]):
            if b - a <= WEEK:
                up[top(q)] = top(p)
    ids = {r: k for k, r in enumerate(sorted({top(e) for e in names}))}
    return {e: ids[top(e)] for e in names}


def align(real, fake, least=10):
    R, F, out = m.units(real), {k: v for k, v in m.units(fake).items() if v[0]["選べた行"] >= least}, {}
    for n in m.NAMES:
        keys = {k for k in R if k in F and m.turbine(R[k], n) is not None and m.turbine(F[k], n) is not None}
        a, b = m.events(R, n, keys), m.events(F, n, keys)
        if not keys:
            out[n] = {"組": 0, "出来事": 0, "まとまり": 0}
            continue
        days = {e: {"本物": [np.datetime64(e)], "にせ": [np.datetime64(r["にせの時刻"]) for k in keys if k[0] == e for r in F[k] if m.value(r["帯"], n) is not None]} for e in a}
        knot = knots(sorted(a), days)
        x = {c: [np.sum([a[e] for e in a if knot[e] == c], 0), np.sum([b[e] for e in a if knot[e] == c], 0), sum(v == c for v in knot.values())] for c in sorted(set(knot.values()))}

        def gap(cs):
            p, q, w = sum(x[c][0] for c in cs), sum(x[c][1] for c in cs), sum(x[c][2] for c in cs)
            return [100 * (p[0] - q[0]) / w, 100 * (p[1] / p[2] - q[1] / q[2])]
        g, C = np.random.default_rng(0), list(x)
        w = np.array([gap(g.choice(C, len(C))) for _ in range(2000)])
        pool = n != "(c) 戻り"
        out[n] = {"組": len(keys), "出来事": len(a), "まとまり": len(C), "本物 中央値 %": 100 * float(np.median([v[0] for v in a.values()])), "にせ 中央値 %": 100 * float(np.median([v[0] for v in b.values()])), "本物 平均 %": 100 * float(np.mean([v[0] for v in a.values()])), "にせ 平均 %": 100 * float(np.mean([v[0] for v in b.values()])),
                  "差（平均どうし）": gap(C)[0], "同・まとまりを引き直した 5〜95%": [float(np.percentile(w[:, 0], p)) for p in (5, 95)], "差（合計どうし）": gap(C)[1] if pool else None, "同・5〜95%": [float(np.percentile(w[:, 1], p)) for p in (5, 95)] if pool else None}
    return out


def main(src, out):
    d = json.load(open(src, encoding="utf-8"))
    A, U, F = align(d["一覧"], d["にせの一覧"]), m.units(d["一覧"]), m.units(d["にせの一覧"])
    days = sorted(np.datetime64(r["にせの時刻"]) for v in F.values() for r in v)
    J = {"本物の組": len(U), "にせが 1 行でも選べた組": len(F), "にせが 10 行以上の中から選べた組": sum(v[0]["選べた行"] >= 10 for v in F.values()), "にせの行": len(days), "にせの行・7 日以内をつないだまとまり": 1 + int(sum(b - a > WEEK for a, b in zip(days, days[1:]))) if days else 0,
         "帯ごとにそろえた比べ": A, "にせが 10 行以上の中から選べなかった組（本物だけ）": m.lump([r for k, v in U.items() if k not in F or F[k][0]["選べた行"] < 10 for r in v])}
    json.dump(J, open(out, "x", encoding="utf-8"), ensure_ascii=False, indent=1, allow_nan=False)
    print({k: v for k, v in J.items() if not isinstance(v, dict)})
    for n, v in A.items():
        print(n, "—" if not v["組"] else f"組 {v['組']}・出来事 {v['出来事']}・まとまり {v['まとまり']} | 平均 本物 {v['本物 平均 %']:.1f}・にせ {v['にせ 平均 %']:.1f}・差 {v['差（平均どうし）']:+.1f}（{v['同・まとまりを引き直した 5〜95%'][0]:+.1f}〜{v['同・まとまりを引き直した 5〜95%'][1]:+.1f}） | 中央値 {v['本物 中央値 %']:.1f}・{v['にせ 中央値 %']:.1f}" + (f" | 合計どうしの差 {v['差（合計どうし）']:+.1f}（{v['同・5〜95%'][0]:+.1f}〜{v['同・5〜95%'][1]:+.1f}）" if v["差（合計どうし）"] is not None else ""))


if __name__ == "__main__":
    main(*sys.argv[1:])
