/**
 * Page registry for the user guide.
 *
 * `slug` is the page filename without the extension and is the stable identity
 * of a page: retitling a page never changes its slug, so links and image
 * directories survive.
 *
 * `status` gates artefact checks. A `draft` page is registered but has no
 * screenshots yet, which keeps the bootstrap tree green while the capture
 * harness is filled in. `pnpm docs:check --strict` treats drafts as failures and
 * is the mode CI uses once every page is captured.
 *
 * `flow` names the journey that makes this page reachable from the narrative.
 * Routes on a page with no flow are only documented as isolated reference
 * screens.
 *
 * `group` is the navigation group the page belongs to. It orders the guide
 * index and the published site sidebar. On the docs site, Starlight supplies
 * previous/next pagination, so pages do not carry their own "Next steps" links.
 *
 * `translations` is optional localized metadata keyed by BCP-47 language tag
 * (for example `"zh-CN"`). Groups map to a translated label; pages map to
 * `{ title, summary }`. Localized user-guide pages live under
 * `docs/<locale>/user-guide/` and fall back to English when absent.
 */
export const pageGroups = [
   {
      id: "get-started",
      label: "Get started",
      translations: { "zh-CN": "入门" }
   },
   {
      id: "data",
      label: "Data",
      translations: { "zh-CN": "数据" }
   },
   {
      id: "notebooks",
      label: "Notebooks",
      translations: { "zh-CN": "笔记本" }
   },
   {
      id: "agents",
      label: "Chat and models",
      translations: { "zh-CN": "对话与模型" }
   },
   {
      id: "workspace",
      label: "Workspace settings",
      translations: { "zh-CN": "工作区设置" }
   }
];

