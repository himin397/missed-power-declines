"""案 2 で使う 4 か所の公開データを取り、大きさと md5 を配布元の登録の値と照らす（切れたら続きから）。中身は開かない。
使い方: python3 230_4か所の取得.py
"""
import hashlib, pathlib, subprocess, time

DATA = pathlib.Path(__file__).resolve().parent.parent / "データ"
Z, S, N = "https://zenodo.org/api/records/1475197/files/{}/content", "https://ndownloader.figshare.com/files/{}", "https://ndownloader.figshare.com/files/{}"
FILES = [  # 置き場・名前・URL・大きさ・md5（2026-12-22 に Zenodo と figshare の API から写した）
    ("Norrekaer", "norre_m2_all.nc", N.format(33904184), 151368786, "ff88a26248b686fc8a236150b8158514"),
    ("Norrekaer", "norre_m2_concurent.nc", N.format(33904181), 12078964, "83267d89bb384b4fe87d87f79c64a600"),
    ("Brazil", "UEPS_v1.nc", Z.format("UEPS_v1.nc"), 205254014, "782d36c7658be7636177216f98c66b7d"),
    ("Brazil", "UEBB_v1.nc", Z.format("UEBB_v1.nc"), 162776597, "adf89ef29c7180ce90ced6474894a3a2"),
    ("SDWPF", "README", S.format(46005789), 4355, "01e64a0581eefbcc3166f912bc8acb76"),
    ("SDWPF", "sdwpf_turb_location_elevation.csv", S.format(46005798), 5612, "153f0c797c994c4698516654c68d156f"),
    ("SDWPF", "sdwpf_2001_2112_full.parquet", S.format(46005810), 291653253, "16e40b93890d43a18946bafbd6aa3577"),
]


def digest(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def fetch(folder, name, url, size, md5):
    to = DATA / folder / name
    to.parent.mkdir(parents=True, exist_ok=True)
    if not to.exists():
        part = to.with_name(name + ".part")
        for _ in range(20):                                       # curl を使う：figshare の転送先（Cloudflare R2）の証明書を、手元の Python の発行元の一覧では検証できないため。検証は切らない（Mac 標準の一覧で通る）
            r = subprocess.run(["curl", "-sSL", "--fail", "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "30", "--speed-limit", "1000", "--speed-time", "60", "-C", "-", "-o", str(part), url], capture_output=True, text=True)
            if r.returncode == 0:
                break
            print("切れた：", name, part.stat().st_size if part.exists() else 0, r.stderr.strip()[:200], flush=True)
            if r.returncode == 60:
                raise SystemExit("止める：証明書の検証に失敗した")
            time.sleep(5)
        if not part.exists():
            raise SystemExit(f"取れなかった：{name}")
        if part.stat().st_size != size or digest(part) != md5:
            raise SystemExit(f"大きさか md5 が登録の値と違う：{name}")
        part.rename(to)
    elif digest(to) != md5:
        raise SystemExit(f"保存した物の md5 が違う：{name}")
    print("よし", folder, name, size, flush=True)


if __name__ == "__main__":
    for f in FILES:
        fetch(*f)
