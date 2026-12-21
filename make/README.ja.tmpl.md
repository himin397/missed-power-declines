# 風車の出力の低下は、どれだけ見逃しうるか：公開の運転データ 4 か所での検出率と、モデルの上での上限

[English](README.md)・**日本語**

> **状態**：査読を受けていない個人の分析です。低下は、実際の記録に計算で入れたものです。**翼の傷みを見つけた、という報告ではありません。傷みが無かった証拠でも、侵食がどれくらい起きるかの見積もりでもありません。** 翼がいつ・どの程度傷んだかを確かめられる記録は、得られませんでした。

## 要旨
風車の運転データ（SCADA・10 分値）から出力の低下を見つける方法は多く提案されていますが、公開データから「いつ、どの風車が、どれだけ傷んだか」が分かることはまれで、見つからなかった時に何が言えるかが分かりません。そこで、重力波や系外惑星の観測と同じやり方を使いました。実際の記録に低下を計算で入れて、見張りの手順が拾える割合（検出率）を測り、実際に鳴った警報の数から、そのような低下が起きる率の上限を出しました。

- **見えるもの。** 手順は、1 基の出力を、ほかの風車から見込んだ出力と比べます。公開データ 4 か所（101 基）で、1 基だけの急な 3% の低下を窓の初めに入れると、6 か月の窓の {{100*window_alarm_min|.0f}}〜{{100*window_alarm_max|.0f}}% で警報が出ました（ここから後の「3%」は、定格の 97% より低い行を一律に 3% 下げたものです）。低下が始まる日をくじで決め、365 日で元に戻し、警報の数が増えた時だけ拾えたと数えると、拾えたのは見張った時間の {{100*found_min|.0f}}〜{{100*found_max|.0f}}% でした。
- **モデルの上で除けるもの。** 見張った {{watched/total|.0f}} 基・年で、警報は {{watched/alarms_total|d}} 件でした。その中に本物の低下があったかは分かりません。全部を本物と数えると、**入れたのと同じ種類の低下**（急に始まり、ほかの風車に比べて 3%、1 基だけ、見張った期間に始まり、365 日で元に戻る）が起きる率の片側 95% の上限は、**陸上の 3 か所で 1 基 1 年あたり {{main/onshore|.2f}} 回、4 か所で {{main/all|.3f}} 回**です。これは 2 つの形の大きい方です。1 つは、低下が起きれば拾えた時間で重みを付けた平均の率の上限（{{sizes/3%/limits/onshore/limit_same_rate|.2f}} 回と {{sizes/3%/limits/all/limit_same_rate|.3f}} 回。4 か所では、その時間の {{100*offshore_weight|.0f}}% が洋上の 1 か所から来ています）、もう 1 つは、風車ごとの率を共通の指数分布から 1 基ずつ独立に引く時の、その分布の平均の上限です。検出率と、同時に下がる時の補正は、測った値のとおりだとしています。低下は、一定の率で独立に起き（ポアソン過程）、風車と始まりの日が決まれば、拾えるかどうかはほかの低下が拾えたかによらず、拾えた低下は、それぞれ別の警報になると仮定しています。
- **見えないもの。** 全部の風車が一緒に下がる低下は、この手順ではほとんど見えず、上限にも入りません。ゆっくりした低下は、参考値しか出せませんでした（4.5 節）。

## 1. はじめに
翼の前縁が荒れると出力が減ります。しかし、実際の損失を運転データで確かめた例は少なく、国際エネルギー機関の作業部会の報告書 [1] は、侵食の程度と出力の損失を結ぶ、検証に足りるデータがまだ無いと書いています。同じ報告書に載っている、修理した風車としていない風車の比べは 2 組だけで、+2% と −2% に割れ、「3% の変化を 90% を超える確率で見つけるには 10 組要る」という見積もりで終わっています [1, 2]。

正解の記録が無い時、ほかの分野は「何なら見つけられるか」を先に測り、見つからなかったことを上限として報告してきました。重力波の観測は、信号が 0 件だった期間から、起きる率の上限を出しました [3]。系外惑星の探索は、偽の信号をデータに入れて検出率を測ります [4]。風車の分野でも、鳥やコウモリの死骸が見つからなかった時に、見つける確率から死亡数の上限を出す方法があります [5]。この文書は、同じ考え方を、風車の出力の低下に当てたものです。考え方そのものは新しくありません。

## 2. データ
| 発電所 | 場所 | 風車 | 学び始め | 急な低下を見張った期間 | 出どころ |
|---|---|---|---|---|---|
| Hill of Towie | 陸上・英国 | 21 基・2.3 MW | 2016-01 | 2019-01〜2021-06 | [6] |
| Penmanshiel | 陸上・英国 | 14 基・2.05 MW | 2018-07 | 2021-07〜2023-12 | [7] |
| Kelmarsh | 陸上・英国 | 6 基・2.05 MW | 2018-01 | 2021-01〜2024-12 | [8] |
| Princess Amalia | 洋上・オランダ | 60 基・2.0 MW | 2009-01 | 2012-01〜2015-09 | [9, 14] |

