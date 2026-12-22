import json
import os
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from flask import Blueprint, request, jsonify, current_app, send_file
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models.core import School
from app.models.catalogue import Item, Supplier, SupplierItem
from app.models.procurement import (
    PurchaseRequest,
    PurchaseRequestItem,
    Quotation,
    QuotationItem,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderApproval,
    GoodsReceipt,
    GoodsReceiptItem,
)
from app.middleware.auth import (
    auth_required,
    roles_required,
    get_current_user,
    enforce_school_scope,
    assert_record_school_access,
)
from app.services.inventory_service import record_stock_movement
from app.services.quotation_service import (
    extract_text_from_document,
    parse_quotation_text,
    match_item_to_catalogue,
    validate_quotation,
    compute_effective_base_price,
)
from app.services.supplier_service import evaluate_all_suppliers
from app.utils.validators import parse_int, parse_decimal, parse_date, safe_filename_ext
from app.utils.audit import log_audit

procurement_bp = Blueprint("procurement", __name__)

ALLOWED_PO_TRANSITIONS = {
    "draft": {"approved", "cancelled"},
    "approved": {"sent", "draft", "cancelled"},
    "sent": {"partly_received", "received", "cancelled"},
    "partly_received": {"partly_received", "received", "cancelled"},
    "received": {"closed"},
    "closed": set(),
    "cancelled": set(),
}


