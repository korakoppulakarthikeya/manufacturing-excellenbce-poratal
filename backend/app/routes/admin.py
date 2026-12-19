from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import User, Role, Permission, UserRole, UserCustomerAccess, PermissionHistory, Customer, utcnow
from app.authz import require_permission, get_current_user, paginate_query
from app.services.audit import log_audit, log_permission_change

admin_users_bp = Blueprint("users", __name__, url_prefix="/api/users")
admin_roles_bp = Blueprint("roles", __name__, url_prefix="/api/roles")


def _parse_iso(val):
    if not val:
        return None
    try:
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


@admin_users_bp.get("")
@require_permission("admin", "view")
def list_users():
    q = User.query
    portal = request.args.get("portal_type")
    search = (request.args.get("search") or "").strip()
    if portal:
        q = q.filter(User.portal_type == portal)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(User.full_name.ilike(like), User.email.ilike(like), User.department.ilike(like)))
    q = q.order_by(User.created_at.desc())
    return jsonify(paginate_query(q, lambda u: u.to_dict(include_security=True), default_per_page=50))


@admin_users_bp.post("")
@require_permission("admin", "create")
def create_user():
    actor = get_current_user()
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or "Enterprise@123"
    full_name = (data.get("full_name") or "").strip()
    portal_type = data.get("portal_type") or "internal"

    if not email or not full_name:
        return jsonify({"error": "email and full_name are required."}), 400
    if portal_type not in ("customer", "internal", "admin"):
        return jsonify({"error": "Invalid portal_type."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "A user with this email already exists."}), 409

    primary_cid = data.get("primary_customer_id")
    if portal_type == "customer" and not primary_cid:
        return jsonify({"error": "Customer portal users must have primary_customer_id."}), 400

    user = User(
        email=email,
        full_name=full_name,
        job_title=data.get("job_title"),
        portal_type=portal_type,
        department=data.get("department"),
        primary_customer_id=int(primary_cid) if primary_cid else None,
        is_active=data.get("is_active", True),
    )
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    for rid in (data.get("role_ids") or []):
        role = db.session.get(Role, int(rid))
        if role:
            db.session.add(UserRole(user_id=user.id, role_id=role.id, assigned_by_id=actor.id, reason="Initial assignment"))

    for cid in (data.get("customer_ids") or []):
        if db.session.get(Customer, int(cid)):
            db.session.add(UserCustomerAccess(user_id=user.id, customer_id=int(cid), granted_by_id=actor.id))

    log_permission_change(actor, "USER_CREATED", target_user_id=user.id, details={"email": email, "portal_type": portal_type, "role_ids": data.get("role_ids", [])})
    log_audit(actor, "CREATE", "user", user.id, primary_cid, f"Created user {email}", new_values=user.to_dict())
    db.session.commit()
    return jsonify(user.to_dict(include_security=True)), 201


@admin_users_bp.put("/<int:user_id>")
@require_permission("admin", "edit")
def update_user(user_id):
    actor = get_current_user()
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404
    data = request.get_json(silent=True) or {}
    prev = user.to_dict()
    for field in ("full_name", "job_title", "department", "is_active", "portal_type"):
        if field in data:
            setattr(user, field, data[field])
    if "primary_customer_id" in data:
        user.primary_customer_id = int(data["primary_customer_id"]) if data["primary_customer_id"] else None
    if data.get("password"):
        user.set_password(data["password"])

    log_audit(actor, "UPDATE", "user", user.id, user.primary_customer_id, f"Updated user {user.email}", previous_values=prev, new_values=user.to_dict())
    db.session.commit()
    return jsonify(user.to_dict(include_security=True))


@admin_users_bp.post("/<int:user_id>/roles")
@require_permission("admin", "edit")
def assign_role(user_id):
    actor = get_current_user()
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404
    data = request.get_json(silent=True) or {}
    role = db.session.get(Role, int(data.get("role_id", 0)))
    if not role:
        return jsonify({"error": "Role not found."}), 404

    expires_at = _parse_iso(data.get("expires_at"))
    ur = UserRole(
        user_id=user.id,
        role_id=role.id,
        assigned_by_id=actor.id,
        expires_at=expires_at,
        reason=data.get("reason") or "Admin role assignment",
    )
    db.session.add(ur)
    log_permission_change(actor, "ROLE_ASSIGNED", target_user_id=user.id, role_id=role.id, details={"expires_at": data.get("expires_at"), "reason": ur.reason})
    log_audit(actor, "PERMISSION_CHANGE", "user_role", user.id, None, f"Assigned role {role.display_name} to {user.email}")
    db.session.commit()
    return jsonify(user.to_dict(include_security=True)), 201


@admin_users_bp.delete("/<int:user_id>/roles/<int:user_role_id>")
@require_permission("admin", "delete")
def revoke_role(user_id, user_role_id):
    actor = get_current_user()
    ur = UserRole.query.filter_by(id=user_role_id, user_id=user_id).first()
    if not ur:
        return jsonify({"error": "Role assignment not found."}), 404
    ur.is_revoked = True
    ur.revoked_at = utcnow()
    log_permission_change(actor, "ROLE_REVOKED", target_user_id=user_id, role_id=ur.role_id, details={"role": ur.role.display_name if ur.role else None})
    log_audit(actor, "PERMISSION_CHANGE", "user_role", user_id, None, f"Revoked role assignment #{user_role_id}")
    db.session.commit()
    return jsonify({"message": "Role revoked."})