どれも CC BY 4.0 で公開されている 10 分値です。データの本体はこのリポジトリに入れていません。公開した組織・版・加えた変更は [DATA.md](DATA.md) にあります。公開データには警報の記録や一部の改修の日付も入っていますが、この分析では、見つけた物が正しいかを照らせる翼の傷みの記録は得られませんでした。

Kelmarsh の 2023 年と 2024 年のファイルには、年の初めからの行が何十回も繰り返し入っていて、同じ時刻の行のうち、測った値があるのは 1 つだけです [13]。どの時刻も、値のある行を使いました（2019 年から後は、どの年も 10 分の区間の 98〜100% に出力の値があります）。最後の行を採ると、値のほとんどを失います。

**使った行。** 1 基の 10 分値は、次の全部を満たす時だけ使います：その 10 分のあいだ運転していた／出力の抑制の記録や、抑制とみなせる形が無い／値が前の行と丸ごと同じでない（記録が止まっていない）／陸上の 3 か所では、その日に、どの風車にも着氷の記録が無い。抑制は、出力の指令値（Hill of Towie）、状態の記録と、定格より低いまま 1 時間以上変わらない指令値（Penmanshiel・Kelmarsh）、出力が定格の 85% より低い時に翼の角度がふだんより大きく開いていること（Princess Amalia。ここでは警報のある行も外します）で見分けました。

## 3. 方法
### 3.1 見込みと警報
風車 1 基ずつ、直前の 12 か月で「ほかの全部の風車の出力と風向きから、この風車の出力を見込む」回帰（勾配ブースティング）を学びます。風向きは、動いている風車の向きの中央値です。ほかの風車の半分以上に使える値がある行を使い、欠けた分は空のまま渡します（この回帰は空を受け付けます）。続く 6 か月の（実際の合計 ÷ 見込みの合計 − 1）をずれとします。判定は 3 か月ごとなので、隣の窓とは 3 か月重なります。

ずれが、その風車の閾値を下回ったら警報です。閾値は、見張る期間より前の 2 年から作ります（1 基につき、重なり合う 6 か月の窓が 7 つ）。風車ごとの揺れの大きさを、発電所全体の揺れの方へ、窓 10 個ぶんの重みで寄せ、その大きさで割った全部の風車のずれの 1% 点で、高さを決めます。

### 3.2 入れた低下
ある日から後の、出力が定格の 97% より低い行を、一律に 1・2・3・5% 下げます（1% は 4.1 節だけ）。97% は、計算のために引いた境です。それより上の行を変えないのは、「翼が少し傷んでも、風が強ければ定格に届く」という仮定です。だからこの文書の「3%」は、**定格の 97% より低い時の出力に対する割合**です。年間発電量に対する割合は、ふつうはこれより小さくなります。

### 3.3 いつ始まっても拾えるか
風車ごとに、見張った期間の月ごと（洋上は 3 か月ごと）に 1 日をくじで選び、その日から低下を入れて手順の全部を通します。低下は **365 日で元に戻します**。記録の終わりまで続く低下の上限も並べます。その間の長さと、もっと短い低下は計算していません。低下が、学ぶ月に入る窓では、下げたデータで学び直します。記録の終わりまで続く低下では、学ぶ月と比べる月の両方が下がっている窓も計算します。定格の近くの行は下げないので、ずれは元とまったく同じにはならないためです。

警報は、同じ風車で 3 か月ずつ続く窓のものを 1 つにまとめて数えます。**まとめた後の警報の数が増えた時だけ**、「拾えた」とします。上限を、まとめた警報の数から計算するためです。

*例。* Kelmarsh で、365 日の低下が 2022 年 1 月 15 日に始まり、2023 年 1 月 15 日には元に戻っているとします。2021 年 10 月と 2022 年 1 月に始まる窓は、低下の初日を含みます。2022 年 4・7・10 月と 2023 年 1 月に始まる窓では、初日が学ぶ月の中にあるので、一部が下がったデータで学びます。2022 年 1 月と 4 月の窓が警報になり、もともと警報が無ければ、まとめた警報が 1 つ増えるので、拾えたと数えます。低下が無くても 2022 年 7 月の窓で警報が出ていた風車なら、3 つの窓はつながって 1 つになり、数は 1 のままなので、拾えたと数えません。低下が終わった後も、2023 年 4 月から 2024 年 1 月までに始まる窓では、学ぶ月に低下が残っています。この時は、もともとあった警報が隠れることがあります。そこで、もともと警報のあった風車では、この窓も計算し直します。もともと警報の無かった風車でも、そこまでに拾えていない時は、終わった後の窓を計算します。もう拾えていれば、窓を足しても答えは変わらないので省きます。

### 3.4 答えを隠した試験
101 基 × 4 組の記録に、それぞれ 1/4 の確率で、くじで決めた日から 3% の低下を入れました。**この低下は、記録の終わりまで続きます。** 答えを封じたまま手順を流し、後から照らしました。同じ組の記録で、その風車の低下だけを外した時より、その風車の全部の窓をまとめた警報の数が多ければ、拾えたと数えます。同じ時に相手の風車も下がるので、「1 基だけが下がる」という仮定が崩れた時に、拾える数がどれだけ減るかも分かります。合格の線は、計算の前に「予想した割合との差が 10 ポイント以内」と決めました。何を「拾えた」と数えるかは、結果を見た後に直しました（7 節）。直す前と後の、どちらの数え方でも合格でした。