def _recompute_po_totals(po: PurchaseOrder):
    subtotal = Decimal("0.00")
    gst_total = Decimal("0.00")
    for line in po.items:
        qty = Decimal(str(line.ordered_qty))
        price = Decimal(str(line.unit_price))
        gst = Decimal(str(line.gst_rate or 0))
        l_sub = (qty * price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        l_gst = (l_sub * gst / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        line.line_subtotal = l_sub
        line.line_gst = l_gst
        line.line_total = l_sub + l_gst
        subtotal += l_sub
        gst_total += l_gst

    other = Decimal(str(po.other_charges or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    po.subtotal = subtotal
    po.gst_total = gst_total
    po.other_charges = other
    po.grand_total = subtotal + gst_total + other

    # SRS FR-113 / FR-114 / 6.8: strictly GREATER than threshold (₹25,000) triggers Principal approval
    threshold = Decimal(str(current_app.config.get("PO_APPROVAL_THRESHOLD", 25000)))
    po.requires_principal_approval = po.grand_total > threshold


# ─── Purchase Requests ────────────────────────────────────────────────────────

@procurement_bp.route("/purchase-requests", methods=["GET"])
@auth_required
def list_prs():
    user = get_current_user()
    school_id, err = enforce_school_scope(user, request.args.get("school_id"))
    if err:
        return err
    q = PurchaseRequest.query
    if school_id is not None:
        q = q.filter(PurchaseRequest.school_id == school_id)
    prs = q.order_by(PurchaseRequest.created_at.desc()).all()
    return jsonify({"purchase_requests": [p.to_dict(include_items=True) for p in prs]})


@procurement_bp.route("/purchase-requests", methods=["POST"])
@roles_required("purchase_officer", "admin")
def create_pr():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        school_id = parse_int(data.get("school_id"), "school_id", min_value=1)
        req_date = parse_date(data.get("required_by_date"), "required_by_date")
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    if not db.session.get(School, school_id):
        return jsonify({"error": "School not found"}), 404
    items_in = data.get("items") or []
    if not items_in:
        return jsonify({"error": "At least one item line is required"}), 400

    pr_num = f"PR-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:5].upper()}"
    pr = PurchaseRequest(
        pr_number=pr_num,
        school_id=school_id,
        requested_by=user.id,
        required_by_date=req_date,
        status="open",
        notes=data.get("notes"),
    )
    db.session.add(pr)
    db.session.flush()

    for line in items_in:
        item_id = int(line.get("item_id"))
        qty = parse_int(line.get("requested_qty"), "requested_qty", min_value=1)
        if not db.session.get(Item, item_id):
            db.session.rollback()
            return jsonify({"error": f"Item {item_id} not found"}), 404
        db.session.add(PurchaseRequestItem(
            purchase_request_id=pr.id,
            item_id=item_id,
            requested_qty=qty,
            notes=line.get("notes"),
        ))

    log_audit("create_pr", "purchase_request", pr.id, {"pr_number": pr_num}, user=user, school_id=school_id)
    db.session.commit()
    return jsonify({"purchase_request": pr.to_dict(include_items=True)}), 201


# ─── Quotations & OCR (Modules 8 & 12) ───────────────────────────────────────

@procurement_bp.route("/quotations", methods=["GET"])
@roles_required("purchase_officer", "admin", "principal")
def list_quotations():
    user = get_current_user()
    pr_id = request.args.get("purchase_request_id")
    supplier_id = request.args.get("supplier_id")
    flagged_only = request.args.get("flagged_only", "false").lower() == "true"

    q = Quotation.query
    if user.role.name == "principal":
        q = q.join(PurchaseRequest, Quotation.purchase_request_id == PurchaseRequest.id).filter(
            PurchaseRequest.school_id == user.assigned_school_id
        )
    if pr_id:
        q = q.filter(Quotation.purchase_request_id == int(pr_id))
    if supplier_id:
        q = q.filter(Quotation.supplier_id == int(supplier_id))
    if flagged_only:
        q = q.filter(Quotation.has_flags.is_(True))

    rows = q.order_by(Quotation.created_at.desc()).all()
    return jsonify({"quotations": [r.to_dict(include_items=True) for r in rows]})


@procurement_bp.route("/quotations/<int:quotation_id>", methods=["GET"])
@roles_required("purchase_officer", "admin", "principal")
def get_quotation(quotation_id):
    qt = db.session.get(Quotation, quotation_id)
    if not qt:
        return jsonify({"error": "Quotation not found"}), 404
    return jsonify({"quotation": qt.to_dict(include_items=True)})


@procurement_bp.route("/quotations/<int:quotation_id>/file", methods=["GET"])
@roles_required("purchase_officer", "admin", "principal")
def download_quotation_file(quotation_id):
    qt = db.session.get(Quotation, quotation_id)
    if not qt:
        return jsonify({"error": "Quotation not found"}), 404
    if not os.path.exists(qt.file_path):
        return jsonify({"error": "Stored file not found on disk"}), 404
    return send_file(qt.file_path, as_attachment=False, download_name=qt.original_filename)


@procurement_bp.route("/quotations/upload", methods=["POST"])
@roles_required("purchase_officer", "admin")
def upload_quotation():
    user = get_current_user()
    if "file" not in request.files:
        return jsonify({"error": "Quotation file is required (form field 'file')"}), 400
    f = request.files["file"]
    if not f.filename:
        return jsonify({"error": "Empty filename"}), 400

    ext = safe_filename_ext(f.filename)
    allowed = current_app.config.get("ALLOWED_QUOTATION_EXTENSIONS", {"pdf", "jpg", "jpeg", "png"})
    if ext not in allowed:
        return jsonify({
            "error": f"Unsupported file format '.{ext}'. Only PDF, JPG, and PNG files are allowed."
        }), 400

    max_bytes = current_app.config.get("MAX_UPLOAD_SIZE_MB", 10) * 1024 * 1024
    raw = f.read()
    if len(raw) == 0:
        return jsonify({"error": "Uploaded file is empty"}), 400
    if len(raw) > max_bytes:
        return jsonify({
            "error": f"File exceeds maximum allowed size of {current_app.config.get('MAX_UPLOAD_SIZE_MB', 10)} MB."
        }), 400

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"user_{uuid.uuid4().hex[:10]}_{secure_filename(f.filename)}"
    file_path = upload_dir / safe_name
    file_path.write_bytes(raw)

    pr_id = request.form.get("purchase_request_id")
    supplier_id = request.form.get("supplier_id")
    pr_id = int(pr_id) if pr_id and pr_id.strip().isdigit() else None
    supplier_id = int(supplier_id) if supplier_id and supplier_id.strip().isdigit() else None

    # Run PyMuPDF / OpenCV+Tesseract extraction
    ext_result = extract_text_from_document(
        str(file_path), ext, tesseract_cmd=current_app.config.get("TESSERACT_CMD", "")
    )
    header, matched_sup, extracted_lines, header_conf = parse_quotation_text(
        ext_result["text"], avg_confidence=ext_result["avg_ocr_confidence"]
    )

    q_num = header.get("quotation_number") or f"QT-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    if Quotation.query.filter_by(quotation_number=q_num).first():
        q_num = f"{q_num}-{uuid.uuid4().hex[:4].upper()}"

    qt = Quotation(
        quotation_number=q_num,
        purchase_request_id=pr_id,
        supplier_id=supplier_id or (matched_sup.id if matched_sup else None),
        supplier_name_extracted=header.get("supplier_name"),
        file_path=str(file_path),
        original_filename=f.filename,
        file_type=ext,
        file_size_bytes=len(raw),
        is_scanned=ext_result["is_scanned"],
        quotation_date=header.get("quotation_date"),
        validity_date=header.get("validity_date"),
        delivery_terms=header.get("delivery_terms"),
        extraction_status=ext_result["status"],
        extraction_confidence=Decimal(str(ext_result["avg_ocr_confidence"])),
        raw_text=ext_result["text"],
        extraction_notes=ext_result["notes"],
        uploaded_by=user.id,
    )
    db.session.add(qt)
    db.session.flush()

    for ln in extracted_lines:
        db.session.add(QuotationItem(
            quotation_id=qt.id,
            line_number=ln["line_number"],
            raw_description=ln["raw_description"],
            matched_item_id=ln["matched_item_id"],
            match_confidence=Decimal(str(ln["match_confidence"])),
            unit=ln["unit"],
            quantity=Decimal(str(ln["quantity"])),
            unit_price=Decimal(str(ln["unit_price"])),
            gst_rate=Decimal(str(ln["gst_rate"])),
            gst_inclusive=ln["gst_inclusive"],
            discount_amount=Decimal(str(ln["discount_amount"])),
            freight_charge=Decimal(str(ln["freight_charge"])),
            line_total=Decimal(str(ln["line_total"])),
            field_confidences_json=json.dumps(ln["field_confidences"]),
            is_verified=False,
        ))
    db.session.flush()

    validate_quotation(qt)
    log_audit(
        "upload_quotation", "quotation", qt.id,
        {"filename": f.filename, "is_scanned": qt.is_scanned, "status": qt.extraction_status, "lines": len(extracted_lines)},
        user=user,
    )
    db.session.commit()
    return jsonify({"quotation": qt.to_dict(include_items=True)}), 201


@procurement_bp.route("/quotations/<int:quotation_id>/verify", methods=["PUT"])
@roles_required("purchase_officer", "admin")
def verify_and_correct_quotation(quotation_id):
    """
    Allows Purchase Officer to manually correct low-confidence OCR fields,
    adjust matched catalogue items, verify header/lines, and re-run price checks.
    """
    user = get_current_user()
    qt = db.session.get(Quotation, quotation_id)
    if not qt:
        return jsonify({"error": "Quotation not found"}), 404
    data = request.get_json(silent=True) or {}

    try:
        if "supplier_id" in data:
            qt.supplier_id = int(data["supplier_id"]) if data["supplier_id"] else None
        if "supplier_name_extracted" in data:
            qt.supplier_name_extracted = data["supplier_name_extracted"]
        if "quotation_date" in data and data["quotation_date"]:
            qt.quotation_date = parse_date(data["quotation_date"], "quotation_date")
        if "validity_date" in data and data["validity_date"]:
            qt.validity_date = parse_date(data["validity_date"], "validity_date")
        if "delivery_terms" in data:
            qt.delivery_terms = data["delivery_terms"]

        if isinstance(data.get("items"), list):
            for ln in data["items"]:
                if ln.get("id"):
                    qi = QuotationItem.query.filter_by(id=int(ln["id"]), quotation_id=qt.id).first()
                else:
                    qi = QuotationItem(
                        quotation_id=qt.id,
                        line_number=len(qt.items) + 1,
                        raw_description=ln.get("raw_description") or "Manual Entry",
                    )
                    db.session.add(qi)
                if not qi:
                    continue
                if "raw_description" in ln:
                    qi.raw_description = ln["raw_description"]
                if "matched_item_id" in ln:
                    qi.matched_item_id = int(ln["matched_item_id"]) if ln["matched_item_id"] else None
                    if qi.matched_item_id and not ln.get("match_confidence"):
                        qi.match_confidence = Decimal("100.00")
                if "unit" in ln:
                    qi.unit = ln["unit"]
                if "quantity" in ln:
                    qi.quantity = parse_decimal(ln["quantity"], "quantity", min_value=0)
                if "unit_price" in ln:
                    qi.unit_price = parse_decimal(ln["unit_price"], "unit_price", min_value=0)
                if "gst_rate" in ln:
                    qi.gst_rate = parse_decimal(ln["gst_rate"], "gst_rate", min_value=0)
                if "gst_inclusive" in ln:
                    qi.gst_inclusive = bool(ln["gst_inclusive"])
                if "discount_amount" in ln:
                    qi.discount_amount = parse_decimal(ln["discount_amount"], "discount_amount", min_value=0)
                if "freight_charge" in ln:
                    qi.freight_charge = parse_decimal(ln["freight_charge"], "freight_charge", min_value=0)
                if "line_total" in ln:
                    qi.line_total = parse_decimal(ln["line_total"], "line_total", min_value=0)
                qi.manually_corrected = True
                qi.is_verified = True
                qi.corrected_by = user.id
                qi.corrected_at = datetime.now(timezone.utc)
    except ValueError as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400

    db.session.flush()
    validate_quotation(qt)
    qt.extraction_status = "verified"
    qt.verified_by = user.id
    qt.verified_at = datetime.now(timezone.utc)

    log_audit("verify_quotation", "quotation", qt.id, {"quotation_number": qt.quotation_number}, user=user)
    db.session.commit()
    return jsonify({"quotation": qt.to_dict(include_items=True)})


@procurement_bp.route("/quotations/compare", methods=["GET"])
@roles_required("purchase_officer", "admin", "principal")
def compare_quotations():
    item_id = request.args.get("item_id")
    if not item_id:
        return jsonify({"error": "item_id is required"}), 400
    rows = (
        db.session.query(QuotationItem, Quotation)
        .join(Quotation, QuotationItem.quotation_id == Quotation.id)
        .filter(QuotationItem.matched_item_id == int(item_id))
        .order_by(QuotationItem.effective_base_unit_price_incl_gst.asc())
        .all()
    )
    comparisons = []
    for qi, qt in rows:
        lead_days = None
        if qt.supplier_id:
            si = SupplierItem.query.filter_by(supplier_id=qt.supplier_id, item_id=int(item_id)).first()
            if si:
                lead_days = si.lead_time_days
        comparisons.append({
            "quotation_id": qt.id,
            "quotation_number": qt.quotation_number,
            "supplier_id": qt.supplier_id,
            "supplier_name": qt.supplier.name if qt.supplier else qt.supplier_name_extracted,
            "quotation_date": qt.quotation_date.isoformat() if qt.quotation_date else None,
            "validity_date": qt.validity_date.isoformat() if qt.validity_date else None,
            "is_verified": qi.is_verified,
            "raw_description": qi.raw_description,
            "unit": qi.unit,
            "quantity": float(qi.quantity),
            "unit_price": float(qi.unit_price),
            "gst_rate": float(qi.gst_rate),
            "effective_price_incl_gst": float(qi.effective_base_unit_price_incl_gst or 0),
            "line_total": float(qi.line_total),
            "lead_time_days": lead_days,
            "flags": json.loads(qi.validation_flags_json) if qi.validation_flags_json else [],
        })
    return jsonify({"item_id": int(item_id), "comparisons": comparisons})


# ─── Purchase Orders (Module 13) ─────────────────────────────────────────────

@procurement_bp.route("/purchase-orders", methods=["GET"])
@auth_required
def list_pos():
    user = get_current_user()
    school_id, err = enforce_school_scope(user, request.args.get("school_id"))
    if err:
        return err
    status = request.args.get("status")
    supplier_id = request.args.get("supplier_id")
    pending_approval = request.args.get("pending_approval", "false").lower() == "true"

    q = PurchaseOrder.query
    if school_id is not None:
        q = q.filter(PurchaseOrder.school_id == school_id)
    if status and status != "all":
        q = q.filter(PurchaseOrder.status == status)
    if supplier_id and supplier_id != "all":
        q = q.filter(PurchaseOrder.supplier_id == int(supplier_id))
    if pending_approval:
        q = q.filter(
            PurchaseOrder.status == "draft",
            PurchaseOrder.requires_principal_approval.is_(True),
            PurchaseOrder.is_principal_approved.is_(False),
        )

    page = max(1, int(request.args.get("page", 1)))
    per_page = min(100, max(10, int(request.args.get("per_page", 30))))
    pag = q.order_by(PurchaseOrder.order_date.desc(), PurchaseOrder.id.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return jsonify({
        "purchase_orders": [p.to_dict(include_details=False) for p in pag.items],
        "total": pag.total,
        "page": pag.page,
        "pages": pag.pages,
    })


@procurement_bp.route("/purchase-orders/<int:po_id>", methods=["GET"])
@auth_required
def get_po(po_id):
    user = get_current_user()
    po = db.session.get(PurchaseOrder, po_id)
    if not po:
        return jsonify({"error": "Purchase order not found"}), 404
    err = assert_record_school_access(user, po.school_id)
    if err:
        return err
    return jsonify({"purchase_order": po.to_dict(include_details=True)})


@procurement_bp.route("/purchase-orders", methods=["POST"])
@roles_required("purchase_officer", "admin")
def create_po():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        school_id = parse_int(data.get("school_id"), "school_id", min_value=1)
        supplier_id = parse_int(data.get("supplier_id"), "supplier_id", min_value=1)
        order_date = parse_date(data.get("order_date") or date.today().isoformat(), "order_date")
        promised_date = parse_date(data.get("promised_delivery_date"), "promised_delivery_date", allow_none=True)
        other_charges = parse_decimal(data.get("other_charges", 0), "other_charges", min_value=0)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    if not db.session.get(School, school_id):
        return jsonify({"error": "School not found"}), 404
    if not db.session.get(Supplier, supplier_id):
        return jsonify({"error": "Supplier not found"}), 404
    lines = data.get("items") or []
    if not lines:
        return jsonify({"error": "At least one PO line item is required"}), 400

    po_num = f"PO-{order_date.strftime('%Y%m')}-{uuid.uuid4().hex[:5].upper()}"
    po = PurchaseOrder(
        po_number=po_num,
        school_id=school_id,
        supplier_id=supplier_id,
        purchase_request_id=data.get("purchase_request_id"),
        status="draft",
        order_date=order_date,
        promised_delivery_date=promised_date,
        other_charges=other_charges,
        notes=data.get("notes"),
        created_by=user.id,
    )
    db.session.add(po)
    db.session.flush()

    for ln in lines:
        try:
            item_id = parse_int(ln.get("item_id"), "item_id", min_value=1)
            qty = parse_int(ln.get("ordered_qty"), "ordered_qty", min_value=1)
            item = db.session.get(Item, item_id)
            if not item:
                db.session.rollback()
                return jsonify({"error": f"Item {item_id} not found"}), 404
            price = parse_decimal(
                ln.get("unit_price", item.reference_unit_cost), "unit_price", min_value=0
            )
            gst = parse_decimal(
                ln.get("gst_rate", item.standard_gst_rate), "gst_rate", min_value=0
            )
        except ValueError as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 400

        db.session.add(PurchaseOrderItem(
            purchase_order_id=po.id,
            item_id=item_id,
            ordered_qty=qty,
            unit_price=price,
            gst_rate=gst,
            line_subtotal=Decimal("0"),
            line_gst=Decimal("0"),
            line_total=Decimal("0"),
        ))

    db.session.flush()
    _recompute_po_totals(po)
    log_audit(
        "create_po", "purchase_order", po.id,
        {
            "po_number": po.po_number,
            "grand_total": float(po.grand_total),
            "requires_principal_approval": po.requires_principal_approval,
        },
        user=user, school_id=school_id,
    )
    db.session.commit()
    return jsonify({"purchase_order": po.to_dict(include_details=True)}), 201


@procurement_bp.route("/purchase-orders/<int:po_id>", methods=["PUT"])
@roles_required("purchase_officer", "admin")
def update_draft_po(po_id):
    user = get_current_user()
    po = db.session.get(PurchaseOrder, po_id)
    if not po:
        return jsonify({"error": "Purchase order not found"}), 404
    if po.status not in ("draft", "approved"):
        return jsonify({"error": f"Cannot edit PO in '{po.status}' status."}), 400

    data = request.get_json(silent=True) or {}
    old_total = po.grand_total
    old_sup = po.supplier_id

    if "supplier_id" in data:
        po.supplier_id = int(data["supplier_id"])
    if "promised_delivery_date" in data:
        po.promised_delivery_date = parse_date(data["promised_delivery_date"], "promised_delivery_date", allow_none=True)
    if "other_charges" in data:
        po.other_charges = parse_decimal(data["other_charges"], "other_charges", min_value=0)
    if "notes" in data:
        po.notes = data["notes"]

    if isinstance(data.get("items"), list) and data["items"]:
        PurchaseOrderItem.query.filter_by(purchase_order_id=po.id).delete()
        for ln in data["items"]:
            item = db.session.get(Item, int(ln["item_id"]))
            if not item:
                db.session.rollback()
                return jsonify({"error": "Item not found"}), 404
            db.session.add(PurchaseOrderItem(
                purchase_order_id=po.id,
                item_id=item.id,
                ordered_qty=parse_int(ln["ordered_qty"], "ordered_qty", min_value=1),
                unit_price=parse_decimal(ln["unit_price"], "unit_price", min_value=0),
                gst_rate=parse_decimal(ln.get("gst_rate", item.standard_gst_rate), "gst_rate", min_value=0),
                line_subtotal=Decimal("0"),
                line_gst=Decimal("0"),
                line_total=Decimal("0"),
            ))
    db.session.flush()
    _recompute_po_totals(po)

    # SRS 6.8: material edit increasing total or changing supplier invalidates prior approval
    if po.status == "approved" and (po.grand_total > old_total or po.supplier_id != old_sup):
        po.status = "draft"
        po.is_principal_approved = False
        db.session.add(PurchaseOrderApproval(
            purchase_order_id=po.id,
            approver_id=user.id,
            decision="invalidated",
            comments=f"Material edit invalidated prior approval (total ₹{old_total} → ₹{po.grand_total}).",
        ))

    log_audit("update_po", "purchase_order", po.id, {"grand_total": float(po.grand_total)}, user=user, school_id=po.school_id)
    db.session.commit()
    return jsonify({"purchase_order": po.to_dict(include_details=True)})


@procurement_bp.route("/purchase-orders/<int:po_id>/approve", methods=["POST"])
@roles_required("principal", "purchase_officer", "admin")
def approve_or_reject_po(po_id):
    """
    SRS FR-113..117:
      - If PO grand_total > ₹25,000, ONLY the Principal assigned to that PO's school can approve.
      - If PO grand_total <= ₹25,000, Purchase Officer or Admin can approve directly.
      - Rejection requires a non-empty comment/reason.
    """
    user = get_current_user()
    po = db.session.get(PurchaseOrder, po_id)
    if not po:
        return jsonify({"error": "Purchase order not found"}), 404

    err = assert_record_school_access(user, po.school_id)
    if err:
        return err

    if po.status != "draft":
        return jsonify({"error": f"Only draft POs can be approved/rejected (current status: {po.status})."}), 400

    data = request.get_json(silent=True) or {}
    decision = (data.get("decision") or "approved").strip().lower()
    comments = (data.get("comments") or "").strip()

    if decision not in ("approved", "rejected"):
        return jsonify({"error": "decision must be 'approved' or 'rejected'"}), 400
    if decision == "rejected" and not comments:
        return jsonify({"error": "A reason/comment is required when rejecting a purchase order."}), 400

    if po.requires_principal_approval:
        if user.role.name != "principal":
            return jsonify({
                "error": (
                    f"PO total ₹{float(po.grand_total):,.2f} exceeds ₹{current_app.config['PO_APPROVAL_THRESHOLD']:,.0f}. "
                    "Approval from the Principal assigned to this school is strictly required."
                )
            }), 403
        if user.assigned_school_id != po.school_id:
            return jsonify({"error": "Forbidden: only the assigned school's Principal can approve this PO."}), 403

    approval = PurchaseOrderApproval(
        purchase_order_id=po.id,
        approver_id=user.id,
        decision=decision,
        comments=comments or ("Approved" if decision == "approved" else ""),
    )
    db.session.add(approval)

    if decision == "approved":
        po.status = "approved"
        if user.role.name == "principal":
            po.is_principal_approved = True
    else:
        po.status = "draft"
        po.is_principal_approved = False

    log_audit(
        f"po_{decision}", "purchase_order", po.id,
        {"po_number": po.po_number, "grand_total": float(po.grand_total), "comments": comments},
        user=user, school_id=po.school_id,
    )
    db.session.commit()
    return jsonify({"purchase_order": po.to_dict(include_details=True)})


@procurement_bp.route("/purchase-orders/<int:po_id>/status", methods=["POST"])
@roles_required("purchase_officer", "admin")
def transition_po_status(po_id):
    """
    Validates PO state transitions server-side (SRS FR-111, FR-112, FR-118, FR-119, 6.9).
    'sent' means internally marked as sent for tracking only — no external supplier transmission.
    """
    user = get_current_user()
    po = db.session.get(PurchaseOrder, po_id)
    if not po:
        return jsonify({"error": "Purchase order not found"}), 404

    data = request.get_json(silent=True) or {}
    target = (data.get("status") or "").strip().lower()
    reason = (data.get("reason") or "").strip()

    if target not in ALLOWED_PO_TRANSITIONS.get(po.status, set()):
        return jsonify({
            "error": f"Invalid status transition from '{po.status}' to '{target}'."
        }), 400

    if target == "sent":
        if po.requires_principal_approval and not po.is_principal_approved:
            return jsonify({
                "error": "Cannot mark PO as Sent: Principal approval is required for orders above ₹25,000."
            }), 403
        po.status = "sent"
    elif target == "closed":
        po.status = "closed"
    elif target == "cancelled":
        if not reason:
            return jsonify({"error": "A non-empty cancellation reason is required."}), 400
        # SRS 6.9: preserve received quantities; cancel only unreceived remaining balance
        has_receipts = any((ln.received_qty or 0) > 0 for ln in po.items)
        if has_receipts:
            for ln in po.items:
                rem = max(0, ln.ordered_qty - ln.received_qty)
                ln.cancelled_qty = rem
        po.cancel_reason = reason
        po.status = "cancelled"
    else:
        po.status = target

    log_audit(
        f"po_status_{target}", "purchase_order", po.id,
        {"po_number": po.po_number, "new_status": po.status, "reason": reason},
        user=user, school_id=po.school_id,
    )
    db.session.commit()
    return jsonify({"purchase_order": po.to_dict(include_details=True)})


# ─── Goods Receiving (Module 14) ─────────────────────────────────────────────

@procurement_bp.route("/goods-receipts", methods=["GET"])
@auth_required
def list_grns():
    user = get_current_user()
    school_id, err = enforce_school_scope(user, request.args.get("school_id"))
    if err:
        return err
    q = GoodsReceipt.query
    if school_id is not None:
        q = q.filter(GoodsReceipt.school_id == school_id)
    grns = q.order_by(GoodsReceipt.created_at.desc()).limit(100).all()
    return jsonify({"goods_receipts": [g.to_dict(include_items=True) for g in grns]})


@procurement_bp.route("/goods-receipts", methods=["POST"])
@roles_required("store_keeper", "admin", "purchase_officer")
def record_goods_receipt():
    """
    SRS Module 14 / FR-120..127:
      - Only against Sent or Partly Received POs
      - Store Keeper restricted to own school
      - Rejects over-receipt BEFORE posting any stock movement
      - Atomically creates 'received' inventory movements ONLY for accepted goods
      - Updates PO status to partly_received or received automatically
    """
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        po_id = parse_int(data.get("purchase_order_id"), "purchase_order_id", min_value=1)
        receipt_date = parse_date(data.get("receipt_date") or date.today().isoformat(), "receipt_date")
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    po = db.session.get(PurchaseOrder, po_id)
    if not po:
        return jsonify({"error": "Purchase order not found"}), 404

    err = assert_record_school_access(user, po.school_id)
    if err:
        return err

    if po.status not in ("sent", "partly_received"):
        return jsonify({
            "error": f"Goods can only be received against 'sent' or 'partly_received' POs (current: '{po.status}')."
        }), 400

    lines_in = data.get("items") or []
    if not lines_in:
        return jsonify({"error": "At least one receipt line is required."}), 400

    poi_map = {ln.id: ln for ln in po.items}

    # Pre-validate ALL lines first to prevent partial corruption or over-receipt (AT-007)
    validated = []
    for entry in lines_in:
        poi_id = int(entry.get("purchase_order_item_id"))
        accepted = parse_int(entry.get("accepted_qty", 0), "accepted_qty", min_value=0)
        rejected = parse_int(entry.get("rejected_qty", 0), "rejected_qty", min_value=0)
        if accepted == 0 and rejected == 0:
            continue
        poi = poi_map.get(poi_id)
        if not poi:
            return jsonify({"error": f"PO line item {poi_id} does not belong to {po.po_number}."}), 400
        outstanding = poi.ordered_qty - poi.received_qty - poi.cancelled_qty
        if accepted > outstanding:
            return jsonify({
                "error": (
                    f"Over-receipt refused for {poi.item.name}: trying to receive {accepted}, "
                    f"but only {outstanding} unit(s) remain outstanding (ordered {poi.ordered_qty}, "
                    f"already received {poi.received_qty})."
                )
            }), 400
        validated.append((poi, accepted, rejected, (entry.get("rejection_reason") or "").strip() or None))

    if not validated:
        return jsonify({"error": "Please enter a positive received or rejected quantity for at least one line."}), 400

    grn_num = f"GRN-{receipt_date.strftime('%Y%m%d')}-{uuid.uuid4().hex[:5].upper()}"
    grn = GoodsReceipt(
        grn_number=grn_num,
        purchase_order_id=po.id,
        school_id=po.school_id,
        receipt_date=receipt_date,
        delivery_note_ref=data.get("delivery_note_ref"),
        notes=data.get("notes"),
        received_by=user.id,
    )
    db.session.add(grn)
    db.session.flush()

    for poi, accepted, rejected, rej_reason in validated:
        db.session.add(GoodsReceiptItem(
            goods_receipt_id=grn.id,
            purchase_order_item_id=poi.id,
            item_id=poi.item_id,
            accepted_qty=accepted,
            rejected_qty=rejected,
            rejection_reason=rej_reason,
        ))
        poi.received_qty += accepted
        poi.rejected_qty += rejected

        # Only ACCEPTED goods update inventory ledger
        if accepted > 0:
            record_stock_movement(
                school_id=po.school_id,
                item_id=poi.item_id,
                movement_type="received",
                quantity=accepted,
                performed_by=user.id,
                unit_cost=poi.unit_price,
                reference_type="goods_receipt",
                reference_id=grn.id,
                reference_code=grn_num,
                reason=f"Received against {po.po_number}",
                auto_commit=False,
            )

    # Recompute PO status
    all_complete = all(
        (ln.received_qty + ln.cancelled_qty) >= ln.ordered_qty for ln in po.items
    )
    if all_complete:
        po.status = "received"
        po.actual_completion_date = receipt_date
    else:
        po.status = "partly_received"

    log_audit(
        "goods_receipt", "goods_receipt", grn.id,
        {"grn_number": grn_num, "po_number": po.po_number, "new_po_status": po.status},
        user=user, school_id=po.school_id,
    )
    db.session.commit()

    # Refresh supplier evaluation after order completion
    if all_complete:
        evaluate_all_suppliers()

    return jsonify({
        "goods_receipt": grn.to_dict(include_items=True),
        "purchase_order": po.to_dict(include_details=True),
    }), 201
