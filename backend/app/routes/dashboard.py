from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import (
    Customer, Project, Product, NpiProject, EngineeringChange,
    ProductionOrder, QualityInspection, NonConformance, PurchaseOrder,
    Shipment, ServiceTicket, ComplianceDocument, AuditLog, Notification
)
from app.authz import require_auth, require_permission, get_current_user, apply_customer_scope, paginate_query, has_permission

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")
reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")
audit_bp = Blueprint("audit", __name__, url_prefix="/api/audit")


@dashboard_bp.get("/summary")
@require_auth
def summary():
    user = get_current_user()

    customers_q = apply_customer_scope(Customer.query, Customer.id, user)
    projects_q = apply_customer_scope(Project.query, Project.customer_id, user)
    products_q = apply_customer_scope(Product.query, Product.customer_id, user)
    npi_q = apply_customer_scope(NpiProject.query, NpiProject.customer_id, user)
    eco_q = apply_customer_scope(EngineeringChange.query, EngineeringChange.customer_id, user)
    prod_q = apply_customer_scope(ProductionOrder.query, ProductionOrder.customer_id, user)
    qi_q = apply_customer_scope(QualityInspection.query, QualityInspection.customer_id, user)
    ncr_q = apply_customer_scope(NonConformance.query, NonConformance.customer_id, user)
    po_q = apply_customer_scope(PurchaseOrder.query, PurchaseOrder.customer_id, user)
    ship_q = apply_customer_scope(Shipment.query, Shipment.customer_id, user)
    svc_q = apply_customer_scope(ServiceTicket.query, ServiceTicket.customer_id, user)
    comp_q = apply_customer_scope(ComplianceDocument.query, ComplianceDocument.customer_id, user, include_shared=True)
    if user.portal_type == "customer":
        comp_q = comp_q.filter(ComplianceDocument.visibility == "customer_visible")

    prod_orders = prod_q.all()
    total_planned = sum(o.planned_qty for o in prod_orders) or 1
    total_completed = sum(o.completed_qty for o in prod_orders)
    prod_completion_pct = round(min(100, (total_completed / total_planned) * 100), 1)
    avg_yield = round(sum(o.yield_pct for o in prod_orders) / len(prod_orders), 1) if prod_orders else 0.0

    projects = projects_q.all()
    phase_counts = {}
    status_counts = {}
    for p in projects:
        phase_counts[p.phase] = phase_counts.get(p.phase, 0) + 1
        status_counts[p.status] = status_counts.get(p.status, 0) + 1

    # Production vs Plan by site/order
    prod_chart = [
        {
            "name": o.order_number,
            "planned": o.planned_qty,
            "completed": o.completed_qty,
            "yield": o.yield_pct,
        }
        for o in prod_orders[:8]
    ]

    # Department summary
    dept_summary = [
        {"department": "R&D / Engineering", "open": eco_q.filter(EngineeringChange.status == "Pending Review").count(), "total": eco_q.count(), "metric": "ECOs Pending"},
        {"department": "NPI", "open": npi_q.filter(NpiProject.status == "Active").count(), "total": npi_q.count(), "metric": "Active NPIs"},
        {"department": "Production", "open": prod_q.filter(ProductionOrder.status.in_(["Scheduled", "In Progress", "Delayed"])).count(), "total": len(prod_orders), "metric": "Open Orders"},
        {"department": "Quality", "open": ncr_q.filter(NonConformance.status != "Closed").count(), "total": qi_q.count(), "metric": "Open NCRs"},
        {"department": "Procurement", "open": po_q.filter(PurchaseOrder.status.in_(["Issued", "Confirmed", "In Transit", "Delayed"])).count(), "total": po_q.count(), "metric": "Open POs"},
        {"department": "After-Sales", "open": svc_q.filter(ServiceTicket.status != "Closed").count(), "total": svc_q.count(), "metric": "Open Tickets"},
    ]

    # Pending approvals
    pending_ecos = eco_q.filter(EngineeringChange.status == "Pending Review").order_by(EngineeringChange.created_at.desc()).limit(5).all()
    pending_inspections = qi_q.filter(QualityInspection.result == "Pending").order_by(QualityInspection.created_at.desc()).limit(5).all()

    pending_approvals = [
        {"type": "ECO", "id": e.id, "code": e.eco_number, "title": e.title, "customer": e.customer.name if e.customer else None, "priority": e.priority, "link": "/engineering"}
        for e in pending_ecos
    ] + [
        {"type": "Inspection", "id": q.id, "code": q.inspection_code, "title": f"{q.inspection_type} - {q.lot_number or 'Lot'}", "customer": q.customer.name if q.customer else None, "priority": "High" if q.oos_alert else "Medium", "link": "/quality"}
        for q in pending_inspections
    ]

    # Recent activity from audit logs (strictly customer-scoped & safe for customers)
    audit_q = apply_customer_scope(AuditLog.query, AuditLog.customer_id, user, include_shared=(user.portal_type != "customer"))
    if user.portal_type == "customer":
        audit_q = audit_q.filter(AuditLog.action.notin_(["PERMISSION_CHANGE", "LOGIN", "LOGOUT"]))
    recent_activities = [a.to_dict() for a in audit_q.order_by(AuditLog.created_at.desc()).limit(10).all()]

    unread_notifs = Notification.query.filter_by(user_id=user.id, is_read=False).count()

    # Quality trend chart
    qi_all = qi_q.order_by(QualityInspection.id.asc()).limit(10).all()
    quality_chart = [
        {"name": q.inspection_code, "cpk": q.cpk or 1.33, "defects": q.defects_found}
        for q in qi_all
    ]

    return jsonify({
        "kpis": {
            "total_customers": customers_q.count(),
            "active_projects": projects_q.filter(Project.status != "Completed").count(),
            "products_under_dev": products_q.filter(Product.lifecycle_stage.in_(["Concept", "Development", "NPI"])).count(),
            "active_npi": npi_q.filter(NpiProject.status == "Active").count(),
            "production_orders": len(prod_orders),
            "production_completion_pct": prod_completion_pct,
            "avg_yield_pct": avg_yield,
            "pending_inspections": qi_q.filter(QualityInspection.result == "Pending").count(),
            "open_ncrs": ncr_q.filter(NonConformance.status != "Closed").count(),
            "open_pos": po_q.filter(PurchaseOrder.status.in_(["Issued", "Confirmed", "In Transit", "Delayed"])).count(),
            "delayed_shipments": ship_q.filter(Shipment.is_delayed == True).count(),
            "open_service_tickets": svc_q.filter(ServiceTicket.status != "Closed").count(),
            "expiring_compliance": comp_q.filter(ComplianceDocument.status.in_(["Expiring Soon", "Expired"])).count(),
            "unread_notifications": unread_notifs,
        },
        "charts": {
            "projects_by_phase": [{"name": k, "value": v} for k, v in phase_counts.items()],
            "projects_by_status": [{"name": k, "value": v} for k, v in status_counts.items()],
            "production_vs_plan": prod_chart,
            "quality_spc": quality_chart,
        },
        "department_summary": dept_summary,
        "pending_approvals": pending_approvals,
        "recent_activities": recent_activities,
        "projects_overview": [p.to_dict() for p in projects[:6]],
    })


