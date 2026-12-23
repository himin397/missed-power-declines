"""段階 14-5：59 の出力（CSV）を、道具箱（tashikame.py）の入力の形にする。誤報と検知の割合を、別のコードで数え直すため。
- 1 行＝1 基 × 1 つの比べる期間。点数＝−e ÷ その風車の尺度（大きいほど低下らしい）
- 参照＝設計の期間（2017〜2018 年）。尺度は、年を分けて作る（59 の thresholds と同じ作り。道具箱が参照の 95% 点から自分で閾値を出す。設定には「条件を抜いて作った」と申告する＝抜いたのは年）
- 確かめの正常＝2019-01〜2021-08 の低下 0・異常＝同じ期間に低下を入れたもの（正常と異常は同じ風車・同じ期間の対なので、日付の重なりは意味を持たない）
使い方：.venv/bin/python -I 実験/60_段階14を道具箱の形に.py <59 の出力フォルダ> <出力フォルダ> <W>
"""
import importlib.util
import json
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def main():
    src, out, W = sys.argv[1], sys.argv[2], int(sys.argv[3])
    M = load("m59", "59_HillOfTowieの確かめ.py")
    d = pd.read_csv(os.path.join(src, "設計の揺れ.csv"))
    c = pd.read_csv(os.path.join(src, "確かめ.csv"))
    d, c = d[(d["W"] == W) & d["e"].notna()], c[(c["W"] == W) & c["e"].notna()]
    end = pd.PeriodIndex(d["cut"], freq="M") + W - 1
    a, b = d[end <= pd.Period("2017-12")], d[d["cut"] >= "2018-01"]
    if min(a["cut"].nunique(), b["cut"].nunique()) < 3:
        sys.exit("止める：この W は、59 でも年を分けた尺度を使っていない")
    ref = pd.concat([b.assign(score=-b["e"] / b["turbine"].map(M.scale(a))), a.assign(score=-a["e"] / a["turbine"].map(M.scale(b)))])
    test = c.assign(score=-c["e"] / c["turbine"].map(M.scale(d)))
    ref, test = ref.assign(split="ref", k=0.0), test.assign(split="test")
    x = pd.concat([ref, test], ignore_index=True)
    x["kind"] = ["" if k == 0 else f"低下{-k * 100:g}%" for k in x["k"]]
    x["label"] = ["normal" if k == 0 else "down" for k in x["k"]]
    x["id"] = [f"{s}_{t}_{q}_{k}" for s, t, q, k in zip(x["split"], x["turbine"], x["cut"], x["kind"])]
    x["date"] = x["cut"] + "-01"
    os.makedirs(out, exist_ok=True)
    p = os.path.join(out, f"入力_W{W}.csv")
    x[["id", "label", "kind", "turbine", "date", "split", "score"]].to_csv(p, index=False)
    cfg = {"columns": {"id": "id", "label": "label", "kind": "kind", "group": "turbine", "date": "date", "split": "split"},
           "label_normal": ["normal"], "label_anomaly": ["down"], "split_ref": ["ref"], "split_test": ["test"], "date_format": "%Y-%m-%d",
           "methods": [{"name": "周りとの比べ", "type": "column", "column": "score", "ref_scores": "condition_out"}], "goal": {"false_alarm": 0.05, "detect": 0.8}}
    with open(os.path.join(out, f"設定_W{W}.json"), "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=1)
    print(p, x.groupby(["split", "kind"]).size().to_dict())


if __name__ == "__main__":
    main()