### 3.5 上限
警報は、理由を問わず**全部が本物だったかもしれない**と数えます。風車 *i* について、低下を拾えたくじの日が代表する時間（年）を足し、3.4 節で測った比 *r*（一緒に下がる時に拾えた数 ÷ 1 基だけの時に拾えた数。1 を超えたら 1）を掛けたものを *S<sub>i</sub>* とします。その合計 *E* = Σ *S<sub>i</sub>* を「有効年数」と呼びます（低下が起きれば拾えたはずの時間）。どの風車でも、低下が 1 年あたり λ 回の一定の率で起きる（ポアソン過程）とすると、それによる警報の数は、平均 λ*E* のポアソン分布になります。実際の警報が *k* 件の時、上限は

P( ポアソン(λ*E*) ≤ *k* ) = 0.05

を満たす λ です。起きる率がこれより大きければ、警報がこれほど少ない確率は 5% より小さくなります。もう 1 つの形では、風車ごとに違う一定の率があり、それを平均 λ の共通の指数分布から、風車ごとに独立に引くとします。この時の上限は、その平均についてのものです。この時、風車 *i* で拾える数は幾何分布 P(*n*) = (1 − *u<sub>i</sub>*) *u<sub>i</sub>*<sup>*n*</sup>、*u<sub>i</sub>* = λ*S<sub>i</sub>* / (1 + λ*S<sub>i</sub>*) になり、その合計が *k* 以下になる確率が 0.05 の λ が上限です。

1 つ目の形は、風車ごとに違う一定の率 λ<sub>i</sub> があっても、*S<sub>i</sub>* で重みを付けた平均 Σ λ<sub>i</sub>*S<sub>i</sub>* / Σ *S<sub>i</sub>* の上限になります。2 つ目の形の上限は、指数分布の平均についてのもので、101 基の平均ではありません。**2 つの大きい方を採ります。** だから、採った値は、重みを付けた平均についても、広めに取った上限になります。

**95% は、次の条件の中での値です**：検出率と比 *r* は、測った値のとおり／記録の終わりまで続く低下で測った *r* が、365 日の低下にも当てはまる／低下は、同じ風車の中でも風車どうしでも、一定の率で独立に起きる／風車と始まりの日が決まれば、低下が拾えるかどうかは、ほかの低下が拾えたかによらず、同時に下がる効き目は一定の比 *r* だけで表せる（3.4 節の隠した試験は、平均の比を確かめるもので、この独立を確かめるものではありません）／拾えた低下は、それぞれ別の警報になる。条件の一部を緩めた時の値を 4.4 節に並べます。

## 4. 結果
### 4.1 低下の大きさごとの、警報の出た窓
![低下の大きさごとの、警報の出た窓の割合](figures/fig1_detection_by_size.png)

| 窓の初めに入れた低下 | Hill of Towie | Penmanshiel | Kelmarsh | Princess Amalia |
|---|---|---|---|---|
| 無し | {{detection_from_window_start/Hill/alarms/0%}}/{{detection_from_window_start/Hill/judged}} | {{detection_from_window_start/Pen/alarms/0%}}/{{detection_from_window_start/Pen/judged}} | {{detection_from_window_start/Kel/alarms/0%}}/{{detection_from_window_start/Kel/judged}} | {{detection_from_window_start/Ama/alarms/0%}}/{{detection_from_window_start/Ama/judged}} |
| 1% | {{detection_from_window_start/Hill/alarms/1%}} | {{detection_from_window_start/Pen/alarms/1%}} | {{detection_from_window_start/Kel/alarms/1%}} | {{detection_from_window_start/Ama/alarms/1%}} |
| 2% | {{detection_from_window_start/Hill/alarms/2%}} | {{detection_from_window_start/Pen/alarms/2%}} | {{detection_from_window_start/Kel/alarms/2%}} | {{detection_from_window_start/Ama/alarms/2%}} |
| 3% | {{detection_from_window_start/Hill/alarms/3%}} | {{detection_from_window_start/Pen/alarms/3%}} | {{detection_from_window_start/Kel/alarms/3%}} | {{detection_from_window_start/Ama/alarms/3%}} |
| 5% | {{detection_from_window_start/Hill/alarms/5%}} | {{detection_from_window_start/Pen/alarms/5%}} | {{detection_from_window_start/Kel/alarms/5%}} | {{detection_from_window_start/Ama/alarms/5%}} |

数は、警報の出た窓の数です。**4.2 節とは数え方が違います。** ここでは、低下が窓の初めに始まり、警報の出た窓を全部数えます（もともと警報の出ていた窓も入ります）。だから、2 つの節の違いは、始まる日の効き目だけではありません。隣の窓は重なるので、独立な数は窓の数より少なくなります。

### 4.2 いつ始まっても拾えるか
![始まった時期ごとの拾えた割合](figures/fig2_found_by_onset.png)

