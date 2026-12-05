"""User profile endpoints: GET/PATCH /api/v1/me."""

import logging

from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import get_current_user
from app.repositories import users as users_repo
from app.schemas.profile import UpdateProfileRequest, UserProfile

logger = logging.getLogger("dahjanji.profile")

router = APIRouter(prefix="/me", tags=["profile"])


@router.get("", response_model=UserProfile)
def get_me(user_id: str = Depends(get_current_user)) -> UserProfile:
    row = users_repo.get_user_by_id(user_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return UserProfile.model_validate({name: row.get(name) for name in users_repo.PROFILE_FIELDS})


@router.patch("", response_model=UserProfile)
def patch_me(body: UpdateProfileRequest, user_id: str = Depends(get_current_user)) -> UserProfile:
    updates = body.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=422, detail="No profile fields to update.")
    updated = users_repo.update_user_profile(user_id, updates)
    if updated is None:
        raise HTTPException(status_code=404, detail="Profile not found.")
    logger.info("profile_updated user_id=%s fields=%s", user_id, sorted(updates))
    return UserProfile.model_validate(
        {name: updated.get(name) for name in users_repo.PROFILE_FIELDS}
    )
