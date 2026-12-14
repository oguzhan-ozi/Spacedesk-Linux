# Spacedesk Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

把 Android 手机或平板用作 Linux 的扩展显示器。**Spacedesk Linux** 是为免费的 **spacedesk** Android 查看器应用编写的原生 Python/GTK4 服务器。它在 GNOME (Wayland) 上创建真正的虚拟显示器，你可以通过 Wi-Fi 或 USB 数据线把窗口拖到手机或平板上。

> 非官方项目，与 datronicsoft 无关，也未获其认可。spacedesk 是 datronicsoft 的商标。协议出于互操作目的从 Windows 驱动中分析得出。参见 [`notes/protocol.md`](notes/protocol.md)（协议笔记）。

<p align="center">
  <img src="docs/screenshot-main.png" width="300" alt="Spacedesk Linux 主窗口：服务器、虚拟显示器设置">
  <img src="docs/screenshot-settings.png" width="300" alt="Spacedesk Linux 主窗口：安全、USB 和应用设置">
</p>

## 功能

- Wi-Fi 连接，已用真实手机和平板验证；查看器会自动找到电脑
- USB 数据线模式（Android Open Accessory），已用真实手机和平板验证，无需 Wi-Fi
- 使用 NVIDIA 硬件编码器 (NVENC) 或 OpenH264 的 H.264 视频，JPEG 作为备用
- 低延迟：每台设备使用自己的分辨率和帧率，画质随连接自动调整，并告知解码器不要缓存帧
- 带 TLS 加密的密码保护，兼容查看器的密码提示
- 为倒置使用的设备提供 180° 翻转
- 后台运行：关闭窗口后服务器仍然开启，带托盘图标和桌面通知
- 登录时启动（在后台运行，服务器开启）
- 9 种界面语言（跟随系统语言，可在应用中选择）
- 安装包：`.deb`、`.rpm` 和 AppImage

## 系统要求

- **Wayland 上的 GNOME**（Mutter 虚拟显示器）和 PipeWire
- Python 3、PyGObject、GTK 4 + libadwaita、Pillow
- 带 base、good 和 PipeWire 插件的 GStreamer；H.264 需要 gst-plugins-bad（以及 NVIDIA 显卡或 OpenH264）
- 手机或平板上的 **spacedesk** 查看器应用（[Google Play](https://play.google.com/store/apps/details?id=ph.spacedesk.beta)）

## 安装

从 [Releases](https://github.com/oguzhan-ozi/Spacedesk-Linux/releases) 页面下载适合你发行版的安装包。

**Debian / Ubuntu / Mint**

```bash
sudo apt install ./spacedesk-linux_1.0.0_all.deb
```

**Fedora / openSUSE / RHEL**

```bash
sudo dnf install ./spacedesk-linux-1.0.0-1.noarch.rpm
```

**AppImage**

```bash
chmod +x Spacedesk-Linux-x86_64.AppImage
./Spacedesk-Linux-x86_64.AppImage   # 使用系统中的 python3、PyGObject、GTK 4、libadwaita、Pillow 和 GStreamer
```

**Arch Linux**（AppImage 或源码所需的依赖）

```bash
sudo pacman -S python-gobject python-pillow gtk4 libadwaita gst-plugins-base gst-plugins-good gst-plugins-bad gst-plugin-pipewire
```

**从源码运行**

```bash
git clone https://github.com/oguzhan-ozi/Spacedesk-Linux.git && cd Spacedesk-Linux
bin/spacedesk-linux
```

## 使用方法

1. 从应用菜单打开 **Spacedesk Linux**（或运行 `spacedesk-linux`），打开 **服务器** 开关。
2. 在同一 Wi-Fi 网络中的手机或平板上打开 **spacedesk** 应用。电脑会出现在列表中，点击它。
3. 虚拟显示器会按设备自身的分辨率创建。像其他显示器一样在 GNOME 设置 → 显示器中排列它。

`spacedesk-linux --help` 会列出无窗口服务器的选项，例如 `--usb`、`--password`、`--flip`。

## USB 数据线模式

1. 用 USB 数据线连接手机，并将 USB 模式选为 **文件传输**。
2. 手机会询问是否打开 spacedesk：选择允许。连接会自动开始。

`.deb` 和 `.rpm` 安装包会自动安装 USB 访问权限（udev 规则）。使用 AppImage 或源码时，在 *USB 访问权限* 旁点击一次 **安装**，然后重新插拔数据线。

## 后台模式

*关闭窗口后继续在后台运行* 默认开启：关闭窗口不会停止服务器和连接。可从应用菜单或托盘图标重新打开窗口（右键：显示 / 启动或停止服务器 / 退出）。在 GNOME 上，托盘图标需要“AppIndicator and KStatusNotifierItem Support”扩展。`spacedesk-linux --background` 会在不打开窗口的情况下启动并开启服务器；*登录时自动启动* 会在每次登录时这样做。

## 防火墙

查看器通过 UDP 发现电脑，并通过 TCP 连接，二者都使用端口 `28252`。请放行该端口，例如使用 `ufw`（按需修改子网）：

```bash
sudo ufw allow from 192.168.1.0/24 to any port 28252
```

也可以在应用中完成：当 ufw 阻止该端口时，会出现 **开放端口** 按钮（会要求输入密码）。

## 旋转

要倒置使用设备，请在应用中打开 **翻转 (180°)**，并在 GNOME 设置中把显示器方向保持为 *横向*。GNOME 自己旋转虚拟显示器时，画面中会残留之前帧的碎片（这是 GNOME 的问题）。

## 限制

- 尚未实现来自设备的触摸、触控笔、鼠标和键盘输入（仅显示画面）。
- 仅支持 Wayland 上的 GNOME（暂不支持 KDE Plasma 和 wlroots 合成器）。
- 没有音频；没有 iPhone/iPad 的 USB 模式；只支持 180° 旋转（不支持竖屏）。
- 仅在 Android 设备上测试过。

## 许可证

MIT，参见 `LICENSE` 文件。

© 2026 [Oğuzhan Arslan](https://github.com/oguzhan-ozi)
