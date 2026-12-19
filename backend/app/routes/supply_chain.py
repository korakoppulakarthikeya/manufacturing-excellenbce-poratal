from datetime import date
from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import Supplier, PurchaseOrder, InventoryItem, Shipment
from app.authz import (
    require_permission, get_current_user, apply_customer_scope,
    assert_customer_access, resolve_requested_customer_id,
    AuthorizationError, paginate_query
)
from app.services.audit import log_audit
from app.services.realtime import emit_entity_event, notify_users_for_customer

procurement_bp = Blueprint("procurement", __name__, url_prefix="/api/procurement")
inventory_bp = Blueprint("inventory", __name__, url_prefix="/api/inventory")
logistics_bp = Blueprint("logistics", __name__, url_prefix="/api/logistics")
shipments_bp = Blueprint("shipments", __name__, url_prefix="/api/shipments")


def _parse_date(val):
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except Exception:
        return None


# ----------------------------- SUPPLIERS & POs ---------------------------
@procurement_bp.get("/suppliers")
@require_permission("procurement", "view")
def list_suppliers():
    search = (request.args.get("search") or "").strip()
    q = Supplier.query
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(Supplier.name.ilike(like), Supplier.supplier_code.ilike(like), Supplier.category.ilike(like)))
    return jsonify({"items": [s.to_dict() for s in q.order_by(Supplier.name.asc()).all()]})


@procurement_bp.post("/suppliers")
@require_permission("procurement", "create")
def create_supplier():
    user = get_current_user()
    if user.portal_type == "customer":
        return jsonify({"error": "Customers cannot add global suppliers."}), 403
    data = request.get_json(silent=True) or {}
    code = (data.get("supplier_code") or f"SUP-{Supplier.query.count() + 101}").strip().upper()
    s = Supplier(
        supplier_code=code,
        name=data.get("name") or "New Supplier",
        category=data.get("category") or "Electronics",
        country=data.get("country") or "USA",
        contact_email=data.get("contact_email"),
        status=data.get("status") or "Approved",
        quality_score=float(data.get("quality_score") or 90),
        delivery_score=float(data.get("delivery_score") or 88),
        cost_score=float(data.get("cost_score") or 85),
        responsiveness_score=float(data.get("responsiveness_score") or 87),
        certifications=data.get("certifications") or "ISO 9001",
        lead_time_days=int(data.get("lead_time_days") or 21),
    )
    db.session.add(s)
    db.session.flush()
    log_audit(user, "CREATE", "supplier", s.id, None, f"Added supplier {s.name}", new_values=s.to_dict())
    db.session.commit()
    return jsonify(s.to_dict()), 201


@procurement_bp.get("/purchase-orders")
@require_permission("procurement", "view")
def list_pos():
    user = get_current_user()
    q = apply_customer_scope(PurchaseOrder.query, PurchaseOrder.customer_id, user)
    status = request.args.get("status")
    search = (request.args.get("search") or "").strip()
    if status:
        q = q.filter(PurchaseOrder.status == status)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(PurchaseOrder.po_number.ilike(like), PurchaseOrder.part_description.ilike(like)))
    return jsonify(paginate_query(q.order_by(PurchaseOrder.updated_at.desc()), lambda p: p.to_dict(), default_per_page=25))


@procurement_bp.post("/purchase-orders")
@require_permission("procurement", "create")
def create_po():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        cid = resolve_requested_customer_id(user, data.get("customer_id"))
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    qty = int(data.get("quantity") or 0)
    price = float(data.get("unit_price") or 0)
    po = PurchaseOrder(
        po_number=data.get("po_number") or f"PO-2026-{PurchaseOrder.query.count() + 401}",
        customer_id=cid,
        project_id=data.get("project_id") or None,
        supplier_id=int(data.get("supplier_id") or 1),
        part_description=data.get("part_description") or "Production Material",
        quantity=qty,
        unit_price=price,
        total_amount=round(qty * price, 2),
        status=data.get("status") or "Issued",
        incoming_inspection_status="Pending",
        order_date=date.today(),
        expected_delivery=_parse_date(data.get("expected_delivery")),
        forecast_qty=int(data.get("forecast_qty") or qty),
    )
    db.session.add(po)
    db.session.flush()
    log_audit(user, "CREATE", "purchase_order", po.id, cid, f"Issued PO {po.po_number}", new_values=po.to_dict())
    notify_users_for_customer(cid, "Procurement", f"PO Issued: {po.po_number}", f"{po.part_description} (Qty {qty})", "procurement", po.id, "/procurement", exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "purchase_order", "action": "created", "record": po.to_dict()}, customer_id=cid, customer_safe=True)
    return jsonify(po.to_dict()), 201


