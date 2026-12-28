# ruff: noqa: RUF001
"""Simplified Chinese backend message catalog."""

from __future__ import annotations

TITLES: dict[str, str] = {
    "Bad Request": "错误请求",
    "Conflict": "冲突",
    "Forbidden": "禁止访问",
    "Internal Server Error": "服务器内部错误",
    "Not Found": "未找到",
    "Path Access Denied": "路径访问被拒绝",
    "Service Unavailable": "服务不可用",
    "Unauthorized": "未授权",
}

MESSAGES: dict[str, str] = {
    # Generic
    "An unexpected error occurred.": "发生意外错误。",
    "Not found": "未找到",
    # Authentication / JWT
    "Authentication required": "需要身份验证",
    "API authentication is misconfigured. Please contact administrator.": "API 身份验证配置错误，请联系管理员。",
    "Authentication failed due to an internal error.": "由于内部错误，身份验证失败。",
    "Authorization check failed": "授权检查失败",
    "Invalid authentication context": "无效的身份验证上下文",
    "Invalid or expired token.": "令牌无效或已过期。",
    "Invalid token.": "令牌无效。",
    "Not authenticated.": "未通过身份验证。",
    "Please provide a valid Bearer token in the Authorization header.": "请在 Authorization 请求头中提供有效的 Bearer 令牌。",
    "Token is empty": "令牌为空",
    "Token has expired": "令牌已过期",
    "Invalid token signature": "令牌签名无效",
    "Invalid token issuer": "令牌签发者无效",
    "Invalid token audience": "令牌受众无效",
    "Malformed token": "令牌格式错误",
    "Token validation failed: {exc}": "令牌验证失败：{exc}",
    "Unsupported token version": "不支持的令牌版本",
    "Token missing 'sub' (user ID) claim": "令牌缺少 'sub'（用户 ID）声明",
    # Context / authorization
    "User context required": "需要用户上下文",
    "Project context required": "需要项目上下文",
    "Project context required but not provided": "需要项目上下文但未提供",
    "Project context not loaded": "项目上下文未加载",
    "Project or user context not loaded": "项目或用户上下文未加载",
    "Project features not configured": "项目功能未配置",
    "Required project features not enabled: {features}": "未启用所需的项目功能：{features}",
    "Access denied: Insufficient permissions": "访问被拒绝：权限不足",
    "Access denied: Resource project mismatch": "访问被拒绝：资源项目不匹配",
    "Invalid project_id: must be a UUID": "无效的 project_id：必须是 UUID",
    "Invalid {param_name}: '{value}' is not a valid UUID": "无效的 {param_name}：“{value}”不是有效的 UUID",
    # Paths
    "Path '{path}' is outside the allowed Kontext storage roots.": "路径“{path}”不在允许的 Kontext 存储根目录内。",
    "'{entry}' must be an absolute path.": "“{entry}”必须是绝对路径。",
    "Path '{candidate}' does not exist.": "路径“{candidate}”不存在。",
    "Path '{candidate}' is not a file or folder.": "路径“{candidate}”不是文件或文件夹。",
    "Granting the filesystem root is not allowed.": "不允许授予文件系统根目录。",
    # Files
    "File {file_id} not found": "未找到文件 {file_id}",
    "File {file_id} not found or has no content": "未找到文件 {file_id} 或文件没有内容",
    "File must have a filename": "文件必须包含文件名",
    "At least one file is required": "至少需要一个文件",
    "Range Not Satisfiable: no content at offset {start}": "范围不可满足：偏移量 {start} 处没有内容",
    "Range Not Satisfiable: {start} >= {size}": "范围不可满足：{start} >= {size}",
    # Catalog / knowledge / projects
    "Catalog connection not found.": "未找到目录连接。",
    "Catalog entity not found.": "未找到目录实体。",
    "Model connection not found.": "未找到模型连接。",
    "OKF concept '{concept_id}' not found": "未找到 OKF 概念“{concept_id}”",
    "Upload must be a .tar.gz bundle": "上传内容必须是 .tar.gz 包",
    "Invalid OKF bundle: {exc}": "无效的 OKF 包：{exc}",
    "Project not found.": "未找到项目。",
    "Project {project_id} not found": "未找到项目 {project_id}",
    "Project code '{project_code}' already exists.": "项目代码“{project_code}”已存在。",
    "Project with code '{code}' not found.": "未找到代码为“{code}”的项目。",
    # Chat / uploads
    "Chat session not found": "未找到对话会话",
    "Chat upload preparation not found": "未找到对话上传准备",
    "Failed to start chat upload preparation workflow.": "启动对话上传准备工作流失败。",
    "The upload preparation is missing its internal catalog connection.": "上传准备缺少其内部目录连接。",
    "This upload preparation does not have any ready attached files.": "此上传准备没有任何已就绪的附件文件。",
    "We couldn't resolve any attached tables for this chat.": "无法为此对话解析任何附加表。",
    "We couldn't resolve the prepared attached files for this chat.": "无法为此对话解析已准备的附加文件。",
    "Unable to resolve the internal lakehouse connection.": "无法解析内部数据湖仓连接。",
    # Python environment
    "Preparing the Python environment failed: {exc}": "准备 Python 环境失败：{exc}",
    "Installing Python packages failed: {exc}": "安装 Python 包失败：{exc}",
    "Python execution failed: {exc}": "Python 执行失败：{exc}",
    # Jobs / runs / sessions
    "Run {run_id} not found": "未找到运行 {run_id}",
    "Session {session_id} not found": "未找到会话 {session_id}",
    "Log message cannot be empty": "日志消息不能为空",
    "Job run storage is temporarily unavailable: {exc}": "任务运行存储暂时不可用：{exc}",
    "Job run {run_id} not found": "未找到任务运行 {run_id}",
    "Job type {job_type} not found": "未找到任务类型 {job_type}",
    "Progress must be between 0 and 100, got {progress}": "进度必须介于 0 到 100 之间，当前为 {progress}",
}
