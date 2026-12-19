from datetime import date
from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import WorkCenter, ProductionOrder, ProductionUpdate, InventoryItem
from app.authz import (
    require_permission, get_current_user, apply_customer_scope,
    assert_customer_access, resolve_requested_customer_id,
    AuthorizationError, paginate_query
)
from app.services.audit import log_audit
from app.services.realtime import emit_entity_event, notify_users_for_customer

production_bp = Blueprint("production", __name__, url_prefix="/api/production")
manufacturing_bp = Blueprint("manufacturing", __name__, url_prefix="/api/manufacturing")


def _parse_date(val):
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except Exception:
        return None


@production_bp.get("/work-centers")
@require_permission("production", "view")
def list_work_centers():
    items = WorkCenter.query.order_by(WorkCenter.site, WorkCenter.code).all()
    return jsonify({"items": [w.to_dict() for w in items]})


@production_bp.get("/orders")
@require_permission("production", "view")
def list_orders():
    user = get_current_user()
    q = apply_customer_scope(ProductionOrder.query, ProductionOrder.customer_id, user)
    site = request.args.get("site")
    status = request.args.get("status")
    search = (request.args.get("search") or "").strip()
    if site:
        q = q.filter(ProductionOrder.site == site)
    if status:
        q = q.filter(ProductionOrder.status == status)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(ProductionOrder.order_number.ilike(like), ProductionOrder.line_name.ilike(like)))
    return jsonify(paginate_query(q.order_by(ProductionOrder.updated_at.desc()), lambda o: o.to_dict(), default_per_page=25))


@production_bp.post("/orders")
@require_permission("production", "create")
def create_order():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        cid = resolve_requested_customer_id(user, data.get("customer_id"))
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code

    low_items = InventoryItem.query.filter(
        db.or_(InventoryItem.customer_id == cid, InventoryItem.customer_id.is_(None)),
        (InventoryItem.on_hand_qty - InventoryItem.allocated_qty) < InventoryItem.min_threshold,
    ).count()

    o = ProductionOrder(
        order_number=data.get("order_number") or f"WO-2026-{ProductionOrder.query.count() + 501}",
        customer_id=cid,
        project_id=data.get("project_id") or None,
        product_id=data.get("product_id") or None,
        work_center_id=data.get("work_center_id") or None,
        site=data.get("site") or "Plant Austin-1",
        line_name=data.get("line_name") or "SMT-Line 1",
        shift=data.get("shift") or "Shift A",
        planned_qty=int(data.get("planned_qty") or 100),
        completed_qty=int(data.get("completed_qty") or 0),
        wip_qty=int(data.get("wip_qty") or 0),
        material_ready=bool(data.get("material_ready", low_items == 0)),
        changeover_status=data.get("changeover_status") or "Scheduled",
        status=data.get("status") or "Scheduled",
        start_date=_parse_date(data.get("start_date")) or date.today(),
        due_date=_parse_date(data.get("due_date")),
    )
    db.session.add(o)
    db.session.flush()
    log_audit(user, "CREATE", "production_order", o.id, cid, f"Scheduled production order {o.order_number}", new_values=o.to_dict())
    notify_users_for_customer(cid, "Production Update", f"Work Order Scheduled: {o.order_number}", f"Planned Qty: {o.planned_qty} on {o.line_name} ({o.site})", "production", o.id, "/production", exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "production_order", "action": "created", "record": o.to_dict()}, customer_id=cid, customer_safe=True)
    return jsonify(o.to_dict()), 201


