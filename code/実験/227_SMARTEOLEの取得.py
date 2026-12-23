"""SMARTEOLE の公開データ（Zenodo 7342466・Etalab 2.0）を取り、md5 を照らし、zip の中身を安全な名前だけ取り出す。
使い方: python3 227_SMARTEOLEの取得.py
"""
import hashlib, pathlib, time, urllib.request, zipfile

HERE = pathlib.Path(__file__).resolve().parent.parent / "データ" / "SMARTEOLE"
URL = "https://zenodo.org/api/records/7342466/files/SMARTEOLE-WFC-open-dataset.zip/content"
MD5, SIZE = "ffecd4b8cfe3ef3c744a5e0ff4a981c2", 150226596


def digest(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    z = HERE / "SMARTEOLE-WFC-open-dataset.zip"
    if not z.exists():
        part = z.with_suffix(".part")
        for _ in range(60):                                       # 切れたら、書けた所の続きから取り直す
            have = part.stat().st_size if part.exists() else 0
            if have >= SIZE:
                break
            q = urllib.request.Request(URL, headers={"Range": f"bytes={have}-"})
            try:
                with urllib.request.urlopen(q, timeout=60) as r, open(part, "ab" if r.status == 206 else "wb") as f:
                    while b := r.read(1 << 16):
                        f.write(b)
            except OSError as e:
                print("切れた：", have, type(e).__name__, flush=True)
                time.sleep(5)
        if part.stat().st_size != SIZE or digest(part) != MD5:
            raise SystemExit("大きさか md5 が登録の値と違う")
        part.rename(z)
    if digest(z) != MD5:
        raise SystemExit("保存した zip の md5 が違う")
    with zipfile.ZipFile(z) as q:
        for i in q.infolist():
            to = (HERE / "中身" / i.filename).resolve()
            if not to.is_relative_to((HERE / "中身").resolve()):
                raise SystemExit(f"外へ出る名前：{i.filename}")
            print(f"{i.file_size:>12,} {i.filename}")
        q.extractall(HERE / "中身")


if __name__ == "__main__":
    main()
