"""段階 19-1：公開の気象の再解析（1 時間ごと）を、3 つの発電所の真ん中の座標で取る。送るのは座標と期間だけ。
- ERA5（ECMWF）＝Open-Meteo の無料の窓口（非商用だけ・CC BY 4.0・1 日 1 万回まで）。風速 100 m・風向・気温・気圧
- MERRA-2（NASA）＝NASA POWER の窓口。風速 50 m・風向・気温・気圧。ERA5 とは別の仕組みで作られているので、物差しどうしの食い違いを見るために使う
使い方：.venv/bin/python -I 実験/86_気象の再解析の取得.py <出力フォルダ>（年ごとの JSON。ある年は飛ばす）
"""
import json
import os
import sys
import time
import urllib.request

SITES = {"HillOfTowie": (57.506, -3.069, 2016, 2024), "Penmanshiel": (55.904, -2.291, 2018, 2023), "Kelmarsh": (52.402, -0.943, 2018, 2024)}      # 緯度・経度・最初の年・最後の年
ERA5 = "https://archive-api.open-meteo.com/v1/archive?latitude={a}&longitude={b}&start_date={y}-01-01&end_date={y}-12-31&hourly=wind_speed_100m,wind_direction_100m,temperature_2m,surface_pressure&models=era5&wind_speed_unit=ms&timezone=UTC"
MERRA2 = "https://power.larc.nasa.gov/api/temporal/hourly/point?parameters=WS50M,WD50M,T2M,PS&community=RE&longitude={b}&latitude={a}&start={y}0101&end={y}1231&format=JSON&time-standard=UTC"


def hours(y):
    return 8784 if y % 4 == 0 else 8760


def count(name, d):
    """時間の数と、値の無い時間の数。時刻が年の始まりから 1 時間ずつ続いていなければ止まる"""
    if name == "ERA5":
        t, v = d["hourly"]["time"], d["hourly"]["wind_speed_100m"]
        return len(t), sum(x is None for x in v), t[0], t[-1]
    v = d["properties"]["parameter"]["WS50M"]
    return len(v), sum(x < -900 for x in v.values()), min(v), max(v)


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for site, (a, b, y0, y1) in SITES.items():
        for name, url in (("ERA5", ERA5), ("MERRA2", MERRA2)):
            for y in range(y0, y1 + 1):
                p = os.path.join(out, f"{name}_{site}_{y}.json")
                if not os.path.exists(p):
                    with urllib.request.urlopen(urllib.request.Request(url.format(a=a, b=b, y=y), headers={"User-Agent": "python-urllib"}), timeout=180) as r:
                        raw = r.read()
                    if count(name, json.loads(raw))[0] != hours(y):
                        sys.exit(f"止める：時間の数が合わない {p}")
                    with open(p + ".part", "wb") as f:
                        f.write(raw)
                    os.replace(p + ".part", p)
                    time.sleep(1)
                with open(p, encoding="utf-8") as f:
                    print(os.path.basename(p), *count(name, json.load(f)), flush=True)


if __name__ == "__main__":
    main()
