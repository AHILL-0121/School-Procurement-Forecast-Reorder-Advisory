import json
from flask import request
from app.extensions import db
from app.models.core import AuditLog


def log_audit(
    action: str,
    entity_type: str,
    entity_id=None,
    details=None,
    user=None,
    school_id=None,
    commit=False,
):
    ip = None
    try:
        ip = request.remote_addr
    except RuntimeError:
        ip = None

    entry = AuditLog(
        user_id=user.id if user else None,
        username=user.username if user else "system",
        role_name=user.role.name if (user and user.role) else "system",
        school_id=school_id if school_id is not None else (user.assigned_school_id if user else None),
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details_json=json.dumps(details, default=str) if details is not None else None,
        ip_address=ip,
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
    return entry
