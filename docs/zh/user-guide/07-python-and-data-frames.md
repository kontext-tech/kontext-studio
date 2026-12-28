# Python 与数据帧

Python 块在项目运行时中运行，而不是在浏览器中运行。其输出保存在笔记本中，
因此重新打开笔记本时会显示相同的文本、JSON 和图像，无需再次运行。

在首次运行之前，请检查 [Python 环境](12-python-environment.md)。如果显示
**需要准备**，请选择**准备环境**，以便创建托管运行时。

## 与 Python 共享 SQL 结果

为 SQL 块设置别名，然后从 Python 中加载：

```python
revenue = await kontext.load_data("revenue_by_country")
revenue["share_pct"] = revenue["revenue"] / revenue["revenue"].sum() * 100
revenue
```

别名的作用范围限于当前笔记本。结果已经物化，因此加载它不会重新运行查询，
并且后续同一笔记本中的块都可以使用该数据帧。

<!-- docs:capture 07-python-and-data-frames hash=e10b40ad6eb1 -->
1. SQL 块会保留其结果，并将其绑定到别名 **revenue_by_country**。
   ![SQL 块会保留其结果，并将其绑定到别名 revenue_by_country。](assets/07-python-and-data-frames/sql-alias.png)
2. Python 块使用 `await kontext.load_data("revenue_by_country")` 加载结果，新增占比列并打印表格。Python 会在项目的运行时中以服务器端方式运行。
   ![Python 块使用 await kontext.load_data("revenue_by_country") 加载结果，新增占比列并打印表格。Python 会在项目的运行时中以服务器端方式运行。](assets/07-python-and-data-frames/python-code.png)
<!-- /docs:capture -->

## 运行块

在 Python 块上选择**运行**。Kontext 会在项目运行时中执行代码，将输出与笔记本
一起保存，并将该块链接到此次执行的托管**运行详情**。

<!-- docs:capture 07-python-and-data-frames#2 hash=8cddc34967f7 -->
1. 在 Python 块上选择 **运行** 以执行它。输出会与笔记本一同保存，并且该块会链接到受管理的 **运行详情**。
   ![在 Python 块上选择 运行 以执行它。输出会与笔记本一同保存，并且该块会链接到受管理的 运行详情。](assets/07-python-and-data-frames/python-execute.png)
2. **运行详情** 会报告该块运行的执行状态、耗时、触发器、尝试次数、执行 ID 和工作进程。
   ![运行详情 会报告该块运行的执行状态、耗时、触发器、尝试次数、执行 ID 和工作进程。](assets/07-python-and-data-frames/python-run-details.png)
<!-- /docs:capture -->

## 输出

<!-- docs:capture 07-python-and-data-frames#3 hash=9332e4df7251 -->
1. 在 Python 块上选择 **运行**。代码会在项目运行时中执行，其输出会与笔记本一同保存。
   ![在 Python 块上选择 运行。代码会在项目运行时中执行，其输出会与笔记本一同保存。](assets/07-python-and-data-frames/python-execution.gif)
<!-- /docs:capture -->

Python 块可以返回纯文本、JSON 载荷（例如数据帧预览）、图像或对已存储图像的
引用。所有这些都会随笔记本一起保存，并在重新加载后继续存在。

## 将数据帧保存为数据表

如果要在笔记本之外保留数据帧，可将其持久化为数据表：

```python
saved = await kontext.save_table(revenue, "revenue_by_country")
saved["dataTableId"]
```

该表会成为项目文件中的 `.dt` 文件，因此可以单独重新打开，也可以用作图表
的数据源。对于需要保留的结果请使用此方式；中间数据帧无需保存。
