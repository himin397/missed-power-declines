"""段階 78（下調べ）：Turbine Upgrade Dataset（Zenodo 5516556）の形だけを見る。値（出力・風速など）は表示しない。
見るもの＝列の名前・行の数・印（0／1）ごとの行の数と、印が切り替わる回数・時刻か通し番号の列の範囲と間隔・空の割合・数字でない所の割合。
使い方：.venv/bin/python -I 実験/242_渦発生器の下調べ.py <zip>"""
import csv
import io
import re
import sys
import zipfile
from collections import Counter
from datetime import datetime

NUM = re.compile(r"^-?\d+(\.\d+)?([eE][-+]?\d+)?$")


def when(v, flag):
    """時刻の重なり・順番・間隔・印ごとの範囲と日の数（値は使わない）"""
    t = [datetime.strptime(x, "%m/%d/%Y %H:%M") for x in v]
    gap = Counter(int((b - a).total_seconds() // 60) for a, b in zip(t, t[1:]))
    print(f"    時刻：重なり {len(t) - len(set(t))}・順番どおり {t == sorted(t)}・10 分の格子から外れ {sum(x.minute % 10 != 0 for x in t)}・間隔（分）の多い順 {gap.most_common(4)}")
    for s in sorted(set(flag)):
        u = [x for x, k in zip(t, flag) if k == s]
        slots = int((u[-1] - u[0]).total_seconds() // 600) + 1
        print(f"    印 {s}：{u[0]} 〜 {u[-1]}・行 {len(u)}・枠の {len(u) / slots:.2f}・行のある日 {len({x.date() for x in u})}・月ごとの行 {dict(Counter(x.strftime('%Y-%m') for x in u))}")


def look(name, raw):
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig", "replace"))))
    head, body = rows[0], [r for r in rows[1:] if any(c.strip() for c in r)]
    print(f"== {name}\n列 {len(head)}：{head}\n行 {len(body)}・列の数のばらつき {dict(Counter(len(r) for r in body))}")
    for k, h in enumerate(head):
        v = [r[k].strip() if k < len(r) else "" for r in body]
        empty, text = sum(x == "" for x in v), sum(x != "" and not NUM.match(x) for x in v)
        out = f"  {k}: {h!r} 空 {empty / len(v):.3f}・数字でない {text / len(v):.3f}・違う値 {len(set(v))}"
        if len(set(v)) <= 3:                                    # 印だけは、値と切り替わりを出す
            out += f"・値ごと {dict(Counter(v))}・切り替わり {[i for i in range(1, len(v)) if v[i] != v[i - 1]][:5]}"
        elif h.strip().lower() in ("time", ""):
            out += f"・初め {v[0]!r}・終わり {v[-1]!r}"
            if h.strip().lower() == "time":
                when(v, [r[k + 1].strip() for r in body])
            elif text == 0 and empty == 0:
                x = [float(a) for a in v]
                d = Counter(round(b - a, 6) for a, b in zip(x, x[1:]))
                out += f"・差の多い順 {d.most_common(4)}・差の種類 {len(d)}"
        print(out)


with zipfile.ZipFile(sys.argv[1]) as z:
    for i in z.infolist():
        if i.filename.startswith("/") or ".." in i.filename:
            raise SystemExit("止める：zip の中の名前がおかしい " + i.filename)
        look(i.filename, z.read(i))