@procurement_bp.put("/purchase-orders/<int:po_id>")
@require_permission("procurement", "edit")
def update_po(po_id):
    user = get_current_user()
    po = db.session.get(PurchaseOrder, po_id)
    if not po:
        return jsonify({"error": "Purchase order not found."}), 404
    try:
        assert_customer_access(user, po.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    prev = po.to_dict()
    for field in ("status", "incoming_inspection_status"):
        if field in data:
            setattr(po, field, data[field])
    if "expected_delivery" in data:
        po.expected_delivery = _parse_date(data["expected_delivery"])
    if po.status == "Received" and not po.actual_delivery:
        po.actual_delivery = date.today()
    log_audit(user, "UPDATE", "purchase_order", po.id, po.customer_id, f"PO {po.po_number} updated to {po.status}", previous_values=prev, new_values=po.to_dict())
    notify_users_for_customer(po.customer_id, "Procurement Delay" if po.status == "Delayed" else "Procurement", f"PO {po.po_number}: {po.status}", f"{po.part_description} inspection: {po.incoming_inspection_status}", "procurement", po.id, "/procurement", priority="High" if po.status == "Delayed" else "Medium", exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "purchase_order", "action": "updated", "record": po.to_dict()}, customer_id=po.customer_id, customer_safe=True)
    return jsonify(po.to_dict())


# ----------------------------- INVENTORY ---------------------------------
@inventory_bp.get("")
@require_permission("inventory", "view")
def list_inventory():
    user = get_current_user()
    q = apply_customer_scope(InventoryItem.query, InventoryItem.customer_id, user, include_shared=(user.portal_type != "customer"))
    site = request.args.get("site")
    alert = request.args.get("obsolescence_alert")
    search = (request.args.get("search") or "").strip()
    if site:
        q = q.filter(InventoryItem.site == site)
    if alert:
        q = q.filter(InventoryItem.obsolescence_alert == alert)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(InventoryItem.part_number.ilike(like), InventoryItem.description.ilike(like)))
    return jsonify(paginate_query(q.order_by(InventoryItem.part_number.asc()), lambda i: i.to_dict(), default_per_page=30))


@inventory_bp.put("/<int:item_id>")
@require_permission("inventory", "edit")
def update_inventory(item_id):
    user = get_current_user()
    item = db.session.get(InventoryItem, item_id)
    if not item:
        return jsonify({"error": "Inventory item not found."}), 404
    try:
        assert_customer_access(user, item.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    prev = item.to_dict()
    for field in ("on_hand_qty", "allocated_qty", "min_threshold", "max_threshold", "forecast_90d"):
        if field in data:
            setattr(item, field, int(data[field]))
    for field in ("obsolescence_alert", "alternate_part", "location"):
        if field in data:
            setattr(item, field, data[field])
    log_audit(user, "UPDATE", "inventory", item.id, item.customer_id, f"Adjusted stock for {item.part_number} (on-hand: {item.on_hand_qty})", previous_values=prev, new_values=item.to_dict())
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "inventory", "action": "updated", "record": item.to_dict()}, customer_id=item.customer_id, customer_safe=True)
    return jsonify(item.to_dict())


# ----------------------------- LOGISTICS & SHIPMENTS ---------------------
@logistics_bp.get("/overview")
@require_permission("shipments", "view")
def logistics_overview():
    user = get_current_user()
    ships = apply_customer_scope(Shipment.query, Shipment.customer_id, user).all()
    inv = apply_customer_scope(InventoryItem.query, InventoryItem.customer_id, user, include_shared=(user.portal_type != "customer")).all()
    return jsonify({
        "total_shipments": len(ships),
        "in_transit": len([s for s in ships if s.status == "In Transit"]),
        "delayed": len([s for s in ships if s.is_delayed]),
        "delivered": len([s for s in ships if s.status == "Delivered"]),
        "low_stock_items": len([i for i in inv if i.stock_status() in ("Low", "Critical")]),
        "obsolescence_alerts": len([i for i in inv if i.obsolescence_alert in ("NRND", "EOL")]),
    })


