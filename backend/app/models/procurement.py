import json
from app.extensions import db
from app.models.base import TimestampMixin, utcnow, to_float, to_iso


class PurchaseRequest(TimestampMixin, db.Model):
    __tablename__ = "purchase_requests"

    id = db.Column(db.Integer, primary_key=True)
    pr_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False, index=True)
    requested_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    required_by_date = db.Column(db.Date, nullable=False)
    status = db.Column(
        db.Enum("draft", "open", "quoted", "converted", "cancelled", name="pr_status_enum"),
        default="open",
        nullable=False,
        index=True,
    )
    notes = db.Column(db.Text)

    school = db.relationship("School", lazy="joined")
    requester = db.relationship("User", lazy="joined")
    items = db.relationship(
        "PurchaseRequestItem", backref="purchase_request", cascade="all, delete-orphan", lazy="select"
    )

    def to_dict(self, include_items=False):
        data = {
            "id": self.id,
            "pr_number": self.pr_number,
            "school_id": self.school_id,
            "school_code": self.school.school_code if self.school else None,
            "school_name": self.school.name if self.school else None,
            "requested_by": self.requested_by,
            "requested_by_name": self.requester.full_name if self.requester else None,
            "required_by_date": to_iso(self.required_by_date),
            "status": self.status,
            "notes": self.notes,
            "item_count": len(self.items),
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }
        if include_items:
            data["items"] = [i.to_dict() for i in self.items]
        return data


