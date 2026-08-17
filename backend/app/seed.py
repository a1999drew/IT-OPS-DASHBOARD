"""
Populates roles, permissions, one account per role, and enough sample
tickets/assets/devices that the dashboard has something to show the first
time it boots.

Run with:  python -m app.seed
Safe to re-run: it no-ops on anything that already exists.
"""
from datetime import timedelta

from .database import Base, SessionLocal, engine
from . import models
from .security import hash_password
from .utils import utcnow

ROLE_PERMISSIONS = {
    "admin": [
        "ticket:create", "ticket:read:all", "ticket:update:any", "ticket:delete", "ticket:assign",
        "asset:create", "asset:read", "asset:update", "asset:delete",
        "device:manage", "device:read",
        "backup:trigger", "backup:read",
        "report:read", "report:generate",
        "user:manage", "audit:read",
    ],
    "technician": [
        "ticket:create", "ticket:read:all", "ticket:update:any", "ticket:assign",
        "asset:create", "asset:read", "asset:update",
        "device:manage", "device:read",
        "backup:trigger", "backup:read",
        "report:read",
    ],
    "manager": [
        "ticket:read:all", "ticket:assign",
        "asset:read", "device:read", "backup:read",
        "report:read", "report:generate",
    ],
    "employee": [
        "ticket:create", "ticket:read:own", "ticket:update:own",
        "asset:read",
    ],
}

ROLE_DESCRIPTIONS = {
    "admin": "Full system access: users, RBAC, all modules.",
    "technician": "Works tickets and assets, manages devices and backups.",
    "manager": "Read-only operational oversight plus reporting and ticket assignment.",
    "employee": "Submits and tracks their own tickets.",
}

DEMO_PASSWORD = "ChangeMe123!"  # noqa: S105 - seed/demo data only, not a real secret


def _get_or_create_permission(db, code: str) -> models.Permission:
    perm = db.query(models.Permission).filter(models.Permission.code == code).first()
    if not perm:
        perm = models.Permission(code=code, description=code.replace(":", " ").replace("_", " "))
        db.add(perm)
        db.flush()
    return perm


def seed_roles_and_permissions(db) -> dict[str, models.Role]:
    roles = {}
    for role_name, perm_codes in ROLE_PERMISSIONS.items():
        role = db.query(models.Role).filter(models.Role.name == role_name).first()
        if not role:
            role = models.Role(name=role_name, description=ROLE_DESCRIPTIONS[role_name])
            db.add(role)
            db.flush()
        role.permissions = [_get_or_create_permission(db, code) for code in perm_codes]
        roles[role_name] = role
    db.commit()
    return roles


def seed_users(db, roles: dict[str, models.Role]) -> dict[str, models.User]:
    users = {}
    defaults = [
        ("admin@itops-dashboard.com", "Ada Admin", "admin"),
        ("tech@itops-dashboard.com", "Tom Technician", "technician"),
        ("manager@itops-dashboard.com", "Mona Manager", "manager"),
        ("employee@itops-dashboard.com", "Eli Employee", "employee"),
    ]
    for email, name, role_name in defaults:
        user = db.query(models.User).filter(models.User.email == email).first()
        if not user:
            user = models.User(
                email=email,
                full_name=name,
                hashed_password=hash_password(DEMO_PASSWORD),
                role_id=roles[role_name].id,
            )
            db.add(user)
            db.flush()
        users[role_name] = user
    db.commit()
    return users


def seed_demo_data(db, users: dict[str, models.User]) -> None:
    if db.query(models.Asset).count() > 0:
        return  # already seeded

    laptop = models.Asset(
        name="Dell Latitude 5440", category="laptop", serial_number="SN-88213",
        location="HQ - 3rd Floor", assigned_to_id=users["employee"].id, status="in_use",
    )
    server = models.Asset(
        name="App Server 01", category="server", serial_number="SN-10021",
        location="Datacenter Rack A3", status="in_use",
    )
    printer = models.Asset(
        name="HP LaserJet M404", category="printer", serial_number="SN-55310",
        location="HQ - 2nd Floor", status="in_use",
    )
    db.add_all([laptop, server, printer])
    db.commit()
    for asset in (laptop, server, printer):
        db.refresh(asset)
        asset.asset_tag = f"AST-{asset.id:05d}"
    db.commit()

    app_server_device = models.Device(
        asset_id=server.id, hostname="app-server-01", ip_address="10.0.4.12",
        status=models.DeviceStatus.online, cpu_usage=42.0, memory_usage=61.0, disk_usage=55.0,
    )
    db_server_device = models.Device(
        hostname="db-server-01", ip_address="10.0.4.13",
        status=models.DeviceStatus.degraded, cpu_usage=91.0, memory_usage=88.0, disk_usage=72.0,
    )
    edge_router = models.Device(
        hostname="edge-router-01", ip_address="10.0.0.1",
        status=models.DeviceStatus.offline, cpu_usage=0.0, memory_usage=0.0, disk_usage=0.0,
        last_heartbeat=utcnow() - timedelta(hours=6),
    )
    db.add_all([app_server_device, db_server_device, edge_router])
    db.commit()

    db.add(models.Alert(
        device_id=db_server_device.id, severity=models.AlertSeverity.critical,
        message="db-server-01: CPU at 91%, memory at 88%", source="monitoring",
    ))
    db.add(models.Alert(
        device_id=edge_router.id, severity=models.AlertSeverity.critical,
        message="edge-router-01 stopped responding to heartbeats", source="monitoring",
    ))
    db.commit()

    t1 = models.Ticket(
        title="Cannot log in to VPN after password reset",
        description=(
            "I reset my password yesterday following the email instructions. Now the VPN "
            "client rejects my credentials with 'authentication failed'. I can log into email "
            "fine with the new password, just not the VPN."
        ),
        priority=models.TicketPriority.high, category="network",
        requester_id=users["employee"].id, assignee_id=users["technician"].id,
        status=models.TicketStatus.in_progress,
    )
    t2 = models.Ticket(
        title="Laptop running very slow since this morning",
        description=(
            "My laptop has been extremely slow since I turned it on this morning. Chrome takes "
            "over a minute to open and the fan is running constantly. It was fine yesterday."
        ),
        priority=models.TicketPriority.medium, category="hardware",
        requester_id=users["employee"].id, asset_id=laptop.id,
    )
    t3 = models.Ticket(
        title="Printer on 2nd floor jamming repeatedly",
        description="The HP LaserJet on the 2nd floor jams on almost every print job today.",
        priority=models.TicketPriority.low, category="hardware",
        requester_id=users["manager"].id, asset_id=printer.id,
        status=models.TicketStatus.resolved,
        created_at=utcnow() - timedelta(days=1),
        resolved_at=utcnow() - timedelta(hours=2),
    )
    db.add_all([t1, t2, t3])
    db.commit()
    db.refresh(t1)

    db.add(models.Comment(
        ticket_id=t1.id, author_id=users["technician"].id,
        body="Looking into it now — checking the RADIUS server logs for your account.",
    ))
    db.commit()

    db.add(models.Notification(
        user_id=users["employee"].id,
        message=f"Ticket #{t1.id} '{t1.title}' is now in_progress",
    ))
    db.commit()


def run() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        roles = seed_roles_and_permissions(db)
        users = seed_users(db, roles)
        seed_demo_data(db, users)
        print("Seed complete. Demo accounts (password for all: %s):" % DEMO_PASSWORD)
        for role_name, user in users.items():
            print(f"  {role_name:<10} {user.email}")
    finally:
        db.close()


if __name__ == "__main__":
    run()
