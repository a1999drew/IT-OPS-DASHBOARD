import io

import qrcode
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_audit
from ..database import get_db
from ..deps import get_current_user, require_roles

router = APIRouter(prefix="/api/assets", tags=["assets"])

MANAGE_ROLES = ("admin", "technician")


@router.get("", response_model=list[schemas.AssetOut])
def list_assets(
    category: str | None = None,
    status: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    query = db.query(models.Asset)
    if category:
        query = query.filter(models.Asset.category == category)
    if status:
        query = query.filter(models.Asset.status == status)
    if q:
        query = query.filter(models.Asset.name.ilike(f"%{q}%"))
    return query.order_by(models.Asset.id.desc()).all()


@router.post("", response_model=schemas.AssetOut, status_code=201)
def create_asset(
    payload: schemas.AssetCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles(*MANAGE_ROLES)),
):
    asset = models.Asset(**payload.model_dump())
    db.add(asset)
    db.commit()
    db.refresh(asset)

    # Asset tag is generated from the row id so it's guaranteed unique and is
    # the value encoded into the printable QR sticker (see /qrcode below).
    asset.asset_tag = f"AST-{asset.id:05d}"
    db.commit()
    db.refresh(asset)

    record_audit(db, user_id=current_user.id, action="CREATE", entity="asset",
                 entity_id=asset.id, detail=asset.name)
    return asset


def _get_asset_or_404(db: Session, asset_id: int) -> models.Asset:
    asset = db.get(models.Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    return asset


@router.get("/{asset_id}", response_model=schemas.AssetOut)
def get_asset(
    asset_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)
):
    return _get_asset_or_404(db, asset_id)


@router.patch("/{asset_id}", response_model=schemas.AssetOut)
def update_asset(
    asset_id: int,
    payload: schemas.AssetUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles(*MANAGE_ROLES)),
):
    asset = _get_asset_or_404(db, asset_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(asset, field, value)
    db.commit()
    db.refresh(asset)
    record_audit(db, user_id=current_user.id, action="UPDATE", entity="asset",
                 entity_id=asset.id, detail=str(payload.model_dump(exclude_unset=True)))
    return asset


@router.delete("/{asset_id}", status_code=204)
def delete_asset(
    asset_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin")),
):
    asset = _get_asset_or_404(db, asset_id)
    db.delete(asset)
    db.commit()
    record_audit(db, user_id=current_user.id, action="DELETE", entity="asset",
                 entity_id=asset_id, detail=asset.name)


@router.get("/{asset_id}/qrcode")
def get_asset_qrcode(
    asset_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)
):
    """Renders a scannable QR sticker encoding the asset tag — this is the
    'QR tagging' feature from the Asset Inventory module. Point a phone
    camera at the printed sticker and it resolves straight to the tag."""
    asset = _get_asset_or_404(db, asset_id)
    img = qrcode.make(f"itops-asset:{asset.asset_tag}")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")
