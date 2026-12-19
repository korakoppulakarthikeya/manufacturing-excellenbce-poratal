from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import ServiceTicket, RepairRecord, SparePart, utcnow
from app.authz import (
    require_permission, get_current_user, apply_customer_scope,
    assert_customer_access, resolve_requested_customer_id,
    AuthorizationError, paginate_query
)
from app.services.audit import log_audit
from app.services.realtime import emit_entity_event, notify_users_for_customer

service_bp = Blueprint("service", __name__, url_prefix="/api/service")


@service_bp.get("/tickets")
@require_permission("service", "view")
def list_tickets():
    user = get_current_user()
    q = apply_customer_scope(ServiceTicket.query, ServiceTicket.customer_id, user)
    status = request.args.get("status")
    ttype = request.args.get("ticket_type")
    search = (request.args.get("search") or "").strip()
    if status:
        q = q.filter(ServiceTicket.status == status)
    if ttype:
        q = q.filter(ServiceTicket.ticket_type == ttype)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(ServiceTicket.ticket_number.ilike(like), ServiceTicket.rma_number.ilike(like), ServiceTicket.subject.ilike(like), ServiceTicket.serial_number.ilike(like)))
    return jsonify(paginate_query(q.order_by(ServiceTicket.updated_at.desc()), lambda t: t.to_dict(include_repairs=True), default_per_page=25))


@service_bp.get("/tickets/<int:ticket_id>")
@require_permission("service", "view")
def get_ticket(ticket_id):
    user = get_current_user()
    t = db.session.get(ServiceTicket, ticket_id)
    if not t:
        return jsonify({"error": "Service ticket not found."}), 404
    try:
        assert_customer_access(user, t.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    return jsonify(t.to_dict(include_repairs=True))


@service_bp.post("/tickets")
@require_permission("service", "create")
def create_ticket():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        cid = resolve_requested_customer_id(user, data.get("customer_id"))
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    idx = ServiceTicket.query.count() + 801
    ttype = data.get("ticket_type") or "RMA"
    t = ServiceTicket(
        ticket_number=f"SRV-2026-{idx}",
        rma_number=f"RMA-2026-{idx}" if ttype == "RMA" else None,
        customer_id=cid,
        product_id=data.get("product_id") or None,
        project_id=data.get("project_id") or None,
        assigned_tech_id=data.get("assigned_tech_id") or None,
        ticket_type=ttype,
        subject=data.get("subject") or "Service Request",
        description=data.get("description"),
        serial_number=data.get("serial_number"),
        return_reason_code=data.get("return_reason_code") or "RC-FUNC",
        triage_level=data.get("triage_level") or "Tier 1 - Intake",
        warranty_status=data.get("warranty_status") or "In Warranty",
        priority=data.get("priority") or "High",
        status="Open",
        return_tracking=data.get("return_tracking"),
        eol_notice=bool(data.get("eol_notice", False)),
    )
    db.session.add(t)
    db.session.flush()
    log_audit(user, "CREATE", "service_ticket", t.id, cid, f"Opened {t.ticket_number} ({t.ticket_type}): {t.subject}", new_values=t.to_dict())
    notify_users_for_customer(cid, "Service Ticket", f"New {t.ticket_type}: {t.ticket_number}", t.subject, "ticket", t.id, "/service", priority=t.priority, exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "service_ticket", "action": "created", "record": t.to_dict()}, customer_id=cid, customer_safe=True)
    return jsonify(t.to_dict(include_repairs=True)), 201


@service_bp.put("/tickets/<int:ticket_id>")
@require_permission("service", "edit")
def update_ticket(ticket_id):
    user = get_current_user()
    t = db.session.get(ServiceTicket, ticket_id)
    if not t:
        return jsonify({"error": "Service ticket not found."}), 404
    try:
        assert_customer_access(user, t.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    prev = t.to_dict()
    for field in ("status", "priority", "triage_level", "warranty_status", "return_tracking", "assigned_tech_id"):
        if field in data:
            setattr(t, field, data[field])
    log_audit(user, "UPDATE", "service_ticket", t.id, t.customer_id, f"Ticket {t.ticket_number} updated to {t.status}", previous_values=prev, new_values=t.to_dict())
    notify_users_for_customer(t.customer_id, "Service Ticket", f"Ticket {t.ticket_number}: {t.status}", t.subject, "ticket", t.id, "/service", exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "service_ticket", "action": "updated", "record": t.to_dict(include_repairs=True)}, customer_id=t.customer_id, customer_safe=True)
    return jsonify(t.to_dict(include_repairs=True))


@service_bp.post("/tickets/<int:ticket_id>/repairs")
@require_permission("service", "create")
def add_repair(ticket_id):
    user = get_current_user()
    t = db.session.get(ServiceTicket, ticket_id)
    if not t:
        return jsonify({"error": "Service ticket not found."}), 404
    try:
        assert_customer_access(user, t.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    rep = RepairRecord(
        service_ticket_id=t.id,
        customer_id=t.customer_id,
        technician_id=user.id,
        diagnostics=data.get("diagnostics"),
        repair_actions=data.get("repair_actions"),
        spare_parts_used=data.get("spare_parts_used"),
        final_test_result=data.get("final_test_result") or "Pending",
        labor_hours=float(data.get("labor_hours") or 0),
        status=data.get("status") or "In Progress",
        completed_at=utcnow() if data.get("status") == "Completed" else None,
    )
    db.session.add(rep)
    if rep.status == "Completed" and rep.final_test_result == "Passed":
        t.status = "Shipped Back"
    elif t.status in ("Open", "Triage", "Received"):
        t.status = "In Repair"
    log_audit(user, "CREATE", "repair_record", t.id, t.customer_id, f"Logged repair on {t.ticket_number}: {rep.final_test_result}")
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "service_ticket", "action": "updated", "record": t.to_dict(include_repairs=True)}, customer_id=t.customer_id, customer_safe=True)
    return jsonify(rep.to_dict()), 201


@service_bp.get("/spare-parts")
@require_permission("service", "view")
def list_spare_parts():
    search = (request.args.get("search") or "").strip()
    q = SparePart.query
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(SparePart.part_number.ilike(like), SparePart.name.ilike(like), SparePart.compatible_sku.ilike(like)))
    return jsonify({"items": [p.to_dict() for p in q.order_by(SparePart.part_number.asc()).all()]})
