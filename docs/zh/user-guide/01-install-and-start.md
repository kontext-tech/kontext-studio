# 安装并启动 Kontext Studio

Kontext Studio 在您自己的机器上运行。本地服务器、数据引擎和 Web 应用会一起启动，
您创建的所有内容都保存在磁盘上的工作区目录中。

## 开始之前

您需要 Python 3.12–3.14；目前尚不支持 3.15。请使用 `uv`、`pipx`，
或在虚拟环境中使用 `pip` 安装 Kontext Studio。
如果尚未安装 [`uv`](https://docs.astral.sh/uv/)，请先安装。

解释器名称很重要：直接运行 `python3` 可能指向不在支持范围内的版本。
请在创建环境时指定版本。

| 平台          | 创建环境                          |
| ------------- | --------------------------------- |
| macOS / Linux | `python3.13 -m venv .venv`        |
| Windows       | `py -3.13 -m venv .venv`          |
| uv            | `uv venv --python 3.13`           |

`3.12`、`3.13` 或 `3.14` 都可以。安装前请检查结果：

```bash
python -c "import sys; print(sys.version)"
```

`uv tool install` 会为您选择受支持的解释器，因此不需要指定版本参数。

您还需要一个 AI 模型：Ollama 或 LM Studio 等本地运行时，或云端提供商的 API 密钥。
Kontext 启动时不会预置模型连接，首次对话时会提示您添加一个。请参阅
[连接 AI 模型](10-connect-a-model-provider.md)。

## 安装

### 使用 uv（推荐）

```bash
uv tool install kontext-studio
```

### 使用 pipx

```bash
pipx install kontext-studio
```

### 在虚拟环境中使用 pip

```bash
python3.13 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install kontext-studio
```

如需固定到特定版本，请在任意安装命令后添加版本号：

```bash
uv tool install "kontext-studio==0.269.2"
pipx install "kontext-studio==0.269.2"
python -m pip install "kontext-studio==0.269.2"
```

之后如需升级：

```bash
uv tool upgrade kontext-studio
pipx upgrade kontext-studio
python -m pip install --upgrade kontext-studio
```

> pip 会安装到当前激活的 Python 环境中，请使用虚拟环境。
> 如果服务器因 SQLite 3.51.0 或 3.51.1 而拒绝启动，请改用其他 SQLite 版本的
> Python，例如 uv 托管的 Python。

## 启动服务器

```bash
kontext serve
```

首次启动会在 `~/.kontext/` 中创建工作区，并打印要打开的 URL。
打开该 URL 后会进入设置页面，您可以在其中创建本地个人资料。
Kontext 还会创建 **Local Project**，因此您登录后即可开始工作。如果服务器报告
缺少启动令牌、Host/Origin 错误或端口冲突，请参阅
[本地运维与故障排查](../../development/local-operations.md)。

如需自动打开浏览器：

```bash
kontext serve --open
```

使用 `--host`、`--port` 或 `--lake-path` 可以更改地址、端口或工作区文件夹。

## 创建本地个人资料

首次启动时，Kontext 会在与应用程序相同的地址上打开 `/setup` 设置页面，例如
<http://localhost:8000/setup>。输入姓名和电子邮箱地址以创建本地个人资料；该资料
会保存在本机上，并在后续启动时为您登录。

<!-- docs:capture 01-install-and-start hash=84e05dd4ad72 -->
1. 首次启动时，Kontext 会打开设置页面以创建您的本地个人资料。
   ![首次启动时，Kontext 会打开设置页面以创建您的本地个人资料。](assets/01-install-and-start/setup-page.png)
2. 输入名、可选的姓以及电子邮箱地址。
   ![输入名、可选的姓以及电子邮箱地址。](assets/01-install-and-start/profile.png)
3. 选择 **创建本地个人资料**。Kontext 会将个人资料保存在这台机器上，并为您登录。
   ![选择 创建本地个人资料。Kontext 会将个人资料保存在这台机器上，并为您登录。](assets/01-install-and-start/finish.png)
4. Kontext 会打开您的工作区，并已预先创建 Local Project。
   ![Kontext 会打开您的工作区，并已预先创建 Local Project。](assets/01-install-and-start/landing.png)
<!-- /docs:capture -->

## 探索示例项目

创建本地个人资料后，Kontext 会添加一个 **Synthetic Banking Test Dataset sample** 项目。该项目包含作为只读 **Synthetic Banking Test Dataset** DuckDB 数据源的随附 `smoke` 数据库、引导式概览笔记本、README 和示例知识概念。这些数据是合成数据，不是真实客户数据。

在 **设置 → 示例数据** 中可以管理示例项目和数据集下载：查看示例项目及各个数据集配置是否可用、恢复示例项目，以及带进度和校验和验证地下载较大的 `standard` 配置。删除示例项目后，后续启动不会自动重新创建它。

也可以在终端执行同样的操作：

```bash
kontext sample restore
kontext dataset download --profile standard
```

下载器默认使用与当前安装的 Kontext Studio 版本匹配的固定数据集发布；如需显式选择其他数据集版本，请添加 `--version <dataset-version>`。

示例项目在界面中的位置请参阅 [打开或创建项目](02-create-a-project.md) 和 [连接数据源](03-connect-a-data-source.md)。

## 连接 AI 模型

Kontext Studio 不内置模型。登录后，打开
**设置 → AI 模型**（或在首页设置清单中选择 **连接**），
添加本地或云端连接，然后选择默认模型。有关支持的提供商和设置，请参阅
[连接 AI 模型](10-connect-a-model-provider.md)。

## 命令行命令

大部分操作都在浏览器中进行，但 `kontext` 也提供了终端访问本地工作区的命令：

| 命令 | 说明 |
| --- | --- |
| `kontext serve` | 启动本地服务器和 UI |
| `kontext project list` | 列出本地工作区中的项目 |
| `kontext project create <name>` | 创建项目 |
| `kontext project import <files…>` | 将数据文件导入项目 |
| `kontext job list` | 列出可用的任务类型 |
| `kontext job run <type>` | 同步运行任务 |
| `kontext dataset download [--profile smoke\|standard]` | 下载并验证已发布的数据集产物 |
| `kontext sample restore` | 恢复 Synthetic Banking Test Dataset 示例项目 |

`project import` 支持 CSV、Parquet、JSON 及其他数据文件。使用
`--project` 可指定第一个项目之外的目标项目，使用 `--subdir`
可选择文件放在项目数据目录下的哪个位置。

## 支持的平台

| 平台 | 架构 |
| --- | --- |
| macOS | arm64、x86_64 |
| Linux | x86_64 |
| Windows | x86_64 |

需要 Python 3.12–3.14。
