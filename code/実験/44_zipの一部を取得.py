"""段階 9：Zenodo の大きな zip から、必要な測定ファイル（zip の中の 1 本ずつ）だけを HTTP の範囲指定で取り出す。
全部の zip（88.5 GB）を取ると、Zenodo の速さ（1 本の接続で約 12 MB/分・2026-12-15 に測った）では約 5 日かかるため。

- zip の末尾（中央ディレクトリ）を範囲指定で取り、ファイルの位置・圧縮の方式・CRC32・大きさを読む
- 欲しいファイルの圧縮されたままのバイト列を範囲指定で取り（途中で切れたら続きから）、展開して CRC32 と大きさを確かめてから
  `<保存先>/<zip の名前>/<zip の中のパス>.deflate`（圧縮のまま）と `.json`（方式・CRC32・大きさ）に置く。確かめに通らなければ残さない
- 読み出しは open_member()（展開しながら 1 行ずつ）
使い方：python3 -I 実験/44_zipの一部を取得.py <Zenodo の記録の JSON> <保存先> --計画 段階9 [--並列 3]
       （計画は 段階9 の取り決め＝`結果/段階9_取り決め_2026-12-15.md` の「使うデータ」をそのまま作る）
"""
import argparse
import json
import os
import re
import struct
import subprocess
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed

EOCD = b"PK\x05\x06"
CDH = b"PK\x01\x02"
LFH = b"PK\x03\x04"


def parse_central_directory(tail, tail_start, fetch):
    """tail＝zip の末尾のバイト列（tail_start はその先頭の位置）。中央ディレクトリの項目の並びを返す"""
    i = tail.rfind(EOCD)
    if i < 0:
        raise ValueError("中央ディレクトリの終わりの印が見つからない")
    n_total, cd_size, cd_off = struct.unpack("<HII", tail[i + 10:i + 20])
    if cd_off == 0xFFFFFFFF or n_total == 0xFFFF:
        raise ValueError("ZIP64 は扱っていない")
    if cd_off >= tail_start:
        cd = tail[cd_off - tail_start:cd_off - tail_start + cd_size]
    else:
        cd = fetch(cd_off, cd_off + cd_size - 1)
    if len(cd) != cd_size:
        raise ValueError(f"中央ディレクトリの長さが合わない（{len(cd)} 対 {cd_size}）")
    out, p = [], 0
    while p < len(cd):
        if cd[p:p + 4] != CDH:
            raise ValueError(f"中央ディレクトリの項目の印が合わない（位置 {p}）")
        method, = struct.unpack("<H", cd[p + 10:p + 12])
        crc, csize, usize, nlen, elen, clen = struct.unpack("<IIIHHH", cd[p + 16:p + 34])
        off, = struct.unpack("<I", cd[p + 42:p + 46])
        name = cd[p + 46:p + 46 + nlen].decode("utf-8", "replace")
        out.append({"name": name, "method": method, "crc": crc, "csize": csize, "usize": usize, "offset": off})
        p += 46 + nlen + elen + clen
    if len(out) != n_total:
        raise ValueError(f"項目の数が合わない（{len(out)} 対 {n_total}）")
    return out


def data_range(entry, fetch):
    """ローカルヘッダーを読み、圧縮されたデータの始まりと終わり（両端を含む）を返す"""
    h = fetch(entry["offset"], entry["offset"] + 29)
    if h[:4] != LFH:
        raise ValueError(f"{entry['name']}：ローカルヘッダーの印が合わない")
    nlen, elen = struct.unpack("<HH", h[26:30])
    start = entry["offset"] + 30 + nlen + elen
    return start, start + entry["csize"] - 1


def verify(path, entry):
    """圧縮されたままのファイルを展開しながら CRC32 と大きさを確かめる"""
    crc, n = 0, 0
    d = zlib.decompressobj(-15) if entry["method"] == 8 else None
    if entry["method"] not in (0, 8):
        raise ValueError(f"知らない圧縮の方式 {entry['method']}")
    # 圧縮後の大きさ・展開の誤り・圧縮の終わり・余分な末尾も確かめる（Codex 段階 9・1回目の推奨：展開の誤りや欠けた末尾で通っていた）
    if os.path.getsize(path) != entry["csize"]:
        return False
    try:
        with open(path, "rb") as fh:
            while True:
                b = fh.read(1 << 20)
                if not b:
                    break
                u = d.decompress(b) if d else b
                crc, n = zlib.crc32(u, crc), n + len(u)
            if d:
                u = d.flush()
                crc, n = zlib.crc32(u, crc), n + len(u)
                if not d.eof or d.unused_data:
                    return False
    except zlib.error:
        return False
    return (crc & 0xFFFFFFFF) == entry["crc"] and n == entry["usize"]


