from app.extensions import db
from app.models.base import TimestampMixin, utcnow, to_iso


class School(TimestampMixin, db.Model):
    __tablename__ = "schools"

    id = db.Column(db.Integer, primary_key=True)
    school_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    address = db.Column(db.Text)
    city = db.Column(db.String(80))
    contact_email = db.Column(db.String(150))
    contact_phone = db.Column(db.String(32))
    student_count = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "school_code": self.school_code,
            "name": self.name,
            "address": self.address,
            "city": self.city,
            "contact_email": self.contact_email,
            "contact_phone": self.contact_phone,
            "student_count": self.student_count,
            "is_active": self.is_active,
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }


class Role(db.Model):
    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), unique=True, nullable=False, index=True)
    display_name = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "display_name": self.display_name,
            "description": self.description,
        }


class User(TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(150), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False)
    assigned_school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    last_login_at = db.Column(db.DateTime, nullable=True)

    role = db.relationship("Role", lazy="joined")
    assigned_school = db.relationship("School", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "full_name": self.full_name,
            "role_id": self.role_id,
            "role": self.role.name if self.role else None,
            "role_display_name": self.role.display_name if self.role else None,
            "assigned_school_id": self.assigned_school_id,
            "assigned_school_name": self.assigned_school.name if self.assigned_school else None,
            "assigned_school_code": self.assigned_school.school_code if self.assigned_school else None,
            "is_active": self.is_active,
            "last_login_at": to_iso(self.last_login_at),
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }


class SystemConfig(TimestampMixin, db.Model):
    __tablename__ = "system_config"

    id = db.Column(db.Integer, primary_key=True)
    config_key = db.Column(db.String(80), unique=True, nullable=False, index=True)
    config_value = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text)
    updated_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "config_key": self.config_key,
            "config_value": self.config_value,
            "description": self.description,
            "updated_at": to_iso(self.updated_at),
        }


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    username = db.Column(db.String(80))
    role_name = db.Column(db.String(40))
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=True, index=True)
    action = db.Column(db.String(80), nullable=False, index=True)
    entity_type = db.Column(db.String(80), nullable=False, index=True)
    entity_id = db.Column(db.String(64))
    details_json = db.Column(db.Text)
    ip_address = db.Column(db.String(64))
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)

    def to_dict(self):
        import json
        details = None
        if self.details_json:
            try:
                details = json.loads(self.details_json)
            except Exception:
                details = self.details_json
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.username,
            "role_name": self.role_name,
            "school_id": self.school_id,
            "action": self.action,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "details": details,
            "ip_address": self.ip_address,
            "created_at": to_iso(self.created_at),
        }