class PurchaseRequestItem(db.Model):
    __tablename__ = "purchase_request_items"

    id = db.Column(db.Integer, primary_key=True)
    purchase_request_id = db.Column(db.Integer, db.ForeignKey("purchase_requests.id"), nullable=False, index=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    requested_qty = db.Column(db.Integer, nullable=False)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    item = db.relationship("Item", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "purchase_request_id": self.purchase_request_id,
            "item_id": self.item_id,
            "item_code": self.item.item_code if self.item else None,
            "item_name": self.item.name if self.item else None,
            "base_unit": self.item.base_unit if self.item else None,
            "pack_size": self.item.pack_size if self.item else 1,
            "requested_qty": self.requested_qty,
            "notes": self.notes,
        }


class Quotation(TimestampMixin, db.Model):
    __tablename__ = "quotations"

    id = db.Column(db.Integer, primary_key=True)
    quotation_number = db.Column(db.String(60), unique=True, nullable=False, index=True)
    purchase_request_id = db.Column(db.Integer, db.ForeignKey("purchase_requests.id"), nullable=True, index=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=True, index=True)
    supplier_name_extracted = db.Column(db.String(200), nullable=True)
    file_path = db.Column(db.String(500), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    file_type = db.Column(db.String(16), nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False, default=0)
    is_scanned = db.Column(db.Boolean, default=False, nullable=False)
    quotation_date = db.Column(db.Date, nullable=True)
    validity_date = db.Column(db.Date, nullable=True)
    delivery_terms = db.Column(db.String(200), nullable=True)
    extraction_status = db.Column(db.String(40), default="pending", nullable=False)
    extraction_confidence = db.Column(db.Numeric(5, 2), nullable=True)
    raw_text = db.Column(db.Text, nullable=True)
    extraction_notes = db.Column(db.Text, nullable=True)
    verified_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    verified_at = db.Column(db.DateTime, nullable=True)
    has_flags = db.Column(db.Boolean, default=False, nullable=False)
    flags_summary_json = db.Column(db.Text, nullable=True)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    purchase_request = db.relationship("PurchaseRequest", lazy="joined")
    supplier = db.relationship("Supplier", lazy="joined")
    uploader = db.relationship("User", foreign_keys=[uploaded_by], lazy="joined")
    verifier = db.relationship("User", foreign_keys=[verified_by], lazy="joined")
    items = db.relationship(
        "QuotationItem", backref="quotation", cascade="all, delete-orphan", lazy="select"
    )

    def to_dict(self, include_items=False):
        flags = []
        if self.flags_summary_json:
            try:
                flags = json.loads(self.flags_summary_json)
            except Exception:
                flags = []
        data = {
            "id": self.id,
            "quotation_number": self.quotation_number,
            "purchase_request_id": self.purchase_request_id,
            "pr_number": self.purchase_request.pr_number if self.purchase_request else None,
            "school_id": self.purchase_request.school_id if self.purchase_request else None,
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier.name if self.supplier else self.supplier_name_extracted,
            "supplier_name_extracted": self.supplier_name_extracted,
            "original_filename": self.original_filename,
            "file_type": self.file_type,
            "file_size_bytes": self.file_size_bytes,
            "is_scanned": self.is_scanned,
            "quotation_date": to_iso(self.quotation_date),
            "validity_date": to_iso(self.validity_date),
            "delivery_terms": self.delivery_terms,
            "extraction_status": self.extraction_status,
            "extraction_confidence": to_float(self.extraction_confidence),
            "extraction_notes": self.extraction_notes,
            "verified_by": self.verified_by,
            "verified_by_name": self.verifier.full_name if self.verifier else None,
            "verified_at": to_iso(self.verified_at),
            "has_flags": self.has_flags,
            "flags": flags,
            "uploaded_by_name": self.uploader.full_name if self.uploader else None,
            "line_count": len(self.items),
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }
        if include_items:
            data["raw_text"] = self.raw_text
            data["items"] = [i.to_dict() for i in self.items]
        return data


class QuotationItem(TimestampMixin, db.Model):
    __tablename__ = "quotation_items"

    id = db.Column(db.Integer, primary_key=True)
    quotation_id = db.Column(db.Integer, db.ForeignKey("quotations.id"), nullable=False, index=True)
    line_number = db.Column(db.Integer, nullable=False, default=1)
    raw_description = db.Column(db.String(255), nullable=False)
    matched_item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=True, index=True)
    match_confidence = db.Column(db.Numeric(5, 2), nullable=True)
    unit = db.Column(db.String(40), nullable=True)
    quantity = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    unit_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    gst_rate = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    gst_inclusive = db.Column(db.Boolean, default=False, nullable=False)
    discount_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    freight_charge = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    line_total = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    effective_base_unit_price_incl_gst = db.Column(db.Numeric(14, 4), nullable=True)
    field_confidences_json = db.Column(db.Text, nullable=True)
    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    manually_corrected = db.Column(db.Boolean, default=False, nullable=False)
    corrected_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    corrected_at = db.Column(db.DateTime, nullable=True)
    validation_flags_json = db.Column(db.Text, nullable=True)

    matched_item = db.relationship("Item", lazy="joined")

    def to_dict(self):
        field_conf = {}
        if self.field_confidences_json:
            try:
                field_conf = json.loads(self.field_confidences_json)
            except Exception:
                field_conf = {}
        flags = []
        if self.validation_flags_json:
            try:
                flags = json.loads(self.validation_flags_json)
            except Exception:
                flags = []
        return {
            "id": self.id,
            "quotation_id": self.quotation_id,
            "line_number": self.line_number,
            "raw_description": self.raw_description,
            "matched_item_id": self.matched_item_id,
            "matched_item_code": self.matched_item.item_code if self.matched_item else None,
            "matched_item_name": self.matched_item.name if self.matched_item else None,
            "base_unit": self.matched_item.base_unit if self.matched_item else None,
            "pack_size": self.matched_item.pack_size if self.matched_item else 1,
            "match_confidence": to_float(self.match_confidence),
            "unit": self.unit,
            "quantity": to_float(self.quantity),
            "unit_price": to_float(self.unit_price),
            "gst_rate": to_float(self.gst_rate),
            "gst_inclusive": self.gst_inclusive,
            "discount_amount": to_float(self.discount_amount),
            "freight_charge": to_float(self.freight_charge),
            "line_total": to_float(self.line_total),
            "effective_base_unit_price_incl_gst": to_float(self.effective_base_unit_price_incl_gst),
            "field_confidences": field_conf,
            "is_verified": self.is_verified,
            "manually_corrected": self.manually_corrected,
            "corrected_at": to_iso(self.corrected_at),
            "validation_flags": flags,
        }


class PurchaseOrder(TimestampMixin, db.Model):
    __tablename__ = "purchase_orders"

    id = db.Column(db.Integer, primary_key=True)
    po_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False, index=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=False, index=True)
    purchase_request_id = db.Column(db.Integer, db.ForeignKey("purchase_requests.id"), nullable=True)
    status = db.Column(
        db.Enum(
            "draft",
            "approved",
            "sent",
            "partly_received",
            "received",
            "closed",
            "cancelled",
            name="po_status_enum",
        ),
        default="draft",
        nullable=False,
        index=True,
    )
    order_date = db.Column(db.Date, nullable=False, index=True)
    promised_delivery_date = db.Column(db.Date, nullable=True, index=True)
    actual_completion_date = db.Column(db.Date, nullable=True)
    subtotal = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    gst_total = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    other_charges = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    grand_total = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    requires_principal_approval = db.Column(db.Boolean, default=False, nullable=False)
    is_principal_approved = db.Column(db.Boolean, default=False, nullable=False)
    notes = db.Column(db.Text)
    cancel_reason = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    school = db.relationship("School", lazy="joined")
    supplier = db.relationship("Supplier", lazy="joined")
    creator = db.relationship("User", lazy="joined")
    items = db.relationship(
        "PurchaseOrderItem", backref="purchase_order", cascade="all, delete-orphan", lazy="select"
    )
    approvals = db.relationship(
        "PurchaseOrderApproval", backref="purchase_order", cascade="all, delete-orphan", lazy="select"
    )
    receipts = db.relationship(
        "GoodsReceipt", backref="purchase_order", lazy="select"
    )

    def to_dict(self, include_details=False):
        data = {
            "id": self.id,
            "po_number": self.po_number,
            "school_id": self.school_id,
            "school_code": self.school.school_code if self.school else None,
            "school_name": self.school.name if self.school else None,
            "supplier_id": self.supplier_id,
            "supplier_code": self.supplier.supplier_code if self.supplier else None,
            "supplier_name": self.supplier.name if self.supplier else None,
            "purchase_request_id": self.purchase_request_id,
            "status": self.status,
            "order_date": to_iso(self.order_date),
            "promised_delivery_date": to_iso(self.promised_delivery_date),
            "actual_completion_date": to_iso(self.actual_completion_date),
            "subtotal": to_float(self.subtotal),
            "gst_total": to_float(self.gst_total),
            "other_charges": to_float(self.other_charges),
            "grand_total": to_float(self.grand_total),
            "requires_principal_approval": self.requires_principal_approval,
            "is_principal_approved": self.is_principal_approved,
            "notes": self.notes,
            "cancel_reason": self.cancel_reason,
            "created_by": self.created_by,
            "created_by_name": self.creator.full_name if self.creator else None,
            "line_count": len(self.items),
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }
        if include_details:
            data["items"] = [i.to_dict() for i in self.items]
            data["approvals"] = [a.to_dict() for a in sorted(self.approvals, key=lambda x: x.decided_at, reverse=True)]
            data["receipts"] = [r.to_dict(include_items=True) for r in sorted(self.receipts, key=lambda x: x.created_at, reverse=True)]
        return data