@shipments_bp.get("")
@require_permission("shipments", "view")
def list_shipments():
    user = get_current_user()
    q = apply_customer_scope(Shipment.query, Shipment.customer_id, user)
    status = request.args.get("status")
    delayed = request.args.get("delayed")
    search = (request.args.get("search") or "").strip()
    if status:
        q = q.filter(Shipment.status == status)
    if delayed == "true":
        q = q.filter(Shipment.is_delayed == True)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(Shipment.shipment_number.ilike(like), Shipment.tracking_number.ilike(like), Shipment.carrier.ilike(like)))
    return jsonify(paginate_query(q.order_by(Shipment.updated_at.desc()), lambda s: s.to_dict(), default_per_page=25))


@shipments_bp.post("")
@require_permission("shipments", "create")
def create_shipment():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        cid = resolve_requested_customer_id(user, data.get("customer_id"))
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    s = Shipment(
        shipment_number=data.get("shipment_number") or f"SHP-2026-{Shipment.query.count() + 701}",
        customer_id=cid,
        project_id=data.get("project_id") or None,
        production_order_id=data.get("production_order_id") or None,
        po_number=data.get("po_number"),
        carrier=data.get("carrier") or "DHL Express",
        tracking_number=data.get("tracking_number") or f"TRK{Shipment.query.count() + 900100}",
        origin_site=data.get("origin_site") or "Plant Austin-1",
        destination=data.get("destination") or "Customer Facility",
        quantity=int(data.get("quantity") or 0),
        status=data.get("status") or "Preparing",
        ship_date=_parse_date(data.get("ship_date")) or date.today(),
        eta_date=_parse_date(data.get("eta_date")),
        is_delayed=bool(data.get("is_delayed", False)),
        delay_reason=data.get("delay_reason"),
    )
    db.session.add(s)
    db.session.flush()
    log_audit(user, "CREATE", "shipment", s.id, cid, f"Created shipment {s.shipment_number}", new_values=s.to_dict())
    notify_users_for_customer(cid, "Shipment Update", f"Shipment Created: {s.shipment_number}", f"Carrier {s.carrier} — ETA {s.eta_date}", "shipment", s.id, "/shipments", exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "shipment", "action": "created", "record": s.to_dict()}, customer_id=cid, customer_safe=True)
    return jsonify(s.to_dict()), 201


@shipments_bp.put("/<int:shipment_id>")
@require_permission("shipments", "edit")
def update_shipment(shipment_id):
    user = get_current_user()
    s = db.session.get(Shipment, shipment_id)
    if not s:
        return jsonify({"error": "Shipment not found."}), 404
    try:
        assert_customer_access(user, s.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    prev = s.to_dict()
    for field in ("status", "carrier", "tracking_number", "delay_reason"):
        if field in data:
            setattr(s, field, data[field])
    if "is_delayed" in data:
        s.is_delayed = bool(data["is_delayed"])
    if s.status == "Delayed":
        s.is_delayed = True
    if "eta_date" in data:
        s.eta_date = _parse_date(data["eta_date"])
    if s.status == "Delivered" and not s.delivered_date:
        s.delivered_date = date.today()
        s.is_delayed = False
    log_audit(user, "UPDATE", "shipment", s.id, s.customer_id, f"Shipment {s.shipment_number} updated to {s.status}", previous_values=prev, new_values=s.to_dict())
    notify_users_for_customer(s.customer_id, "Shipment Update", f"Shipment {s.shipment_number}: {s.status}", f"Tracking {s.tracking_number} — ETA {s.eta_date}", "shipment", s.id, "/shipments", priority="High" if s.is_delayed else "Medium", exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "shipment", "action": "updated", "record": s.to_dict()}, customer_id=s.customer_id, customer_safe=True)
    return jsonify(s.to_dict())