365 日続く 3% の低下を拾えたのは、見張った時間のうち、Hill of Towie {{100*sizes/3%/found_share/Hill|.0f}}%・Penmanshiel {{100*sizes/3%/found_share/Pen|.0f}}%・Kelmarsh {{100*sizes/3%/found_share/Kel|.0f}}%・Princess Amalia {{100*sizes/3%/found_share/Ama|.0f}}% でした。見張った期間の終わりの 6 か月に始まる低下は、拾いにくくなります（6 か月の記録がたまるまで、低下の分が薄まるため）。もともと警報のあった 8 基でも、拾いにくくなります。入れた低下の警報が、もとの警報とつながったり、もとの警報が消えたりするためです。

### 4.3 答えを隠した試験
4 組・のべ 404 基のうち、{{blinded/declines|d}} 基に低下（3%・記録の終わりまで続く）が入りました。拾えたのは {{blinded/found|d}} 個です（{{100*blinded/found_share|.0f}}%。同じ形の低下の検出率からの予想は {{100*blinded/expected_share|.0f}}%）。計算の前に決めた許す差（±10 ポイント）の中でした。計算の前に決めた数え方では、拾えた 67 個・予想 72.6 個（−5.5 ポイント）で、これも合格です。同じ低下を 1 基だけに入れた時は {{blinded/found_if_alone|d}} 個で、どちらでも拾えたのが {{blinded/found_both_ways|d}} 個、1 基だけの時だけ拾えたのが {{blinded/lost_together|d}} 個、一緒の時だけ拾えたのが {{blinded/gained_together|d}} 個です。相手も一緒に下がると、拾える数は {{blinded/ratio|.2f}} 倍になります。この比は、少ない数で決まっています。3% の低下が 4 分の 1 の風車に起きる条件で測ったもので、ほかの大きさや頻度、365 日で終わる低下では測っていません。

### 4.4 急な低下の上限
![上限](figures/fig3_upper_limits.png)

| 365 日続く 3% の急な低下 | 警報 | 見張った年数（基・年） | 拾えた割合（比を掛ける前） | 有効年数（比を掛けた後・基・年） | 警報 ÷ 有効年数 | 率を固定した上限（重み付きの平均） | 率がばらつく上限（平均） | **モデルの片側 95% の上限・大きい方（回／基・年）** |
|---|---|---|---|---|---|---|---|---|
| **陸上の 3 か所** | {{sizes/3%/limits/onshore/alarms|d}} | {{watched/total_onshore|.1f}} | {{100*sizes/3%/found_share_pooled/onshore|.0f}}% | {{sizes/3%/limits/onshore/sensitive_turbine_years|.1f}} | {{sizes/3%/limits/onshore/point_value|.3f}} | {{sizes/3%/limits/onshore/limit_same_rate|.2f}} | {{sizes/3%/limits/onshore/limit_varying_rate|.2f}} | **{{sizes/3%/limits/onshore/limit|.2f}}** |
| **4 か所の、重みを付けた平均** | {{sizes/3%/limits/all/alarms|d}} | {{watched/total|.1f}} | {{100*sizes/3%/found_share_pooled/all|.0f}}% | {{sizes/3%/limits/all/sensitive_turbine_years|.1f}} | {{sizes/3%/limits/all/point_value|.3f}} | {{sizes/3%/limits/all/limit_same_rate|.3f}} | {{sizes/3%/limits/all/limit_varying_rate|.3f}} | **{{sizes/3%/limits/all/limit|.3f}}** |
| Hill of Towie | {{sizes/3%/limits/Hill/alarms|d}} | {{watched/turbine_years/Hill|.1f}} | {{100*sizes/3%/found_share/Hill|.0f}}% | {{sizes/3%/limits/Hill/sensitive_turbine_years|.1f}} | {{sizes/3%/limits/Hill/point_value|.3f}} | {{sizes/3%/limits/Hill/limit_same_rate|.2f}} | {{sizes/3%/limits/Hill/limit_varying_rate|.2f}} | {{sizes/3%/limits/Hill/limit|.2f}} |
| Penmanshiel | {{sizes/3%/limits/Pen/alarms|d}} | {{watched/turbine_years/Pen|.1f}} | {{100*sizes/3%/found_share/Pen|.0f}}% | {{sizes/3%/limits/Pen/sensitive_turbine_years|.1f}} | {{sizes/3%/limits/Pen/point_value|.3f}} | {{sizes/3%/limits/Pen/limit_same_rate|.2f}} | {{sizes/3%/limits/Pen/limit_varying_rate|.2f}} | {{sizes/3%/limits/Pen/limit|.2f}} |
| Kelmarsh | {{sizes/3%/limits/Kel/alarms|d}} | {{watched/turbine_years/Kel|.1f}} | {{100*sizes/3%/found_share/Kel|.0f}}% | {{sizes/3%/limits/Kel/sensitive_turbine_years|.1f}} | {{sizes/3%/limits/Kel/point_value|.3f}} | {{sizes/3%/limits/Kel/limit_same_rate|.2f}} | {{sizes/3%/limits/Kel/limit_varying_rate|.2f}} | {{sizes/3%/limits/Kel/limit|.2f}} |
| Princess Amalia（洋上） | {{sizes/3%/limits/Ama/alarms|d}} | {{watched/turbine_years/Ama|.1f}} | {{100*sizes/3%/found_share/Ama|.0f}}% | {{sizes/3%/limits/Ama/sensitive_turbine_years|.1f}} | {{sizes/3%/limits/Ama/point_value|.3f}} | {{sizes/3%/limits/Ama/limit_same_rate|.3f}} | {{sizes/3%/limits/Ama/limit_varying_rate|.3f}} | {{sizes/3%/limits/Ama/limit|.3f}} |

