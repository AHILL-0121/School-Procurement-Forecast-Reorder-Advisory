from functools import wraps
from flask import jsonify, g
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from app.extensions import db
from app.models.core import User


def get_current_user():
    identity = get_jwt_identity()
    if identity is None:
        return None
    try:
        user_id = int(identity)
    except (ValueError, TypeError):
        return None
    if hasattr(g, "current_user") and g.current_user is not None and g.current_user.id == user_id:
        return g.current_user
    user = db.session.get(User, user_id)
    if user and user.is_active:
        g.current_user = user
        return user
    return None


def auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        user = get_current_user()
        if not user:
            return jsonify({"error": "Invalid or inactive user account"}), 401
        return fn(*args, **kwargs)
    return wrapper


def roles_required(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_current_user()
            if not user:
                return jsonify({"error": "Invalid or inactive user account"}), 401
            role_name = user.role.name if user.role else None
            if role_name not in allowed_roles:
                return (
                    jsonify({
                        "error": "Forbidden: insufficient role permissions",
                        "required_roles": list(allowed_roles),
                        "current_role": role_name,
                    }),
                    403,
                )
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def is_all_schools_role(user: User) -> bool:
    return user.role is not None and user.role.name in ("purchase_officer", "admin")


def enforce_school_scope(user: User, requested_school_id=None):
    """
    Returns (effective_school_id, error_response_tuple_or_None).
    - Purchase Officer / Admin: can access any school, or None for consolidated all-school view.
    - Store Keeper / Principal: strictly restricted to user.assigned_school_id.
      If they explicitly request another school_id, return 403 Forbidden.
    """
    if is_all_schools_role(user):
        if requested_school_id is None or str(requested_school_id).strip() in ("", "all"):
            return None, None
        try:
            return int(requested_school_id), None
        except (ValueError, TypeError):
            return None, (jsonify({"error": "Invalid school_id parameter"}), 400)

    assigned = user.assigned_school_id
    if not assigned:
        return None, (jsonify({"error": "User account has no assigned school"}), 403)

    if requested_school_id is not None and str(requested_school_id).strip() not in ("", "all"):
        try:
            req_id = int(requested_school_id)
        except (ValueError, TypeError):
            return None, (jsonify({"error": "Invalid school_id parameter"}), 400)
        if req_id != assigned:
            return None, (
                jsonify({
                    "error": "Forbidden: cross-school data access is not permitted",
                    "assigned_school_id": assigned,
                }),
                403,
            )

    return assigned, None


def assert_record_school_access(user: User, record_school_id: int):
    if is_all_schools_role(user):
        return None
    if user.assigned_school_id != record_school_id:
        return jsonify({"error": "Forbidden: you may only access records for your assigned school"}), 403
    return None
