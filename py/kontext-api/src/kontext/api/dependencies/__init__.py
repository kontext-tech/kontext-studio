"""
FastAPI dependencies for the Kontext API.
"""

from .auth import (
    AccessScope,
    AuthContext,
    create_auth_dependency,
    get_auth_context,
    get_project_name,
    get_user_id,
    require_project_authorization,
)
from .params import (
    BLOCK_ID_PATH,
    CHAT_SESSION_ID_PATH,
    CONNECTION_ID_PATH,
    ENTITY_ID_PATH,
    FILE_ID_PATH,
    FILTER_QUERY,
    JOB_TYPE_PATH,
    MY_OWNED_ONLY_QUERY,
    PAGE_INDEX_QUERY,
    PAGE_SIZE_QUERY,
    PROJECT_CODE_PATH,
    PROJECT_ID_PATH,
    PROJECT_ID_QUERY,
    RUN_ID_PATH,
    SESSION_ID_PATH,
)
from .site_features import require_site_feature
from .utils import (
    extract_path_param,
    get_client_ip,
)

__all__ = [
    "BLOCK_ID_PATH",
    "CHAT_SESSION_ID_PATH",
    "CONNECTION_ID_PATH",
    "ENTITY_ID_PATH",
    "FILE_ID_PATH",
    "FILTER_QUERY",
    "JOB_TYPE_PATH",
    "MY_OWNED_ONLY_QUERY",
    "PAGE_INDEX_QUERY",
    "PAGE_SIZE_QUERY",
    "PROJECT_CODE_PATH",
    "PROJECT_ID_PATH",
    "PROJECT_ID_QUERY",
    "RUN_ID_PATH",
    "SESSION_ID_PATH",
    "AccessScope",
    "AuthContext",
    "create_auth_dependency",
    "extract_path_param",
    "get_auth_context",
    "get_client_ip",
    "get_project_name",
    "get_user_id",
    "require_project_authorization",
    "require_site_feature",
]
