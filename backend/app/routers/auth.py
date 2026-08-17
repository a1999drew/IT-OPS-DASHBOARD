from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_audit
from ..database import get_db
from ..deps import get_current_user
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=schemas.UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    """Self-service signup. New accounts always land in the 'employee' role;
    an admin can promote them afterwards via PATCH /api/users/{id}/role."""
    if db.query(models.User).filter(models.User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    employee_role = db.query(models.Role).filter(models.Role.name == "employee").first()
    if not employee_role:
        raise HTTPException(status_code=500, detail="Roles are not seeded. Run app/seed.py first.")

    user = models.User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role_id=employee_role.id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    record_audit(db, user_id=user.id, action="CREATE", entity="user", entity_id=user.id,
                 detail=f"Self-registered as employee ({user.email})")
    return user


@router.post("/login", response_model=schemas.Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account has been deactivated")

    token = create_access_token(subject=str(user.id), extra_claims={"role": user.role_name})
    record_audit(db, user_id=user.id, action="LOGIN", entity="user", entity_id=user.id, detail="")
    return schemas.Token(access_token=token, user=user)


@router.get("/me", response_model=schemas.UserOut)
def me(current_user: models.User = Depends(get_current_user)):
    return current_user
