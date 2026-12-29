# Kontext Studio 用户指南

Kontext Studio 是一款开源、本地优先的 AI 分析师，专为敏感数据设计。
连接您的文件和数据库，使用您自己的模型，然后直接提问。
每个回答都会附带其背后的 SQL、图表、Python 代码或笔记本，
方便您检查和重新运行。

有关产品功能和本地优先设计，请参阅
[Kontext Studio 概览](https://kontext.tech/zh)。

每个页面介绍一个工作流程，以及所需的界面和控件。如果您是新手，请从
安装开始；也可以直接跳转到您需要完成的任务。

## 入门

- [安装并启动 Kontext Studio](01-install-and-start.md) — 安装已发布的 wheel 包，启动本地服务器并创建本地个人资料。
- [打开或创建项目](02-create-a-project.md) — 项目包含数据源、文件、对话和设置。
- [使用桌面应用](16-desktop-app.md) — 下载、安装并更新内置 Python 运行时的桌面应用。

## 数据

- [连接数据源](03-connect-a-data-source.md) — 连接外部数据库或查看默认数据湖仓。
- [浏览和管理文件](04-browse-and-open-files.md) — 上传、整理、搜索并打开项目文件。

## 笔记本

- [使用笔记本](05-work-with-notebooks.md) — 在同一个文档中使用文本、表格、SQL、代码、图表、图示和图片块。
- [为查询结果制作图表](06-chart-results.md) — 选择图表类型，数据与配置都会保存在文档中。
- [Python 与数据帧](07-python-and-data-frames.md) — 运行 Python 代码块，并通过 kontext.load_data 加载 SQL 结果，无需重新查询。

## 对话与模型

- [与智能体对话](08-chat-with-an-agent.md) — 开始对话并重新查看之前的会话。
- [用知识支撑智能体](09-ground-an-agent-in-knowledge.md) — 整理分析师引用的业务定义，包括智能体在对话中保存的概念。
- [连接 AI 模型](10-connect-a-model-provider.md) — 添加本地或云端模型，并选择默认模型。

## 工作区设置

- [Python 环境](12-python-environment.md) — 查看并准备用于执行笔记本和对话中 Python 代码块的运行时。
- [项目设置](13-project-settings.md) — 编辑项目名称和描述。
- [任务与运行详情](14-jobs.md) — 查看笔记本和对话触发的后台运行详情、参数、日志和耗时。
- [设置与文件访问](15-settings.md) — 选择主题和语言，管理 AI 模型和 Python 运行时，并控制文件访问。
