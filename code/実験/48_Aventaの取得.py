"""段階 11：Aventa AV-7（Zenodo 8229750）の 4 GB を超える zip（ZIP64）から、指定した日の HDF5 だけを取る。
44 の道具は ZIP64 の一覧を読めないので、一覧は Python の zipfile に範囲指定で読ませ、取得と確かめ（HTTP の範囲・CRC32・大きさ）は 44 の部品を使う。
同じ日が複数の zip にある時は、CRC32 と大きさが同じことを確かめて 1 回だけ取る。展開した HDF5 は作らない（圧縮のまま置く）。
使い方：.venv/bin/python -I 実験/48_Aventaの取得.py <記録の JSON> <保存先> --日付 2022-04-08 [2022-04-09 …] [--並列 3]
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
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("m44", os.path.join(HERE, "実験", "44_zipの一部を取得.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class RangeFile(io.RawIOBase):
    """範囲指定で読むファイル。zipfile が末尾の一覧を読むのに使う"""
    BLOCK = 1 << 18

    def __init__(self, fetch, size):
        self.fetch, self.size, self.pos, self.cache = fetch, size, 0, {}

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, o, w=0):
        self.pos = o if w == 0 else self.pos + o if w == 1 else self.size + o
        return self.pos

    def read(self, n=-1):
        end = self.size if n < 0 else min(self.size, self.pos + n)
        out = []
        while self.pos < end:
            b = self.pos // self.BLOCK
            if b not in self.cache:
                a = b * self.BLOCK
                self.cache[b] = self.fetch(a, min(a + self.BLOCK, self.size) - 1)
            s = self.pos - b * self.BLOCK
            part = self.cache[b][s:s + end - self.pos]
            out.append(part)
            self.pos += len(part)
        return b"".join(out)


def day_of(name):
    m = re.search(r"Aventa_Taggenberg_(\d\d)_(\d\d)_(\d{4})\.hdf5$", name)
    return f"{m[3]}-{m[2]}-{m[1]}" if m else None


def entries_by_day(listing):
    """listing＝[(zip の名前, zipfile の項目の並び)]。日付 → 取る項目。同じ日の中身が zip の間で違えば止める"""
    out = {}
    for key, infos in listing:
        for i in infos:
            d = day_of(i.filename)
            if d is None:
                continue
            e = {"zip": key, "name": i.filename, "method": i.compress_type, "crc": i.CRC, "csize": i.compress_size,
                 "usize": i.file_size, "offset": i.header_offset}
            if d in out and (out[d]["crc"], out[d]["usize"]) != (e["crc"], e["usize"]):
                raise RuntimeError(f"{d} の中身が zip の間で違う（{out[d]['zip']}・{key}）")
            out.setdefault(d, e)
    return out


def get_day(day, e, f, out_dir, fetch=None, download=None):
    base = os.path.join(out_dir, f"Aventa_{day}.hdf5")
    if os.path.exists(base + ".json") and os.path.exists(base + ".deflate"):
        return "取得済み"
    url, total = f["links"]["self"], f["size"]
    a, b = M.data_range(e, fetch or M.http_fetch(url, total=total))
    part = base + ".deflate.part"
    (download or (lambda a_, b_, p: M.download_range(url, a_, b_, p, lambda s: None, total=total)))(a, b, part)
    if not M.verify(part, e):
        os.remove(part)
        raise RuntimeError(f"{day}：CRC32 か大きさが合わない（消した）")
    os.replace(part, base + ".deflate")
    with open(base + ".json", "w", encoding="utf-8") as fh:
        json.dump(e, fh, ensure_ascii=False)
    return "取得"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("record")
    ap.add_argument("out")
    ap.add_argument("--日付", nargs="+", required=True)
    ap.add_argument("--並列", type=int, default=3)
    a = ap.parse_args()
    files = {f["key"]: f for f in json.load(open(a.record, encoding="utf-8"))["files"]}
    listing = [(k, zipfile.ZipFile(RangeFile(M.http_fetch(f["links"]["self"], total=f["size"]), f["size"])).infolist())
               for k, f in files.items() if k.endswith(".zip")]
    days = entries_by_day(listing)
    miss = [d for d in a.日付 if d not in days]
    if miss:
        sys.exit(f"止める：記録に無い日付 {miss}（ある日付 {sorted(days)}）")
    os.makedirs(a.out, exist_ok=True)
    total = sum(days[d]["csize"] for d in a.日付)
    print(f"{len(a.日付)} 日分・圧縮で {total / 1e9:.2f} GB（並列 {a.並列}）", flush=True)
    t0, fails = time.time(), 0
    with ThreadPoolExecutor(a.並列) as ex:
        futs = {ex.submit(get_day, d, days[d], files[days[d]["zip"]], a.out): d for d in a.日付}
        for fu in as_completed(futs):
            try:
                print(f"{fu.result()} {futs[fu]}（{(time.time() - t0) / 60:.0f} 分）", flush=True)
            except Exception as e:
                fails += 1
                print(f"失敗 {futs[fu]}：{e}", flush=True)
    print(f"終わり：失敗 {fails}・{(time.time() - t0) / 60:.0f} 分", flush=True)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
