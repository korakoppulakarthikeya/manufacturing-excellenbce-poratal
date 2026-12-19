from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, create_refresh_token, jwt_required, get_jwt_identity
from app.extensions import db
from app.models import User, utcnow
from app.authz import require_auth, get_current_user
from app.services.audit import log_audit

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Invalid email or password."}), 401
    if not user.is_active:
        return jsonify({"error": "Account is deactivated. Contact your administrator."}), 403

    user.last_login_at = utcnow()
    log_audit(
        user=user,
        action="LOGIN",
        entity_type="user",
        entity_id=user.id,
        customer_id=user.primary_customer_id,
        summary=f"User {user.email} signed into {user.portal_type} portal",
    )
    db.session.commit()

    access_token = create_access_token(
        identity=str(user.id),
        additional_claims={"portal_type": user.portal_type},
    )
    refresh_token = create_refresh_token(identity=str(user.id))

    return jsonify({
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": user.to_dict(include_security=True),
    }), 200


@auth_bp.post("/refresh")
@jwt_required(refresh=True)
def refresh():
    user_id = get_jwt_identity()
    user = db.session.get(User, int(user_id))
    if not user or not user.is_active:
        return jsonify({"error": "Invalid user."}), 401
    access_token = create_access_token(
        identity=str(user.id),
        additional_claims={"portal_type": user.portal_type},
    )
    return jsonify({"access_token": access_token}), 200


@auth_bp.get("/me")
@require_auth
def me():
    user = get_current_user()
    return jsonify({"user": user.to_dict(include_security=True)}), 200


@auth_bp.post("/logout")
@require_auth
def logout():
    user = get_current_user()
    log_audit(user=user, action="LOGOUT", entity_type="user", entity_id=user.id, summary=f"{user.email} logged out", commit=True)
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.put("/preferences")
@require_auth
def update_preferences():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    prefs = dict(user.dashboard_preferences or {})
    prefs.update(data)
    user.dashboard_preferences = prefs
    db.session.commit()
    return jsonify({"dashboard_preferences": user.dashboard_preferences}), 200
