"""Local profile endpoints used by Kontext local mode."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from kontext.account import UserProfile
from kontext.schema import UserWithRolesModel

from ..dependencies.local_auth import get_current_user, profile_to_model

router = APIRouter(prefix="/host/account", tags=["Account"])

_CURRENT_USER_DEP = Depends(get_current_user)


@router.get("/info")
def account_info(
    current_user: UserProfile = _CURRENT_USER_DEP,
) -> UserWithRolesModel:
    return profile_to_model(current_user)
