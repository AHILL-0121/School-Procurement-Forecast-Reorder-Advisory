import json
from app.extensions import db
from app.models.base import TimestampMixin, utcnow, to_float, to_iso


class InventoryMovement(db.Model):
    __tablename__ = "inventory_movements"
    __table_args__ = (
        db.Index("ix_inv_mov_school_item_date", "school_id", "item_id", "movement_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False, index=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False, index=True)
    movement_type = db.Column(
        db.Enum("received", "issued", "adjusted", name="movement_type_enum"),
        nullable=False,
        index=True,
    )
    signed_quantity = db.Column(db.Integer, nullable=False)
    unit_cost = db.Column(db.Numeric(12, 2), nullable=True)
    reference_type = db.Column(db.String(40), nullable=True)
    reference_id = db.Column(db.Integer, nullable=True)
    reference_code = db.Column(db.String(80), nullable=True)
    reason = db.Column(db.Text, nullable=True)
    performed_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    movement_date = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    school = db.relationship("School", lazy="joined")
    item = db.relationship("Item", lazy="joined")
    user = db.relationship("User", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "school_id": self.school_id,
            "school_code": self.school.school_code if self.school else None,
            "school_name": self.school.name if self.school else None,
            "item_id": self.item_id,
            "item_code": self.item.item_code if self.item else None,
            "item_name": self.item.name if self.item else None,
            "base_unit": self.item.base_unit if self.item else None,
            "movement_type": self.movement_type,
            "signed_quantity": self.signed_quantity,
            "abs_quantity": abs(self.signed_quantity),
            "unit_cost": to_float(self.unit_cost),
            "reference_type": self.reference_type,
            "reference_id": self.reference_id,
            "reference_code": self.reference_code,
            "reason": self.reason,
            "performed_by": self.performed_by,
            "performed_by_name": self.user.full_name if self.user else None,
            "movement_date": to_iso(self.movement_date),
            "created_at": to_iso(self.created_at),
        }


class UsageImport(db.Model):
    __tablename__ = "usage_imports"

    id = db.Column(db.Integer, primary_key=True)
    batch_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    filename = db.Column(db.String(255), nullable=False)
    file_hash = db.Column(db.String(64), nullable=False, index=True)
    total_rows = db.Column(db.Integer, default=0, nullable=False)
    accepted_rows = db.Column(db.Integer, default=0, nullable=False)
    duplicate_rows = db.Column(db.Integer, default=0, nullable=False)
    rejected_rows = db.Column(db.Integer, default=0, nullable=False)
    status = db.Column(db.String(32), default="completed", nullable=False)
    error_report_json = db.Column(db.Text, nullable=True)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)

    user = db.relationship("User", lazy="joined")

    def to_dict(self, include_errors=False):
        data = {
            "id": self.id,
            "batch_code": self.batch_code,
            "filename": self.filename,
            "file_hash": self.file_hash,
            "total_rows": self.total_rows,
            "accepted_rows": self.accepted_rows,
            "duplicate_rows": self.duplicate_rows,
            "rejected_rows": self.rejected_rows,
            "status": self.status,
            "uploaded_by": self.uploaded_by,
            "uploaded_by_name": self.user.full_name if self.user else None,
            "created_at": to_iso(self.created_at),
        }
        if include_errors:
            try:
                data["errors"] = json.loads(self.error_report_json) if self.error_report_json else []
            except Exception:
                data["errors"] = []
        return data


class MonthlyUsage(TimestampMixin, db.Model):
    __tablename__ = "monthly_usage"
    __table_args__ = (
        db.UniqueConstraint("school_id", "item_id", "usage_month", name="uq_monthly_usage_school_item_month"),
        db.Index("ix_usage_school_month", "school_id", "usage_month"),
    )

    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False, index=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False, index=True)
    usage_month = db.Column(db.Date, nullable=False, index=True)
    quantity_used = db.Column(db.Numeric(12, 2), nullable=False)
    source = db.Column(db.String(32), default="csv_import", nullable=False)
    import_batch_id = db.Column(db.Integer, db.ForeignKey("usage_imports.id"), nullable=True)

    school = db.relationship("School", lazy="joined")
    item = db.relationship("Item", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "school_id": self.school_id,
            "school_code": self.school.school_code if self.school else None,
            "school_name": self.school.name if self.school else None,
            "item_id": self.item_id,
            "item_code": self.item.item_code if self.item else None,
            "item_name": self.item.name if self.item else None,
            "usage_month": self.usage_month.strftime("%Y-%m") if self.usage_month else None,
            "quantity_used": to_float(self.quantity_used),
            "source": self.source,
            "import_batch_id": self.import_batch_id,
        }


class SchoolCalendar(TimestampMixin, db.Model):
    __tablename__ = "school_calendar"

    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=True, index=True)
    event_name = db.Column(db.String(160), nullable=False)
    event_type = db.Column(
        db.Enum("term", "exam", "holiday", "vacation", name="calendar_event_type_enum"),
        nullable=False,
        index=True,
    )
    start_date = db.Column(db.Date, nullable=False, index=True)
    end_date = db.Column(db.Date, nullable=False, index=True)
    demand_factor = db.Column(db.Numeric(5, 2), nullable=False, default=1.00)
    notes = db.Column(db.Text, nullable=True)

    school = db.relationship("School", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "school_id": self.school_id,
            "school_name": self.school.name if self.school else "All Schools",
            "school_code": self.school.school_code if self.school else "ALL",
            "event_name": self.event_name,
            "event_type": self.event_type,
            "start_date": to_iso(self.start_date),
            "end_date": to_iso(self.end_date),
            "demand_factor": to_float(self.demand_factor),
            "notes": self.notes,
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }
