from functools import wraps
from flask import jsonify, request, g
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from app.extensions import db
from app.models import User


class AuthorizationError(Exception):
    def __init__(self, message="Forbidden", status_code=403):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def get_current_user():
    identity = get_jwt_identity()
    if identity is None:
        return None
    uid = int(identity)
    cached = getattr(g, "current_user", None)
    if cached is not None and cached.id == uid:
        return cached if cached.is_active else None
    user = db.session.get(User, uid)
    if not user or not user.is_active:
        return None
    g.current_user = user
    return user


def has_permission(user, module, action):
    if not user or not user.is_active:
        return False
    if user.portal_type == "admin":
        return True
    target = f"{module}.{action}"
    codes = set(user.permission_codes())
    return (
        target in codes
        or f"{module}.manage" in codes
        or "*" in codes
    )


def has_any_permission(user, checks):
    return any(has_permission(user, m, a) for m, a in checks)


def get_authorized_customer_ids(user):
    """
    Returns None ONLY for unrestricted admins/all-customer roles.
    Returns a sorted list of integer customer IDs for everyone else.
    Customer portal users strictly receive [primary_customer_id] (or []).
    """
    if not user or not user.is_active:
        return []
    if user.portal_type == "customer":
        return [user.primary_customer_id] if user.primary_customer_id else []
    if user.has_all_customers():
        return None
    ids = {
        ca.customer_id
        for ca in user.customer_accesses
        if ca.is_active()
    }
    return sorted(ids)


def can_access_customer(user, customer_id):
    if customer_id is None:
        # Shared/corporate records are readable by internal/admin; customer only if explicitly allowed by caller
        return user.portal_type in ("internal", "admin")
    allowed = get_authorized_customer_ids(user)
    if allowed is None:
        return True
    return int(customer_id) in allowed


def assert_customer_access(user, customer_id):
    if not can_access_customer(user, customer_id):
        raise AuthorizationError("You are not authorized to access this customer's records.", 403)


def apply_customer_scope(query, customer_id_col, user, include_shared=False):
    allowed = get_authorized_customer_ids(user)
    if allowed is None:
        return query
    if not allowed:
        return query.filter(customer_id_col == -1)
    if include_shared:
        return query.filter(db.or_(customer_id_col.in_(allowed), customer_id_col.is_(None)))
    return query.filter(customer_id_col.in_(allowed))


def apply_visibility_scope(query, visibility_col, user):
    if user.portal_type == "customer":
        return query.filter(visibility_col == "customer_visible")
    return query


def can_view_visibility(user, visibility):
    if visibility == "internal_only" and user.portal_type == "customer":
        return False
    return True


def resolve_requested_customer_id(user, requested_customer_id):
    """
    For create endpoints: validates that a user can create a record for requested_customer_id.
    Customer users are always locked to their own primary_customer_id.
    """
    if user.portal_type == "customer":
        if not user.primary_customer_id:
            raise AuthorizationError("No customer account assigned to user.", 403)
        if requested_customer_id is not None and int(requested_customer_id) != user.primary_customer_id:
            raise AuthorizationError("Customers cannot create records for another customer.", 403)
        return user.primary_customer_id
    if requested_customer_id is None:
        raise AuthorizationError("customer_id is required.", 400)
    cid = int(requested_customer_id)
    assert_customer_access(user, cid)
    return cid


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        user = get_current_user()
        if not user:
            return jsonify({"error": "Authentication required or account deactivated."}), 401
        return fn(*args, **kwargs)
    return wrapper


def require_permission(module, action):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_current_user()
            if not user:
                return jsonify({"error": "Authentication required or account deactivated."}), 401
            if not has_permission(user, module, action):
                return jsonify({
                    "error": "Forbidden: insufficient permission.",
                    "required_permission": f"{module}.{action}",
                }), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def require_portal(*portals):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_current_user()
            if not user:
                return jsonify({"error": "Authentication required."}), 401
            if user.portal_type not in portals and user.portal_type != "admin":
                return jsonify({"error": "Forbidden: portal access denied."}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def pagination_params(default_per_page=20, max_per_page=100):
    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    try:
        per_page = min(max_per_page, max(1, int(request.args.get("per_page", default_per_page))))
    except ValueError:
        per_page = default_per_page
    return page, per_page


def paginate_query(query, serializer, default_per_page=20):
    page, per_page = pagination_params(default_per_page)
    p = query.paginate(page=page, per_page=per_page, error_out=False)
    return {
        "items": [serializer(item) for item in p.items],
        "page": p.page,
        "per_page": p.per_page,
        "total": p.total,
        "pages": p.pages,
    }
