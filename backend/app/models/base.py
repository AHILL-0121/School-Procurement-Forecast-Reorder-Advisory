from datetime import datetime, timezone
from decimal import Decimal
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


def to_float(value):
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    return float(value)


def to_iso(value):
    if value is None:
        return None
    return value.isoformat()


class TimestampMixin:
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)
