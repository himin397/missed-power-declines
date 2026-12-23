"""段階 69：Hill of Towie（Zenodo 25017004・CC BY 4.0）の turbine_fastlog.zip（11.9 GB）から、2026-01〜04 の「入り切りの状態」と「向きのずらしの命令」だけを、HTTP の範囲指定で取る。
zip の一覧（名前・位置・大きさ・CRC32）は先に読んで `参考/段階14_HillOfTowie/v2.2.0/turbine_fastlog_一覧.json` に置いてある。風車・日ごとに 2 つのファイルは隣り合うので、2 つを含む範囲（約 3 KB）を 1 回で取り、
zip の中の見出しで切り分け、展開して CRC32 と大きさを確かめてから置く（通らなければ残さない）。中身の値はここでは読まない。
使い方：python3 -I 実験/198_入り切りの記録の取得.py <Zenodo の記録の JSON> <zip の一覧の JSON> <保存先> [--並列 3]（取得済みは飛ばす）"""
import argparse
import importlib.util
import json
import os
import re
import struct
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location("m44", os.path.join(HERE, "44_zipの一部を取得.py"))
M = importlib.util.module_from_spec(_s)
_s.loader.exec_module(M)
TAGS = {"offset": "computed_core_post_processed_core_wake_steering_offset_degrees", "toggle": "computed_driver_post_processed_toggle_state"}
NAME = re.compile(r"/(\d+)/(\d{4}-\d\d-\d\d)/FL(\d+)_(.+)_(\d{4})_(\d\d)_(\d\d)\.prq$")
KEY = "turbine_fastlog.zip"


def pairs(entries, size):
    """{(風車の番号, 日): (範囲の始まり, 範囲の終わり〔含む〕, {記録の名前: 項目})}。終わりは、zip で次に来る項目の手前まで。2 つがそろわない日・名前の中の風車や日が食い違う項目は止める"""
    at = sorted(e["offset"] for e in entries)
    after = dict(zip(at, [*at[1:], size]))
    out = {}
    for e in entries:
        m = NAME.search(e["name"])
        short = m and next((k for k, t in TAGS.items() if t == m[4]), None)
        if not short:
            continue
        if m[1] != m[3] or m[2] != "-".join(m.group(5, 6, 7)) or short in out.setdefault((m[1], m[2]), {}):
            raise RuntimeError(f"名前が食い違うか、重なっている {e['name']}")
        out[m[1], m[2]][short] = e
    bad = [k for k, v in out.items() if set(v) != set(TAGS)]
    if bad:
        raise RuntimeError(f"2 つがそろわない日がある {bad[:3]}")
    return {k: (min(e["offset"] for e in v.values()), max(after[e["offset"]] for e in v.values()) - 1, v) for k, v in out.items()}


def cut(raw, start, e):
    """範囲のバイト列 raw（zip の中の位置 start から）から、項目 e を切り出して展開し、確かめた中身を返す"""
    p = e["offset"] - start
    h = raw[p:p + 30]
    if h[:4] != M.LFH:
        raise RuntimeError(f"{e['name']}：見出しの印が合わない")
    n, x = struct.unpack("<HH", h[26:30])
    if raw[p + 30:p + 30 + n].decode("utf-8", "replace") != e["name"]:
        raise RuntimeError(f"{e['name']}：見出しの名前が違う")
    body = raw[p + 30 + n + x:p + 30 + n + x + e["csize"]]
    if e["method"] not in (0, 8):
        raise RuntimeError(f"{e['name']}：知らない圧縮の方式 {e['method']}")
    u = zlib.decompress(body, -15) if e["method"] == 8 else body
    if len(body) != e["csize"] or len(u) != e["usize"] or (zlib.crc32(u) & 0xFFFFFFFF) != e["crc"]:
        raise RuntimeError(f"{e['name']}：大きさか CRC32 が合わない")
    return u


def path_of(out, k, short):
    return os.path.join(out, k[0], f"{k[1]}_{short}.prq")


def have(out, k, v):
    """前に取ったファイルが一覧と合うか。どちらか無ければ False・あるのに合わなければ止める"""
    P = {s: path_of(out, k, s) for s in v}
    if not all(os.path.exists(p) for p in P.values()):
        return False
    for s, p in P.items():
        b = open(p, "rb").read()
        if len(b) != v[s]["usize"] or (zlib.crc32(b) & 0xFFFFFFFF) != v[s]["crc"]:
            raise RuntimeError(f"{p}：前に取ったファイルが一覧と合わない（消していない）")
    return True


def get(out, k, w, fetch):
    a, b, v = w
    if have(out, k, v):
        return 0
    raw = fetch(a, b)
    U = {s: cut(raw, a, e) for s, e in v.items()}                         # 両方が通ってから書く
    os.makedirs(os.path.join(out, k[0]), exist_ok=True)
    for s, u in U.items():
        p = path_of(out, k, s)
        with open(p + ".part", "wb") as f:
            f.write(u)
        os.replace(p + ".part", p)
    return b - a + 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("record")
    ap.add_argument("listing")
    ap.add_argument("out")
    ap.add_argument("--並列", type=int, default=3)
    q = ap.parse_args()
    f = {x["key"]: x for x in json.load(open(q.record, encoding="utf-8"))["files"]}[KEY]
    J = pairs(json.load(open(q.listing, encoding="utf-8")), f["size"])
    fetch, t0, fails, got = M.http_fetch(f["links"]["self"], total=f["size"]), time.time(), [], 0
    print(len(J), "組（風車 × 日）", flush=True)
    with ThreadPoolExecutor(q.並列) as ex:
        F = {ex.submit(get, q.out, k, w, fetch): k for k, w in sorted(J.items(), key=lambda x: (x[0][1], x[0][0]))}
        for n, u in enumerate(as_completed(F), 1):
            try:
                got += u.result()
            except Exception as er:
                fails.append((F[u], str(er)[:120]))
            if n % 250 == 0 or n == len(J):
                print(f"{n}/{len(J)}・{got / 1e6:.1f} MB・{(time.time() - t0) / 60:.1f} 分・失敗 {len(fails)}", fails[-1:], flush=True)
    sys.exit(bool(fails))


if __name__ == "__main__":
    main()
