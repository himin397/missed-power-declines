# Code as it was run

These are the original scripts, unchanged, so file names, comments and printed messages are in Japanese. The folder names `実験` (experiments) and `道具箱` (toolbox) must stay as they are: the scripts load each other by path.

## What each script does
| Script | Role |
|---|---|
| `道具箱/mihari.py` | The monitoring tool: expected power from the other turbines, thresholds, alarms |
| `実験/218_…` | Scan of onset days: does the procedure find a decline whenever it starts? (section 3.3) |
| `実験/219_…` | Blinded injections: make, solve, open (section 3.4) |
| `実験/220_…` | Upper limits for sudden and slow declines (section 3.5) |
| `実験/221_…` | Recount of what 218–220 produce, written separately (a sample of the regressions is repeated) |
| `実験/222_…` | The rules behind the results of the paper, corrected after the reviews: what counts as found, declines that end after 365 days, values under other conditions, the two-step bound for slow declines (sections 3.3–3.5, 4.2–4.5) |
| `実験/223_…` | Recount of 222, written separately (a sample of its regressions is repeated) |
| `実験/226_…` | Check by brute force: for a random sample, the decline is put into the record itself and **all** windows are calculated, without selecting any |
| `実験/test_218_…`, `test_221_…`, `test_222_…`, `mutate_218.py`, `mutate_222.py` | Tests on synthetic farms, a full dress rehearsal, and mutation tests |
| `実験/57_…`, `68_…`, `108_…` | Turn the published files of Hill of Towie, Penmanshiel / Kelmarsh and Princess Amalia into arrays and mark the usable rows |
| `実験/75_…`, `109_…` | Deviations of every six-month window without any injected decline |
| `実験/83_…`, `109_…` | Deviations of twelve-month windows several years apart |
| `実験/114_…` | Declines applied to below-rated rows only, with the windows of the two lines above |
| `実験/249_…` | Limits by length and size of the decline; the marks of the checks (section 4.4, second half) |
| `実験/250_…`, `254_…`, `255_…`, `256_…` | Synthetic records: the check fixed beforehand (250), a look at the count of alarms after it (254), the check added later and the count without the alarms of noise (255), noise compared with the records, and the offshore noise matched to them (256) |
| `実験/251_…`, `252_…`, `253_…` | Offshore rows near rated power (251), brute force with all windows (252) and a recount written separately (253) for 249 |
| `実験/57_…`–`64_…`, `71_…`, `72_…` | Rows 5 and 8 of the table of events (section 4.9): first retrofitted turbine, pitch adjustment |
| `実験/99_…`, `100_…`, `103_…`; `193_…`–`197_…` | Row 6; row 7: the retrofit of the other turbines |
| `実験/109_…`, `110_…`, `112_…`; `142_…`, `144_…` | Row 9: controller update offshore; row 10: anemometer fault |
| `実験/198_…`–`205_…`; `227_…`–`229_…`, `231_…`, `235_…` | Rows 1–2 and 3–4: the control tests |
| `実験/210_…`, `214_…`–`217_…` | Row 11: icing alarms |
| `実験/242_…`–`244_…`, `246_…`–`248_…` | Row 12: vortex generators (also section 4.8) |
| `実験/162_…`; `206_…`, `207_…`; `230_…`, `232_…`–`234_…`, `236_…`, `237_…`, `240_…`, `241_…` | Section 4.6; section 5; the shorter procedure at four more farms (section 4.8) |
| the others | Parts loaded by the scripts above, and their tests (`test_…`) and mutation tests (`mutate_…`) |

## Running it
Python 3.11 with `numpy 1.26.4`, `pandas 3.0.6`, `scikit-learn 1.9.1`, `scipy 1.17.1` (and `matplotlib` for the figures).

The tests need no data:
```
python -I 実験/test_218_多くても何件か.py
python -I 実験/test_221_数え直しが壊れに気づくか.py
python -I 実験/test_222_段階74の直し.py
```
The full analysis needs the published data (see [DATA.md](../DATA.md)). In the commands below, `<raw>` is the folder with all intermediate outputs, `<out>` is `<raw>/段階74`, and `<problem>` is a new folder outside both. The folder names inside `<raw>` are fixed in `SITES` of `218`.

Two inputs from the Hill of Towie data set are looked up at fixed places inside `code/` (they are not included here, and `.gitignore` keeps them out):
- `code/参考/段階14_HillOfTowie/Hill_of_Towie_AeroUp_install_dates.csv`, the dates of the blade retrofit, needed by every step that reads the Hill of Towie arrays;
- `code/データ/HillOfTowie/<year>/`, the unpacked yearly files, needed by `57` only.

