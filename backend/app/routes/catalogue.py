from decimal import Decimal
from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models.core import School
from app.models.catalogue import ItemCategory, Item, SchoolItemSetting, Supplier, SupplierItem
from app.models.procurement import PurchaseOrder, PurchaseOrderItem
from app.middleware.auth import auth_required, roles_required, get_current_user, enforce_school_scope
from app.services.supplier_service import evaluate_all_suppliers, get_latest_supplier_metrics, compare_suppliers_for_item
from app.utils.validators import validate_gstin, validate_email, parse_decimal, parse_int, parse_date
from app.utils.audit import log_audit

catalogue_bp = Blueprint("catalogue", __name__)


@catalogue_bp.route("/categories", methods=["GET"])
@auth_required
def list_categories():
    cats = ItemCategory.query.order_by(ItemCategory.name).all()
    return jsonify({"categories": [c.to_dict() for c in cats]})


@catalogue_bp.route("/items", methods=["GET"])
@auth_required
def list_items():
    user = get_current_user()
    search = (request.args.get("search") or "").strip()
    category_id = request.args.get("category_id")
    status = request.args.get("status", "all")
    page = max(1, int(request.args.get("page", 1)))
    per_page = min(250, max(10, int(request.args.get("per_page", 25))))
    include_settings = request.args.get("include_settings", "false").lower() == "true"

    q = Item.query
    if search:
        like = f"%{search}%"
        q = q.filter(
            (Item.name.ilike(like)) | (Item.item_code.ilike(like)) | (Item.description.ilike(like))
        )
    if category_id and category_id != "all":
        q = q.filter(Item.category_id == int(category_id))
    if status == "active":
        q = q.filter(Item.is_active.is_(True))
    elif status == "inactive":
        q = q.filter(Item.is_active.is_(False))

    pag = q.order_by(Item.item_code).paginate(page=page, per_page=per_page, error_out=False)
    items_out = []
    for it in pag.items:
        d = it.to_dict(include_school_settings=include_settings)
        if include_settings and user.role.name not in ("purchase_officer", "admin"):
            d["school_settings"] = [
                s for s in d.get("school_settings", []) if s["school_id"] == user.assigned_school_id
            ]
        items_out.append(d)

    return jsonify({
        "items": items_out,
        "total": pag.total,
        "page": pag.page,
        "pages": pag.pages,
        "per_page": per_page,
    })