@reports_bp.get("/analytics")
@require_permission("reports", "view")
def analytics():
    user = get_current_user()
    prod_orders = apply_customer_scope(ProductionOrder.query, ProductionOrder.customer_id, user).all()
    ncrs = apply_customer_scope(NonConformance.query, NonConformance.customer_id, user).all()
    tickets = apply_customer_scope(ServiceTicket.query, ServiceTicket.customer_id, user).all()
    pos = apply_customer_scope(PurchaseOrder.query, PurchaseOrder.customer_id, user).all()
    shipments = apply_customer_scope(Shipment.query, Shipment.customer_id, user).all()

    # Defect Pareto
    defect_map = {}
    for n in ncrs:
        defect_map[n.defect_category] = defect_map.get(n.defect_category, 0) + 1
    defect_pareto = sorted(
        [{"category": k, "count": v} for k, v in defect_map.items()],
        key=lambda x: x["count"],
        reverse=True,
    )

    # Failure trends by ticket type / reason
    reason_map = {}
    for t in tickets:
        reason_map[t.return_reason_code or "Other"] = reason_map.get(t.return_reason_code or "Other", 0) + 1

    # On-time delivery
    delivered = [s for s in shipments if s.status == "Delivered"]
    otd_pct = round((len([s for s in delivered if not s.is_delayed]) / len(delivered)) * 100, 1) if delivered else 100.0

    # PO spend by status
    po_spend = {}
    for po in pos:
        po_spend[po.status] = round(po_spend.get(po.status, 0) + (po.total_amount or 0), 2)

    return jsonify({
        "defect_pareto": defect_pareto,
        "failure_trends": [{"reason": k, "count": v} for k, v in reason_map.items()],
        "on_time_delivery_pct": otd_pct,
        "po_spend_by_status": [{"status": k, "amount": v} for k, v in po_spend.items()],
        "production_summary": {
            "total_planned": sum(o.planned_qty for o in prod_orders),
            "total_completed": sum(o.completed_qty for o in prod_orders),
            "total_rework": sum(o.rework_qty for o in prod_orders),
            "total_scrap": sum(o.scrap_qty for o in prod_orders),
        },
    })


@audit_bp.get("")
@require_auth
def list_audit_logs():
    user = get_current_user()
    if not has_permission(user, "audit", "view") and user.portal_type != "admin":
        return jsonify({"error": "Forbidden: audit log access requires audit.view permission."}), 403

    q = apply_customer_scope(AuditLog.query, AuditLog.customer_id, user, include_shared=(user.portal_type != "customer"))
    action = request.args.get("action")
    entity_type = request.args.get("entity_type")
    search = (request.args.get("search") or "").strip()
    if action:
        q = q.filter(AuditLog.action == action)
    if entity_type:
        q = q.filter(AuditLog.entity_type == entity_type)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(AuditLog.summary.ilike(like), AuditLog.entity_type.ilike(like)))
    q = q.order_by(AuditLog.created_at.desc())
    return jsonify(paginate_query(q, lambda a: a.to_dict(), default_per_page=30))
