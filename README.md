# GL800 API 調査資料

Raspberry Piで低速多チャンネル計測・高速波形・CANメッセージを統合記録するための開発資料です。GL800は低速アナログ計測を受け持ち、高速波形とCANはそれぞれ別の入力機器で取得します。

| 資料 | 内容 |
| --- | --- |
| [GL800 コマンドとデータ形式](docs/gl800-api.md) | LAN・USB共通コマンド、瞬時値、連続データ、GBD回収 |
| [USB接続とDLL](docs/usb.md) | 実機のUSB記述子、Windows DLLのABI、Raspberry Piでの検証手順 |
| [Windows USBドライバー](docs/windows-usb-driver.md) | V2.05のINF・署名・実機への割り当て、DLLがドライバーを開く手順 |
| [統合ロガー設計](docs/integration.md) | 3系統の役割、時刻、欠測、実機での受入試験 |
| [出典と実機確認記録](docs/evidence.md) | メーカー資料、確認済みの範囲、応答時間 |

## まず1サンプルを読む

LANはPython 3の標準ライブラリで動きます。`<GL800のIP>` は本体の設定に合わせて置き換えます。プローブは `:MEAS:OUTP:ONE?` を送り、アナログ値を生の整数で表示します。

```sh
python3 tools/gl800_probe.py lan <GL800のIP> --port 8023
```

PiからUSBを試す場合は、[USB接続とDLL](docs/usb.md#raspberry-piでの接続)に沿ってPyUSBとUSBアクセス権を準備します。

```sh
python3 tools/gl800_probe.py usb
```

LANの単発取得とWindowsでのUSB取得は実機で確認済みです。LANの連続取得試験ではUSB接続とAPS起動が続く状態で欠測があり、LAN単独での確認が残っています。Pi用USBプローブは、実測したエンドポイントを使う初回検証用です。[実機確認記録](docs/evidence.md)

メーカーの取扱説明書・DLL・ドライバーは[出典](docs/evidence.md#メーカー資料)から入手できます。このリポジトリには調査資料と自作の確認コードを収録します。