export const pages = [
   {
      slug: "01-install-and-start",
      title: "Install and start Kontext Studio",
      translations: {
         "zh-CN": {
            title: "安装并启动 Kontext Studio",
            summary:
               "安装已发布的安装包，启动本地服务器，并创建本地个人资料。"
         }
      },
      group: "get-started",
      order: 1,
      status: "published",
      summary:
         "Install the released wheel, start the local server, and create your local profile.",
      routes: ["LOCAL_SETUP"],
      flow: "first-run"
   },
   {
      slug: "16-desktop-app",
      title: "Use the desktop app",
      translations: {
         "zh-CN": {
            title: "使用桌面应用",
            summary:
               "下载、安装并更新自带 Python 运行时的桌面应用。"
         }
      },
      group: "get-started",
      order: 16,
      status: "published",
      summary:
         "Download, install, and update the desktop app with a bundled Python runtime.",
      routes: []
   },
   {
      slug: "02-create-a-project",
      title: "Open or create a project",
      translations: {
         "zh-CN": {
            title: "打开或创建项目",
            summary:
               "项目用于存放数据源、文件、对话和设置。"
         }
      },
      group: "get-started",
      order: 2,
      status: "published",
      summary: "Projects hold data sources, files, chats, and settings.",
      routes: ["HOME"],
      flow: "first-project"
   },
   {
      slug: "03-connect-a-data-source",
      title: "Connect a data source",
      translations: {
         "zh-CN": {
            title: "连接数据源",
            summary:
               "连接外部数据库或查看默认数据湖仓。"
         }
      },
      group: "data",
      order: 3,
      status: "published",
      summary: "Connect an external database or inspect the default lakehouse.",
      routes: ["PROJECT_CATALOGS"],
      flow: "first-data-source"
   },
   {
      slug: "04-browse-and-open-files",
      title: "Browse and manage files",
      translations: {
         "zh-CN": {
            title: "浏览和管理文件",
            summary:
               "上传、整理、搜索并打开项目文件。"
         }
      },
      group: "data",
      order: 4,
      status: "published",
      summary: "Upload, organize, search, and open project files.",
      routes: ["PROJECT_FILES", "PROJECT_FILE_DETAIL"],
      flow: "first-data-source"
   },
   {
      slug: "05-work-with-notebooks",
      title: "Work with notebooks",
      translations: {
         "zh-CN": {
            title: "使用笔记本",
            summary:
               "在同一文档中使用文本、表格、SQL、代码、图表、图示和图片块。"
         }
      },
      group: "notebooks",
      order: 5,
      status: "published",
      summary:
         "Use text, table, SQL, code, chart, diagram, and image blocks in one document.",
      routes: ["PROJECT_NOTEBOOK_DETAIL", "PROJECT_FILE_DETAIL"],
      flow: "notebook-basics"
   },
   {
      slug: "06-chart-results",
      title: "Chart query results",
      translations: {
         "zh-CN": {
            title: "为查询结果制作图表",
            summary:
               "选择图表类型，数据和配置会保存在文档中。"
         }
      },
      group: "notebooks",
      order: 6,
      status: "published",
      summary: "Chart types, with the data and configuration saved in the document.",
      routes: ["PROJECT_FILE_DETAIL"],
      flow: "notebook-charts"
   },
   {
      slug: "07-python-and-data-frames",
      title: "Python and data frames",
      translations: {
         "zh-CN": {
            title: "Python 与数据帧",
            summary:
               "运行 Python 代码块，并使用 kontext.load_data 加载 SQL 结果，无需重新查询。"
         }
      },
      group: "notebooks",
      order: 7,
      status: "published",
      summary:
         "Run Python blocks and load SQL results with kontext.load_data, without re-querying.",
      routes: ["PROJECT_NOTEBOOK_DETAIL"],
      flow: "notebook-python"
   },
   {
      slug: "08-chat-with-an-agent",
      title: "Chat with an agent",
      translations: {
         "zh-CN": {
            title: "与智能体对话",
            summary:
               "开始对话并重新查看之前的会话。"
         }
      },
      group: "agents",
      order: 8,
      status: "published",
      summary: "Start a conversation and revisit previous sessions.",
      routes: ["PROJECT", "PROJECT_CHAT_SESSIONS", "PROJECT_CHAT_SESSION_DETAIL"],
      flow: "agent-chat"
   },
   {
      slug: "09-ground-an-agent-in-knowledge",
      title: "Ground an agent in knowledge",
      translations: {
         "zh-CN": {
            title: "用知识支撑智能体",
            summary:
               "整理分析师引用的业务定义，包括智能体在对话中保存的概念。"
         }
      },
      group: "agents",
      order: 9,
      status: "published",
      summary:
         "Curate the business definitions the analyst cites, including concepts agents save during chat.",
      routes: ["PROJECT_KNOWLEDGE", "PROJECT_KNOWLEDGE_DETAIL"],
      flow: "knowledge"
   },
   {
      slug: "10-connect-a-model-provider",
      title: "Connect an AI model",
      translations: {
         "zh-CN": {
            title: "连接 AI 模型",
            summary:
               "添加本地或云端模型并选择默认模型。"
         }
      },
      group: "agents",
      order: 10,
      status: "published",
      summary: "Add a local or cloud model and choose the default.",
      routes: ["USER_MODEL_CONNECTIONS"],
      flow: "model-provider"
   },
   {
      slug: "12-python-environment",
      title: "Python environment",
      translations: {
         "zh-CN": {
            title: "Python 环境",
            summary:
               "检查用于执行笔记本和对话 Python 代码块的运行时，并进行准备。"
         }
      },
      group: "workspace",
      order: 12,
      status: "published",
      summary:
         "Inspect the runtime that executes notebook and chat Python blocks, and prepare it.",
      routes: ["USER_PYTHON_ENVIRONMENT"],
      flow: "workspace-settings"
   },
   {
      slug: "13-project-settings",
      title: "Project settings",
      translations: {
         "zh-CN": {
            title: "项目设置",
            summary:
               "编辑项目名称和描述。"
         }
      },
      group: "workspace",
      order: 13,
      status: "published",
      summary: "Edit the project name and description.",
      routes: [],
      flow: "workspace-settings"
   },
   {
      slug: "15-settings",
      title: "Settings and file access",
      translations: {
         "zh-CN": {
            title: "设置与文件访问",
            summary:
               "选择主题和语言，管理 AI 模型和 Python 运行时，并控制文件访问。"
         }
      },
      group: "workspace",
      order: 15,
      status: "published",
      summary:
         "Choose the theme and language, manage AI models and the Python runtime, and control file access.",
      routes: [
         "USER_SETTINGS",
         "USER_SETTINGS_APPEARANCE",
         "USER_SETTINGS_FILE_ACCESS"
      ],
      flow: "workspace-settings"
   },
   {
      slug: "14-jobs",
      title: "Jobs and run details",
      translations: {
         "zh-CN": {
            title: "任务与运行详情",
            summary:
               "查看笔记本和对话中的后台运行详情、参数、日志和耗时。"
         }
      },
      group: "workspace",
      order: 14,
      status: "published",
      summary:
         "Inspect background run details, parameters, logs, and timing from notebooks and chat.",
      routes: [],
      flow: "workspace-settings"
   },
];
