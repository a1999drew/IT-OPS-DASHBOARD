from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_audit
from ..database import get_db
from ..deps import get_current_user, require_roles

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/roles")
def list_roles(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Read-only view of the roles/permissions/role_permissions tables so the
    Admin UI can show, e.g., 'technician has: ticket:update:any, asset:create...'
    instead of RBAC being an invisible implementation detail."""
    roles = db.query(models.Role).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "description": r.description,
            "permissions": sorted(p.code for p in r.permissions),
        }
        for r in roles
    ]


@router.get("", response_model=list[schemas.UserOut])
def list_users(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin", "manager", "technician")),
):
    return db.query(models.User).order_by(models.User.full_name).all()


@router.patch("/{user_id}/role", response_model=schemas.UserOut)
def change_role(
    user_id: int,
    payload: schemas.UserRoleUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin")),
):
    user = db.get(models.User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    role = db.query(models.Role).filter(models.Role.name == payload.role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail=f"Unknown role '{payload.role_name}'")

    old_role = user.role_name
    user.role_id = role.id
    db.commit()
    db.refresh(user)
    record_audit(
        db, user_id=current_user.id, action="UPDATE", entity="user", entity_id=user.id,
        detail=f"Role changed from {old_role} to {role.name}",
    )
    return user


@router.patch("/{user_id}/deactivate", response_model=schemas.UserOut)
def deactivate_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin")),
):
    user = db.get(models.User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    db.commit()
    db.refresh(user)
    record_audit(db, user_id=current_user.id, action="UPDATE", entity="user",
                 entity_id=user.id, detail="Deactivated")
    return user
