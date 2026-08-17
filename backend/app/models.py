import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
)
from sqlalchemy.orm import relationship

from .database import Base
from .utils import utcnow


class TicketStatus(str, enum.Enum):
    open = "open"
    in_progress = "in_progress"
    resolved = "resolved"
    closed = "closed"


class TicketPriority(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class DeviceStatus(str, enum.Enum):
    online = "online"
    offline = "offline"
    degraded = "degraded"


class AlertSeverity(str, enum.Enum):
    info = "info"
    warning = "warning"
    critical = "critical"


class BackupStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    success = "success"
    failed = "failed"


# --- RBAC: roles <-> permissions is a many-to-many join table -------------
role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", Integer, ForeignKey("roles.id"), primary_key=True),
    Column("permission_id", Integer, ForeignKey("permissions.id"), primary_key=True),
)


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True, nullable=False, index=True)
    description = Column(String(255), default="")

    users = relationship("User", back_populates="role")
    permissions = relationship("Permission", secondary=role_permissions, back_populates="roles")


class Permission(Base):
    __tablename__ = "permissions"

    id = Column(Integer, primary_key=True)
    code = Column(String(100), unique=True, nullable=False)  # e.g. "ticket:delete"
    description = Column(String(255), default="")

    roles = relationship("Role", secondary=role_permissions, back_populates="permissions")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)

    role = relationship("Role", back_populates="users")
    tickets_created = relationship(
        "Ticket", back_populates="requester", foreign_keys="Ticket.requester_id"
    )
    tickets_assigned = relationship(
        "Ticket", back_populates="assignee", foreign_keys="Ticket.assignee_id"
    )
    comments = relationship("Comment", back_populates="author")
    notifications = relationship("Notification", back_populates="user")

    @property
    def role_name(self) -> str:
        return self.role.name if self.role else ""


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    status = Column(Enum(TicketStatus), default=TicketStatus.open, index=True)
    priority = Column(Enum(TicketPriority), default=TicketPriority.medium, index=True)
    category = Column(String(100), nullable=True, index=True)
    requester_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    assignee_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True)
    created_at = Column(DateTime, default=utcnow, index=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)
    resolved_at = Column(DateTime, nullable=True)

    requester = relationship("User", back_populates="tickets_created", foreign_keys=[requester_id])
    assignee = relationship("User", back_populates="tickets_assigned", foreign_keys=[assignee_id])
    asset = relationship("Asset", back_populates="tickets")
    comments = relationship("Comment", back_populates="ticket", cascade="all, delete-orphan")


class Comment(Base):
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    body = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)

    ticket = relationship("Ticket", back_populates="comments")
    author = relationship("User", back_populates="comments")


class Asset(Base):
    __tablename__ = "assets"

    id = Column(Integer, primary_key=True)
    asset_tag = Column(String(64), unique=True, index=True)
    name = Column(String(255), nullable=False)
    category = Column(String(100), index=True)  # laptop, server, printer, network...
    serial_number = Column(String(255), default="")
    location = Column(String(255), default="")
    assigned_to_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    status = Column(String(50), default="in_use", index=True)  # in_use, in_storage, retired
    purchase_date = Column(DateTime, nullable=True)
    warranty_expiry = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    assigned_to = relationship("User")
    tickets = relationship("Ticket", back_populates="asset")
    device = relationship("Device", back_populates="asset", uselist=False)


class Device(Base):
    __tablename__ = "devices"

    id = Column(Integer, primary_key=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), unique=True, nullable=True)
    hostname = Column(String(255), nullable=False)
    ip_address = Column(String(64), default="")
    status = Column(Enum(DeviceStatus), default=DeviceStatus.online, index=True)
    cpu_usage = Column(Float, default=0.0)
    memory_usage = Column(Float, default=0.0)
    disk_usage = Column(Float, default=0.0)
    last_heartbeat = Column(DateTime, default=utcnow)

    asset = relationship("Asset", back_populates="device")
    alerts = relationship("Alert", back_populates="device", cascade="all, delete-orphan")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=True)
    severity = Column(Enum(AlertSeverity), default=AlertSeverity.warning, index=True)
    message = Column(Text, nullable=False)
    source = Column(String(100), default="monitoring")  # monitoring | log-analysis
    acknowledged = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=utcnow)

    device = relationship("Device", back_populates="alerts")


class Backup(Base):
    __tablename__ = "backups"

    id = Column(Integer, primary_key=True)
    target = Column(String(255), default="database")
    status = Column(Enum(BackupStatus), default=BackupStatus.pending, index=True)
    checksum = Column(String(128), nullable=True)
    size_bytes = Column(Integer, nullable=True)
    started_at = Column(DateTime, default=utcnow)
    completed_at = Column(DateTime, nullable=True)
    log = Column(Text, default="")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True)
    title = Column(String(255), nullable=False)
    kind = Column(String(100), index=True)  # kpi-snapshot | log-analysis | backup-summary
    data = Column(Text, nullable=False)  # JSON-serialised payload
    generated_at = Column(DateTime, default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", back_populates="notifications")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String(50), index=True)  # CREATE | UPDATE | DELETE | LOGIN
    entity = Column(String(100), index=True)
    entity_id = Column(Integer, nullable=True)
    detail = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow, index=True)
