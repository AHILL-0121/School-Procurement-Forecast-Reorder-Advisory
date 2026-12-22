from app.extensions import db
from app.models.base import TimestampMixin, utcnow, to_float, to_iso


class Forecast(TimestampMixin, db.Model):
    __tablename__ = "forecasts"
    __table_args__ = (
        db.UniqueConstraint(
            "school_id", "item_id", "target_month", "model_version",
            name="uq_forecast_school_item_month_ver",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False, index=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False, index=True)
    model_version = db.Column(db.String(40), nullable=False, default="v1_ridge_calendar")
    run_date = db.Column(db.Date, nullable=False)
    target_month = db.Column(db.Date, nullable=False, index=True)
    predicted_qty = db.Column(db.Numeric(12, 2), nullable=False)
    lower_bound = db.Column(db.Numeric(12, 2), nullable=False)
    upper_bound = db.Column(db.Numeric(12, 2), nullable=False)
    baseline_qty = db.Column(db.Numeric(12, 2), nullable=False)
    calendar_adjustment_note = db.Column(db.Text, nullable=True)
    explanation = db.Column(db.Text, nullable=True)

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
            "category_name": self.item.category.name if self.item and self.item.category else None,
            "base_unit": self.item.base_unit if self.item else None,
            "model_version": self.model_version,
            "run_date": to_iso(self.run_date),
            "target_month": self.target_month.strftime("%Y-%m") if self.target_month else None,
            "predicted_qty": to_float(self.predicted_qty),
            "lower_bound": to_float(self.lower_bound),
            "upper_bound": to_float(self.upper_bound),
            "baseline_qty": to_float(self.baseline_qty),
            "calendar_adjustment_note": self.calendar_adjustment_note,
            "explanation": self.explanation,
        }


class ForecastEvaluation(db.Model):
    __tablename__ = "forecast_evaluations"

    id = db.Column(db.Integer, primary_key=True)
    model_version = db.Column(db.String(40), nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("item_categories.id"), nullable=True)
    category_name = db.Column(db.String(100), nullable=False)
    sample_count = db.Column(db.Integer, nullable=False, default=0)
    train_window = db.Column(db.String(80), nullable=False)
    holdout_window = db.Column(db.String(80), nullable=False)
    model_mae = db.Column(db.Numeric(12, 4), nullable=False)
    baseline_mae = db.Column(db.Numeric(12, 4), nullable=False)
    improvement_pct = db.Column(db.Numeric(8, 2), nullable=True)
    winner = db.Column(db.String(32), nullable=False)
    interval_coverage_pct = db.Column(db.Numeric(6, 2), nullable=True)
    evaluated_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "model_version": self.model_version,
            "category_id": self.category_id,
            "category_name": self.category_name,
            "sample_count": self.sample_count,
            "train_window": self.train_window,
            "holdout_window": self.holdout_window,
            "model_mae": to_float(self.model_mae),
            "baseline_mae": to_float(self.baseline_mae),
            "improvement_pct": to_float(self.improvement_pct),
            "winner": self.winner,
            "interval_coverage_pct": to_float(self.interval_coverage_pct),
            "evaluated_at": to_iso(self.evaluated_at),
        }


