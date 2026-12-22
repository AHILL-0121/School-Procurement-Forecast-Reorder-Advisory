import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from flask import Blueprint, request, jsonify
from sqlalchemy import func

from app.extensions import db
from app.models.core import School
from app.models.catalogue import Item, ItemCategory, SchoolItemSetting, Supplier, SupplierItem
from app.models.inventory import MonthlyUsage
from app.models.procurement import PurchaseOrder, PurchaseOrderItem
from app.models.analytics import Forecast, ForecastEvaluation, ReorderRecommendation, SupplierEvaluation
from app.middleware.auth import auth_required, roles_required, get_current_user, enforce_school_scope
from app.services.inventory_service import get_stock_map
from app.services.supplier_service import evaluate_all_suppliers
from app.services.nl_assistant_service import answer_procurement_question
from app.ml.forecasting import run_demand_forecasting, generate_reorder_recommendations, MODEL_VERSION
from app.utils.validators import parse_int, parse_date, compute_reorder_qty
from app.utils.audit import log_audit

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.route("/dashboard", methods=["GET"])
@auth_required
def dashboard():
    user = get_current_user()
    school_id, err = enforce_school_scope(user, request.args.get("school_id"))
    if err:
        return err

    category_id = request.args.get("category_id")
    supplier_id = request.args.get("supplier_id")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    cat_int = int(category_id) if category_id and category_id not in ("all", "") else None
    sup_int = int(supplier_id) if supplier_id and supplier_id not in ("all", "") else None
    d_from = parse_date(date_from, "date_from", allow_none=True) if date_from else None
    d_to = parse_date(date_to, "date_to", allow_none=True) if date_to else None

    # 1. Total catalogue items
    item_q = Item.query.filter_by(is_active=True)
    if cat_int:
        item_q = item_q.filter(Item.category_id == cat_int)
    total_items = item_q.count()

    # 2. Stock value by school & items below safety stock
    stock_map = get_stock_map(school_id=school_id)
    schools = School.query.filter_by(is_active=True)
    if school_id is not None:
        schools = schools.filter(School.id == school_id)
    schools = schools.all()

    settings_q = (
        db.session.query(SchoolItemSetting, Item, School)
        .join(Item, SchoolItemSetting.item_id == Item.id)
        .join(School, SchoolItemSetting.school_id == School.id)
        .filter(Item.is_active.is_(True), School.is_active.is_(True))
    )
    if school_id is not None:
        settings_q = settings_q.filter(SchoolItemSetting.school_id == school_id)
    if cat_int:
        settings_q = settings_q.filter(Item.category_id == cat_int)

    stock_value_by_school = {s.id: {"school_id": s.id, "school_code": s.school_code, "school_name": s.name, "stock_value": 0.0, "low_stock_items": 0} for s in schools}
    below_safety_list = []

    for setting, item, school in settings_q.all():
        curr = stock_map.get((school.id, item.id), int(setting.opening_balance or 0))
        val = curr * float(item.reference_unit_cost or 0)
        if school.id in stock_value_by_school:
            stock_value_by_school[school.id]["stock_value"] += val
        if curr < int(setting.safety_stock or 0):
            if school.id in stock_value_by_school:
                stock_value_by_school[school.id]["low_stock_items"] += 1
            below_safety_list.append({
                "school_id": school.id,
                "school_code": school.school_code,
                "school_name": school.name,
                "item_id": item.id,
                "item_code": item.item_code,
                "item_name": item.name,
                "category_name": item.category.name if item.category else None,
                "current_stock": curr,
                "safety_stock": int(setting.safety_stock),
                "shortfall": int(setting.safety_stock) - curr,
            })

    for v in stock_value_by_school.values():
        v["stock_value"] = round(v["stock_value"], 2)

    below_safety_list.sort(key=lambda x: x["shortfall"], reverse=True)

    # 3. Open POs & pending principal approvals
    po_q = PurchaseOrder.query
    if school_id is not None:
        po_q = po_q.filter(PurchaseOrder.school_id == school_id)
    if sup_int:
        po_q = po_q.filter(PurchaseOrder.supplier_id == sup_int)
    if d_from:
        po_q = po_q.filter(PurchaseOrder.order_date >= d_from)
    if d_to:
        po_q = po_q.filter(PurchaseOrder.order_date <= d_to)

    all_pos = po_q.all()
    open_pos = [p for p in all_pos if p.status in ("draft", "approved", "sent", "partly_received")]
    pending_principal_pos = [
        p for p in open_pos
        if p.status == "draft" and p.requires_principal_approval and not p.is_principal_approved
    ]

    # 4. Monthly spending by category
    spend_q = (
        db.session.query(
            PurchaseOrder.order_date,
            ItemCategory.name,
            PurchaseOrderItem.line_total,
        )
        .join(PurchaseOrderItem, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .join(Item, PurchaseOrderItem.item_id == Item.id)
        .join(ItemCategory, Item.category_id == ItemCategory.id)
        .filter(PurchaseOrder.status.notin_(["draft", "cancelled"]))
    )
    if school_id is not None:
        spend_q = spend_q.filter(PurchaseOrder.school_id == school_id)
    if sup_int:
        spend_q = spend_q.filter(PurchaseOrder.supplier_id == sup_int)
    if cat_int:
        spend_q = spend_q.filter(Item.category_id == cat_int)
    if d_from:
        spend_q = spend_q.filter(PurchaseOrder.order_date >= d_from)
    if d_to:
        spend_q = spend_q.filter(PurchaseOrder.order_date <= d_to)

    monthly_cat = defaultdict(lambda: defaultdict(float))
    cat_totals = defaultdict(float)
    for odate, cname, ltot in spend_q.all():
        mkey = odate.strftime("%Y-%m")
        val = float(ltot or 0)
        monthly_cat[mkey][cname] += val
        cat_totals[cname] += val

    monthly_spending = []
    for mkey in sorted(monthly_cat.keys())[-12:]:
        row = {"month": mkey}
        for cname, v in monthly_cat[mkey].items():
            row[cname] = round(v, 2)
        row["total"] = round(sum(monthly_cat[mkey].values()), 2)
        monthly_spending.append(row)

    # 5. Supplier late deliveries & on-time delivery rate
    sup_stats = defaultdict(lambda: {"completed": 0, "on_time": 0, "late": 0})
    suppliers_map = {s.id: s for s in Supplier.query.all()}
    for po in all_pos:
        if po.status in ("received", "closed") and po.promised_delivery_date and po.actual_completion_date:
            st = sup_stats[po.supplier_id]
            st["completed"] += 1
            if po.actual_completion_date <= po.promised_delivery_date:
                st["on_time"] += 1
            else:
                st["late"] += 1

    supplier_performance = []
    for sid, st in sup_stats.items():
        sp = suppliers_map.get(sid)
        if not sp:
            continue
        rate = round(st["on_time"] / st["completed"] * 100.0, 1) if st["completed"] > 0 else 0.0
        supplier_performance.append({
            "supplier_id": sid,
            "supplier_code": sp.supplier_code,
            "supplier_name": sp.name,
            "completed_orders": st["completed"],
            "on_time_orders": st["on_time"],
            "late_deliveries": st["late"],
            "on_time_rate": rate,
            "is_provisional": st["completed"] < 3,
        })
    supplier_performance.sort(key=lambda x: x["late_deliveries"], reverse=True)

    # 6. Upcoming shortages & AI reorder recommendations
    rec_q = ReorderRecommendation.query.filter_by(status="pending")
    if school_id is not None:
        rec_q = rec_q.filter(ReorderRecommendation.school_id == school_id)
    if sup_int:
        rec_q = rec_q.filter(ReorderRecommendation.recommended_supplier_id == sup_int)
    if cat_int:
        rec_q = rec_q.join(Item, ReorderRecommendation.item_id == Item.id).filter(Item.category_id == cat_int)
    pending_recs = rec_q.order_by(ReorderRecommendation.predicted_shortage_date.asc()).limit(10).all()
    total_pending_recs = rec_q.count()

    return jsonify({
        "summary": {
            "total_catalogue_items": total_items,
            "total_stock_value": round(sum(s["stock_value"] for s in stock_value_by_school.values()), 2),
            "items_below_safety_stock": len(below_safety_list),
            "open_purchase_orders": len(open_pos),
            "pending_principal_approvals": len(pending_principal_pos),
            "total_late_deliveries": sum(s["late_deliveries"] for s in supplier_performance),
            "pending_reorder_recommendations": total_pending_recs,
            "total_spend": round(sum(cat_totals.values()), 2),
        },
        "stock_value_by_school": list(stock_value_by_school.values()),
        "monthly_spending_by_category": monthly_spending,
        "spending_by_category": [{"category": k, "total": round(v, 2)} for k, v in sorted(cat_totals.items())],
        "supplier_performance": supplier_performance,
        "below_safety_stock": below_safety_list[:15],
        "upcoming_shortages": [r.to_dict() for r in pending_recs],
        "scope": {
            "school_id": school_id,
            "category_id": cat_int,
            "supplier_id": sup_int,
            "date_from": date_from,
            "date_to": date_to,
            "calculation_basis": "Stock value = current ledger stock × item reference unit cost. Spend = approved/completed PO line totals incl. GST.",
        },
    })


# ─── AI Demand Forecasting & Evaluation (Module 9) ───────────────────────────

@analytics_bp.route("/forecasts/run", methods=["POST"])
@roles_required("purchase_officer", "admin")
def trigger_forecasts():
    result = run_demand_forecasting()
    if "error" in result:
        return jsonify(result), 400
    recs = generate_reorder_recommendations()
    result["reorder_recommendations_generated"] = len(recs)
    log_audit(
        "run_forecast_engine", "forecast", MODEL_VERSION,
        {"forecasts": result["forecasts_generated"], "recommendations": len(recs)},
        user=get_current_user(),
    )
    db.session.commit()
    return jsonify(result)


@analytics_bp.route("/forecasts/evaluation", methods=["GET"])
@auth_required
def get_forecast_evaluation():
    rows = (
        ForecastEvaluation.query.filter_by(model_version=MODEL_VERSION)
        .all()
    )
    # Sort so Overall is last
    ordered = sorted(rows, key=lambda r: (r.category_id is None, r.category_name))
    return jsonify({
        "model_version": MODEL_VERSION,
        "evaluations": [r.to_dict() for r in ordered],
        "methodology": (
            "Chronological holdout evaluation: earliest months are used for training, final 3 months are held out. "
            "Model = Calendar-aware Ridge Regression (predicting ratio vs rolling 3-month average). "
            "Baseline = Plain average of the preceding 3 months. Metric = Mean Absolute Error (MAE). "
            "Categories where baseline achieves lower MAE are explicitly marked."
        ),
    })


@analytics_bp.route("/forecasts", methods=["GET"])
@auth_required
def list_forecasts():
    user = get_current_user()
    school_id, err = enforce_school_scope(user, request.args.get("school_id"))
    if err:
        return err
    item_id = request.args.get("item_id")
    category_id = request.args.get("category_id")

    q = Forecast.query.filter_by(model_version=MODEL_VERSION)
    if school_id is not None:
        q = q.filter(Forecast.school_id == school_id)
    if item_id:
        q = q.filter(Forecast.item_id == int(item_id))
    if category_id and category_id != "all":
        q = q.join(Item, Forecast.item_id == Item.id).filter(Item.category_id == int(category_id))

    page = max(1, int(request.args.get("page", 1)))
    per_page = min(300, max(12, int(request.args.get("per_page", 60))))
    pag = q.order_by(Forecast.school_id, Forecast.item_id, Forecast.target_month).paginate(
        page=page, per_page=per_page, error_out=False
    )

    result = {
        "forecasts": [f.to_dict() for f in pag.items],
        "total": pag.total,
        "page": pag.page,
        "pages": pag.pages,
    }

    # If a specific school+item is selected, also return its historical series for chart plotting
    if school_id and item_id:
        hist = (
            MonthlyUsage.query.filter_by(school_id=school_id, item_id=int(item_id))
            .order_by(MonthlyUsage.usage_month.asc())
            .all()
        )
        result["history"] = [
            {"month": h.usage_month.strftime("%Y-%m"), "actual": float(h.quantity_used)}
            for h in hist
        ]

    return jsonify(result)


# ─── Reorder Advisory (Module 10) ────────────────────────────────────────────

@analytics_bp.route("/reorder-recommendations", methods=["GET"])
@roles_required("purchase_officer", "admin", "principal")
def list_reorder_recommendations():
    user = get_current_user()
    school_id, err = enforce_school_scope(user, request.args.get("school_id"))
    if err:
        return err
    status = request.args.get("status", "pending")
    supplier_id = request.args.get("supplier_id")

    q = ReorderRecommendation.query
    if school_id is not None:
        q = q.filter(ReorderRecommendation.school_id == school_id)
    if status and status != "all":
        q = q.filter(ReorderRecommendation.status == status)
    if supplier_id and supplier_id != "all":
        q = q.filter(ReorderRecommendation.recommended_supplier_id == int(supplier_id))

    rows = q.order_by(ReorderRecommendation.predicted_shortage_date.asc(), ReorderRecommendation.id.asc()).all()
    return jsonify({
        "recommendations": [r.to_dict() for r in rows],
        "total": len(rows),
    })


@analytics_bp.route("/reorder-recommendations/generate", methods=["POST"])
@roles_required("purchase_officer", "admin")
def regenerate_reorders():
    recs = generate_reorder_recommendations()
    return jsonify({
        "generated": len(recs),
        "recommendations": [r.to_dict() for r in recs[:50]],
    })


@analytics_bp.route("/reorder-recommendations/<int:rec_id>/decision", methods=["POST"])
@roles_required("purchase_officer", "admin")
def decide_reorder(rec_id):
    """
    SRS FR-101..105:
      - accept: creates/appends line to a draft PO grouped by (school_id, supplier_id)
      - edit: revalidates quantity against pack size & MOQ, then adds to draft PO
      - dismiss: REQUIRES a non-empty dismissal_reason
    """
    user = get_current_user()
    rec = db.session.get(ReorderRecommendation, rec_id)
    if not rec:
        return jsonify({"error": "Recommendation not found"}), 404
    if rec.status != "pending":
        return jsonify({"error": f"Recommendation already processed (status: {rec.status})"}), 400

    data = request.get_json(silent=True) or {}
    decision = (data.get("decision") or "").strip().lower()

    if decision == "dismiss":
        reason = (data.get("dismissal_reason") or "").strip()
        if not reason:
            return jsonify({"error": "A non-empty dismissal reason is required."}), 400
        rec.status = "dismissed"
        rec.dismissal_reason = reason
        rec.reviewed_by = user.id
        rec.reviewed_at = datetime.now(timezone.utc)
        log_audit(
            "dismiss_reorder", "reorder_recommendation", rec.id,
            {"reason": reason, "school_id": rec.school_id, "item_id": rec.item_id},
            user=user, school_id=rec.school_id,
        )
        db.session.commit()
        return jsonify({"recommendation": rec.to_dict()})

    if decision not in ("accept", "edit"):
        return jsonify({"error": "decision must be 'accept', 'edit', or 'dismiss'"}), 400

    qty = rec.suggested_qty
    if decision == "edit":
        try:
            raw_edit = parse_int(data.get("quantity"), "quantity", min_value=1)
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
        # Revalidate edited qty against pack size & MOQ
        qty = compute_reorder_qty(raw_edit, rec.pack_size, rec.moq)

    supplier_id = int(data.get("supplier_id") or rec.recommended_supplier_id or 0)
    if not supplier_id:
        si = SupplierItem.query.filter_by(item_id=rec.item_id).first()
        supplier_id = si.supplier_id if si else None
    if not supplier_id:
        return jsonify({"error": "No supplier assigned to this item. Map a supplier first."}), 400

    # Group accepted lines into an existing draft PO for the SAME (school_id, supplier_id)
    from app.routes.procurement import _recompute_po_totals
    po = PurchaseOrder.query.filter_by(
        school_id=rec.school_id,
        supplier_id=supplier_id,
        status="draft",
    ).order_by(PurchaseOrder.created_at.desc()).first()

    if not po:
        today = date.today()
        po = PurchaseOrder(
            po_number=f"PO-{today.strftime('%Y%m')}-{uuid.uuid4().hex[:5].upper()}",
            school_id=rec.school_id,
            supplier_id=supplier_id,
            status="draft",
            order_date=today,
            promised_delivery_date=today + timedelta(days=rec.lead_time_days),
            other_charges=Decimal("0.00"),
            notes="Generated from accepted AI Reorder Advisory suggestions.",
            created_by=user.id,
        )
        db.session.add(po)
        db.session.flush()

    si = SupplierItem.query.filter_by(supplier_id=supplier_id, item_id=rec.item_id).first()
    item = db.session.get(Item, rec.item_id)
    unit_price = si.base_price_excl_gst if si else item.reference_unit_cost
    gst_rate = si.gst_rate if si else item.standard_gst_rate

    existing_line = PurchaseOrderItem.query.filter_by(purchase_order_id=po.id, item_id=rec.item_id).first()
    if existing_line:
        existing_line.ordered_qty += qty
    else:
        db.session.add(PurchaseOrderItem(
            purchase_order_id=po.id,
            item_id=rec.item_id,
            ordered_qty=qty,
            unit_price=unit_price,
            gst_rate=gst_rate,
            line_subtotal=Decimal("0"),
            line_gst=Decimal("0"),
            line_total=Decimal("0"),
            source_recommendation_id=rec.id,
        ))

    db.session.flush()
    _recompute_po_totals(po)

    rec.status = "edited" if decision == "edit" else "accepted"
    rec.final_qty = qty
    rec.reviewed_by = user.id
    rec.reviewed_at = datetime.now(timezone.utc)
    rec.created_po_id = po.id

    log_audit(
        f"{decision}_reorder", "reorder_recommendation", rec.id,
        {"po_number": po.po_number, "final_qty": qty, "supplier_id": supplier_id},
        user=user, school_id=rec.school_id,
    )
    db.session.commit()
    return jsonify({"recommendation": rec.to_dict(), "purchase_order": po.to_dict(include_details=True)})


# ─── Reports ─────────────────────────────────────────────────────────────────

@analytics_bp.route("/reports/supplier-performance", methods=["GET"])
@auth_required
def report_supplier_performance():
    evals = SupplierEvaluation.query.all()
    if not evals:
        evals = evaluate_all_suppliers()
    evals.sort(key=lambda e: (e.overall_score is None, -(float(e.overall_score) if e.overall_score is not None else 0.0)))
    return jsonify({
        "suppliers": [e.to_dict() for e in evals],
        "calculation_basis": "On-time rate = completed orders received in full on/before promised date ÷ total completed orders with promised date × 100.",
    })


# ─── Natural Language Assistant (Module 15) ─────────────────────────────────

@analytics_bp.route("/assistant/query", methods=["POST"])
@roles_required("purchase_officer", "admin", "principal")
def assistant_query():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    result = answer_procurement_question(question, user)
    if "error" in result and result.get("status") == 400:
        return jsonify({"error": result["error"]}), 400

    log_audit(
        "nl_assistant_query", "assistant", None,
        {"question": question[:200], "refused": result.get("refused", False), "mode": result.get("db_connection_mode")},
        user=user,
    )
    db.session.commit()
    return jsonify(result)
