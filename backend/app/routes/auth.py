from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token
from app.extensions import db
from app.models.core import School, Role, User, AuditLog, SystemConfig
from app.models.base import utcnow
from app.middleware.auth import auth_required, roles_required, get_current_user, is_all_schools_role
from app.utils.security import hash_password, verify_password
from app.utils.validators import validate_email
from app.utils.audit import log_audit

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400

    user = User.query.filter(
        (User.username == username) | (User.email == username)
    ).first()
    if not user or not verify_password(password, user.password_hash):
        return jsonify({"error": "Invalid username or password"}), 401
    if not user.is_active:
        return jsonify({"error": "Account is deactivated. Contact administrator."}), 403

    user.last_login_at = utcnow()
    log_audit("login", "user", user.id, {"username": user.username}, user=user)
    db.session.commit()

    token = create_access_token(
        identity=str(user.id),
        additional_claims={
            "role": user.role.name if user.role else None,
            "school_id": user.assigned_school_id,
        },
    )
    return jsonify({
        "access_token": token,
        "user": user.to_dict(),
    })


@auth_bp.route("/auth/me", methods=["GET"])
@auth_required
def me():
    user = get_current_user()
    return jsonify({"user": user.to_dict()})


@auth_bp.route("/auth/logout", methods=["POST"])
@auth_required
def logout():
    user = get_current_user()
    log_audit("logout", "user", user.id, user=user, commit=True)
    return jsonify({"message": "Logged out successfully"})


@auth_bp.route("/roles", methods=["GET"])
@auth_required
def list_roles():
    roles = Role.query.order_by(Role.id).all()
    return jsonify({"roles": [r.to_dict() for r in roles]})


@auth_bp.route("/schools", methods=["GET"])
@auth_required
def list_schools():
    user = get_current_user()
    q = School.query
    if not is_all_schools_role(user):
        q = q.filter(School.id == user.assigned_school_id)
    schools = q.order_by(School.id).all()
    return jsonify({"schools": [s.to_dict() for s in schools]})