class ReorderRecommendation(TimestampMixin, db.Model):
    __tablename__ = "reorder_recommendations"

    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False, index=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False, index=True)
    recommended_supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=True, index=True)
    current_stock = db.Column(db.Integer, nullable=False, default=0)
    on_order_qty = db.Column(db.Integer, nullable=False, default=0)
    safety_stock = db.Column(db.Integer, nullable=False, default=0)
    forecast_need_until_delivery = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    predicted_shortage_date = db.Column(db.Date, nullable=True, index=True)
    lead_time_days = db.Column(db.Integer, nullable=False, default=7)
    raw_shortfall_qty = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    suggested_qty = db.Column(db.Integer, nullable=False, default=0)
    final_qty = db.Column(db.Integer, nullable=True)
    pack_size = db.Column(db.Integer, nullable=False, default=1)
    moq = db.Column(db.Integer, nullable=False, default=1)
    urgency = db.Column(db.String(24), default="warning", nullable=False)
    status = db.Column(
        db.Enum("pending", "accepted", "edited", "dismissed", name="reorder_status_enum"),
        default="pending",
        nullable=False,
        index=True,
    )
    explanation = db.Column(db.Text, nullable=False)
    dismissal_reason = db.Column(db.Text, nullable=True)
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    created_po_id = db.Column(db.Integer, db.ForeignKey("purchase_orders.id"), nullable=True)

    school = db.relationship("School", lazy="joined")
    item = db.relationship("Item", lazy="joined")
    recommended_supplier = db.relationship("Supplier", lazy="joined")
    reviewer = db.relationship("User", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "school_id": self.school_id,
            "school_code": self.school.school_code if self.school else None,
            "school_name": self.school.name if self.school else None,
            "item_id": self.item_id,
            "item_code": self.item.item_code if self.item else None,
            "item_name": self.item.name if self.item else None,
            "category_name": self.item.category.name if self.item and self.item.category else None,
            "base_unit": self.item.base_unit if self.item else None,
            "pack_unit": self.item.pack_unit if self.item else "pack",
            "recommended_supplier_id": self.recommended_supplier_id,
            "recommended_supplier_name": self.recommended_supplier.name if self.recommended_supplier else None,
            "current_stock": self.current_stock,
            "on_order_qty": self.on_order_qty,
            "safety_stock": self.safety_stock,
            "forecast_need_until_delivery": to_float(self.forecast_need_until_delivery),
            "predicted_shortage_date": to_iso(self.predicted_shortage_date),
            "lead_time_days": self.lead_time_days,
            "raw_shortfall_qty": to_float(self.raw_shortfall_qty),
            "suggested_qty": self.suggested_qty,
            "final_qty": self.final_qty if self.final_qty is not None else self.suggested_qty,
            "pack_size": self.pack_size,
            "moq": self.moq,
            "urgency": self.urgency,
            "status": self.status,
            "explanation": self.explanation,
            "dismissal_reason": self.dismissal_reason,
            "reviewed_by_name": self.reviewer.full_name if self.reviewer else None,
            "reviewed_at": to_iso(self.reviewed_at),
            "created_po_id": self.created_po_id,
            "created_at": to_iso(self.created_at),
        }


class SupplierEvaluation(db.Model):
    __tablename__ = "supplier_evaluations"

    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=False, index=True)
    period_start = db.Column(db.Date, nullable=False)
    period_end = db.Column(db.Date, nullable=False)
    total_completed_orders = db.Column(db.Integer, nullable=False, default=0)
    on_time_orders = db.Column(db.Integer, nullable=False, default=0)
    late_orders = db.Column(db.Integer, nullable=False, default=0)
    on_time_rate = db.Column(db.Numeric(6, 2), nullable=True)
    avg_delay_days = db.Column(db.Numeric(6, 2), nullable=False, default=0)
    price_competitiveness_score = db.Column(db.Numeric(6, 2), nullable=True)
    overall_score = db.Column(db.Numeric(6, 2), nullable=True)
    is_provisional = db.Column(db.Boolean, default=False, nullable=False)
    notes = db.Column(db.Text, nullable=True)
    evaluated_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    supplier = db.relationship("Supplier", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "supplier_id": self.supplier_id,
            "supplier_code": self.supplier.supplier_code if self.supplier else None,
            "supplier_name": self.supplier.name if self.supplier else None,
            "period_start": to_iso(self.period_start),
            "period_end": to_iso(self.period_end),
            "total_completed_orders": self.total_completed_orders,
            "on_time_orders": self.on_time_orders,
            "late_orders": self.late_orders,
            "on_time_rate": to_float(self.on_time_rate),
            "avg_delay_days": to_float(self.avg_delay_days),
            "price_competitiveness_score": to_float(self.price_competitiveness_score),
            "overall_score": to_float(self.overall_score),
            "is_provisional": self.is_provisional,
            "notes": self.notes,
            "evaluated_at": to_iso(self.evaluated_at),
        }
