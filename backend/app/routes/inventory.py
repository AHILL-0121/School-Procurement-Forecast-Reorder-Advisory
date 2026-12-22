import csv
import hashlib
import io
import json
import uuid
from datetime import datetime
from decimal import Decimal
from flask import Blueprint, request, jsonify, Response
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.core import School
from app.models.catalogue import Item, SchoolItemSetting
from app.models.inventory import InventoryMovement, UsageImport, MonthlyUsage, SchoolCalendar
from app.middleware.auth import auth_required, roles_required, get_current_user, enforce_school_scope
from app.services.inventory_service import get_stock_map, record_stock_movement
from app.utils.validators import parse_int, parse_decimal, parse_date, parse_month
from app.utils.audit import log_audit

inventory_bp = Blueprint("inventory", __name__)


@inventory_bp.route("/inventory", methods=["GET"])
@auth_required
def list_inventory():
    user = get_current_user()
    school_id, err = enforce_school_scope(user, request.args.get("school_id"))
    if err:
        return err

    search = (request.args.get("search") or "").strip().lower()
    category_id = request.args.get("category_id")
    low_stock_only = request.args.get("low_stock_only", "false").lower() == "true"
    page = max(1, int(request.args.get("page", 1)))
    per_page = min(500, max(10, int(request.args.get("per_page", 40))))

    stock_map = get_stock_map(school_id=school_id)

    q = (
        db.session.query(SchoolItemSetting, School, Item)
        .join(School, SchoolItemSetting.school_id == School.id)
        .join(Item, SchoolItemSetting.item_id == Item.id)
        .filter(Item.is_active.is_(True), School.is_active.is_(True))
    )
    if school_id is not None:
        q = q.filter(SchoolItemSetting.school_id == school_id)
    if category_id and category_id != "all":
        q = q.filter(Item.category_id == int(category_id))
    if search:
        like = f"%{search}%"
        q = q.filter((Item.name.ilike(like)) | (Item.item_code.ilike(like)))

    rows = []
    for setting, school, item in q.order_by(School.school_code, Item.item_code).all():
        curr = stock_map.get((school.id, item.id), int(setting.opening_balance or 0))
        below = curr < int(setting.safety_stock or 0)
        if low_stock_only and not below:
            continue
        unit_cost = float(item.reference_unit_cost or 0)
        rows.append({
            "school_id": school.id,
            "school_code": school.school_code,
            "school_name": school.name,
            "item_id": item.id,
            "item_code": item.item_code,
            "item_name": item.name,
            "category_id": item.category_id,
            "category_name": item.category.name if item.category else None,
            "base_unit": item.base_unit,
            "pack_size": item.pack_size,
            "opening_balance": int(setting.opening_balance or 0),
            "current_stock": curr,
            "safety_stock": int(setting.safety_stock or 0),
            "minimum_level": int(setting.minimum_level or 0),
            "below_safety_stock": below,
            "unit_cost": unit_cost,
            "stock_value": round(curr * unit_cost, 2),
        })

    total = len(rows)
    start = (page - 1) * per_page
    paged = rows[start : start + per_page]
    return jsonify({
        "inventory": paged,
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": max(1, (total + per_page - 1) // per_page),
        "summary": {
            "total_records": total,
            "low_stock_count": sum(1 for r in rows if r["below_safety_stock"]),
            "total_stock_value": round(sum(r["stock_value"] for r in rows), 2),
        },
    })


