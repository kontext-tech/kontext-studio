"""Public local-account API for profile and model-connection helpers."""

from .model_connections import (
    ModelConnectionValidationError,
    _LocalModelConnectionDB,
    create_model_connection,
    delete_model_connection,
    get_default_model_connection,
    get_model_connection,
    list_model_connections,
    record_model_connection_validation_state,
    resolve_model_connection_credentials,
    update_model_connection,
)
from .profile import (
    UserProfile,
    _LocalProfileDB,
    hash_password,
    is_default_local_profile,
    is_setup_complete,
    read_profile,
    workspace_has_user_content,
    write_profile,
)

__all__ = [
    "ModelConnectionValidationError",
    "UserProfile",
    "_LocalModelConnectionDB",
    "_LocalProfileDB",
    "create_model_connection",
    "delete_model_connection",
    "get_default_model_connection",
    "get_model_connection",
    "hash_password",
    "is_default_local_profile",
    "is_setup_complete",
    "list_model_connections",
    "read_profile",
    "record_model_connection_validation_state",
    "resolve_model_connection_credentials",
    "update_model_connection",
    "workspace_has_user_content",
    "write_profile",
]
