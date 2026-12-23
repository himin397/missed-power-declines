"""段階 14：Hill of Towie（Zenodo 20204946・CC BY 4.0）の年ごとの zip から、指定した表の月別 CSV だけを取る。
年の zip は約 1.4 GB で、使わない表（圧力・温度・カウンタなど）が半分以上を占めるため。一覧の読み取りは 48、取得と確かめ
（HTTP の範囲・CRC32・大きさ）は 44 の部品を使う。展開した CSV は作らない（圧縮のまま置き、read_table で読む）。
使い方：python3 -I 実験/55_HillOfTowieの取得.py <記録の JSON> <保存先> --年 2016 2017 … --表 tblAlarmLog … [--並列 4]
"""
import argparse
import importlib.util
import io
import json
import os
import re
import sys
import time
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_s = importlib.util.spec_from_file_location("m48", os.path.join(HERE, "実験", "48_Aventaの取得.py"))
A = importlib.util.module_from_spec(_s)
_s.loader.exec_module(A)
M = A.M

NAME = re.compile(r"(tbl\w+?)_(\d{4})_(\d\d)\.csv")


def pick(key, infos, tables):
    """zip の項目から、頼んだ表の月別ファイルを選ぶ。年が zip の名前と違うもの・月が 12（途中の年は 1 以上）にならないものは止める"""
    year = key[:-4]
    out = {t: {} for t in tables}
    for i in infos:
        m = NAME.fullmatch(i.filename.split("/")[-1])
        if not m or m[1] not in out:
            continue
        if m[2] != year:
            raise RuntimeError(f"{key}：年の違うファイル {i.filename}")
        if m[3] in out[m[1]]:
            raise RuntimeError(f"{key}：同じ月のファイルが 2 つある {i.filename}")
        out[m[1]][m[3]] = {"zip": key, "name": i.filename, "method": i.compress_type, "crc": i.CRC,
                           "csize": i.compress_size, "usize": i.file_size, "offset": i.header_offset}
    for t, months in out.items():
        want = [f"{k:02d}" for k in range(1, len(months) + 1)]
        if not months or sorted(months) != want:
            raise RuntimeError(f"{key}：{t} の月がそろわない（{sorted(months)}）")
    return [e for t in tables for _, e in sorted(out[t].items())]


def get_one(e, f, out_dir, fetch=None, download=None):
    base = os.path.join(out_dir, e["zip"][:-4], os.path.basename(e["name"]))
    if os.path.exists(base + ".json") and os.path.exists(base + ".deflate"):
        if M.verify(base + ".deflate", e):
            return "取得済み"
        raise RuntimeError(f"{e['name']}：前に取ったファイルが一覧と合わない（消していない）")
    os.makedirs(os.path.dirname(base), exist_ok=True)
    url, total = f["links"]["self"], f["size"]
    a, b = M.data_range(e, fetch or M.http_fetch(url, total=total))
    part = base + ".deflate.part"
    (download or (lambda a_, b_, p: M.download_range(url, a_, b_, p, lambda s: None, total=total)))(a, b, part)
    if not M.verify(part, e):
        os.remove(part)
        raise RuntimeError(f"{e['name']}：CRC32 か大きさが合わない（消した）")
    os.replace(part, base + ".deflate")
    with open(base + ".json", "w", encoding="utf-8") as fh:
        json.dump(e, fh, ensure_ascii=False)
    return "取得"


def read_bytes(out_dir, table, year, month):
    """保存した 1 か月分を展開して返す（大きさと CRC32 を確かめる）。pandas には io.BytesIO で渡す"""
    base = os.path.join(out_dir, str(year), f"{table}_{year}_{month:02d}.csv")
    e = json.load(open(base + ".json", encoding="utf-8"))
    raw = open(base + ".deflate", "rb").read()
    u = zlib.decompress(raw, -15) if e["method"] == 8 else raw
    if len(u) != e["usize"] or (zlib.crc32(u) & 0xFFFFFFFF) != e["crc"]:
        raise RuntimeError(f"{base}：展開した中身が一覧と合わない")
    return io.BytesIO(u)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("record")
    ap.add_argument("out")
    ap.add_argument("--年", nargs="+", required=True)
    ap.add_argument("--表", nargs="+", required=True)
    ap.add_argument("--並列", type=int, default=4)
    a = ap.parse_args()
    files = {f["key"]: f for f in json.load(open(a.record, encoding="utf-8"))["files"]}
    miss = [y for y in a.年 if f"{y}.zip" not in files]
    if miss:
        sys.exit(f"止める：記録に無い年 {miss}")
    jobs = []
    for y in a.年:
        f = files[f"{y}.zip"]
        infos = zipfile.ZipFile(A.RangeFile(M.http_fetch(f["links"]["self"], total=f["size"]), f["size"])).infolist()
        jobs += [(e, f) for e in pick(f"{y}.zip", infos, a.表)]
    total = sum(e["csize"] for e, _ in jobs)
    print(f"{len(jobs)} 本・圧縮で {total / 1e6:,.0f} MB（並列 {a.並列}）", flush=True)
    t0, fails, done = time.time(), 0, 0
    with ThreadPoolExecutor(a.並列) as ex:
        futs = {ex.submit(get_one, e, f, a.out): e for e, f in jobs}
        for k, fu in enumerate(as_completed(futs), 1):
            e = futs[fu]
            try:
                fu.result()
                done += e["csize"]
            except Exception as er:
                fails += 1
                print(f"失敗 {e['name']}：{er}", flush=True)
            if k % 20 == 0 or k == len(jobs):
                m = (time.time() - t0) / 60
                print(f"{k}/{len(jobs)} 本・{done / 1e6:,.0f} MB・{m:.1f} 分・残り約 {m * (total - done) / max(done, 1):.0f} 分", flush=True)
    print(f"終わり：失敗 {fails}・{(time.time() - t0) / 60:.1f} 分", flush=True)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
