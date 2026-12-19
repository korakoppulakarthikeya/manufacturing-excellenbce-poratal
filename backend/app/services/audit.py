from flask import request, has_request_context
from app.extensions import db
from app.models import AuditLog, PermissionHistory


def log_audit(
    user=None,
    action="UPDATE",
    entity_type="system",
    entity_id=None,
    customer_id=None,
    summary=None,
    previous_values=None,
    new_values=None,
    commit=False,
):
    ip = None
    if has_request_context():
        ip = request.headers.get("X-Forwarded-For", request.remote_addr)
    entry = AuditLog(
        user_id=user.id if user else None,
        customer_id=customer_id,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        action=action,
        summary=summary or f"{action} {entity_type} {entity_id or ''}".strip(),
        previous_values=previous_values,
        new_values=new_values,
        ip_address=ip,
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
    return entry


def log_permission_change(actor, change_type, target_user_id=None, role_id=None, details=None):
    entry = PermissionHistory(
        target_user_id=target_user_id,
        role_id=role_id,
        actor_id=actor.id if actor else None,
        change_type=change_type,
        details=details or {},
    )
    db.session.add(entry)
    return entry


def diff_fields(obj, fields):
    return {f: getattr(obj, f, None) for f in fields}


def make_json_safe(data):
    if not isinstance(data, dict):
        return data
    out = {}
    for k, v in data.items():
        if hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        elif isinstance(v, (str, int, float, bool, list, dict)) or v is None:
            out[k] = v
        else:
            out[k] = str(v)
    return out