**0. From the published files to arrays and window tables.** These scripts belong to earlier steps of the project. The commands are taken from the usage line at the top of each script. **This part is documented, not tested as a chain, and not tested on another machine.** Run them from `code/`; `<pen>`, `<kel>` and `<ama>` are folders with the downloaded files of Penmanshiel, Kelmarsh and Princess Amalia, and `<weather>` is a new folder.
```
python -I 実験/57_HillOfTowieの整理.py <raw>/段階14/配列2 2016 2017 2018 2019 2020 2021
python -I 実験/68_Penmanshielの整理.py <pen> <raw>/段階17/配列_Pen2 2018 2019 2020 2021 2022 2023
python -I 実験/68_Penmanshielの整理.py <kel> <raw>/段階17/配列_Kel3 2018 2019 2020 2021 2022 2023 2024
python -I 実験/108_PrincessAmaliaの整理.py 配列 <ama> <raw>/段階27/配列
python -I 実験/108_PrincessAmaliaの整理.py 印 <raw>/段階27/配列 <raw>/段階27/印_主.json 主 1 3
python -I 実験/75_続けて外れた時の計算.py HillOfTowie <raw>/段階14/配列2 <raw>/段階17/Hill.csv
python -I 実験/75_続けて外れた時の計算.py Penmanshiel <raw>/段階17/配列_Pen2 <raw>/段階17/Pen_2.csv
python -I 実験/75_続けて外れた時の計算.py Kelmarsh <raw>/段階17/配列_Kel3 <raw>/段階17/Kel.csv
python -I 実験/83_離れた年どうしの計算.py HillOfTowie <raw>/段階14/配列2 <raw>/段階18/Hill.csv        (likewise Penmanshiel → Pen.csv, Kelmarsh → Kel.csv)
python -I 実験/109_洋上60基の計算.py 急な低下 <raw>/段階27/配列 <raw>/段階27/急.csv
python -I 実験/109_洋上60基の計算.py ゆっくり <raw>/段階27/配列 <raw>/段階27/ゆっくり.csv
python -I 実験/86_気象の再解析の取得.py <weather>
python -I 実験/101_段差を除いた傾き.py 計算 <weather> HillOfTowie <raw>/段階14/配列2 <raw>/段階25/Hill.csv        (likewise Pen.csv, Kel.csv)
python -I 実験/114_定格より下だけの低下.py <raw> <raw>/段階27/定格より下だけ_直し.json
```
`86` downloads hourly ERA5 and MERRA-2 reanalysis for the coordinates of the three onshore farms (Open-Meteo and NASA POWER; it sends only coordinates and dates). The free Open-Meteo API is for non-commercial use only (https://open-meteo.com/en/terms); for other uses, obtain the data under suitable terms. None of these data are stored here, and they are not used for the numbers of the paper. `101` needs it, and `114` reads the output of `101`; section 4.1 uses `114`.

**1. The analysis as it was planned**
```
python -I 実験/218_急な低下はいつ始まっても拾えるか.py 元 <raw> <out>
python -I 実験/218_急な低下はいつ始まっても拾えるか.py いつ <raw> <out>
```
The blinded test comes in two forms. **To repeat the test of the paper**, rebuild it from the published list of hidden declines (run from the folder above this one):
```
python -I make/replay.py <raw> <problem> <out>/答え.json
```
It stops unless the new answers file has the same SHA-256 as the one of the original run.
**For a new test**, draw new declines. They come from the random source of the operating system, so the values of section 4.3, the factor *r* and the limits will differ from the paper:
```
python -I 実験/219_答えを隠した低下.py 作る <raw> <problem> <out>/答え.json
```
Then, in both cases:
```
python -I 実験/219_答えを隠した低下.py 解く <raw> <problem> <out>/解答.csv
python -I 実験/219_答えを隠した低下.py 開ける <raw> <problem> <out> <out>/答え.json <sha256 of it> <out>/解答.csv <sha256 of it> <out>/目隠し.json
python -I 実験/220_多くても何件か.py <raw> <out> <out>/まとめ.json
python -I 実験/221_段階74の数え直し.py <raw> <out> <out>/答え.json <out>/解答.csv
```
**2. The corrected rules, which give the results of the paper**
```
python -I 実験/222_段階74の直し.py 計算 <raw> <out>
python -I 実験/222_段階74の直し.py 後 <raw> <out>
python -I 実験/222_段階74の直し.py 後の残り <raw> <out>
python -I 実験/222_段階74の直し.py 続き <raw> <out>
python -I 実験/222_段階74の直し.py 隠した <raw> <out> <problem> <out>/答え.json
python -I 実験/222_段階74の直し.py 外した <raw> <out> <problem> <out>/答え.json
python -I 実験/222_段階74の直し.py まとめ <raw> <out>
python -I 実験/223_段階74の直しの数え直し.py <raw> <out>
python -I 実験/226_段階74の総当たり.py <raw> <out> <out>/直し_総当たり.csv
```
**2b. Other lengths and sizes** (`<grid>` is `<raw>/段階80`; about 80 minutes with six processes)
```
python -I 実験/250_作り物の世界で上限を試す.py <raw> <out> <grid>/作り物.json
python -I 実験/255_作り物の世界から読む上限.py <raw> <grid>/作り物_率の表.json
python -I 実験/249_長さと大きさの面.py 計算 <raw> <out> <grid>
python -I 実験/249_長さと大きさの面.py みなし <raw> <out> <grid>
python -I 実験/249_長さと大きさの面.py まとめ <raw> <out> <grid>
python -I 実験/256_揺れだけの世界を実際と比べる.py 比べる <raw> <out> <grid>/揺れだけ.json
python -I 実験/256_揺れだけの世界を実際と比べる.py 表 <raw> <grid>/揺れだけ.json <grid>/作り物_率の表_洋上の揺れを合わせる.json Ama
python -I 実験/256_揺れだけの世界を実際と比べる.py 札 <grid>/面.json <grid>/作り物_率の表_洋上の揺れを合わせる.json <grid>/札_洋上の揺れを合わせる.json
```
The scripts of sections 4.6–4.9 and 5 are included as they were run, for reading; their inputs come from earlier steps, and we give no tested commands for them. The usage line at the top of each script names its inputs.

**3. Tables, figures and text** (run from the folder above this one)
```
python -I make/export.py <raw> <raw>/段階74/答え.json <raw>/段階74/解答.csv
python -I make/grid.py export <raw>
python -I make/figures.py
python -I make/build.py
```
`make/replay.py` reads `results/blinded_injections.csv`, and `make/export.py` writes that folder anew, so run the former first. The onset days of section 4.2 come from a fixed seed and are the same in every run. The scripts in `code/` refuse to overwrite existing outputs. `make/export.py` replaces only the files it writes in `results/`, after all of its checks have passed.