たとえば 4 か所では、見張った {{watched/total|.1f}} 基・年 × 拾えた割合 × {{blinded/ratio|.3f}} ＝ 有効年数 {{sizes/3%/limits/all/sensitive_turbine_years|.1f}} 基・年です。警報が {{watched/alarms_total|d}} 件の時、3.5 節の 2 つの形の大きい方が {{sizes/3%/limits/all/limit|.3f}} になります。

**4 か所では、有効年数の {{100*offshore_weight|.0f}}% が洋上の 1 か所です。** 有効年数あたりの警報は陸上の方が 10 倍以上多く、警報の数が有効年数に比例するモデルとは合いません。本物の低下の率が違うのか、誤報の率が違うのかは、見分けられません。陸上の風車について言う時は、陸上の数を使ってください。101 基のうち {{never_found_total|d}} 基（洋上 {{sizes/3%/turbines_never_found/Ama|d}}・陸上 {{never_found_onshore|d}}）では、くじで選んだどの日から始まっても、3% の低下を拾えませんでした。上限は、この風車については何も言いません。

**条件を変えた時**

| | 主 | 低下が記録の終わりまで続く | 検出率と比を引き直す（感度分析） | 1 基に何回低下が起きても、警報は 1 件（＊） | 計算の前に決めた数え方（直す前） |
|---|---|---|---|---|---|
| 陸上の 3 か所 | {{main/onshore|.2f}} | {{sizes/3%/lasting_to_end_of_record/limits/onshore/limit|.2f}} | {{sizes/3%/sensitivity/onshore/uncertain_detection|.2f}} | {{sizes/3%/sensitivity/onshore/one_alarm_per_turbine|.2f}} | {{as_planned/main/onshore|.2f}} |
| 4 か所 | {{main/all|.3f}} | {{sizes/3%/lasting_to_end_of_record/limits/all/limit|.3f}} | {{sizes/3%/sensitivity/all/uncertain_detection|.3f}} | {{sizes/3%/sensitivity/all/one_alarm_per_turbine|.3f}} | {{as_planned/main/all|.3f}} |

- （＊）「警報は 1 件」は、1 つずつの低下の検出率は測った値のままで、同じ風車で拾えた低下の警報が全部 1 件にまとまるとした場合です。この時の上限は、警報の鳴った風車の数から、どの風車でも率が同じか、率を指数分布から独立に引くと仮定して計算します。主の上限と違い、勝手な一定の率の重み付きの平均の上限にはなりません（低下が一部の風車に集まると、その風車からは何回起きても 1 件しか出ないため）。低下の重なりで検出率そのものが変わる場合は、計算していません。
- いちばん右の列は、最初の数え方での値です。もとからの警報につながって鳴った分まで「拾えた」に入れていました。入れた低下を終わらせておらず、終わった後にもとの警報が隠れることも見落としていました。どれも結果を見た後に直しました。初めの 2 回の直しで上限は緩み、3 回目と 4 回目の直しでは、上限・比・隠した試験の合格は変わりませんでした。
- 本物の低下を見逃すと、低下を入れる先の記録が下がっているので、しばらくは、入れた低下が見つけやすく出るかもしれません。見逃した低下の後の 12 か月を「見張っていない」とみなす近似式では、初めて 5% を下回る点が、陸上 {{sizes/3%/sensitivity/onshore/missed_declines_approximation/first_below_5_percent|.2f}}・4 か所 {{sizes/3%/sensitivity/all/missed_declines_approximation/first_below_5_percent|.3f}} です。この式は、1 年に何回も低下が起きるような率では意味を失うので、目安であって、上限ではありません。

| 低下の大きさ（365 日） | 陸上 3 か所の上限 | 4 か所の、重みを付けた平均の上限 |
|---|---|---|
| 2% | {{sizes/2%/limits/onshore/limit|.2f}} | {{sizes/2%/limits/all/limit|.3f}} |
| 3% | {{sizes/3%/limits/onshore/limit|.2f}} | {{sizes/3%/limits/all/limit|.3f}} |
| 5% | {{sizes/5%/limits/onshore/limit|.2f}} | {{sizes/5%/limits/all/limit|.3f}} |

この表を「この大きさ以上」と読むには、大きい低下ほど拾いにくくはならない、という仮定が要ります。この 3 つの大きさでは、どの発電所でも、大きいほど拾えた割合は下がりませんでした。ただし、1 基ずつでは逆のこともあります。Penmanshiel の 1 基は、3% の低下なら拾える日があるのに、5% ではどの日からも拾えませんでした（警報が、もともとあった警報とつながるため）。間の大きさは確かめていません。