@inventory_bp.route("/inventory/movements", methods=["GET"])
@auth_required
def list_movements():
    user = get_current_user()
    school_id, err = enforce_school_scope(user, request.args.get("school_id"))
    if err:
        return err

    item_id = request.args.get("item_id")
    movement_type = request.args.get("movement_type")
    page = max(1, int(request.args.get("page", 1)))
    per_page = min(100, max(10, int(request.args.get("per_page", 30))))

    q = InventoryMovement.query
    if school_id is not None:
        q = q.filter(InventoryMovement.school_id == school_id)
    if item_id:
        q = q.filter(InventoryMovement.item_id == int(item_id))
    if movement_type and movement_type != "all":
        q = q.filter(InventoryMovement.movement_type == movement_type)

    pag = q.order_by(InventoryMovement.movement_date.desc(), InventoryMovement.id.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return jsonify({
        "movements": [m.to_dict() for m in pag.items],
        "total": pag.total,
        "page": pag.page,
        "pages": pag.pages,
    })


@inventory_bp.route("/inventory/movements", methods=["POST"])
@roles_required("store_keeper", "purchase_officer", "admin")
def create_movement():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    school_id, err = enforce_school_scope(user, data.get("school_id"))
    if err:
        return err
    if not school_id:
        return jsonify({"error": "school_id is required"}), 400

    try:
        item_id = parse_int(data.get("item_id"), "item_id", min_value=1)
        m_type = (data.get("movement_type") or "").strip().lower()
        qty = parse_int(data.get("quantity"), "quantity")
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    if not db.session.get(Item, item_id):
        return jsonify({"error": "Item not found"}), 404

    try:
        movement, new_balance = record_stock_movement(
            school_id=school_id,
            item_id=item_id,
            movement_type=m_type,
            quantity=qty,
            performed_by=user.id,
            reason=data.get("reason"),
            reference_type="manual_entry",
            reference_code=data.get("reference_code"),
            auto_commit=False,
        )
        log_audit(
            f"stock_{m_type}", "inventory_movement", movement.id,
            {"item_id": item_id, "signed_quantity": movement.signed_quantity, "new_balance": new_balance, "reason": data.get("reason")},
            user=user, school_id=school_id,
        )
        db.session.commit()
    except ValueError as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400

    return jsonify({"movement": movement.to_dict(), "new_balance": new_balance}), 201


# ─── Monthly Usage CSV Import (Module 6) ─────────────────────────────────────

@inventory_bp.route("/usage/template", methods=["GET"])
@auth_required
def download_usage_template():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["school_code", "item_code", "month", "quantity_used"])
    writer.writerow(["SCH-01", "STN-001", "2026-11", "45"])
    writer.writerow(["SCH-02", "LAB-001", "2026-11", "18"])
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=monthly_usage_template.csv"},
    )


