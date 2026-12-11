from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.profile import CandidateProfile
from app.models.user import AccountStatus, User, UserSession
from app.schemas.auth import MessageResponse
from app.schemas.profile import CandidateProfileResponse, CandidateProfileUpdate
from app.services.audit import record_audit_log

router = APIRouter(prefix="/profile", tags=["profile"])


def _get_or_create_profile(db: Session, user: User) -> CandidateProfile:
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not profile:
        profile = CandidateProfile(user_id=user.id, full_name=user.full_name)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


@router.get("", response_model=CandidateProfileResponse)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, current_user)
    return CandidateProfileResponse.model_validate(profile)


@router.put("", response_model=CandidateProfileResponse)
def update_profile(
    payload: CandidateProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, current_user)

    data = payload.model_dump()
    data["workplace_preference"] = payload.workplace_preference.value
    for field, value in data.items():
        setattr(profile, field, value)

    if payload.full_name is not None:
        current_user.full_name = payload.full_name

    record_audit_log(
        db,
        user_id=current_user.id,
        action="profile.update",
        resource_type="candidate_profile",
        resource_id=profile.id,
        details={"workplace_preference": profile.workplace_preference},
    )
    db.commit()
    db.refresh(profile)
    return CandidateProfileResponse.model_validate(profile)


@router.get("/export")
def export_profile_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, current_user)
    record_audit_log(
        db,
        user_id=current_user.id,
        action="profile.export",
        resource_type="candidate_profile",
        resource_id=profile.id,
    )
    db.commit()
    return {
        "user": {
            "id": str(current_user.id),
            "email": current_user.email,
            "full_name": current_user.full_name,
            "role": current_user.role,
            "created_at": current_user.created_at.isoformat(),
        },
        "profile": CandidateProfileResponse.model_validate(profile).model_dump(mode="json"),
    }


@router.delete("/account", response_model=MessageResponse)
def delete_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.account_status = AccountStatus.DELETED.value
    (
        db.query(UserSession)
        .filter(UserSession.user_id == current_user.id, UserSession.is_revoked.is_(False))
        .update({"is_revoked": True})
    )
    record_audit_log(
        db,
        user_id=current_user.id,
        action="user.account_deleted",
        resource_type="user",
        resource_id=current_user.id,
    )
    db.commit()
    return MessageResponse(message="Account deleted successfully")
