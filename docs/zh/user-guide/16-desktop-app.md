# 使用桌面应用

桌面应用内置了 Kontext Studio、其 Python 运行时以及笔记本所需的包，无需单独安装
Python，也不需要执行终端步骤。由于内置了运行时，下载文件有数百 MB。

## 下载

打开[最新版本](https://github.com/kontext-tech/kontext-studio/releases/latest)，
下载适用于您机器的文件：

| 系统 | 文件 |
| --- | --- |
| macOS Apple Silicon（M1 及更新机型）、macOS 13 Ventura 或更新版本 | `Kontext-Studio-<version>-macOS-arm64.dmg` |
| Windows x64、Windows 10 或更新版本 | `Kontext-Studio-<version>-Windows-x64.exe` |

要检查您的 Mac，请选择苹果菜单 → 关于本机；芯片一栏应显示 Apple M…。Intel Mac
可以使用[命令行安装](https://docs.kontext.tech/user-guide/install-and-start/)代替。

## 在 macOS 上安装

1. 打开下载的 DMG。
2. 将 **Kontext Studio** 拖入 **应用程序**。
3. 打开 **应用程序**，然后双击 **Kontext Studio**。

### 首次启动未签名的测试版

当前测试版尚未经过 Apple 公证。首次启动时，macOS 可能会提示：

> Apple 无法验证“Kontext Studio”是否不含可能损害您的 Mac 或危及您隐私的
> 恶意软件。

请先将应用安装到 **应用程序** 中再打开；直接从挂载的磁盘映像运行也会触发相同警告。
然后执行以下操作之一：

- 打开 **系统设置 → 隐私与安全性**，向下滚动，然后在 Kontext Studio 旁点击
  **仍要打开**。请在大约一小时内重试。
- 或者在终端中运行：

```bash
xattr -dr com.apple.quarantine "/Applications/Kontext Studio.app"
```

仅对从本仓库 Releases 页面下载的应用使用这些步骤。DMG 中还包含一个
**Read Me First** 文件，列出了这些步骤。

## 在 Windows 上安装

1. 运行下载的 `Kontext-Studio-<version>-Windows-x64.exe` 安装程序，并按照提示操作。
2. 从开始菜单或桌面快捷方式启动 Kontext Studio。

当前测试版安装程序未进行代码签名，因此 Windows 可能会显示 **SmartScreen** 警告。
请为安装程序选择 **更多信息 → 仍要运行**。
仅对从本仓库 Releases 页面下载的应用执行此操作。

## 首次运行

应用会启动本地服务器并打开设置页面。创建您的本地个人资料；Kontext 还会创建
**Local Project**，因此您可以立即开始工作。应用可以离线运行。模型提供商和语义搜索
模型可能会在首次使用时下载数据。

## 您的工作内容保存在哪里

| 内容 | macOS | Windows |
| --- | --- | --- |
| 项目、文件、对话、设置 | `~/.kontext` | `%USERPROFILE%\.kontext` |
| 日志 | `~/Library/Logs/Kontext Studio` | `%LOCALAPPDATA%\Kontext\logs` |

桌面应用和命令行安装共享同一个工作区文件夹。请勿同时让两者使用同一个工作区运行。

## 更新

macOS：从最新版本下载较新的 DMG，并替换应用程序中的旧版本。Windows：运行较新的
安装程序。两种情况下，您的工作区都不会受到影响。使用 **帮助 → 检查更新**
可以打开版本发布页面。

## 卸载

macOS：将 **Kontext Studio** 从应用程序拖到废纸篓。Windows：从
**设置 → 应用** 中移除 Kontext Studio。如需同时删除工作区，请删除
`~/.kontext`（macOS）或 `%USERPROFILE%\.kontext`（Windows）。这将永久删除
项目、文件、对话和设置。

## 故障排查

- **应用无法启动。** 打开 **文件 → 打开日志** 并检查 `desktop.log`。
  报告问题时请附上最后几行日志。
- **下载的文件没有出现。** 检查您在保存对话框中选择的文件夹，或检查“下载”文件夹。
- **更新后窗口空白。** 退出并重新打开应用。如果问题仍然存在，请打开日志并报告问题。
- **找不到外部数据库。** 首个桌面版本包含本地文件、DuckDB、笔记本和智能体。
  外部数仓连接器尚未内置。

<!-- docs:capture 16-desktop-app hash=6e86f3e34700 -->
1. 桌面应用会打开与本地服务器相同的工作区、项目和设置。
   ![桌面应用会打开与本地服务器相同的工作区、项目和设置。](assets/16-desktop-app/desktop.png)
<!-- /docs:capture -->
