# GL800のUSB接続とWindows DLL

PC接続用USB端子を通常起動の状態で使います。計測コマンドと応答形式はLANと共通です。USBメモリ用端子とUSBドライブモードには、別の用途があります。[共通API](gl800-api.md)

## USB記述子の実測値

WindowsのUSBハブAPIで、接続中のGL800からデバイス記述子と構成記述子を取得しました。

| 項目 | 値 |
| --- | --- |
| USB VID:PID | `0b4d:3000` |
| USBバージョン、デバイスリリース | `2.00`、`1.00`（USB記述子の値） |
| 構成、インターフェース、代替設定 | 構成値 `1`、IF `0`、alt `0` |
| インターフェースクラス | `ff/00/00`（ベンダー固有） |
| OUT | `0x01`、Bulk、最大パケット512バイト |
| IN | `0x82`、Bulk、最大パケット512バイト |
| USBシリアル番号文字列 | 記述子の `iSerialNumber = 0` |

```text
Device: 12 01 00 02 ff 00 00 40 4d 0b 00 30 00 01 01 02 00 01
Config: 09 02 20 00 01 01 00 c0 32 09 04 00 00 02 ff 00 00 00
        07 05 01 02 00 02 00 07 05 82 02 00 02 00
```

VID:PIDはWindowsドライバーがGLシリーズなどに共通で使うIDです。複数台接続の識別は、物理ポートと、コマンド通信確立後の `*IDN?` を組み合わせます。USBアドレスは再接続で変化します。

## Windows DLLのインターフェース

`gtcusbr.dll` はWindowsのユーザーモードDLL、`gtcusbr.sys` はUSBデバイスを扱うカーネルドライバーです。V2.05の実機への割り当てと、DLLからデバイスを開く手順は[Windows USBドライバー](windows-usb-driver.md)にまとめています。

旧 `GL200_800APS` V1.04付属DLL（1.3.0.0、57,344バイト）は、付属開発資料内のDLLとSHA-256が一致しました。PE32/I386で、`KERNEL32.dll` のファイルI/O・`DeviceIoControl` と `SETUPAPI.dll` のデバイス列挙に依存します。32ビットWindowsプロセスから `__stdcall` で呼びます。

| DLLの関数 | 実際のエクスポート名（旧版） | 引数と戻り値 |
| --- | --- | --- |
| `OpenDevice` | `_GtcUSBr_OpenDevice@0` | 引数なし。未使用の先頭機器のDLL用ハンドル。失敗は `NULL` |
| `CloseDevice` | `_GtcUSBr_CloseDevice@4` | `(handle)` → `BOOL` |
| `ReadDevice` | `_GtcUSBr_ReadDevice@20` | `(handle, buffer, requestedBytes, &actualBytes, timeoutMs)` → `BOOL` |
| `WriteDevice` | `_GtcUSBr_WriteDevice@20` | 同じ引数構成。書き込みバッファと実送信サイズを渡す |
| `ReadDeviceEx` | `_GtcUSBr_ReadDeviceEx@16` | `(handle, buffer, byteCount, &overlapped)` → `BOOL` |
| `WriteDeviceEx` | `_GtcUSBr_WriteDeviceEx@16` | 同じ引数構成。戻り値は処理スレッド起動の成否 |
| `GetLastError` | `_GtcUSBr_GetLastError@0` | 引数なし。DLLが保持するエラーコードを取得 |

`byteCount`、`actualBytes`、`timeoutMs` は32ビットDWORDです。同期I/Oで `FALSE` でも部分転送があり得るため、実バイト数を確認します。`OVERLAPPED` はDLL独自の構造体で、順に `DWORD dwErrorCode`、`DWORD dwNumberOfBytesTransfered`、`HANDLE hEvent` を持ちます。イベント完了までバッファと構造体を保持します。ハンドルはDLL専用で、`GtcUSBr_CloseDevice` で閉じます。

旧版のハッシュと新旧DLLでの試験結果は[実機確認記録](evidence.md)を参照してください。C/C++は配布の `gtcusbr.h` と `gtcusbr.lib` を使用できます。動的ロードでは使用DLLの実際の公開名を照合します。

## Raspberry Piでの接続

Piでは `libusb` またはPyUSBで、実機から確認したBulkエンドポイントへアクセスします。Windows用DLLをPiで使用する必要はありません。Raspberry Pi OSのAPTに `python3-pyusb` がある環境での手順です。

1. `lsusb -d 0b4d:3000` と `lsusb -v -d 0b4d:3000` で列挙と記述子を確認します。候補が複数あれば、初回は1台に絞ります。
2. `sudo apt install python3-pyusb` でPyUSBを用意し、実行アカウントに該当デバイスのアクセス権を設定します。専用グループを使う例は `SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="0b4d", ATTR{idProduct}=="3000", GROUP="gl800", MODE="0660"` です。サービス用グループの作成、ユーザー追加、udevの再読込後に再接続します。
3. `python3 tools/gl800_probe.py usb` で、構成1・IF 0を使い `:MEAS:OUTP:ONE?\r\n` をBulk OUT `0x01` へ送り、Bulk IN `0x82` の応答を確認します。パケット受信とバイナリフレームの長さ解析を分けます。20CHなら `#6000066` と66バイトが期待値です。
4. 応答が来なければ、記述子と接続モード、単独アクセス、応答待ち時間を順に確認します。続いて正常動作するWindows構成で、対象GL800のUSB通信だけを観察し、開始時の制御転送、送受信データ、パケット終端を確認します。観測していないベンダー固有の初期化値を推測で送らないようにします。

Piでの直接通信は未検証です。記述子はエンドポイントの存在を示します。Bulk上の実際のコマンド転送と、Windowsドライバーがセットアップ時に行う処理は今後の確認項目です。

参照：[Microsoft USBView](https://github.com/microsoft/Windows-driver-samples/tree/main/usb/usbview)、[libusbの同期I/O](https://libusb.sourceforge.io/api-1.0/group__libusb__syncio.html)、[PyUSBのチュートリアル](https://github.com/pyusb/pyusb/blob/master/docs/tutorial.rst)。
