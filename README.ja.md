# Spacedesk Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Android のスマートフォンやタブレットを Linux の追加ディスプレイとして使えます。**Spacedesk Linux** は、無料の Android ビューアーアプリ **spacedesk** 向けのネイティブな Python/GTK4 サーバーです。GNOME (Wayland) 上に本物の仮想ディスプレイを作成するので、Wi-Fi または USB ケーブル経由でウィンドウをスマートフォンやタブレットにドラッグできます。

> 非公式プロジェクトであり、datronicsoft とは関係がなく、その承認も受けていません。spacedesk は datronicsoft の商標です。プロトコルは相互運用性の目的で Windows ドライバーから解析しました。[`notes/protocol.md`](notes/protocol.md)（プロトコルのメモ）を参照してください。

<p align="center">
  <img src="docs/screenshot-main.png" width="300" alt="Spacedesk Linux のメインウィンドウ: サーバー、仮想ディスプレイの設定">
  <img src="docs/screenshot-settings.png" width="300" alt="Spacedesk Linux のメインウィンドウ: セキュリティ、USB、アプリケーションの設定">
</p>

## 機能

- Wi-Fi 接続（実機のスマートフォンとタブレットで確認済み）。ビューアーがコンピューターを自動で見つけます
- USB ケーブルモード（Android Open Accessory、実機のスマートフォンとタブレットで確認済み）。Wi-Fi は不要です
- NVIDIA のハードウェアエンコーダー (NVENC) または OpenH264 による H.264 映像。代替として JPEG
- 低遅延: 各デバイスが自分の解像度と FPS を受け取り、画質は接続状況に合わせて調整され、デコーダーにはフレームをため込まないよう指示します
- TLS 暗号化付きのパスワード保護（ビューアーのパスワード入力に対応）
- 逆さまに使うデバイス向けの 180° 反転
- バックグラウンドで動作: ウィンドウを閉じてもサーバーはオンのまま。トレイアイコンとデスクトップ通知付き
- ログイン時に起動（バックグラウンドでサーバーをオンにして起動）
- 9 つの表示言語（システムの言語に従い、アプリ内でも選択可能）
- パッケージ: `.deb`、`.rpm`、AppImage

## 必要なもの

- **Wayland 上の GNOME**（Mutter の仮想ディスプレイ）と PipeWire
- Python 3、PyGObject、GTK 4 + libadwaita、Pillow
- base、good、PipeWire プラグイン付きの GStreamer。H.264 には gst-plugins-bad（と NVIDIA GPU または OpenH264）
- スマートフォンまたはタブレットの **spacedesk** ビューアーアプリ（[Google Play](https://play.google.com/store/apps/details?id=ph.spacedesk.beta)）

## インストール

お使いのディストリビューション用のパッケージを [Releases](https://github.com/oguzhan-ozi/Spacedesk-Linux/releases) ページからダウンロードしてください。

**Debian / Ubuntu / Mint**

```bash
sudo apt install ./spacedesk-linux_1.1.0_all.deb
```

**Fedora / openSUSE / RHEL**

```bash
sudo dnf install ./spacedesk-linux-1.1.0-1.noarch.rpm
```

**AppImage**

```bash
chmod +x Spacedesk-Linux-x86_64.AppImage
./Spacedesk-Linux-x86_64.AppImage   # システムの python3、PyGObject、GTK 4、libadwaita、Pillow、GStreamer を使用します
```

**Arch Linux**（AppImage またはソースに必要な依存パッケージ）

```bash
sudo pacman -S python-gobject python-pillow gtk4 libadwaita gst-plugins-base gst-plugins-good gst-plugins-bad gst-plugin-pipewire
```

**ソースから実行**

```bash
git clone https://github.com/oguzhan-ozi/Spacedesk-Linux.git && cd Spacedesk-Linux
bin/spacedesk-linux
```

## 使い方

1. アプリメニューから **Spacedesk Linux** を開き（または `spacedesk-linux` を実行し）、**サーバー** スイッチをオンにします。
2. 同じ Wi-Fi ネットワークにあるスマートフォンまたはタブレットで **spacedesk** アプリを開きます。一覧にコンピューターが表示されるのでタップします。
3. 仮想ディスプレイはデバイス自身の解像度で作成されます。GNOME 設定 → ディスプレイで、ほかのディスプレイと同じように配置してください。

`spacedesk-linux --help` で、ウィンドウなしのサーバーのオプション（`--usb`、`--password`、`--flip` など）を表示できます。

## USB ケーブルモード

1. スマートフォンを USB ケーブルで接続し、USB モードで **ファイル転送** を選びます。
2. スマートフォンが spacedesk を開くか尋ねるので、許可します。接続は自動で始まります。

`.deb` と `.rpm` パッケージは USB アクセス許可（udev ルール）を自動でインストールします。AppImage またはソースの場合は、*USB アクセス許可* の横の **インストール** を一度クリックし、ケーブルを抜き差ししてください。

## バックグラウンドモード

*ウィンドウを閉じてもバックグラウンドで実行を続ける* は既定でオンです。ウィンドウを閉じてもサーバーと接続は止まりません。ウィンドウはアプリメニューまたはトレイアイコンから再び開けます（右クリック: 表示 / サーバーを開始・停止 / 終了）。GNOME では、トレイアイコンに「AppIndicator and KStatusNotifierItem Support」拡張機能が必要です。`spacedesk-linux --background` はウィンドウを開かずにサーバーをオンにして起動します。*ログイン時に自動で起動* はログインのたびに同じことを行います。

## ファイアウォール

ビューアーは UDP でコンピューターを見つけ、TCP で接続します。どちらもポート `28252` を使います。たとえば `ufw` で許可してください（サブネットは環境に合わせて変更）:

```bash
sudo ufw allow from 192.168.1.0/24 to any port 28252
```

アプリからも設定できます。ufw がポートをブロックしていると **ポートを開く** ボタンが表示されます（パスワードを求められます）。

## 回転

デバイスを逆さまに使うには、アプリで **上下反転 (180°)** をオンにし、GNOME 設定ではディスプレイの向きを *横* のままにしてください。GNOME 自身が仮想ディスプレイを回転させると、以前のフレームの断片が画面に残ります（GNOME の問題です）。

## 制限事項

- デバイスからのタッチ、ペン、マウス、キーボード入力はまだ実装されていません（表示のみ）。
- 対応しているのは Wayland 上の GNOME のみです（KDE Plasma や wlroots 系コンポジターは未対応）。
- 音声なし。iPhone/iPad の USB モードなし。回転は 180° のみ（縦向きなし）。
- Android デバイスでのみテストしています。

## ライセンス

MIT。`LICENSE` ファイルを参照してください。

© 2026 [Oğuzhan Arslan](https://github.com/oguzhan-ozi)
