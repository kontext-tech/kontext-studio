# 使用笔记本

笔记本是一个按顺序排列的类型化块列表，保存为单个 JSON 文档。它可以将正文、
表格、SQL、Python、图表、图示和图像混合在一起，您看到的结果会随文档一起
保存，而不是在打开时重新计算。

## 块类型

| 块 | 用途 |
| --- | --- |
| 标题 | 章节标题，支持第 2 到第 5 级 |
| 段落 | 支持粗体、链接和行内代码的富文本 |
| 列表 | 有序、无序和清单列表，包括嵌套项 |
| 引用 | 可附带署名的突出显示语句 |
| 分隔线 | 章节之间的视觉分隔 |
| 表格 | 带可选表头行的小型静态表格 |
| SQL | 查询、查询结果以及笔记本范围的别名 |
| Python | 可执行代码，保存文本、图像或 JSON 输出 |
| 图表 | 包含配置和数据的可视化 |
| Mermaid | 用文本编写的图示 |
| 图片 | 内嵌文件，支持说明文字和边框选项 |

## 插入和排列块

将鼠标悬停在块上可显示其工具栏。**+** 会在其后插入新块，设置按钮可以更改块
类型或标题级别，也可以移动或删除该块。眼睛图标可在不显示编辑控件的情况下
预览笔记本；铅笔图标则返回编辑模式。

<!-- docs:capture 05-work-with-notebooks#5 hash=770432636292 -->
1. 将鼠标悬停在块上并选择 **+** 可插入另一个块，例如文本、表格、SQL、Python 代码、图表、图示或图片。
   ![将鼠标悬停在块上并选择 + 可插入另一个块，例如文本、表格、SQL、Python 代码、图表、图示或图片。](assets/05-work-with-notebooks/insert-menu.png)
2. 块设置菜单可更改块类型和标题级别，并在笔记本中移动块。
   ![块设置菜单可更改块类型和标题级别，并在笔记本中移动块。](assets/05-work-with-notebooks/block-actions.png)
3. 选择眼睛图标可在隐藏编辑控件的情况下预览笔记本；选择铅笔图标可返回编辑。
   ![选择眼睛图标可在隐藏编辑控件的情况下预览笔记本；选择铅笔图标可返回编辑。](assets/05-work-with-notebooks/preview-mode.png)
<!-- /docs:capture -->

## 文本与结构

标题、段落、列表、引用、分隔线和表格无需连接数据，是让笔记本更易读的最快
方式。

## 数据与代码

**SQL** 块会保留查询文本、结果表和可选别名。别名让 Python 块无需再次运行
查询即可使用结果。查询使用目录限定的表名，例如 `banking.main.transaction`
（请参阅 [连接数据源](03-connect-a-data-source.md)）。**Python** 块在项目运行时中运行并保存其输出。**图表**块
保存其配置以及用于可视化的数据。

已保存的结果会保留在文档中。重新运行 SQL、Python 或图表块时会在您的机器上
执行，不会调用模型。

<!-- docs:capture 05-work-with-notebooks hash=52ab72aa5eb0 -->
1. 笔记本是由带类型的块组成的有序列表。文本块涵盖标题、段落、列表和引用。
   ![笔记本是由带类型的块组成的有序列表。文本块涵盖标题、段落、列表和引用。](assets/05-work-with-notebooks/structure.png)
2. 表格块保存静态行，并可包含表头行。它们适用于无需查询的简短参考表格。
   ![表格块保存静态行，并可包含表头行。它们适用于无需查询的简短参考表格。](assets/05-work-with-notebooks/table.png)
3. SQL 块会在文档中保存其查询、结果以及笔记本作用域内的别名。
   ![SQL 块会在文档中保存其查询、结果以及笔记本作用域内的别名。](assets/05-work-with-notebooks/sql.png)
4. Python 块会运行代码并保留其输出。上一个块中的 SQL 别名无需重新运行查询即可使用。
   ![Python 块会运行代码并保留其输出。上一个块中的 SQL 别名无需重新运行查询即可使用。](assets/05-work-with-notebooks/python.png)
5. Mermaid 块会根据文本渲染图示，因此架构说明可保持可编辑。
   ![Mermaid 块会根据文本渲染图示，因此架构说明可保持可编辑。](assets/05-work-with-notebooks/diagram.png)
6. 图片块会嵌入文件，并可添加说明文字和边框。
   ![图片块会嵌入文件，并可添加说明文字和边框。](assets/05-work-with-notebooks/image.png)
<!-- /docs:capture -->

## 完整的 SQL 编辑器

在 SQL 块上选择**在完整编辑器中打开**即可展开。编辑器会显示查询、**执行**操作
以及带有结果网格和列类型的**输出**选项卡。保存块之前，可在此反复调整查询。

<!-- docs:capture 05-work-with-notebooks#2 hash=ec7eab52b429 -->
1. 在 SQL 块上选择 **在完整编辑器中打开** 可将其展开。它会显示查询、**执行** 操作，以及包含结果网格和列类型的 **输出** 标签页。
   ![在 SQL 块上选择 在完整编辑器中打开 可将其展开。它会显示查询、执行 操作，以及包含结果网格和列类型的 输出 标签页。](assets/05-work-with-notebooks/sql-drawer.png)
<!-- /docs:capture -->

<!-- docs:capture 05-work-with-notebooks#4 hash=dea7265c411c -->
1. 在完整编辑器中打开 SQL 块，运行查询并查看结果，无需离开笔记本。
   ![在完整编辑器中打开 SQL 块，运行查询并查看结果，无需离开笔记本。](assets/05-work-with-notebooks/sql-run.gif)
<!-- /docs:capture -->

## 已保存的数据表

结果也可以作为独立的 `.dt` 数据表保存在项目文件中。打开后会显示只读网格，
其中包含列名和行数。

<!-- docs:capture 05-work-with-notebooks#3 hash=1c9c52cfd3fd -->
1. 保存的 **.dt** 数据表会在只读网格中打开，并显示其列名和行数。
   ![保存的 .dt 数据表会在只读网格中打开，并显示其列名和行数。](assets/05-work-with-notebooks/data-table.png)
<!-- /docs:capture -->