@auth_bp.route("/schools", methods=["POST"])
@roles_required("admin")
def create_school():
    data = request.get_json(silent=True) or {}
    code = (data.get("school_code") or "").strip().upper()
    name = (data.get("name") or "").strip()
    if not code or not name:
        return jsonify({"error": "school_code and name are required"}), 400
    if School.query.filter_by(school_code=code).first():
        return jsonify({"error": f"School code '{code}' already exists"}), 409

    school = School(
        school_code=code,
        name=name,
        address=data.get("address"),
        city=data.get("city"),
        contact_email=data.get("contact_email"),
        contact_phone=data.get("contact_phone"),
        student_count=int(data.get("student_count") or 0),
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(school)
    db.session.flush()
    log_audit("create_school", "school", school.id, {"school_code": code, "name": name}, user=get_current_user())
    db.session.commit()
    return jsonify({"school": school.to_dict()}), 201


@auth_bp.route("/schools/<int:school_id>", methods=["PUT"])
@roles_required("admin")
def update_school(school_id):
    school = db.session.get(School, school_id)
    if not school:
        return jsonify({"error": "School not found"}), 404
    data = request.get_json(silent=True) or {}
    for field in ("name", "address", "city", "contact_email", "contact_phone"):
        if field in data:
            setattr(school, field, data[field])
    if "student_count" in data:
        school.student_count = int(data["student_count"] or 0)
    if "is_active" in data:
        school.is_active = bool(data["is_active"])
    log_audit("update_school", "school", school.id, data, user=get_current_user())
    db.session.commit()
    return jsonify({"school": school.to_dict()})


@auth_bp.route("/users", methods=["GET"])
@roles_required("admin")
def list_users():
    users = User.query.order_by(User.id).all()
    return jsonify({"users": [u.to_dict() for u in users]})


@auth_bp.route("/users", methods=["POST"])
@roles_required("admin")
def create_user():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip().lower()
    full_name = (data.get("full_name") or "").strip()
    password = data.get("password") or ""
    role_name = (data.get("role") or "").strip()
    role_id = data.get("role_id")

    if not username or not email or not full_name or len(password) < 6:
        return jsonify({"error": "username, email, full_name, and password (min 6 chars) are required"}), 400
    if not validate_email(email):
        return jsonify({"error": "Invalid email address"}), 400
    if User.query.filter((User.username == username) | (User.email == email)).first():
        return jsonify({"error": "Username or email already exists"}), 409

    role = db.session.get(Role, int(role_id)) if role_id else Role.query.filter_by(name=role_name).first()
    if not role:
        return jsonify({"error": "Valid role is required"}), 400

    school_id = data.get("assigned_school_id")
    if role.name in ("store_keeper", "principal") and not school_id:
        return jsonify({"error": f"Assigned school is required for role '{role.display_name}'"}), 400
    if school_id:
        if not db.session.get(School, int(school_id)):
            return jsonify({"error": "Assigned school not found"}), 404
        school_id = int(school_id)
    else:
        school_id = None

    user = User(
        username=username,
        email=email,
        full_name=full_name,
        password_hash=hash_password(password),
        role_id=role.id,
        assigned_school_id=school_id,
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(user)
    db.session.flush()
    log_audit(
        "create_user", "user", user.id,
        {"username": username, "role": role.name, "school_id": school_id},
        user=get_current_user(),
    )
    db.session.commit()
    return jsonify({"user": user.to_dict()}), 201


@auth_bp.route("/users/<int:user_id>", methods=["PUT"])
@roles_required("admin")
def update_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    data = request.get_json(silent=True) or {}
    if "full_name" in data and data["full_name"].strip():
        user.full_name = data["full_name"].strip()
    if "email" in data and data["email"].strip():
        if not validate_email(data["email"]):
            return jsonify({"error": "Invalid email"}), 400
        user.email = data["email"].strip().lower()
    if "role" in data or "role_id" in data:
        role = (
            db.session.get(Role, int(data["role_id"]))
            if data.get("role_id")
            else Role.query.filter_by(name=data.get("role")).first()
        )
        if not role:
            return jsonify({"error": "Invalid role"}), 400
        user.role_id = role.id
    if "assigned_school_id" in data:
        user.assigned_school_id = int(data["assigned_school_id"]) if data["assigned_school_id"] else None
    if "is_active" in data:
        user.is_active = bool(data["is_active"])
    if data.get("password"):
        if len(data["password"]) < 6:
            return jsonify({"error": "Password must be at least 6 characters"}), 400
        user.password_hash = hash_password(data["password"])

    log_audit("update_user", "user", user.id, {"updated_fields": list(data.keys())}, user=get_current_user())
    db.session.commit()
    return jsonify({"user": user.to_dict()})


@auth_bp.route("/audit-logs", methods=["GET"])
@roles_required("admin", "purchase_officer")
def list_audit_logs():
    page = max(1, int(request.args.get("page", 1)))
    per_page = min(100, max(10, int(request.args.get("per_page", 30))))
    action = request.args.get("action")
    entity_type = request.args.get("entity_type")
    q = AuditLog.query
    if action:
        q = q.filter(AuditLog.action == action)
    if entity_type:
        q = q.filter(AuditLog.entity_type == entity_type)
    pag = q.order_by(AuditLog.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify({
        "logs": [l.to_dict() for l in pag.items],
        "total": pag.total,
        "page": pag.page,
        "pages": pag.pages,
    })


@auth_bp.route("/config", methods=["GET"])
@auth_required
def get_config():
    configs = SystemConfig.query.order_by(SystemConfig.config_key).all()
    return jsonify({"configs": [c.to_dict() for c in configs]})


@auth_bp.route("/config", methods=["PUT"])
@roles_required("admin")
def update_config():
    data = request.get_json(silent=True) or {}
    key = (data.get("config_key") or "").strip()
    val = str(data.get("config_value", "")).strip()
    if not key:
        return jsonify({"error": "config_key is required"}), 400
    cfg = SystemConfig.query.filter_by(config_key=key).first()
    user = get_current_user()
    if not cfg:
        cfg = SystemConfig(config_key=key, config_value=val, description=data.get("description"), updated_by=user.id)
        db.session.add(cfg)
    else:
        cfg.config_value = val
        cfg.updated_by = user.id
    log_audit("update_config", "system_config", key, {"value": val}, user=user)
    db.session.commit()
    return jsonify({"config": cfg.to_dict()})