@inventory_bp.route("/usage/import", methods=["POST"])
@roles_required("purchase_officer", "admin")
def import_monthly_usage():
    user = get_current_user()
    if "file" not in request.files:
        return jsonify({"error": "CSV file is required (form field 'file')"}), 400

    f = request.files["file"]
    if not f.filename or not f.filename.lower().endswith(".csv"):
        return jsonify({"error": "Only .csv files are accepted"}), 400

    raw_bytes = f.read()
    if not raw_bytes:
        return jsonify({"error": "Uploaded CSV file is empty"}), 400

    file_hash = hashlib.sha256(raw_bytes).hexdigest()
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return jsonify({"error": "CSV file has no header row"}), 400

    normalized_headers = {h.strip().lower(): h for h in reader.fieldnames if h}
    col_map = {
        "school": normalized_headers.get("school_code") or normalized_headers.get("school"),
        "item": normalized_headers.get("item_code") or normalized_headers.get("item"),
        "month": normalized_headers.get("month") or normalized_headers.get("usage_month"),
        "qty": normalized_headers.get("quantity_used") or normalized_headers.get("quantity"),
    }
    missing = [k for k, v in col_map.items() if not v]
    if missing:
        return jsonify({
            "error": f"Missing required CSV column(s): {', '.join(missing)}. "
                     "Required: school_code (or school), item_code (or item), month, quantity_used (or quantity)."
        }), 400

    schools_by_code = {s.school_code.upper(): s for s in School.query.all()}
    schools_by_name = {s.name.lower(): s for s in School.query.all()}
    items_by_code = {i.item_code.upper(): i for i in Item.query.all()}
    items_by_name = {i.name.lower(): i for i in Item.query.all()}

    existing_keys = set(
        db.session.query(MonthlyUsage.school_id, MonthlyUsage.item_id, MonthlyUsage.usage_month).all()
    )

    batch_code = f"IMP-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    batch = UsageImport(
        batch_code=batch_code,
        filename=f.filename,
        file_hash=file_hash,
        status="processing",
        uploaded_by=user.id,
    )
    db.session.add(batch)
    db.session.flush()

    total_rows = 0
    accepted = 0
    duplicates = 0
    rejected = 0
    errors = []
    seen_in_file = set()

    for idx, row in enumerate(reader, start=2):
        total_rows += 1
        raw_school = (row.get(col_map["school"]) or "").strip()
        raw_item = (row.get(col_map["item"]) or "").strip()
        raw_month = (row.get(col_map["month"]) or "").strip()
        raw_qty = (row.get(col_map["qty"]) or "").strip()

        row_errors = []
        school = schools_by_code.get(raw_school.upper()) or schools_by_name.get(raw_school.lower())
        if not school:
            row_errors.append(f"Unknown school '{raw_school}'")

        item = items_by_code.get(raw_item.upper()) or items_by_name.get(raw_item.lower())
        if not item:
            row_errors.append(f"Unknown item '{raw_item}'")

        month_date = None
        try:
            month_date = parse_month(raw_month)
        except ValueError as e:
            row_errors.append(str(e))

        qty_dec = None
        try:
            qty_dec = parse_decimal(raw_qty, "quantity_used", min_value=0)
            if qty_dec > Decimal("1000000"):
                row_errors.append("quantity_used exceeds permitted maximum (1,000,000)")
        except ValueError as e:
            row_errors.append(str(e))

        if row_errors:
            rejected += 1
            errors.append({
                "row": idx,
                "school": raw_school,
                "item": raw_item,
                "month": raw_month,
                "quantity": raw_qty,
                "status": "rejected",
                "reason": "; ".join(row_errors),
            })
            continue

        key = (school.id, item.id, month_date)
        if key in existing_keys or key in seen_in_file:
            duplicates += 1
            errors.append({
                "row": idx,
                "school": school.school_code,
                "item": item.item_code,
                "month": month_date.strftime("%Y-%m"),
                "quantity": str(qty_dec),
                "status": "duplicate",
                "reason": "Already imported (duplicate school + item + month)",
            })
            continue

        seen_in_file.add(key)
        existing_keys.add(key)
        db.session.add(MonthlyUsage(
            school_id=school.id,
            item_id=item.id,
            usage_month=month_date,
            quantity_used=qty_dec,
            source="csv_import",
            import_batch_id=batch.id,
        ))
        accepted += 1

    batch.total_rows = total_rows
    batch.accepted_rows = accepted
    batch.duplicate_rows = duplicates
    batch.rejected_rows = rejected
    batch.error_report_json = json.dumps(errors)
    batch.status = "completed"

    log_audit(
        "usage_csv_import", "usage_import", batch.id,
        {
            "filename": f.filename,
            "file_hash": file_hash[:12],
            "accepted": accepted,
            "duplicates": duplicates,
            "rejected": rejected,
        },
        user=user,
    )
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Duplicate usage record conflict occurred during import."}), 409

    return jsonify({"batch": batch.to_dict(include_errors=True)}), 201


@inventory_bp.route("/usage/imports", methods=["GET"])
@roles_required("purchase_officer", "admin")
def list_usage_imports():
    batches = UsageImport.query.order_by(UsageImport.created_at.desc()).limit(100).all()
    return jsonify({"imports": [b.to_dict(include_errors=False) for b in batches]})


@inventory_bp.route("/usage/imports/<int:batch_id>", methods=["GET"])
@roles_required("purchase_officer", "admin")
def get_usage_import_detail(batch_id):
    batch = db.session.get(UsageImport, batch_id)
    if not batch:
        return jsonify({"error": "Import batch not found"}), 404
    return jsonify({"batch": batch.to_dict(include_errors=True)})