class PurchaseOrderItem(TimestampMixin, db.Model):
    __tablename__ = "purchase_order_items"

    id = db.Column(db.Integer, primary_key=True)
    purchase_order_id = db.Column(db.Integer, db.ForeignKey("purchase_orders.id"), nullable=False, index=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False, index=True)
    ordered_qty = db.Column(db.Integer, nullable=False)
    received_qty = db.Column(db.Integer, nullable=False, default=0)
    rejected_qty = db.Column(db.Integer, nullable=False, default=0)
    cancelled_qty = db.Column(db.Integer, nullable=False, default=0)
    unit_price = db.Column(db.Numeric(12, 2), nullable=False)
    gst_rate = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    line_subtotal = db.Column(db.Numeric(14, 2), nullable=False)
    line_gst = db.Column(db.Numeric(14, 2), nullable=False)
    line_total = db.Column(db.Numeric(14, 2), nullable=False)
    source_recommendation_id = db.Column(db.Integer, nullable=True)

    item = db.relationship("Item", lazy="joined")

    def to_dict(self):
        remaining = max(0, self.ordered_qty - self.received_qty - self.cancelled_qty)
        return {
            "id": self.id,
            "purchase_order_id": self.purchase_order_id,
            "item_id": self.item_id,
            "item_code": self.item.item_code if self.item else None,
            "item_name": self.item.name if self.item else None,
            "base_unit": self.item.base_unit if self.item else None,
            "pack_size": self.item.pack_size if self.item else 1,
            "ordered_qty": self.ordered_qty,
            "received_qty": self.received_qty,
            "rejected_qty": self.rejected_qty,
            "cancelled_qty": self.cancelled_qty,
            "remaining_qty": remaining,
            "unit_price": to_float(self.unit_price),
            "gst_rate": to_float(self.gst_rate),
            "line_subtotal": to_float(self.line_subtotal),
            "line_gst": to_float(self.line_gst),
            "line_total": to_float(self.line_total),
            "source_recommendation_id": self.source_recommendation_id,
        }