def open_member(deflate_path):
    """保存した .deflate を展開しながら、1 行ずつ（文字列で）返す"""
    meta = json.load(open(deflate_path[:-len(".deflate")] + ".json", encoding="utf-8"))
    d = zlib.decompressobj(-15) if meta["method"] == 8 else None
    rest = b""
    with open(deflate_path, "rb") as fh:
        while True:
            b = fh.read(1 << 20)
            if not b:
                break
            rest += d.decompress(b) if d else b
            *lines, rest = rest.split(b"\n")
            for ln in lines:
                yield ln.decode("latin-1").rstrip("\r")
        if d:
            rest += d.flush()
    for ln in rest.split(b"\n"):
        if ln:
            yield ln.decode("latin-1").rstrip("\r")


SLEEP = time.sleep          # 試験で差し替える
RETRY_STATUS = {429, 500, 502, 503, 504}


def _curl_range(url, a, b, max_time):
    """範囲 [a, b] を curl で頼み、（終了コード・最後の応答の状態・Content-Range・本文）を返す。本文は途中で切れていてもそのまま返す"""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        hp, bp = os.path.join(d, "head"), os.path.join(d, "body")
        r = subprocess.run(["curl", "-L", "--silent", "--show-error", "--max-time", str(max_time), "-r", f"{a}-{b}",
                            "-D", hp, "-o", bp, url], capture_output=True)
        head = open(hp, "rb").read().decode("latin-1") if os.path.exists(hp) else ""
        body = open(bp, "rb").read() if os.path.exists(bp) else b""
    return (r.returncode, *_parse_head(head), body)


def _parse_head(head):
    """ヘッダーの文字列（転送があれば複数の応答）から、最後の応答の状態と Content-Range を返す"""
    blocks = [blk for blk in re.split(r"\r?\n\r?\n", head) if blk.strip().startswith("HTTP/")]
    if not blocks:
        return None, None
    lines = blocks[-1].strip().splitlines()
    status = int(lines[0].split()[1])
    crange = next((ln.split(":", 1)[1].strip() for ln in lines[1:] if ln.lower().startswith("content-range:")), None)
    return status, crange


def _range_parts(crange):
    """Content-Range「bytes 始まり-終わり/全体」を（始まり, 終わり, 全体）に。全体が * なら None。読めなければ (None, None, None)"""
    m = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+|\*)", crange or "")
    if not m:
        return None, None, None
    return int(m.group(1)), int(m.group(2)), (None if m.group(3) == "*" else int(m.group(3)))


def _range_ok(crange, a, b, total):
    """宣言の範囲がちょうど [a, b] で、全体の大きさが分かっていれば一致し、終わりが全体の中に入るか（Codex 段階 9・2回目の推奨）"""
    s, e, t = _range_parts(crange)
    if s != a or e != b:
        return False
    if t is not None and (e >= t or (total is not None and t != total)):
        return False
    return True


def http_fetch(url, total=None):
    def fetch(a, b, tries=20):
        """[a, b] をちょうど取る。部分の応答（206）で、Content-Range がちょうど [a, b]・全体の大きさが合い、本文の長さが範囲と同じ時だけ受け取る"""
        for _ in range(tries):
            rc, status, crange, body = _curl_range(url, a, b, 300)
            if status is not None and status not in RETRY_STATUS and status != 206:
                raise RuntimeError(f"範囲 {a}-{b}：部分の応答でない（状態 {status}）")
            if status == 206 and not _range_ok(crange, a, b, total):
                raise RuntimeError(f"範囲 {a}-{b}：Content-Range が合わない（{crange}）")
            if rc == 0 and status == 206 and len(body) == b - a + 1:
                return body
            SLEEP(5)
        raise RuntimeError(f"範囲 {a}-{b} が取れない")
    return fetch


def download_range(url, a, b, part, log, total=None):
    """[a, b] を part に追記で取る。切れたら続きから（1 回ずつ curl を呼び直す）。
    部分の応答（206）で Content-Range の始まりが頼んだ位置と同じ時だけ足す（Codex 段階 9・1回目の推奨：状態と範囲を見ていなかった）"""
    need = b - a + 1
    for i in range(1, 400):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if have >= need:
            break
        start = a + have
        rc, status, crange, body = _curl_range(url, start, b, 900)
        if status is None or status in RETRY_STATUS:
            SLEEP(10)
            continue
        if status != 206:
            raise RuntimeError(f"{part}：部分の応答でない（状態 {status}・範囲指定を無視された可能性）")
        # 宣言の範囲がちょうど [start, b]・全体の大きさが合うか。本文は宣言より長くてはならず、curl が正常に終わったなら宣言とちょうど同じ長さ
        # （途中で切れた時＝終了コードが 0 でない時だけ、短い本文を続きの材料として受け取る・Codex 段階 9・2回目の推奨）
        if not _range_ok(crange, start, b, total):
            raise RuntimeError(f"{part}：Content-Range が合わない（{crange} 対 {start}-{b}）")
        if len(body) > need - have:
            raise RuntimeError(f"{part}：頼んだ範囲より長い応答（{len(body):,} 対 {need - have:,}）")
        if rc == 0 and len(body) != need - have:
            raise RuntimeError(f"{part}：正常に終わったのに本文が宣言の範囲より短い（{len(body):,} 対 {need - have:,}）")
        if body:
            with open(part, "ab") as fh:
                fh.write(body)
        else:
            SLEEP(10)
    final = os.path.getsize(part) if os.path.exists(part) else 0
    if final != need:
        raise RuntimeError(f"{part}：大きさが合わない（{final} 対 {need}）")
    log(f"取得 {os.path.basename(part)} {need:,} バイト・{i} 回")


