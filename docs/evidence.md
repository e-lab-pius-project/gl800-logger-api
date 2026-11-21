# 出典と実機確認記録

## メーカー資料

| 資料 | 参照箇所・入手先 |
| --- | --- |
| GL800取扱説明書 `GL800-UM-103` | I/F設定、収録、サンプリング周期の制限、ネットワーク機能。 [日本語取扱説明書PDF](https://3d-yd.com/jpdf2/GL800.pdf) |
| GL200_800-APS取扱説明書 `APS(GL200_800)-UM-101` | 第4・7章のUSB/LAN接続、第9章の条件設定、第12章の本体データ再生。 [メーカー作成の説明書](https://manualzilla.com/doc/6560917/gl-gl800) |
| `GL800_IF_Command_English.pdf` | Outline、AMP・DATA・INFO・MEAS・TRANS・STATグループ。 [GL800 Library ZIP](https://www.acquisitionpc.com/html/library.zip) |
| `Data Reception Specifications (GL800).pdf` | §1.1 リアルタイム受信、§1.2 収録済みデータ受信。 [GL800 Library ZIP](https://www.acquisitionpc.com/html/library.zip) |
| `GL800_GBD_File_Specification_Sheet.pdf` | データ領域、`Order`、`Sample`、計測条件と時刻フィールド。 [GL800 Library ZIP](https://www.acquisitionpc.com/html/library.zip) |
| `gtcusbr API Specification Sheet..pdf`、`gtcusbr.h` | ZIP内の `Library/USB/`。Windowsの同期・非同期デバイスI/O。 [GL800 Library ZIP](https://www.acquisitionpc.com/html/library.zip) |
| 旧APS V1.04、GL800ファームウェア | Graphtec AmericaのGL800欄。 [旧機種向け配布ページ](https://graphtec-graphtec.squarespace.com/ins-products-legacy) |
| Graphtec USB Driver V2.05 | 2026-09-02公開、Windows 11向け。 [配布ページと対象機種表](https://graphteciwatsu.com/en/support/download/datalogger/) |

Library ZIPはメーカー作成資料を販売店が保管したものです。調査したZIPのSHA-256は `94288b813c0a5713dd30d514418fdb9ffcbdcc16fef1c8110fc2fb25f1b09eb2` です。

## 2026-11-21の実機確認

LAN側は20CH装着のGL800に、TCP制御ポート・CRLFで接続しました。設定変更や収録開始・停止はせず、以下を照会しました。

| 照会 | 応答（末尾の空白や改行を省略） |
| --- | --- |
| `*IDN?` | `*IDN GRAPHTEC,GL800,0,2.00` |
| `:INFO:CH?` | `:INFO:CH 20` |
| `:INFO:VER:MAIN?` | `:INFO:VER:MAIN 2.00` |
| `:INFO:VER:SYS?` / `PAT?` / `OS?` | `0` / `1.00` / `1.11` |
| `:DATA:SAMP?` | `:DATA:SAMP 200MS` |
| `:AMP:CH1?` | `:AMP:CH1:INP DC;RANG 50V;FILT OFF` |
| `:STAT:COND?` | `:STAT:COND 0` |
| `:MEAS:OUTP:STAT?` | `:MEAS:OUTP:STAT 0,7297,0`（取得時点の値） |
| `:MEAS:OUTP:ONE?` | `#6000066` に続き66バイト |

同じLAN接続で[同梱プローブ](../tools/gl800_probe.py)も実行し、66バイトから20CH分の生値を取得しました。フレームの分割受信、符号、長さ異常、途中切断、200CHのサイズを単体テストで確認しました。

利用者からはV2.20更新完了の報告がありましたが、今回のLAN照会ではMain `2.00` でした。物理個体と接続先の対応、本体インフォメーション表示とコマンド値の関係を再確認するまで、今回の応答は `V2.20で確認済み` とは扱いません。

USB側は機器のPnP ID `0b4d:3000` と、構成1／IF 0／Bulk OUT `0x01`・IN `0x82` を確認しました。[記述子の生データ](usb.md#usb記述子の実測値)

| DLL | 判明した内容 | USBでの結果 |
| --- | --- | --- |
| GL200_800APS V1.04付属 1.3.0.0 | 57,344バイト、x86、7エクスポート。Library ZIP内DLLと同一。SHA-256 `c385acc26ad39899df5a678f893514e12dbd546af34b1e28e42845a38451255b` | 今回の再試験では `OpenDevice` がWin32エラー1248を返した |
| GL-Connection付属 1.6.1.0 | 17,408バイト、x86。先行試験ではWindowsのx86 PowerShellとUSBドライバーV2.05を使用 | 先行試験で `ONE?` に対する66バイト取得を確認 |
| GL28-APS V1.11付属 1.6.1.0 | 17,408バイト。配布CABから読み取り。SHA-256 `c490265d068e85f4938daffeafbe3c9fe0af38025ae58a4bb7cde19c454bdfce` | 今回の再試験では `OpenDevice` がWin32エラー1248を返した |

旧DLLの仕様書でエラー1248（`ERROR_NO_MORE_DEVICES`）は使用可能な未使用機器が見つからない場合に対応します。後続の実機調査と旧DLLの静的解析で、エラー1248が返る条件を追加で確認しました。[Windows USBドライバー](windows-usb-driver.md#実機での接続診断)

### 先行試験の単発コマンド応答時間

Windows上の同じスクリプトで、保持した接続に `ONE?` を送り、ヘッダーと本体66バイトの受信までを計測しました。各経路でウォームアップ3回後に30回計測し、試行間は150 ms待機しました。接続確立時間は含めていません。

| 経路 | 最小 | 中央値 | 平均 | 最大 |
| --- | ---: | ---: | ---: | ---: |
| Windows USB | 1.387 ms | 1.617 ms | 1.885 ms | 6.398 ms |
| LAN | 3.743 ms | 4.899 ms | 5.574 ms | 9.203 ms |

応答時間の結果は連続収録の周期、点数、欠測率を示しません。Raspberry PiでのUSB通信は[受入試験](integration.md#初回の受入試験)に残しています。

## LANのACK連続取得試験

2026-11-21にMain `2.00` のGL800で、全20CHをDC入力、サンプリング周期200 ms、本体保存を行わないフリーランの状態で測定しました。試験開始前に `CLR?` を1回実行し、`DataNo` が0に戻ることを確認しました。TCP接続を維持し、約0.3〜2.1秒の間隔で `ACK?`、続けて `STAT?` を送り、途中で6秒の待ちを3回挟みました。

| 観測項目 | 結果 |
| --- | ---: |
| 経過時間 | 301.235秒 |
| `ACK?` の回数 | 297回（空応答180回） |
| `STAT?` の開始値 → 終了値（`BufferSize,DataNo,BreakNum`） | `1,0,0` → `0,1507,0` |
| バッファ先頭番号 `DataNo` の増分 | 1,507点 |
| LANで回収した実サンプル | 120点（7,920バイト） |
| LANの回収点数と `DataNo` 増分との差 | 1,387点不足 |
| 最大のバッチサイズ | 2点 |

受信したバイナリは1点66バイトで、各点の20CHをデコードできました。`BreakNum` は全照会で0でした。`BreakNum` が0でも、回収点数の照合で不足を検出できます。APS終了後の再試験で `DataNo` はバッファの先頭番号と分かり、当初の集計からバッファの二重計上分1点を除きました。

試験の途中と終了時に、Windowsで `GL200_800APS` が起動し、GL800がUSB機器として接続されていました。APSが同じ転送バッファを読んでいた可能性があります。

### APS終了後の再試験

APSを終了した後、`CLR?` を再送せずLANから取得しました。短い試験では `STAT?` が `185,6772,0` から `0,6984,0` に変化し、その間に4回の `ACK?` で188、5、13、6点を回収しました。合計212点は `DataNo` の増分212と一致しました。最初に蓄積していた185点は増分に含まれており、回収点数の比較には加えません。

続いて同じ20CH・200 ms設定で試験しました。先に溜まっていた233点も保存し、次の `STAT?` を試験区間の基準にしました。USBケーブルは接続したままで、途中と終了時にAPSが起動していないことを確認しました。

| 観測項目 | APS終了後の結果 |
| --- | ---: |
| 経過時間 | 300.218秒 |
| `ACK?` の回数 | 296回 |
| `STAT?` の開始値 → 終了値（`BufferSize,DataNo,BreakNum`） | `1,7217,0` → `0,8719,0` |
| `DataNo` の増分 | 1,502点 |
| 試験区間で受信した20CHデータ | 1,502点（99,132バイト） |
| カウンターとの不一致 | 0回（全296回で一致） |
| 約6秒待った後の回収点数 | 30点ずつ、3回 |

試験区間での新規生成数は `DataNo + BufferSize` の増分1,501点でした。区間開始時に残っていた1点と合わせて、1,502点を回収しました。ホストの経過時間と新規生成数から求めた平均周期は約200.01 msです。各点の実測サンプリング時刻、ジッター、CH間の時刻差はこの試験では測っていません。
