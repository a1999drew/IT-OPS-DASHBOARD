from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..ai_provider import summarize_ticket
from ..database import get_db
from ..deps import require_roles

router = APIRouter(prefix="/api/ai", tags=["ai-assistant"])


@router.post("/tickets/{ticket_id}/summarize", response_model=schemas.TicketSummaryOut)
def summarize(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin", "technician", "manager")),
):
    ticket = db.get(models.Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    comment_bodies = [c.body for c in ticket.comments]
    summary, fix, confidence, provider = summarize_ticket(
        ticket.title, ticket.description, comment_bodies
    )
    return schemas.TicketSummaryOut(
        summary=summary, suggested_fix=fix, confidence=confidence, provider=provider
    )
