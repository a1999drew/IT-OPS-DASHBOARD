from datetime import datetime, timezone


def utcnow() -> datetime:
    """Naive UTC 'now'. Matches the naive DateTime columns used throughout
    the schema (portable across SQLite/Postgres) while avoiding the
    Python 3.12 deprecation of the bare datetime.utcnow() call."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