class PurchaseOrderApproval(db.Model):
    __tablename__ = "purchase_order_approvals"

    id = db.Column(db.Integer, primary_key=True)
    purchase_order_id = db.Column(db.Integer, db.ForeignKey("purchase_orders.id"), nullable=False, index=True)
    approver_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    decision = db.Column(
        db.Enum("approved", "rejected", "invalidated", name="po_approval_decision_enum"),
        nullable=False,
    )
    comments = db.Column(db.Text)
    decided_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    approver = db.relationship("User", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "purchase_order_id": self.purchase_order_id,
            "approver_id": self.approver_id,
            "approver_name": self.approver.full_name if self.approver else None,
            "approver_role": self.approver.role.display_name if self.approver and self.approver.role else None,
            "decision": self.decision,
            "comments": self.comments,
            "decided_at": to_iso(self.decided_at),
        }


class GoodsReceipt(db.Model):
    __tablename__ = "goods_receipts"

    id = db.Column(db.Integer, primary_key=True)
    grn_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    purchase_order_id = db.Column(db.Integer, db.ForeignKey("purchase_orders.id"), nullable=False, index=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False, index=True)
    receipt_date = db.Column(db.Date, nullable=False)
    delivery_note_ref = db.Column(db.String(100), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    received_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    school = db.relationship("School", lazy="joined")
    receiver = db.relationship("User", lazy="joined")
    items = db.relationship(
        "GoodsReceiptItem", backref="goods_receipt", cascade="all, delete-orphan", lazy="select"
    )

    def to_dict(self, include_items=False):
        data = {
            "id": self.id,
            "grn_number": self.grn_number,
            "purchase_order_id": self.purchase_order_id,
            "po_number": self.purchase_order.po_number if self.purchase_order else None,
            "school_id": self.school_id,
            "school_name": self.school.name if self.school else None,
            "receipt_date": to_iso(self.receipt_date),
            "delivery_note_ref": self.delivery_note_ref,
            "notes": self.notes,
            "received_by": self.received_by,
            "received_by_name": self.receiver.full_name if self.receiver else None,
            "created_at": to_iso(self.created_at),
        }
        if include_items:
            data["items"] = [i.to_dict() for i in self.items]
        return data


class GoodsReceiptItem(db.Model):
    __tablename__ = "goods_receipt_items"

    id = db.Column(db.Integer, primary_key=True)
    goods_receipt_id = db.Column(db.Integer, db.ForeignKey("goods_receipts.id"), nullable=False, index=True)
    purchase_order_item_id = db.Column(db.Integer, db.ForeignKey("purchase_order_items.id"), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    accepted_qty = db.Column(db.Integer, nullable=False, default=0)
    rejected_qty = db.Column(db.Integer, nullable=False, default=0)
    rejection_reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    item = db.relationship("Item", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "goods_receipt_id": self.goods_receipt_id,
            "purchase_order_item_id": self.purchase_order_item_id,
            "item_id": self.item_id,
            "item_code": self.item.item_code if self.item else None,
            "item_name": self.item.name if self.item else None,
            "base_unit": self.item.base_unit if self.item else None,
            "accepted_qty": self.accepted_qty,
            "rejected_qty": self.rejected_qty,
            "rejection_reason": self.rejection_reason,
        }