### 4.5 ゆっくりした低下（参考値）
**この節の値は、上の上限と同じ強さでは読めません。** 3 年離れた 12 か月どうしを、1 基につき 1 回だけ比べました。101 基のうち、いちばん新しい組では {{slow/newest_pair/turbines_with_alarm|d}} 基、いちばん古い組では {{slow/oldest_pair/turbines_with_alarm|d}} 基が警報になりました。さらに年 1% ずつ下がっていたら警報になった風車は、{{slow/newest_pair/rates/1%/watched|d}} 基と {{slow/oldest_pair/rates/1%/watched|d}} 基です。

この {{slow/newest_pair/rates/1%/watched|d}} 基や {{slow/oldest_pair/rates/1%/watched|d}} 基の中には、本物の低下を見逃した風車が混じりえます。だから、その数でそのまま割ることはできません。そこで、2.5% ずつの 2 段に分けました。①本物の低下が無く、さらに年 1% を足しても警報にならない風車は、「年 1% を足しても警報にならない」と数えた風車（{{slow/newest_pair/turbines_minus_watched|d}} 基と {{slow/oldest_pair/turbines_minus_watched|d}} 基）より多くありません。ここから、そのような低下が見える確率の下の端を決めます。②本物の低下があって、それが見える風車は、警報になった風車より多くありません。ここから、風車に低下が起きた確率の上の端を決めます。

使ったモデルは次のとおりです。どの風車も、低下が起きた確率 *q* と、それが見える確率が共通で、風車どうしは独立です。低下の有無と、見えるかどうかも独立です。*q* は 0.5 以下とします（実際に下がった風車の数が半分を超えることは、このモデルにも含まれます）。年 1% より大きい低下は見えにくくなりません。警報は全部本物と数えます。このモデルの下で、2 つの期間のあいだに、ほかの風車より年 1% 以上多く下がった確率の上限は、4 か所で約 {{100*slow/newest_pair/rates/1%/two_step_limit/all|.0f}}%（新しい組）・約 {{100*slow/oldest_pair/rates/1%/two_step_limit/all|.0f}}%（古い組）でした。**陸上の 3 か所だけ（{{slow/oldest_pair/turbines_onshore|d}} 基）では、上限は出せません。** これは、101 基のうち実際に何基が下がったかを言うものではありません。95% は、上限を出せない場合も含めた全体についてのもので、数が出た場合だけに限ると成り立ちません。

参考値にとどめるのは、このモデルが実際には成り立たないためです。1 つの発電所の風車は同じ年の組で判定され、1 基の出来事が、ほかの風車の警報を起こすことがあります。見張りやすさも風車ごとに違います。また、比べたのは 2 つの期間だけなので、その間ずっと下がり続けたかどうかは分かりません。

### 4.6 全部の風車が一緒に下がる時
*同じ研究の前の段階からの背景です。4.6・4.7・5 節のもとになる表はこのリポジトリに無いので、ここの数は、ここでは確かめられません。*

全部の風車が同じ割合だけ下がると、見込みも一緒に下がるので、ほとんど見えません。代わりに、風車の自分の風速計を物差しにすることはできます（測った風速が同じ時の出力を、1 年前と比べる）。ただし、風速計の読みが 1% 高くなると、定格に届かない時の出力が 2.3〜2.6% 下がったのと同じに見えます（陸上 3 か所・全部の読みを計算で動かした時）。実際に、陸上 3 か所のどれにも、発電所の全体で風速の信号が変わった出来事が 1 回ずつありました（Penmanshiel では、ここで使った期間より前）。この変化をまたぐ比べには、この方法は使えません。

### 4.7 日付の分かった実際の出来事では
Hill of Towie で、傷みではない 3 種類の出来事を、それぞれ別の比べ方で見ました。

- **同じ日に入と切をくり返した制御の試験**（61 日）。向きをずらす命令は、切の時にも計算だけされているので、命令が 5 度以上の 10 分を、入と切で比べました。値は、風車をまとめた全部の行で、入の時の（実際の合計 ÷ 見込みの合計）を、切の時の同じ比で割って 1 を引いたものです。片側 p は、100 分ずつの入と切の札を入れ替えて出しました。助けられる側の 7 基の上がりは、はっきり見えました（+9.6%・95% の幅 +7.3〜+11.9%）。見込みを使わないと +2.1% で、はっきりしません。この違いに、行の選び方が効いているかは分けていません。向きをわざとずらした側の 6 基の低下は、弱い証拠でした（−2.3%・−4.4〜−0.1%。6 基のうち 2 基のどちらかを除くと、p が 0.05 を超えます）。入り切りの試験は、物差しに有利な比べ方で、見張りの成績ではありません。
- **2 つの群に分けて行われた翼の改修**（先に済んだ 12 基と、後の 6 基）。1 基ずつの出力を、もう一方の群の風車から見込み、2 つの群のずれの平均の差の半分を、指標 *D* としました。*D* は、先の群だけが済んでいた冬に +1.8%、両方が済んだ翌年の冬に +0.7% でしたが、縮んだとは言えず（p = 0.095）、初めの冬の答えも、2 基のどちらかを除くと、はっきりしなくなりました。初めの冬の 151 日のうち 135 日は、データの公開元が、抑制が多いとして外している期間です。また、はじめに決めた比べ方では 2 基しか測れず、この比べ方に替えました。改修が見えた、とは言えません。
- **9 基のピッチの設定の調整**（9 基とほかの 12 基の、ずれの中央値の差）。2024 年の夏は +1.2%、2025 年の夏は −1.3% でした。線は、こうした変化の無い年から作った閾値です。2024 年は決められず、2025 年は閾値の外でしたが、4 基のどれか 1 基を抜くと内側に入りました。

