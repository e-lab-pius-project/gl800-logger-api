# GL800のWindows USBドライバー

Windows 11 x64で、GL800に `GTCUSBR` 2.0.5.0が割り当てられて稼働することを確認しました。メーカーのV2.05配布ページはWindows 11を対象とし、Windows on ARMは対象外としています。対象機種表にはGL800の記載がありません。メーカーの変更履歴では、V2.05の変更点はWindowsのセキュリティ要件への対応とインストーラーの変更です。[公式配布ページと変更履歴](https://graphteciwatsu.com/en/support/download/datalogger/)

## 配布ファイルと実機での割り当て

公式の `USB_Driver_V2.05.zip` には `Setup.exe` と、`x64`・`x86` それぞれの `GTCUSBR.inf`、`gtcusbr.cat`、`gtcusbr.sys` が含まれます。`gtcusbr.dll` はアプリまたは開発資料に同梱されるユーザーモードのライブラリです。[公式ZIP](https://www.mygraphtec.jp/site_download/dv_rec_usb/file/USB_Driver_V2.05.zip)・[DLLのインターフェース](usb.md#windows-dllのインターフェース)

| 項目 | 配布ファイルまたは実機での確認値 |
| --- | --- |
| INF内のバージョン表記 | `DriverVer=06/12/2026,2.0.5.0` |
| INFが照合するハードウェアID | `USB\VID_0B4D&PID_3000`。デバイス表示名は `Graphtec GL/MT/DM/WR Series` |
| INFが登録するサービス | `GTCUSBR`、カーネルドライバー（`ServiceType=1`）、要求時開始（`StartType=3`） |
| ドライバーの配置 | `ServiceBinary=%13%\GTCUSBR.sys`。稼働中のファイルはWindowsのDriver Store内 |
| 実機の状態 | デバイス状態 `Started`、Problem Code `0`、サービス `Running`、スタック `GTCUSBR` → `USBHUB3` |
| 署名の確認 | 公式x64 CATと稼働中のSYSの署名は `Valid`。署名者は Microsoft Windows Hardware Compatibility Publisher |
| SYSの照合 | 稼働中のファイルと公式ZIP内のx64 SYSはSHA-256が一致。`be18fe68691aa45e31e7f4177d25062359ececec82068b687d16d8694abe5740`（35,000バイト） |

INFは `MaximumTransferSize=4096`、`BulkUsbEnable=1`、`DebugLevel=5` をWindowsサービスのレジストリに登録し、調査機でも同じ値を確認しました。`4096` はWindowsドライバーの設定値です。USB記述子の最大パケット長は512バイトで、計測フレームの長さは[共通API](gl800-api.md)に従います。[Microsoft INF AddService](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/inf-addservice-directive)・[Driver Storeからの実行](https://learn.microsoft.com/en-us/windows-hardware/drivers/develop/run-from-driver-store)

## DLLがドライバーを開く手順

PnPで見えるGraphtec固有のデバイスインターフェースGUIDは `{bef58104-7ded-4889-8efb-3820afd1c779}` です。同じGUIDを旧 `gtcusbr.dll` 1.3.0.0とV2.05 x64 SYSから確認しました。SYSは `IoRegisterDeviceInterface`、`IoSetDeviceInterfaceState` と、`USBD.SYS` の構成要求・記述子解析関数をインポートします。

旧DLL 1.3.0.0の `OpenDevice` を静的に追うと、次の順で処理します。[調査したDLLの識別情報](evidence.md#2026-11-21の実機確認)

1. SetupAPIでGUIDに合うインターフェースを列挙し、候補パスを `CreateFileA` で開きます。アクセスは読み書き、共有なし、`OPEN_EXISTING` です。
2. `DeviceIoControl` のコード `0x220000` でUSB構成記述子を取り出します。V2.05 SYSの該当分岐は、保持している記述子を出力側へコピーします。この番号はWindowsドライバーのIOCTLです。
3. 記述子から最初のBulk INとBulk OUTを選び、インターフェースパスに `\PIPE%02d` を付けて、それぞれ読み取り・書き込み用のハンドルを開きます。番号は記述子内で選んだパイプの添字です。送受信はそのハンドルに対する `ReadFile` と `WriteFile` で行います。

Piではlibusbで構成・インターフェースを確認し、USBエンドポイントアドレス `0x01` と `0x82` を指定します。WindowsのインターフェースGUID、IOCTL番号、パイプ名はいずれもWindowsホスト側のインターフェースです。[Piでの実機確認手順](usb.md#raspberry-piでの接続)

## 実機での接続診断

下記はWindows側を読み取り専用で確認するコマンドです。

```powershell
pnputil /enum-devices /connected /deviceid 'USB\VID_0B4D&PID_3000' /drivers /services /interfaces /stack
Get-CimInstance Win32_SystemDriver -Filter "Name = 'gtcusbr'" |
    Select-Object Name, State, StartMode, PathName
```

調査時はデバイスとGraphtec固有インターフェースが有効でした。管理者トークンを持たない調査プロセスで、旧DLLと同じ条件で直接 `CreateFileA` を実行すると `5`（`ERROR_ACCESS_DENIED`）でした。32ビットの旧DLLからは `OpenDevice` が `NULL`、DLLとWin32のエラーコードがともに `1248` でした。検査時には `GL200_800APS` が起動しており、アプリの占有やアクセス権が結果に影響したかは未特定です。[Microsoft CreateFileA](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilea)・[Win32エラーコード](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--0-499-)

旧DLLは、列挙した候補をどれも開けない場合や、開いた後に構成記述子の要求に失敗するか必要なBulkエンドポイントを見つけられない場合に `1248`（`ERROR_NO_MORE_DEVICES`）を返します。エラーだけでは段階を区別できないため、再試験ではAPSの接続状態を記録し、インターフェースを開けるか、記述子を取得できるか、`ONE?` を受信できるかを順に当たります。[Win32エラー1248](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--1000-1299-)・[先行試験の取得結果](evidence.md#先行試験の単発コマンド応答時間)

## 追加解析に使えるツール

REAはネイティブDLLの関数・呼び出し・定数を調べる用途に使えます。Windows x64のGhidra連携は実験的で、ローカルNTFS上のPEアプリとDLLが対象です。Ghidra 12.1.xと64ビットJDK 21以上が必要です。上の確認には既存の `objdump` とCapstoneを使用しました。Windowsドライバーが実機に送るUSB初期化の確認には、USBバスでの観測結果を用います。[REAのネイティブ解析ガイド](https://rea.tools/guides/native/)・[Windowsでのセットアップ条件](https://rea.tools/get-started/)