@production_bp.put("/orders/<int:order_id>")
@require_permission("production", "edit")
def update_order(order_id):
    user = get_current_user()
    o = db.session.get(ProductionOrder, order_id)
    if not o:
        return jsonify({"error": "Production order not found."}), 404
    try:
        assert_customer_access(user, o.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    prev = o.to_dict()
    for field in ("status", "site", "line_name", "shift", "changeover_status"):
        if field in data:
            setattr(o, field, data[field])
    for field in ("planned_qty", "completed_qty", "wip_qty", "rework_qty", "scrap_qty"):
        if field in data:
            setattr(o, field, max(0, int(data[field])))
    if "yield_pct" in data:
        o.yield_pct = float(data["yield_pct"])
    if "material_ready" in data:
        o.material_ready = bool(data["material_ready"])
    log_audit(user, "UPDATE", "production_order", o.id, o.customer_id, f"Updated {o.order_number} -> {o.status} ({o.completion_pct()}%)", previous_values=prev, new_values=o.to_dict())
    priority = "High" if o.status in ("Delayed", "Hold") else "Medium"
    cat = "Production Delay" if o.status == "Delayed" else "Production Update"
    notify_users_for_customer(o.customer_id, cat, f"Order {o.order_number}: {o.status}", f"Completed {o.completed_qty}/{o.planned_qty} ({o.completion_pct()}%) — Yield {o.yield_pct}%", "production", o.id, "/production", priority=priority, exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "production_order", "action": "updated", "record": o.to_dict()}, customer_id=o.customer_id, customer_safe=True)
    return jsonify(o.to_dict())


# ----------------------------- MANUFACTURING OPS -------------------------
@manufacturing_bp.get("/updates")
@require_permission("manufacturing", "view")
def list_updates():
    user = get_current_user()
    q = apply_customer_scope(ProductionUpdate.query, ProductionUpdate.customer_id, user)
    oid = request.args.get("production_order_id")
    if oid:
        q = q.filter(ProductionUpdate.production_order_id == int(oid))
    return jsonify({"items": [u.to_dict() for u in q.order_by(ProductionUpdate.created_at.desc()).limit(60).all()]})


@manufacturing_bp.post("/updates")
@require_permission("manufacturing", "create")
def record_update():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    order = db.session.get(ProductionOrder, int(data.get("production_order_id") or 0))
    if not order:
        return jsonify({"error": "production_order_id not found."}), 404
    try:
        assert_customer_access(user, order.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code

    produced = int(data.get("produced_qty") or 0)
    rework = int(data.get("rework_qty") or 0)
    upd = ProductionUpdate(
        production_order_id=order.id,
        customer_id=order.customer_id,
        recorded_by_id=user.id,
        shift=data.get("shift") or order.shift,
        produced_qty=produced,
        rework_qty=rework,
        downtime_minutes=int(data.get("downtime_minutes") or 0),
        downtime_reason=data.get("downtime_reason"),
        inspection_stage=data.get("inspection_stage") or "AOI",
        inspection_result=data.get("inspection_result") or "Pass",
        defect_category=data.get("defect_category"),
        notes=data.get("notes"),
    )
    db.session.add(upd)

    # Reflect production progress on the linked order immediately
    order.completed_qty = min(order.planned_qty, order.completed_qty + produced)
    order.rework_qty += rework
    total_run = max(1, order.completed_qty + order.rework_qty + order.scrap_qty)
    order.yield_pct = round((order.completed_qty / total_run) * 100, 1)
    if order.completed_qty >= order.planned_qty:
        order.status = "Completed"
        order.wip_qty = 0
    elif order.status == "Scheduled" and produced > 0:
        order.status = "In Progress"

    log_audit(user, "CREATE", "production_update", order.id, order.customer_id, f"Recorded +{produced} units ({upd.inspection_stage}: {upd.inspection_result}) on {order.order_number}")
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "production_order", "action": "updated", "record": order.to_dict()}, customer_id=order.customer_id, customer_safe=True)
    return jsonify({"update": upd.to_dict(), "order": order.to_dict()}), 201


@manufacturing_bp.get("/pareto")
@require_permission("manufacturing", "view")
def defect_pareto():
    user = get_current_user()
    updates = apply_customer_scope(ProductionUpdate.query, ProductionUpdate.customer_id, user).all()
    counts = {}
    downtime = {}
    for u in updates:
        if u.defect_category:
            counts[u.defect_category] = counts.get(u.defect_category, 0) + max(1, u.rework_qty)
        if u.downtime_minutes > 0:
            reason = u.downtime_reason or "Unspecified"
            downtime[reason] = downtime.get(reason, 0) + u.downtime_minutes
    return jsonify({
        "defect_pareto": sorted([{"category": k, "count": v} for k, v in counts.items()], key=lambda x: x["count"], reverse=True),
        "downtime_by_reason": sorted([{"reason": k, "minutes": v} for k, v in downtime.items()], key=lambda x: x["minutes"], reverse=True),
    })
