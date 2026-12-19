from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import Customer, Project, ProductionOrder, ServiceTicket, UserCustomerAccess
from app.authz import require_permission, get_current_user, apply_customer_scope, assert_customer_access, AuthorizationError, paginate_query
from app.services.audit import log_audit
from app.services.realtime import emit_entity_event

customers_bp = Blueprint("customers", __name__, url_prefix="/api/customers")


@customers_bp.get("")
@require_permission("customers", "view")
def list_customers():
    user = get_current_user()
    q = apply_customer_scope(Customer.query, Customer.id, user)
    search = (request.args.get("search") or "").strip()
    status = request.args.get("status")
    if status:
        q = q.filter(Customer.status == status)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(Customer.name.ilike(like), Customer.customer_code.ilike(like), Customer.industry.ilike(like)))
    q = q.order_by(Customer.name.asc())
    return jsonify(paginate_query(q, lambda c: c.to_dict(), default_per_page=25))


@customers_bp.get("/<int:customer_id>")
@require_permission("customers", "view")
def get_customer(customer_id):
    user = get_current_user()
    try:
        assert_customer_access(user, customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code

    customer = db.session.get(Customer, customer_id)
    if not customer:
        return jsonify({"error": "Customer not found."}), 404

    data = customer.to_dict()
    data["project_count"] = Project.query.filter_by(customer_id=customer_id).count()
    data["active_orders"] = ProductionOrder.query.filter_by(customer_id=customer_id).count()
    data["open_tickets"] = ServiceTicket.query.filter(ServiceTicket.customer_id == customer_id, ServiceTicket.status != "Closed").count()
    return jsonify(data)


@customers_bp.post("")
@require_permission("customers", "create")
def create_customer():
    user = get_current_user()
    if user.portal_type == "customer":
        return jsonify({"error": "Customer users cannot create customer accounts."}), 403
    data = request.get_json(silent=True) or {}
    code = (data.get("customer_code") or "").strip().upper()
    name = (data.get("name") or "").strip()
    if not code or not name:
        return jsonify({"error": "customer_code and name are required."}), 400
    if Customer.query.filter_by(customer_code=code).first():
        return jsonify({"error": "customer_code already exists."}), 409

    c = Customer(
        customer_code=code,
        name=name,
        industry=data.get("industry") or "Manufacturing",
        tier=data.get("tier") or "Enterprise",
        status=data.get("status") or "Onboarding",
        onboarding_stage=data.get("onboarding_stage") or "Kickoff",
        primary_contact_name=data.get("primary_contact_name"),
        primary_contact_email=data.get("primary_contact_email"),
        primary_contact_phone=data.get("primary_contact_phone"),
        headquarters=data.get("headquarters"),
        contract_value=float(data.get("contract_value") or 0),
        health_score=int(data.get("health_score") or 90),
        account_manager_id=data.get("account_manager_id") or user.id,
        escalation_notes=data.get("escalation_notes"),
    )
    db.session.add(c)
    db.session.flush()
    if user.portal_type == "internal":
        db.session.add(UserCustomerAccess(user_id=user.id, customer_id=c.id, access_level="account_manager", granted_by_id=user.id))
    log_audit(user, "CREATE", "customer", c.id, c.id, f"Onboarded customer {c.name} ({c.customer_code})", new_values=c.to_dict())
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "customer", "action": "created", "record": c.to_dict()}, customer_id=c.id, customer_safe=False)
    return jsonify(c.to_dict()), 201


@customers_bp.put("/<int:customer_id>")
@require_permission("customers", "edit")
def update_customer(customer_id):
    user = get_current_user()
    try:
        assert_customer_access(user, customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    c = db.session.get(Customer, customer_id)
    if not c:
        return jsonify({"error": "Customer not found."}), 404
    data = request.get_json(silent=True) or {}
    prev = c.to_dict()
    for field in ("name", "industry", "tier", "status", "onboarding_stage", "primary_contact_name", "primary_contact_email", "primary_contact_phone", "headquarters", "escalation_notes"):
        if field in data:
            setattr(c, field, data[field])
    if "contract_value" in data:
        c.contract_value = float(data["contract_value"])
    if "health_score" in data:
        c.health_score = int(data["health_score"])
    log_audit(user, "UPDATE", "customer", c.id, c.id, f"Updated customer {c.name}", previous_values=prev, new_values=c.to_dict())
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "customer", "action": "updated", "record": c.to_dict()}, customer_id=c.id, customer_safe=False)
    return jsonify(c.to_dict())