## 5. 確かめるには何が要るか
修理の順番を選べるなら、計画した比べができます。どこまで見えるかを見積もるため、陸上 2 か所の、何も直していない時期の記録に、上がりを計算で入れて試しました。**くじで選んだ** 7〜8 基が同時に上がり、残りを比べる相手にして、前の 12 か月と後の 12 か月を比べます（回帰は、その前の 12 か月で学びます）。上がったと数えるのは、直した風車と待った風車の札を 999 回入れ替えた片側 p が 0.05 以下の時です。4 つの始まりをまとめると（くじの組み分けは全部で 120 通り）、組み分けの 80% で上がったと数えられる上がりは、定格に届かない時の出力の、Hill of Towie で 1.47%、Penmanshiel で 1.06% でした。始まりごとには 0.77〜2.50% です。上がりが無い時に「上がった」と数えられたのは、組み分けの 1.7〜4.2% でした。期間は重なっていて、独立な期間は発電所ごとに 1〜2 しかなく、別の期間や発電所でも同じになる保証はありません。くじではなく近い所からまとめて選ぶと、何も起きていなくても 14〜16% が「上がった」と出ました。実際の修理では確かめていません。

1 基ずつの試験には、同じ Kelmarsh のデータを使った、公開の道具の先行例があります [10]。比べる相手 5 基・直す前の記録 1 年の条件で、+3% は約 9 週で 90% の検出力、+2% は約 23 週で 80%、+1% は届かない、と説明されています（風車による幅が大きいとも書かれています）。この節は、複数の風車をくじで分ける時の話です。

## 6. 限界
- **計算で入れた低下です。** 人工の傷と本物の傷は同じではありません。軸受の診断では、人工の傷で学ぶと本物の傷への正解率が 75.0% で、本物どうしの 98.3% より低くなりました（分け方も違うので、差の全部が傷の違いとは言えません）[11]。ソフトウェアの試験では、本物の不具合 357 件のうち 73% が人工の不具合と連動しました [12]。
- 上限は、「1 基だけ」「ほかの風車と比べて」「見張った期間に急に始まり」「365 日続く（表の 2 列目では、記録の終わりまで続く）」低下だけのものです。全部が一緒に下がる低下・期間より前から続く低下・ほかの長さの低下・停止中や抑制中に起きたことは入りません。
- 発電所は 4 つで、うち 2 つは持ち主とメーカーが同じです。上限は、この 4 か所・この期間の、3.5 節のモデルの中のものです（陸上の 3 か所を合わせた数、4 か所の重みを付けた平均、ずっと幅の広い 1 か所ずつの数）。ほかの発電所には当てはまりません。
- 分析の手順と閾値は、陸上の 3 か所の成績を見ながら決めたものです。警報の数も、上限を計算する前に知っていました。まだ見ていなかったのは、低下が途中から始まる時の検出率です。数え方は、結果を見た後に直しています（7 節）。
- 警報が本物だったか、誤報だったかは分かりません。
- 洋上の 1 か所には、出力が定格の 85% より低い時だけ働く、行を外す条件があります。入れた低下のために新しくこの条件に当たるようになった行も、外さずに残しました（条件を当て直していません）。

## 7. やり直すには
```
results/   4.1〜4.5 節の数の元になる表（CSV と JSON）。説明は DATA.md
figures/   図
code/      実際に使ったコード（ファイル名と説明は日本語）。一覧は code/README.md
make/      もとの出力 → 表 → 図 → 本文 を作るコード。4.1〜4.5 節の数は summary.json から流し込んでいます
```
図と本文だけなら `python -I make/figures.py` と `python -I make/build.py` で作り直せます。整理した配列から分析をやり直す手順（同じ低下を使った、答えを隠した試験も）と、公開データから配列を作るコードの一覧は、[code/README.md](code/README.md) にあります。全部を通した流しは、別の計算機では試していません。