@admin_users_bp.post("/<int:user_id>/customers")
@require_permission("admin", "edit")
def assign_customer(user_id):
    actor = get_current_user()
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found."}), 404
    data = request.get_json(silent=True) or {}
    cid = int(data.get("customer_id", 0))
    customer = db.session.get(Customer, cid)
    if not customer:
        return jsonify({"error": "Customer not found."}), 404

    existing = UserCustomerAccess.query.filter_by(user_id=user.id, customer_id=cid).first()
    expires_at = _parse_iso(data.get("expires_at"))
    if existing:
        existing.is_revoked = False
        existing.access_level = data.get("access_level", existing.access_level)
        existing.expires_at = expires_at
    else:
        db.session.add(UserCustomerAccess(
            user_id=user.id,
            customer_id=cid,
            access_level=data.get("access_level", "assigned"),
            granted_by_id=actor.id,
            expires_at=expires_at,
        ))
    log_permission_change(actor, "CUSTOMER_ACCESS_GRANTED", target_user_id=user.id, details={"customer": customer.name, "expires_at": data.get("expires_at")})
    log_audit(actor, "PERMISSION_CHANGE", "user_customer_access", user.id, cid, f"Granted {user.email} access to {customer.name}")
    db.session.commit()
    return jsonify(user.to_dict(include_security=True)), 201


@admin_users_bp.delete("/<int:user_id>/customers/<int:access_id>")
@require_permission("admin", "delete")
def revoke_customer_access(user_id, access_id):
    actor = get_current_user()
    ca = UserCustomerAccess.query.filter_by(id=access_id, user_id=user_id).first()
    if not ca:
        return jsonify({"error": "Customer access record not found."}), 404
    ca.is_revoked = True
    log_permission_change(actor, "CUSTOMER_ACCESS_REVOKED", target_user_id=user_id, details={"customer_id": ca.customer_id})
    log_audit(actor, "PERMISSION_CHANGE", "user_customer_access", user_id, ca.customer_id, f"Revoked customer access #{access_id}")
    db.session.commit()
    return jsonify({"message": "Customer access revoked."})


@admin_roles_bp.get("")
@require_permission("admin", "view")
def list_roles():
    roles = Role.query.order_by(Role.portal_type, Role.display_name).all()
    return jsonify({"items": [r.to_dict() for r in roles]})


@admin_roles_bp.get("/permissions")
@require_permission("admin", "view")
def list_permissions():
    perms = Permission.query.order_by(Permission.module, Permission.action).all()
    return jsonify({"items": [p.to_dict() for p in perms]})


@admin_roles_bp.post("")
@require_permission("admin", "create")
def create_role():
    actor = get_current_user()
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip().lower().replace(" ", "_")
    display_name = (data.get("display_name") or "").strip()
    portal_type = data.get("portal_type") or "internal"
    if not name or not display_name:
        return jsonify({"error": "name and display_name are required."}), 400
    if Role.query.filter_by(name=name).first():
        return jsonify({"error": "Role name already exists."}), 409

    role = Role(
        name=name,
        display_name=display_name,
        portal_type=portal_type,
        department=data.get("department"),
        description=data.get("description"),
        is_system=False,
        all_customers=bool(data.get("all_customers", False)),
    )
    perm_codes = data.get("permissions") or []
    if perm_codes:
        role.permissions = Permission.query.filter(Permission.code.in_(perm_codes)).all()
    db.session.add(role)
    db.session.flush()
    log_permission_change(actor, "ROLE_CREATED", role_id=role.id, details={"permissions": perm_codes})
    log_audit(actor, "CREATE", "role", role.id, None, f"Created custom role {display_name}")
    db.session.commit()
    return jsonify(role.to_dict()), 201


@admin_roles_bp.put("/<int:role_id>")
@require_permission("admin", "edit")
def update_role(role_id):
    actor = get_current_user()
    role = db.session.get(Role, role_id)
    if not role:
        return jsonify({"error": "Role not found."}), 404
    data = request.get_json(silent=True) or {}
    prev_perms = [p.code for p in role.permissions]
    if "display_name" in data:
        role.display_name = data["display_name"]
    if "description" in data:
        role.description = data["description"]
    if "department" in data:
        role.department = data["department"]
    if "all_customers" in data and not role.is_system:
        role.all_customers = bool(data["all_customers"])
    if "permissions" in data:
        role.permissions = Permission.query.filter(Permission.code.in_(data["permissions"])).all()

    log_permission_change(actor, "ROLE_PERMISSIONS_UPDATED", role_id=role.id, details={"previous": prev_perms, "updated": [p.code for p in role.permissions]})
    log_audit(actor, "PERMISSION_CHANGE", "role", role.id, None, f"Updated permissions for role {role.display_name}")
    db.session.commit()
    return jsonify(role.to_dict())


@admin_roles_bp.get("/history")
@require_permission("admin", "view")
def permission_history():
    items = PermissionHistory.query.order_by(PermissionHistory.created_at.desc()).limit(100).all()
    return jsonify({"items": [h.to_dict() for h in items]})
