# 打开或创建项目

Kontext 中的所有内容都位于项目内。项目拥有其数据源、文件、笔记本、对话和设置，
每个界面一次只作用于一个项目。

## 打开项目

首页会列出您可以访问的项目。选择项目名称即可打开项目工作区，并默认进入
**新建对话**。使用侧边栏打开对话、文件、数据源和知识。可以从项目卡片或项目切换器
上的齿轮图标编辑项目设置。

完成本地设置后，新安装还会创建一个 **Synthetic Banking Test Dataset sample**
项目。它和其他项目一样打开，并包含只读 DuckDB 数据源、引导式概览笔记本和示例知识概念。
如果删除该项目，可以在 **设置 → 示例数据** 中恢复，或在终端运行 `kontext sample restore`。随附数据和下载方式请参阅
[安装并启动 Kontext Studio](01-install-and-start.md)。

## 查找项目

搜索框会匹配项目名称。点击 **清除** 可重置搜索。

## 创建另一个项目

<!-- docs:capture 02-create-a-project hash=65f952514566 -->
1. 在首页选择 **创建项目**。
   ![在首页选择 创建项目。](assets/02-create-a-project/open-create.png)
2. 为项目命名。Kontext 会根据名称生成项目代码，该代码会出现在项目 URL 中。
   ![为项目命名。Kontext 会根据名称生成项目代码，该代码会出现在项目 URL 中。](assets/02-create-a-project/name-project.png)
3. 在对话框中选择 **创建项目** 以打开新项目。
   ![在对话框中选择 创建项目 以打开新项目。](assets/02-create-a-project/confirm.png)
<!-- /docs:capture -->
