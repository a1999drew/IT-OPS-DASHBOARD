from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import notify, record_audit
from ..database import get_db
from ..deps import get_current_user, require_roles
from ..utils import utcnow

router = APIRouter(prefix="/api/tickets", tags=["tickets"])

STAFF_ROLES = ("admin", "manager", "technician")


@router.get("", response_model=list[schemas.TicketListItem])
def list_tickets(
    status: models.TicketStatus | None = None,
    priority: models.TicketPriority | None = None,
    category: str | None = None,
    assignee_id: int | None = None,
    q: str | None = Query(None, description="Search title & description"),
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Ticket lifecycle: list with filters. Employees only ever see their own
    tickets; staff (technician/manager/admin) see every ticket — this is the
    RBAC boundary for the Helpdesk module."""
    query = db.query(models.Ticket)

    if current_user.role_name not in STAFF_ROLES:
        query = query.filter(models.Ticket.requester_id == current_user.id)

    if status:
        query = query.filter(models.Ticket.status == status)
    if priority:
        query = query.filter(models.Ticket.priority == priority)
    if category:
        query = query.filter(models.Ticket.category == category)
    if assignee_id:
        query = query.filter(models.Ticket.assignee_id == assignee_id)
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(models.Ticket.title.ilike(like), models.Ticket.description.ilike(like))
        )

    return (
        query.order_by(models.Ticket.created_at.desc()).offset(skip).limit(min(limit, 200)).all()
    )


@router.post("", response_model=schemas.TicketOut, status_code=201)
def create_ticket(
    payload: schemas.TicketCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    ticket = models.Ticket(
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        category=payload.category,
        asset_id=payload.asset_id,
        requester_id=current_user.id,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    record_audit(db, user_id=current_user.id, action="CREATE", entity="ticket",
                 entity_id=ticket.id, detail=ticket.title)
    return ticket


def _get_ticket_or_404(db: Session, ticket_id: int) -> models.Ticket:
    ticket = db.get(models.Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


def _assert_can_view(ticket: models.Ticket, user: models.User):
    if user.role_name not in STAFF_ROLES and ticket.requester_id != user.id:
        raise HTTPException(status_code=403, detail="You can only view your own tickets")


@router.get("/{ticket_id}", response_model=schemas.TicketOut)
def get_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    ticket = _get_ticket_or_404(db, ticket_id)
    _assert_can_view(ticket, current_user)
    return ticket


@router.patch("/{ticket_id}", response_model=schemas.TicketOut)
def update_ticket(
    ticket_id: int,
    payload: schemas.TicketUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    ticket = _get_ticket_or_404(db, ticket_id)
    _assert_can_view(ticket, current_user)

    is_staff = current_user.role_name in STAFF_ROLES
    changes = payload.model_dump(exclude_unset=True)

    # Requesters may only edit the title/description of their own still-open ticket.
    if not is_staff:
        forbidden = set(changes) - {"title", "description"}
        if forbidden:
            raise HTTPException(
                status_code=403,
                detail=f"Only staff can change: {', '.join(sorted(forbidden))}",
            )
        if ticket.status != models.TicketStatus.open:
            raise HTTPException(status_code=403, detail="Ticket is no longer open for editing")

    for field, value in changes.items():
        setattr(ticket, field, value)

    if changes.get("status") in (models.TicketStatus.resolved, models.TicketStatus.closed):
        ticket.resolved_at = utcnow()

    db.commit()
    db.refresh(ticket)
    record_audit(db, user_id=current_user.id, action="UPDATE", entity="ticket",
                 entity_id=ticket.id, detail=str(changes))

    if "status" in changes:
        notify(db, user_id=ticket.requester_id,
               message=f"Ticket #{ticket.id} '{ticket.title}' is now {ticket.status.value}")
    if "assignee_id" in changes and ticket.assignee_id:
        notify(db, user_id=ticket.assignee_id,
               message=f"You were assigned ticket #{ticket.id}: '{ticket.title}'")

    return ticket


@router.delete("/{ticket_id}", status_code=204)
def delete_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin")),
):
    ticket = _get_ticket_or_404(db, ticket_id)
    db.delete(ticket)
    db.commit()
    record_audit(db, user_id=current_user.id, action="DELETE", entity="ticket",
                 entity_id=ticket_id, detail=ticket.title)


@router.get("/{ticket_id}/comments", response_model=list[schemas.CommentOut])
def list_comments(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    ticket = _get_ticket_or_404(db, ticket_id)
    _assert_can_view(ticket, current_user)
    return (
        db.query(models.Comment)
        .filter(models.Comment.ticket_id == ticket_id)
        .order_by(models.Comment.created_at)
        .all()
    )


@router.post("/{ticket_id}/comments", response_model=schemas.CommentOut, status_code=201)
def add_comment(
    ticket_id: int,
    payload: schemas.CommentCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    ticket = _get_ticket_or_404(db, ticket_id)
    _assert_can_view(ticket, current_user)

    comment = models.Comment(ticket_id=ticket_id, author_id=current_user.id, body=payload.body)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    record_audit(db, user_id=current_user.id, action="CREATE", entity="comment",
                 entity_id=comment.id, detail=f"On ticket #{ticket_id}")

    # Notify the other party in the conversation.
    other_id = (
        ticket.assignee_id if current_user.id == ticket.requester_id else ticket.requester_id
    )
    if other_id and other_id != current_user.id:
        notify(db, user_id=other_id, message=f"New comment on ticket #{ticket.id}: '{ticket.title}'")

    return comment


@router.post("/{ticket_id}/assign", response_model=schemas.TicketOut)
def assign_ticket(
    ticket_id: int,
    assignee_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles(*STAFF_ROLES)),
):
    ticket = _get_ticket_or_404(db, ticket_id)
    assignee = db.get(models.User, assignee_id)
    if not assignee or assignee.role_name not in STAFF_ROLES:
        raise HTTPException(status_code=400, detail="Assignee must be a technician, manager, or admin")

    ticket.assignee_id = assignee_id
    if ticket.status == models.TicketStatus.open:
        ticket.status = models.TicketStatus.in_progress
    db.commit()
    db.refresh(ticket)
    record_audit(db, user_id=current_user.id, action="UPDATE", entity="ticket",
                 entity_id=ticket.id, detail=f"Assigned to user {assignee_id}")
    notify(db, user_id=assignee_id, message=f"You were assigned ticket #{ticket.id}: '{ticket.title}'")
    return ticket