@catalogue_bp.route("/items/<int:item_id>", methods=["GET"])
@auth_required
def get_item(item_id):
    user = get_current_user()
    item = db.session.get(Item, item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    data = item.to_dict(include_school_settings=True)
    if user.role.name not in ("purchase_officer", "admin"):
        data["school_settings"] = [
            s for s in data["school_settings"] if s["school_id"] == user.assigned_school_id
        ]
    s_items = SupplierItem.query.filter_by(item_id=item_id).all()
    data["suppliers"] = [si.to_dict() for si in s_items]
    return jsonify({"item": data})


@catalogue_bp.route("/items", methods=["POST"])
@roles_required("admin", "purchase_officer")
def create_item():
    data = request.get_json(silent=True) or {}
    code = (data.get("item_code") or "").strip().upper()
    name = (data.get("name") or "").strip()
    if not code or not name:
        return jsonify({"error": "item_code and name are required"}), 400
    if Item.query.filter_by(item_code=code).first():
        return jsonify({"error": f"Item code '{code}' already exists"}), 409

    try:
        cat_id = parse_int(data.get("category_id"), "category_id", min_value=1)
        if not db.session.get(ItemCategory, cat_id):
            return jsonify({"error": "Category not found"}), 404
        pack_size = parse_int(data.get("pack_size", 1), "pack_size", min_value=1)
        moq = parse_int(data.get("moq", 1), "moq", min_value=1)
        gst_rate = parse_decimal(data.get("standard_gst_rate", 12), "standard_gst_rate", min_value=0)
        ref_cost = parse_decimal(data.get("reference_unit_cost", 0), "reference_unit_cost", min_value=0)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    item = Item(
        item_code=code,
        name=name,
        description=data.get("description"),
        category_id=cat_id,
        base_unit=(data.get("base_unit") or "unit").strip(),
        pack_unit=(data.get("pack_unit") or "pack").strip(),
        pack_size=pack_size,
        moq=moq,
        standard_gst_rate=gst_rate,
        reference_unit_cost=ref_cost,
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(item)
    db.session.flush()

    # Initialize school-specific safety stock settings for all schools
    for sc in School.query.all():
        sc_ss = 10
        if isinstance(data.get("school_safety_stock"), dict):
            sc_ss = int(data["school_safety_stock"].get(str(sc.id), 10))
        db.session.add(SchoolItemSetting(
            school_id=sc.id,
            item_id=item.id,
            safety_stock=sc_ss,
            minimum_level=max(1, sc_ss // 2),
            opening_balance=0,
        ))

    log_audit("create_item", "item", item.id, {"item_code": code, "name": name}, user=get_current_user())
    db.session.commit()
    return jsonify({"item": item.to_dict(include_school_settings=True)}), 201


@catalogue_bp.route("/items/<int:item_id>", methods=["PUT"])
@roles_required("admin", "purchase_officer")
def update_item(item_id):
    item = db.session.get(Item, item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    data = request.get_json(silent=True) or {}
    try:
        if "name" in data and data["name"].strip():
            item.name = data["name"].strip()
        if "description" in data:
            item.description = data["description"]
        if "category_id" in data:
            item.category_id = parse_int(data["category_id"], "category_id", min_value=1)
        if "base_unit" in data:
            item.base_unit = data["base_unit"].strip()
        if "pack_unit" in data:
            item.pack_unit = data["pack_unit"].strip()
        if "pack_size" in data:
            item.pack_size = parse_int(data["pack_size"], "pack_size", min_value=1)
        if "moq" in data:
            item.moq = parse_int(data["moq"], "moq", min_value=1)
        if "standard_gst_rate" in data:
            item.standard_gst_rate = parse_decimal(data["standard_gst_rate"], "standard_gst_rate", min_value=0)
        if "reference_unit_cost" in data:
            item.reference_unit_cost = parse_decimal(data["reference_unit_cost"], "reference_unit_cost", min_value=0)
        if "is_active" in data:
            item.is_active = bool(data["is_active"])
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    log_audit("update_item", "item", item.id, {"item_code": item.item_code}, user=get_current_user())
    db.session.commit()
    return jsonify({"item": item.to_dict(include_school_settings=True)})


@catalogue_bp.route("/items/<int:item_id>/school-settings", methods=["PUT"])
@roles_required("admin", "purchase_officer", "store_keeper")
def update_school_item_setting(item_id):
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    school_id, err = enforce_school_scope(user, data.get("school_id"))
    if err:
        return err
    if not school_id:
        return jsonify({"error": "school_id is required"}), 400
    if not db.session.get(Item, item_id):
        return jsonify({"error": "Item not found"}), 404

    try:
        safety_stock = parse_int(data.get("safety_stock"), "safety_stock", min_value=0)
        min_level = parse_int(data.get("minimum_level", safety_stock // 2), "minimum_level", min_value=0)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    setting = SchoolItemSetting.query.filter_by(school_id=school_id, item_id=item_id).first()
    if not setting:
        setting = SchoolItemSetting(school_id=school_id, item_id=item_id, opening_balance=0)
        db.session.add(setting)
    setting.safety_stock = safety_stock
    setting.minimum_level = min_level

    log_audit(
        "update_safety_stock", "school_item_setting", f"{school_id}-{item_id}",
        {"safety_stock": safety_stock, "minimum_level": min_level}, user=user, school_id=school_id,
    )
    db.session.commit()
    return jsonify({"setting": setting.to_dict()})


@catalogue_bp.route("/suppliers", methods=["GET"])
@auth_required
def list_suppliers():
    search = (request.args.get("search") or "").strip()
    q = Supplier.query
    if search:
        like = f"%{search}%"
        q = q.filter((Supplier.name.ilike(like)) | (Supplier.supplier_code.ilike(like)) | (Supplier.gstin.ilike(like)))
    suppliers = q.order_by(Supplier.name).all()
    out = []
    for sp in suppliers:
        d = sp.to_dict()
        d["performance"] = get_latest_supplier_metrics(sp.id)
        d["item_count"] = SupplierItem.query.filter_by(supplier_id=sp.id).count()
        out.append(d)
    return jsonify({"suppliers": out})


@catalogue_bp.route("/suppliers/<int:supplier_id>", methods=["GET"])
@auth_required
def get_supplier(supplier_id):
    sp = db.session.get(Supplier, supplier_id)
    if not sp:
        return jsonify({"error": "Supplier not found"}), 404
    d = sp.to_dict()
    d["performance"] = get_latest_supplier_metrics(sp.id)
    d["items"] = [si.to_dict() for si in SupplierItem.query.filter_by(supplier_id=sp.id).all()]
    pos = PurchaseOrder.query.filter_by(supplier_id=sp.id).order_by(PurchaseOrder.order_date.desc()).limit(25).all()
    d["purchase_history"] = [po.to_dict() for po in pos]
    return jsonify({"supplier": d})


@catalogue_bp.route("/suppliers", methods=["POST"])
@roles_required("admin", "purchase_officer")
def create_supplier():
    data = request.get_json(silent=True) or {}
    code = (data.get("supplier_code") or "").strip().upper()
    name = (data.get("name") or "").strip()
    gstin = (data.get("gstin") or "").strip().upper() or None
    email = (data.get("email") or "").strip() or None

    if not code or not name:
        return jsonify({"error": "supplier_code and name are required"}), 400
    if Supplier.query.filter_by(supplier_code=code).first():
        return jsonify({"error": f"Supplier code '{code}' already exists"}), 409
    if gstin and not validate_gstin(gstin):
        return jsonify({"error": "Invalid GSTIN format (expected 15-character alphanumeric GSTIN)"}), 400
    if gstin and Supplier.query.filter_by(gstin=gstin).first():
        return jsonify({"error": f"GSTIN '{gstin}' is already registered"}), 409
    if email and not validate_email(email):
        return jsonify({"error": "Invalid email address"}), 400

    sp = Supplier(
        supplier_code=code,
        name=name,
        gstin=gstin,
        contact_person=data.get("contact_person"),
        email=email,
        phone=data.get("phone"),
        address=data.get("address"),
        payment_terms=data.get("payment_terms") or "Net 30 Days",
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(sp)
    db.session.flush()
    log_audit("create_supplier", "supplier", sp.id, {"supplier_code": code, "name": name}, user=get_current_user())
    db.session.commit()
    return jsonify({"supplier": sp.to_dict()}), 201


@catalogue_bp.route("/suppliers/<int:supplier_id>", methods=["PUT"])
@roles_required("admin", "purchase_officer")
def update_supplier(supplier_id):
    sp = db.session.get(Supplier, supplier_id)
    if not sp:
        return jsonify({"error": "Supplier not found"}), 404
    data = request.get_json(silent=True) or {}
    if "name" in data and data["name"].strip():
        sp.name = data["name"].strip()
    if "gstin" in data:
        gstin = (data["gstin"] or "").strip().upper() or None
        if gstin and not validate_gstin(gstin):
            return jsonify({"error": "Invalid GSTIN format"}), 400
        sp.gstin = gstin
    for field in ("contact_person", "email", "phone", "address", "payment_terms"):
        if field in data:
            setattr(sp, field, data[field])
    if "is_active" in data:
        sp.is_active = bool(data["is_active"])
    log_audit("update_supplier", "supplier", sp.id, {"supplier_code": sp.supplier_code}, user=get_current_user())
    db.session.commit()
    return jsonify({"supplier": sp.to_dict()})


@catalogue_bp.route("/suppliers/<int:supplier_id>/items", methods=["POST"])
@roles_required("admin", "purchase_officer")
def map_supplier_item(supplier_id):
    sp = db.session.get(Supplier, supplier_id)
    if not sp:
        return jsonify({"error": "Supplier not found"}), 404
    data = request.get_json(silent=True) or {}
    try:
        item_id = parse_int(data.get("item_id"), "item_id", min_value=1)
        lead_time = parse_int(data.get("lead_time_days", 7), "lead_time_days", min_value=1, max_value=180)
        price = parse_decimal(data.get("base_price_excl_gst", 0), "base_price_excl_gst", min_value=0)
        gst = parse_decimal(data.get("gst_rate", 12), "gst_rate", min_value=0)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    item = db.session.get(Item, item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404

    si = SupplierItem.query.filter_by(supplier_id=supplier_id, item_id=item_id).first()
    if not si:
        si = SupplierItem(supplier_id=supplier_id, item_id=item_id)
        db.session.add(si)
    si.lead_time_days = lead_time
    si.base_price_excl_gst = price
    si.gst_rate = gst
    si.supplier_pack_size = parse_int(data.get("supplier_pack_size"), "supplier_pack_size", min_value=1, allow_none=True)
    si.supplier_moq = parse_int(data.get("supplier_moq"), "supplier_moq", min_value=1, allow_none=True)
    si.is_preferred = bool(data.get("is_preferred", False))

    log_audit(
        "map_supplier_item", "supplier_item", f"{supplier_id}-{item_id}",
        {"lead_time_days": lead_time, "price": float(price)}, user=get_current_user(),
    )
    db.session.commit()
    return jsonify({"supplier_item": si.to_dict()})


@catalogue_bp.route("/suppliers/evaluate", methods=["POST"])
@roles_required("admin", "purchase_officer")
def run_supplier_eval():
    evals = evaluate_all_suppliers()
    return jsonify({"evaluations": [e.to_dict() for e in evals]})


@catalogue_bp.route("/suppliers/compare-item/<int:item_id>", methods=["GET"])
@auth_required
def compare_item_suppliers(item_id):
    req_date = None
    if request.args.get("required_by_date"):
        try:
            req_date = parse_date(request.args.get("required_by_date"), "required_by_date")
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
    result = compare_suppliers_for_item(item_id, required_by_date=req_date)
    if "error" in result:
        return jsonify(result), 404
    return jsonify(result)