def fetch_members(url, zip_key, zip_size, pattern, out_dir, log=print, fetch=None, download=None):
    """fetch(a, b)＝範囲のバイト列を返す・download(a, b, part)＝範囲を part に置く（試験では手元の zip から読む形に差し替える）"""
    fetch = fetch or http_fetch(url, total=zip_size)
    download = download or (lambda a, b, part: download_range(url, a, b, part, log, total=zip_size))
    tail_start = max(0, zip_size - (1 << 20))
    tail = fetch(tail_start, zip_size - 1)
    entries = [e for e in parse_central_directory(tail, tail_start, fetch) if re.search(pattern, e["name"])]
    if not entries:
        raise RuntimeError(f"{zip_key}：{pattern} に当たるファイルが無い")
    done = []
    for e in entries:
        base = os.path.join(out_dir, zip_key[:-4], e["name"])
        if os.path.exists(base + ".json"):
            done.append(base)
            continue
        os.makedirs(os.path.dirname(base), exist_ok=True)
        a, b = data_range(e, fetch)
        part = base + ".deflate.part"
        download(a, b, part)
        if not verify(part, e):
            os.remove(part)
            raise RuntimeError(f"{e['name']}：CRC32 か大きさが合わない（消した）")
        os.replace(part, base + ".deflate")
        with open(base + ".json", "w", encoding="utf-8") as fh:
            json.dump({**e, "zip": zip_key}, fh, ensure_ascii=False)
        done.append(base)
    return done


def plan_stage9(files):
    """段階 9 の取り決めの「使うデータ」：配置 1・ホワイトノイズ。R は 12 温度で 1〜10、損傷 A・C・D・F・I・L は確かめの温度で 1〜5"""
    test_t = ["-10", "+00", "+10", "+20", "+30", "+40"]
    all_t = ["-15", "-10", "-05", "+00", "+05", "+10", "+15", "+20", "+25", "+30", "+35", "+40"]
    jobs = []
    for t in all_t:
        jobs.append((f"Case_R_({t}).zip", r"_1/white_noise_([1-9]|10)\.lvm$"))
    for c in "ACDFIL":
        for t in test_t:
            jobs.append((f"Case_{c}_({t}).zip", r"_1/white_noise_[1-5]\.lvm$"))
    keys = {f["key"] for f in files}
    missing = [k for k, _ in jobs if k not in keys]
    if missing:
        raise SystemExit(f"止める：記録に無い zip {missing}")
    return jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("record")
    ap.add_argument("out")
    ap.add_argument("--計画", choices=["段階9"], required=True)
    ap.add_argument("--並列", type=int, default=3)
    a = ap.parse_args()
    rec = json.load(open(a.record, encoding="utf-8"))
    files = {f["key"]: f for f in rec["files"]}
    jobs = plan_stage9(rec["files"])
    print(f"zip {len(jobs)} 個から取り出す（並列 {a.並列}）", flush=True)
    t0 = time.time()

    def run(job):
        key, pat = job
        f = files[key]
        return key, fetch_members(f["links"]["self"], key, f["size"], pat, a.out,
                                  log=lambda s: print(f"{key}：{s}", flush=True))

    n_ok, fails = 0, []
    with ThreadPoolExecutor(a.並列) as ex:
        futs = {ex.submit(run, j): j for j in jobs}
        for fu in as_completed(futs):
            try:
                key, done = fu.result()
                n_ok += len(done)
                print(f"済 {key}：{len(done)} 本（累計 {n_ok} 本・{(time.time() - t0) / 60:.0f} 分）", flush=True)
            except Exception as ex_:
                fails.append((futs[fu][0], str(ex_)))
                print(f"失敗 {futs[fu][0]}：{ex_}", flush=True)
    print(f"終わり：{n_ok} 本・失敗 {len(fails)} 個・{(time.time() - t0) / 60:.0f} 分", flush=True)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
