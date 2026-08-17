from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from .models import AlertSeverity, BackupStatus, DeviceStatus, TicketPriority, TicketStatus

# ---------------------------------------------------------------------------
# Auth / Users
# ---------------------------------------------------------------------------


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: str


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str
    password: str = Field(min_length=8)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    is_active: bool
    role: RoleOut
    created_at: datetime


class UserRoleUpdate(BaseModel):
    role_name: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------------------------------------------------------------------------
# Tickets
# ---------------------------------------------------------------------------


class CommentCreate(BaseModel):
    body: str = Field(min_length=1)


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    ticket_id: int
    author: UserOut
    body: str
    created_at: datetime


class TicketCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=1)
    priority: TicketPriority = TicketPriority.medium
    category: str | None = None
    asset_id: int | None = None


class TicketUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    category: str | None = None
    assignee_id: int | None = None


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    status: TicketStatus
    priority: TicketPriority
    category: str | None
    requester: UserOut
    assignee: UserOut | None
    asset_id: int | None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None


class TicketListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    status: TicketStatus
    priority: TicketPriority
    category: str | None
    requester_id: int
    assignee_id: int | None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Assets
# ---------------------------------------------------------------------------


class AssetCreate(BaseModel):
    name: str
    category: str
    serial_number: str = ""
    location: str = ""
    assigned_to_id: int | None = None
    status: str = "in_use"


class AssetUpdate(BaseModel):
    name: str | None = None
    category: str | None = None
    serial_number: str | None = None
    location: str | None = None
    assigned_to_id: int | None = None
    status: str | None = None


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    asset_tag: str
    name: str
    category: str
    serial_number: str
    location: str
    assigned_to_id: int | None
    status: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Monitoring: devices & alerts
# ---------------------------------------------------------------------------


class DeviceCreate(BaseModel):
    hostname: str
    ip_address: str = ""
    asset_id: int | None = None


class HeartbeatIn(BaseModel):
    cpu_usage: float = Field(ge=0, le=100)
    memory_usage: float = Field(ge=0, le=100)
    disk_usage: float = Field(ge=0, le=100)


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    hostname: str
    ip_address: str
    status: DeviceStatus
    cpu_usage: float
    memory_usage: float
    disk_usage: float
    last_heartbeat: datetime
    asset_id: int | None


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    device_id: int | None
    severity: AlertSeverity
    message: str
    source: str
    acknowledged: bool
    created_at: datetime


# ---------------------------------------------------------------------------
# Backups
# ---------------------------------------------------------------------------


class BackupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    target: str
    status: BackupStatus
    checksum: str | None
    size_bytes: int | None
    started_at: datetime
    completed_at: datetime | None
    log: str


# ---------------------------------------------------------------------------
# Reports / KPIs
# ---------------------------------------------------------------------------


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    kind: str
    data: str
    generated_at: datetime


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    message: str
    is_read: bool
    created_at: datetime


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int | None
    action: str
    entity: str
    entity_id: int | None
    detail: str
    created_at: datetime


# ---------------------------------------------------------------------------
# AI assistant
# ---------------------------------------------------------------------------


class TicketSummaryOut(BaseModel):
    summary: str
    suggested_fix: str
    confidence: float
    provider: str
