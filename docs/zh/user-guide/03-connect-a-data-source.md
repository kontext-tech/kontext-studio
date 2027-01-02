# 连接数据源

项目通过数据源读取数据。每个项目都有一个默认数据湖仓，您还可以在旁边添加外部数据库。

## 默认数据湖仓

**Default Lakehouse** 是 Kontext Studio 为项目托管的 Iceberg 目录。它无需凭据，
始终存在，并保存导入的文件和生成的产物。智能体和查询编辑器无需额外设置即可读取它，
因此新项目在连接任何其他内容之前就能回答问题。

**Synthetic Banking Test Dataset sample** 项目还包含一个名为 **Synthetic Banking Test Dataset**
的只读 DuckDB 数据源。它指向随附的 `smoke` 数据库，可以像其他外部数据源一样查询。

## 支持的数据源

| 数据源 | 类型 | 说明 |
| --- | --- | --- |
| Default Lakehouse | 数据湖仓 | 托管的 Iceberg 目录；始终存在 |
| DuckDB | SQL，基于文件 | 指向 `.duckdb` 文件 |
| SQLite | SQL，基于文件 | 指向 `.db` 文件 |
| PostgreSQL | SQL，服务端 | 主机、端口、数据库、凭据 |
| MySQL | SQL，服务端 | 主机、端口、数据库、凭据 |
| SQL Server | SQL，服务端 | 主机、端口、数据库、凭据；需要 ODBC Driver 18 |
| Oracle | SQL，服务端 | 主机、端口、服务名、凭据 |

## 页面显示的内容

**数据源** 会列出每个连接及其提供商、就绪状态和连接详情。每张卡片还会显示
**SQL 别名** — 智能体和 SQL 查询用于访问其表的名称，例如 `banking.main.transaction`。
外部数据源可以验证、同步、编辑或移除。同步会读取数据源的架构，使查询编辑器和
智能体了解存在哪些表和列。

每个对话和笔记本都可以使用目录限定名称查询数据湖仓以及所有已启用的数据源：
数据湖仓使用 `lakehouse.<namespace>.<table>`，外部数据源使用
`<alias>.<schema>.<table>`（例如 `banking.main.transaction`），对话工作表使用
`workspace.main.<name>`。

## 添加外部数据源

<!-- docs:capture 03-connect-a-data-source hash=26639eb782bb -->
1. 每个已连接的数据源都会显示其提供商、就绪状态、SQL 别名和连接详情。**立即同步** 会刷新其架构。
   ![每个已连接的数据源都会显示其提供商、就绪状态、SQL 别名和连接详情。立即同步 会刷新其架构。](assets/03-connect-a-data-source/connection-list.png)
2. 选择 **新建数据源** 以添加另一个连接。
   ![选择 新建数据源 以添加另一个连接。](assets/03-connect-a-data-source/open-wizard.png)
3. 选择提供商，并在同一表单中输入其连接设置。
   ![选择提供商，并在同一表单中输入其连接设置。](assets/03-connect-a-data-source/choose-provider.png)
4. **编辑** 会重新打开连接表单并填入已保存的值。将已存储的密钥留空即可保留原密钥。
   ![编辑 会重新打开连接表单并填入已保存的值。将已存储的密钥留空即可保留原密钥。](assets/03-connect-a-data-source/edit-source.png)
5. **删除** 会在确认后移除已保存的连接及其已同步的元数据，而不会改动数据库本身。
   ![删除 会在确认后移除已保存的连接及其已同步的元数据，而不会改动数据库本身。](assets/03-connect-a-data-source/delete-source.png)
<!-- /docs:capture -->

## 允许访问本地数据库文件

Kontext 只能读取其托管存储文件夹以及您允许的文件和文件夹中的本地文件。
如果您将 SQLite 或 DuckDB 数据源指向磁盘上的其他位置，表单会报告被阻止的路径，
并提供 **允许访问此文件** 或 **允许访问文件夹**。授予文件权限只会允许访问该数据库；
授予文件夹权限还会允许访问其同级文件。有关完整授权列表及其管理方法，请参阅
[设置与文件访问](15-settings.md)。