@inventory_bp.route("/usage/imports/<int:batch_id>/report", methods=["GET"])
@roles_required("purchase_officer", "admin")
def download_import_report(batch_id):
    batch = db.session.get(UsageImport, batch_id)
    if not batch:
        return jsonify({"error": "Import batch not found"}), 404
    errors = json.loads(batch.error_report_json) if batch.error_report_json else []
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["row_number", "school", "item", "month", "quantity", "status", "reason"])
    for e in errors:
        writer.writerow([e.get("row"), e.get("school"), e.get("item"), e.get("month"), e.get("quantity"), e.get("status"), e.get("reason")])
    return Response(
        out.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={batch.batch_code}_report.csv"},
    )


@inventory_bp.route("/usage/history", methods=["GET"])
@auth_required
def list_usage_history():
    user = get_current_user()
    school_id, err = enforce_school_scope(user, request.args.get("school_id"))
    if err:
        return err
    item_id = request.args.get("item_id")
    q = MonthlyUsage.query
    if school_id is not None:
        q = q.filter(MonthlyUsage.school_id == school_id)
    if item_id:
        q = q.filter(MonthlyUsage.item_id == int(item_id))
    rows = q.order_by(MonthlyUsage.usage_month.desc()).limit(300).all()
    return jsonify({"usage": [r.to_dict() for r in rows]})


# ─── School Calendar (Module 7) ───────────────────────────────────────────────

@inventory_bp.route("/calendar", methods=["GET"])
@auth_required
def list_calendar_events():
    user = get_current_user()
    school_id, err = enforce_school_scope(user, request.args.get("school_id"))
    if err:
        return err
    q = SchoolCalendar.query
    if school_id is not None:
        q = q.filter((SchoolCalendar.school_id == school_id) | (SchoolCalendar.school_id.is_(None)))
    event_type = request.args.get("event_type")
    if event_type and event_type != "all":
        q = q.filter(SchoolCalendar.event_type == event_type)
    events = q.order_by(SchoolCalendar.start_date.asc()).all()
    return jsonify({"events": [e.to_dict() for e in events]})


@inventory_bp.route("/calendar", methods=["POST"])
@roles_required("admin", "purchase_officer", "principal")
def create_calendar_event():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    req_sid = data.get("school_id")
    if req_sid in ("", "all", None) and user.role.name in ("admin", "purchase_officer"):
        school_id = None
    else:
        school_id, err = enforce_school_scope(user, req_sid)
        if err:
            return err

    name = (data.get("event_name") or "").strip()
    ev_type = (data.get("event_type") or "").strip().lower()
    if not name or ev_type not in ("term", "exam", "holiday", "vacation"):
        return jsonify({"error": "event_name and valid event_type (term, exam, holiday, vacation) are required"}), 400
    try:
        sd = parse_date(data.get("start_date"), "start_date")
        ed = parse_date(data.get("end_date"), "end_date")
        if ed < sd:
            return jsonify({"error": "end_date must be >= start_date"}), 400
        factor = parse_decimal(data.get("demand_factor", 1.0), "demand_factor", min_value=0)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    ev = SchoolCalendar(
        school_id=school_id,
        event_name=name,
        event_type=ev_type,
        start_date=sd,
        end_date=ed,
        demand_factor=factor,
        notes=data.get("notes"),
    )
    db.session.add(ev)
    db.session.flush()
    log_audit("create_calendar_event", "school_calendar", ev.id, {"event_name": name, "event_type": ev_type}, user=user, school_id=school_id)
    db.session.commit()
    return jsonify({"event": ev.to_dict()}), 201


@inventory_bp.route("/calendar/<int:event_id>", methods=["DELETE"])
@roles_required("admin", "purchase_officer")
def delete_calendar_event(event_id):
    ev = db.session.get(SchoolCalendar, event_id)
    if not ev:
        return jsonify({"error": "Calendar event not found"}), 404
    db.session.delete(ev)
    log_audit("delete_calendar_event", "school_calendar", event_id, {"event_name": ev.event_name}, user=get_current_user())
    db.session.commit()
    return jsonify({"message": "Deleted"})
