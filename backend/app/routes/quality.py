from datetime import date
from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import QualityInspection, NonConformance, ComplianceDocument, QualityAudit
from app.authz import (
    require_permission, get_current_user, apply_customer_scope,
    assert_customer_access, resolve_requested_customer_id,
    apply_visibility_scope, AuthorizationError, paginate_query
)
from app.services.audit import log_audit
from app.services.realtime import emit_entity_event, notify_users_for_customer

quality_bp = Blueprint("quality", __name__, url_prefix="/api/quality")
compliance_bp = Blueprint("compliance", __name__, url_prefix="/api/compliance")


def _parse_date(val):
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except Exception:
        return None


# ----------------------------- INSPECTIONS & SPC -------------------------
@quality_bp.get("/inspections")
@require_permission("quality", "view")
def list_inspections():
    user = get_current_user()
    q = apply_customer_scope(QualityInspection.query, QualityInspection.customer_id, user)
    result = request.args.get("result")
    itype = request.args.get("inspection_type")
    if result:
        q = q.filter(QualityInspection.result == result)
    if itype:
        q = q.filter(QualityInspection.inspection_type == itype)
    return jsonify(paginate_query(q.order_by(QualityInspection.created_at.desc()), lambda i: i.to_dict(), default_per_page=25))


@quality_bp.post("/inspections")
@require_permission("quality", "create")
def create_inspection():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        cid = resolve_requested_customer_id(user, data.get("customer_id"))
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code

    mean = float(data["sample_mean"]) if data.get("sample_mean") not in (None, "") else None
    lsl = float(data["lsl"]) if data.get("lsl") not in (None, "") else None
    usl = float(data["usl"]) if data.get("usl") not in (None, "") else None
    oos = bool(mean is not None and ((lsl is not None and mean < lsl) or (usl is not None and mean > usl)))
    cpk = float(data["cpk"]) if data.get("cpk") not in (None, "") else (0.85 if oos else 1.45)

    qi = QualityInspection(
        inspection_code=data.get("inspection_code") or f"QI-2026-{QualityInspection.query.count() + 301}",
        customer_id=cid,
        production_order_id=data.get("production_order_id") or None,
        product_id=data.get("product_id") or None,
        inspector_id=user.id,
        inspection_type=data.get("inspection_type") or "Final",
        lot_number=data.get("lot_number") or "LOT-NEW",
        sample_size=int(data.get("sample_size") or 30),
        defects_found=int(data.get("defects_found") or 0),
        result=data.get("result") or ("Failed" if oos else "Pending"),
        parameter_name=data.get("parameter_name"),
        sample_mean=mean,
        lsl=lsl,
        usl=usl,
        cp=float(data.get("cp") or (cpk + 0.12)),
        cpk=cpk,
        oos_alert=oos,
        notes=data.get("notes"),
        inspection_date=date.today(),
    )
    db.session.add(qi)
    db.session.flush()
    log_audit(user, "CREATE", "quality_inspection", qi.id, cid, f"Recorded {qi.inspection_code} ({qi.result})", new_values=qi.to_dict())
    if oos or qi.result == "Failed":
        notify_users_for_customer(cid, "Quality Alert", f"Quality Alert: {qi.inspection_code}", f"OOS/Failure detected on lot {qi.lot_number} (Cpk {qi.cpk}).", "quality", qi.id, "/quality", priority="Critical", exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "quality_inspection", "action": "created", "record": qi.to_dict()}, customer_id=cid, customer_safe=True)
    return jsonify(qi.to_dict()), 201


@quality_bp.post("/inspections/<int:qi_id>/approve")
@require_permission("quality", "approve")
def approve_inspection(qi_id):
    user = get_current_user()
    qi = db.session.get(QualityInspection, qi_id)
    if not qi:
        return jsonify({"error": "Inspection not found."}), 404
    try:
        assert_customer_access(user, qi.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    qi.result = data.get("result") or "Passed"
    qi.approved_by_name = user.full_name
    qi.notes = data.get("notes") or qi.notes
    log_audit(user, "APPROVE", "quality_inspection", qi.id, qi.customer_id, f"Inspection {qi.inspection_code} set to {qi.result}")
    notify_users_for_customer(qi.customer_id, "Quality Alert", f"Inspection {qi.inspection_code}: {qi.result}", f"Approved by {user.full_name}", "quality", qi.id, "/quality", exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "quality_inspection", "action": "approved", "record": qi.to_dict()}, customer_id=qi.customer_id, customer_safe=True)
    return jsonify(qi.to_dict())


# ----------------------------- NCR / CAPA / 8D ---------------------------
@quality_bp.get("/ncrs")
@require_permission("quality", "view")
def list_ncrs():
    user = get_current_user()
    q = apply_customer_scope(NonConformance.query, NonConformance.customer_id, user)
    status = request.args.get("status")
    severity = request.args.get("severity")
    if status:
        q = q.filter(NonConformance.status == status)
    if severity:
        q = q.filter(NonConformance.severity == severity)
    return jsonify(paginate_query(q.order_by(NonConformance.updated_at.desc()), lambda n: n.to_dict(), default_per_page=25))