計算の前に、数え方と合格の線を書いた文書の指紋（SHA-256）を取りました。**計算の後、何回かのレビューと自分の点検で数え方の誤りが見つかり、主の結果には直した数え方を使っています。** 直したのは、何を「拾えた」と数えるか（隠した試験も）・低下の終わり・どの窓を計算し直すか・ゆっくりした低下の上限の式（最初の 2 つの式は、作り物の例で 95% に届きませんでした）です。直す前の数は、4.4 節と `results/summary.json` の `as_planned` に残しています。上限・答えを隠した試験・そのもとの表は、別の書き方のコードで数え直して一致を確かめました。低下の混ざったデータでの学び直しは、全部ではなく、くじで選んだ分だけをやり直しています。数え直しの一致は、決めたとおりに計算できたことを示すもので、決め方が正しいことを示すものではありません。実際、窓についての 2 つの誤りは、数え直しでは見つかりませんでした。そこで、くじで選んだ例では、低下を記録そのものに入れ、窓を選ばずに全部の窓を計算して比べました（{{brute_force/cases|d}} 例のうち {{brute_force/same|d}} 例で同じ答え）。初めの計算は、並列の流し方の誤りで 1 回止まり、答えを開く前に、その部分だけを直して続けました。

## 8. 利用条件
プログラム（`code/` と `make/` の `*.py`）と、`code/README.md` の技術的な説明は MIT ライセンス（[LICENSE](LICENSE)）です。論文の本文（`README.md`・`README.ja.md` と、`make/` にあるその元）・`DATA.md`・図・`results/` の表（CSV と JSON）は、作者が権利を持つ範囲で CC BY 4.0（[LICENSE-CC-BY-4.0.md](LICENSE-CC-BY-4.0.md)）です。もとのデータの帰属は [DATA.md](DATA.md) にあります。もとのデータの利用条件が当てはまる範囲ではそれに従い、表を使う時も、もとのデータを引用してください。

## 9. 作り方について
分析の設計・コード・文章は、AI（Anthropic の Claude Code）が作り、別の AI（OpenAI の Codex）がレビューしました。問いの選び方と、公開するかどうかは人が決めました。

## 文献
1. Maniaci, D. C., Olsen, A. S., Bak, C., Meyer Forsting, A. (2025). Accuracy of LEE performance loss model based on field observations. IEA Wind TCP Task 46 Technical Report. https://iea-wind.org/wp-content/uploads/2025/03/IEA_Wind_Task_46_WP3.5a_FieldObs-of-AEP-loss.pdf
2. Maniaci, D., Reyna, A., Davies, R., Paquette, J. (2023). Validating Impacts of Leading Edge Erosion Repairs on Wind Turbine Power Performance. SAND2023-11987C. https://www.osti.gov/servlets/purl/2432027
3. LIGO Scientific Collaboration and Virgo Collaboration (2012). Search for Gravitational Waves from Low Mass Compact Binary Coalescence in LIGO's Sixth Science Run and Virgo's Science Runs 2 and 3. arXiv:1111.7314
4. Christiansen, J. L. et al. (2020). Measuring Transit Signal Recovery in the Kepler Pipeline IV: Completeness of the DR25 Planet Candidate Catalog. arXiv:2010.04796
5. Huso, M. M. P., Dalthorp, D., Dail, D., Madsen, L. (2015). Estimating wind-turbine-caused bird and bat fatality when zero carcasses are observed. *Ecological Applications* 25(5), 1213–1225. https://doi.org/10.1890/14-0764.1
6. Clerc, A., Lingkan, E. (2026). Hill of Towie wind farm open dataset, version 2.0.0. https://doi.org/10.5281/zenodo.20204946
7. Plumley, C., Takeuchi, R. (2025). Penmanshiel wind farm data. https://doi.org/10.5281/zenodo.16807304
8. Plumley, C., Takeuchi, R. (2025). Kelmarsh wind farm data. https://doi.org/10.5281/zenodo.16807551
9. Eneco (2026). Ten years (2008-2017) of SCADA data from the Princess Amalia offshore wind farm. https://doi.org/10.82135/tno-1036183
10. Did the upgrade work? Causal verification of wind and PV interventions from SCADA data (res-uplift-verification, 2026). コミット 5f17c73027（2026-12-03）の README・MIT ライセンス. https://github.com/kwwaleszczynski-del/res-uplift-verification/blob/5f17c73027/README.md
11. Lessmeier, C., Kimotho, J. K., Zimmer, D., Sextro, W. (2016). Condition Monitoring of Bearing Damage in Electromechanical Drive Systems by Using Motor Current Signals of Electric Motors: A Benchmark Data Set for Data-Driven Classification. European Conference of the PHM Society. https://papers.phmsociety.org/index.php/phme/article/download/1577/542
12. Just, R., Jalali, D., Inozemtseva, L., Ernst, M. D., Holmes, R., Fraser, G. (2014). Are Mutants a Valid Substitute for Real Faults in Software Testing? FSE 2014. https://homes.cs.washington.edu/~mernst/pubs/mutation-effectiveness-fse2014.pdf
13. Park, A., Yin, L., Lee, C., Wong, A., Choi, Y. (2026). Kelmarsh wind farm SCADA data (v4): reconstructed 2023–2024 files, signal onset manifest and flag table. https://zenodo.org/records/23171808
14. Bos, R., Kemp, R. (2026). Ten years of SCADA data from the Princess Amalia offshore wind farm: dataset description and access. *Wind Energy Science Discussions* (preprint). https://doi.org/10.5194/wes-2026-193