@quality_bp.post("/ncrs")
@require_permission("quality", "create")
def create_ncr():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        cid = resolve_requested_customer_id(user, data.get("customer_id"))
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    ncr_num = data.get("ncr_number") or f"NCR-2026-{NonConformance.query.count() + 201}"
    ncr = NonConformance(
        ncr_number=ncr_num,
        customer_id=cid,
        project_id=data.get("project_id") or None,
        inspection_id=data.get("inspection_id") or None,
        production_order_id=data.get("production_order_id") or None,
        title=data.get("title") or "Non-Conformance Report",
        defect_category=data.get("defect_category") or "Dimensional",
        severity=data.get("severity") or "Major",
        status="Open",
        capa_number=data.get("capa_number") or f"CAPA-2026-{NonConformance.query.count() + 201}",
        containment_action=data.get("containment_action"),
        root_cause_5why=data.get("root_cause_5why") or [],
        fishbone=data.get("fishbone") or {},
        eight_d_report=data.get("eight_d_report") or {},
        corrective_action=data.get("corrective_action"),
        preventive_action=data.get("preventive_action"),
        owner_name=data.get("owner_name") or user.full_name,
        due_date=_parse_date(data.get("due_date")),
    )
    db.session.add(ncr)
    db.session.flush()
    log_audit(user, "CREATE", "ncr", ncr.id, cid, f"Opened {ncr.ncr_number}: {ncr.title}", new_values=ncr.to_dict())
    notify_users_for_customer(cid, "Quality Alert", f"New NCR: {ncr.ncr_number}", f"{ncr.severity} — {ncr.title}", "ncr", ncr.id, "/quality", priority="Critical" if ncr.severity == "Critical" else "High", exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "ncr", "action": "created", "record": ncr.to_dict()}, customer_id=cid, customer_safe=True)
    return jsonify(ncr.to_dict()), 201


@quality_bp.put("/ncrs/<int:ncr_id>")
@require_permission("quality", "edit")
def update_ncr(ncr_id):
    user = get_current_user()
    ncr = db.session.get(NonConformance, ncr_id)
    if not ncr:
        return jsonify({"error": "NCR not found."}), 404
    try:
        assert_customer_access(user, ncr.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    prev = ncr.to_dict()
    for field in ("status", "severity", "containment_action", "corrective_action", "preventive_action", "owner_name"):
        if field in data:
            setattr(ncr, field, data[field])
    for jfield in ("root_cause_5why", "fishbone", "eight_d_report"):
        if jfield in data:
            setattr(ncr, jfield, data[jfield])
    if "effectiveness_verified" in data:
        ncr.effectiveness_verified = bool(data["effectiveness_verified"])
    log_audit(user, "UPDATE", "ncr", ncr.id, ncr.customer_id, f"Updated {ncr.ncr_number} -> {ncr.status}", previous_values=prev, new_values=ncr.to_dict())
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "ncr", "action": "updated", "record": ncr.to_dict()}, customer_id=ncr.customer_id, customer_safe=True)
    return jsonify(ncr.to_dict())


@quality_bp.get("/audits")
@require_permission("quality", "view")
def list_audits():
    user = get_current_user()
    q = apply_customer_scope(QualityAudit.query, QualityAudit.customer_id, user, include_shared=(user.portal_type != "customer"))
    return jsonify({"items": [a.to_dict() for a in q.order_by(QualityAudit.scheduled_date.desc()).all()]})


# ----------------------------- COMPLIANCE DOCS ---------------------------
@compliance_bp.get("/documents")
@require_permission("compliance", "view")
def list_compliance_docs():
    user = get_current_user()
    q = apply_customer_scope(ComplianceDocument.query, ComplianceDocument.customer_id, user, include_shared=True)
    q = apply_visibility_scope(q, ComplianceDocument.visibility, user)
    standard = request.args.get("standard")
    status = request.args.get("status")
    search = (request.args.get("search") or "").strip()
    if standard:
        q = q.filter(ComplianceDocument.standard == standard)
    if status:
        q = q.filter(ComplianceDocument.status == status)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(ComplianceDocument.title.ilike(like), ComplianceDocument.doc_code.ilike(like), ComplianceDocument.standard.ilike(like)))
    return jsonify(paginate_query(q.order_by(ComplianceDocument.expiry_date.asc()), lambda d: d.to_dict(), default_per_page=30))


@compliance_bp.post("/documents")
@require_permission("compliance", "create")
def create_compliance_doc():
    user = get_current_user()
    if user.portal_type == "customer":
        return jsonify({"error": "Customers cannot publish compliance certificates."}), 403
    data = request.get_json(silent=True) or {}
    cid = data.get("customer_id")
    if cid:
        try:
            assert_customer_access(user, int(cid))
        except AuthorizationError as e:
            return jsonify({"error": e.message}), e.status_code
    doc = ComplianceDocument(
        doc_code=data.get("doc_code") or f"CMP-{2026}-{ComplianceDocument.query.count() + 101}",
        customer_id=int(cid) if cid else None,
        project_id=data.get("project_id") or None,
        standard=data.get("standard") or "ISO9001",
        title=data.get("title") or "Compliance Certificate",
        version=data.get("version") or "v1.0",
        status=data.get("status") or "Valid",
        visibility=data.get("visibility") or "customer_visible",
        issued_date=_parse_date(data.get("issued_date")) or date.today(),
        expiry_date=_parse_date(data.get("expiry_date")),
        issuing_body=data.get("issuing_body") or "TÜV SÜD",
        doc_metadata=data.get("metadata") or {},
    )
    db.session.add(doc)
    db.session.flush()
    log_audit(user, "CREATE", "compliance_document", doc.id, doc.customer_id, f"Added compliance doc {doc.doc_code} ({doc.standard})")
    db.session.commit()
    return jsonify(doc.to_dict()), 201
