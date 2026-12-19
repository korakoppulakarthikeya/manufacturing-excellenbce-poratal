from datetime import date
from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import (
    Project, ProjectMilestone, ProjectTask, ProjectRisk,
    Product, BomItem, Requirement, EngineeringChange, NpiProject, utcnow
)
from app.authz import (
    require_permission, get_current_user, apply_customer_scope,
    assert_customer_access, resolve_requested_customer_id,
    apply_visibility_scope, AuthorizationError, paginate_query
)
from app.services.audit import log_audit
from app.services.realtime import emit_entity_event, notify_users_for_customer

projects_bp = Blueprint("projects", __name__, url_prefix="/api/projects")
engineering_bp = Blueprint("engineering", __name__, url_prefix="/api/engineering")
npi_bp = Blueprint("npi", __name__, url_prefix="/api/npi")


def _parse_date(val):
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except Exception:
        return None


# ----------------------------- PROJECTS ----------------------------------
@projects_bp.get("")
@require_permission("projects", "view")
def list_projects():
    user = get_current_user()
    q = apply_customer_scope(Project.query, Project.customer_id, user)
    phase = request.args.get("phase")
    status = request.args.get("status")
    cid = request.args.get("customer_id")
    search = (request.args.get("search") or "").strip()
    if phase:
        q = q.filter(Project.phase == phase)
    if status:
        q = q.filter(Project.status == status)
    if cid:
        try:
            assert_customer_access(user, int(cid))
        except AuthorizationError as e:
            return jsonify({"error": e.message}), e.status_code
        q = q.filter(Project.customer_id == int(cid))
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(Project.name.ilike(like), Project.project_code.ilike(like)))
    q = q.order_by(Project.updated_at.desc())
    return jsonify(paginate_query(q, lambda p: p.to_dict(), default_per_page=25))


@projects_bp.get("/<int:project_id>")
@require_permission("projects", "view")
def get_project(project_id):
    user = get_current_user()
    p = db.session.get(Project, project_id)
    if not p:
        return jsonify({"error": "Project not found."}), 404
    try:
        assert_customer_access(user, p.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = p.to_dict(include_details=True)
    if user.portal_type == "customer":
        data["risks"] = [r for r in data["risks"] if r.get("visibility") == "customer_visible"]
    data["products"] = [pr.to_dict() for pr in Product.query.filter_by(project_id=p.id).all()]
    data["requirements"] = [rq.to_dict() for rq in Requirement.query.filter_by(project_id=p.id).all()]
    return jsonify(data)


@projects_bp.post("")
@require_permission("projects", "create")
def create_project():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        cid = resolve_requested_customer_id(user, data.get("customer_id"))
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Project name is required."}), 400
    code = (data.get("project_code") or f"PRJ-{Project.query.count() + 101}").strip().upper()
    p = Project(
        project_code=code,
        customer_id=cid,
        name=name,
        description=data.get("description"),
        phase=data.get("phase") or "R&D",
        status=data.get("status") or "On Track",
        priority=data.get("priority") or "High",
        progress_pct=int(data.get("progress_pct") or 0),
        owner_id=user.id,
        start_date=_parse_date(data.get("start_date")),
        target_date=_parse_date(data.get("target_date")),
        budget=float(data.get("budget") or 0),
    )
    db.session.add(p)
    db.session.flush()
    log_audit(user, "CREATE", "project", p.id, cid, f"Created project {p.project_code}: {p.name}", new_values=p.to_dict())
    notify_users_for_customer(cid, "Project Update", f"New Project: {p.project_code}", f"{p.name} created in phase {p.phase}.", "project", p.id, f"/projects/{p.id}", exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "project", "action": "created", "record": p.to_dict()}, customer_id=cid, customer_safe=True)
    return jsonify(p.to_dict()), 201


@projects_bp.put("/<int:project_id>")
@require_permission("projects", "edit")
def update_project(project_id):
    user = get_current_user()
    p = db.session.get(Project, project_id)
    if not p:
        return jsonify({"error": "Project not found."}), 404
    try:
        assert_customer_access(user, p.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    prev = p.to_dict()
    for field in ("name", "description", "phase", "status", "priority"):
        if field in data:
            setattr(p, field, data[field])
    if "progress_pct" in data:
        p.progress_pct = max(0, min(100, int(data["progress_pct"])))
    if "target_date" in data:
        p.target_date = _parse_date(data["target_date"])
    if "budget" in data:
        p.budget = float(data["budget"])
    log_audit(user, "UPDATE", "project", p.id, p.customer_id, f"Updated project {p.project_code} ({p.status}, {p.progress_pct}%)", previous_values=prev, new_values=p.to_dict())
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "project", "action": "updated", "record": p.to_dict()}, customer_id=p.customer_id, customer_safe=True)
    return jsonify(p.to_dict())


@projects_bp.post("/<int:project_id>/milestones")
@require_permission("projects", "edit")
def add_milestone(project_id):
    user = get_current_user()
    p = db.session.get(Project, project_id)
    if not p:
        return jsonify({"error": "Project not found."}), 404
    try:
        assert_customer_access(user, p.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    m = ProjectMilestone(
        project_id=p.id,
        customer_id=p.customer_id,
        title=data.get("title") or "Milestone",
        gate=data.get("gate") or "G1",
        due_date=_parse_date(data.get("due_date")),
        status=data.get("status") or "Pending",
        owner_name=data.get("owner_name") or user.full_name,
        notes=data.get("notes"),
    )
    db.session.add(m)
    db.session.commit()
    return jsonify(m.to_dict()), 201


@projects_bp.put("/milestones/<int:milestone_id>")
@require_permission("projects", "edit")
def update_milestone(milestone_id):
    user = get_current_user()
    m = db.session.get(ProjectMilestone, milestone_id)
    if not m:
        return jsonify({"error": "Milestone not found."}), 404
    try:
        assert_customer_access(user, m.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    for field in ("title", "status", "notes", "gate"):
        if field in data:
            setattr(m, field, data[field])
    if m.status == "Completed" and not m.completed_date:
        m.completed_date = date.today()
    log_audit(user, "UPDATE", "milestone", m.id, m.customer_id, f"Milestone '{m.title}' set to {m.status}")
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "milestone", "record": m.to_dict()}, customer_id=m.customer_id, customer_safe=True)
    return jsonify(m.to_dict())


@projects_bp.post("/<int:project_id>/tasks")
@require_permission("projects", "edit")
def add_task(project_id):
    user = get_current_user()
    p = db.session.get(Project, project_id)
    if not p:
        return jsonify({"error": "Project not found."}), 404
    try:
        assert_customer_access(user, p.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    t = ProjectTask(
        project_id=p.id,
        customer_id=p.customer_id,
        title=data.get("title") or "Task",
        department=data.get("department") or user.department,
        assignee_id=data.get("assignee_id") or user.id,
        status=data.get("status") or "Open",
        priority=data.get("priority") or "Medium",
        due_date=_parse_date(data.get("due_date")),
    )
    db.session.add(t)
    db.session.flush()
    notify_users_for_customer(p.customer_id, "Task Assignment", f"Task Assigned: {t.title}", f"Assigned on project {p.project_code}", "project", p.id, f"/projects/{p.id}", specific_user_ids=[t.assignee_id] if t.assignee_id else None)
    db.session.commit()
    return jsonify(t.to_dict()), 201


@projects_bp.post("/<int:project_id>/risks")
@require_permission("projects", "edit")
def add_risk(project_id):
    user = get_current_user()
    p = db.session.get(Project, project_id)
    if not p:
        return jsonify({"error": "Project not found."}), 404
    try:
        assert_customer_access(user, p.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    vis = data.get("visibility") or "customer_visible"
    if user.portal_type == "customer":
        vis = "customer_visible"
    r = ProjectRisk(
        project_id=p.id,
        customer_id=p.customer_id,
        title=data.get("title") or "Risk",
        category=data.get("category") or "Schedule",
        severity=data.get("severity") or "Medium",
        status=data.get("status") or "Open",
        mitigation_plan=data.get("mitigation_plan"),
        visibility=vis,
    )
    db.session.add(r)
    db.session.commit()
    return jsonify(r.to_dict()), 201


# ----------------------------- ENGINEERING / PRODUCTS / BOM / ECO --------
@engineering_bp.get("/products")
@require_permission("engineering", "view")
def list_products():
    user = get_current_user()
    q = apply_customer_scope(Product.query, Product.customer_id, user)
    stage = request.args.get("lifecycle_stage")
    search = (request.args.get("search") or "").strip()
    if stage:
        q = q.filter(Product.lifecycle_stage == stage)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(Product.name.ilike(like), Product.sku.ilike(like)))
    return jsonify(paginate_query(q.order_by(Product.id.desc()), lambda p: p.to_dict(), default_per_page=30))


@engineering_bp.get("/bom")
@require_permission("engineering", "view")
def list_bom():
    user = get_current_user()
    q = apply_customer_scope(BomItem.query, BomItem.customer_id, user)
    pid = request.args.get("product_id")
    if pid:
        q = q.filter(BomItem.product_id == int(pid))
    return jsonify({"items": [b.to_dict() for b in q.order_by(BomItem.id.asc()).all()]})


@engineering_bp.get("/requirements")
@require_permission("engineering", "view")
def list_requirements():
    user = get_current_user()
    q = apply_customer_scope(Requirement.query, Requirement.customer_id, user)
    pid = request.args.get("project_id")
    if pid:
        q = q.filter(Requirement.project_id == int(pid))
    return jsonify({"items": [r.to_dict() for r in q.order_by(Requirement.req_code.asc()).all()]})


@engineering_bp.get("/ecos")
@require_permission("engineering", "view")
def list_ecos():
    user = get_current_user()
    q = apply_customer_scope(EngineeringChange.query, EngineeringChange.customer_id, user)
    status = request.args.get("status")
    search = (request.args.get("search") or "").strip()
    if status:
        q = q.filter(EngineeringChange.status == status)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(EngineeringChange.eco_number.ilike(like), EngineeringChange.title.ilike(like)))
    q = q.order_by(EngineeringChange.created_at.desc())
    return jsonify(paginate_query(q, lambda e: e.to_dict(), default_per_page=25))


@engineering_bp.post("/ecos")
@require_permission("engineering", "create")
def create_eco():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        cid = resolve_requested_customer_id(user, data.get("customer_id"))
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "ECO/ECR title is required."}), 400
    eco_type = data.get("change_type") or "ECR"
    num = f"{eco_type}-{2026}-{EngineeringChange.query.count() + 101}"
    eco = EngineeringChange(
        eco_number=num,
        customer_id=cid,
        project_id=data.get("project_id") or None,
        product_id=data.get("product_id") or None,
        change_type=eco_type,
        title=title,
        description=data.get("description"),
        reason=data.get("reason"),
        from_revision=data.get("from_revision") or "Rev A",
        to_revision=data.get("to_revision") or "Rev B",
        impact_assessment=data.get("impact_assessment"),
        status="Pending Review",
        priority=data.get("priority") or "High",
        requested_by_id=user.id,
    )
    db.session.add(eco)
    db.session.flush()
    log_audit(user, "CREATE", "eco", eco.id, cid, f"Submitted {eco.eco_number}: {eco.title}", new_values=eco.to_dict())
    notify_users_for_customer(cid, "Engineering Change", f"New {eco_type}: {eco.eco_number}", f"{eco.title} awaiting review.", "eco", eco.id, "/engineering", priority="High", exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "eco", "action": "created", "record": eco.to_dict()}, customer_id=cid, customer_safe=True)
    return jsonify(eco.to_dict()), 201


@engineering_bp.post("/ecos/<int:eco_id>/decision")
@require_permission("engineering", "approve")
def decide_eco(eco_id):
    user = get_current_user()
    eco = db.session.get(EngineeringChange, eco_id)
    if not eco:
        return jsonify({"error": "ECO not found."}), 404
    try:
        assert_customer_access(user, eco.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    decision = data.get("decision")  # Approved or Rejected
    if decision not in ("Approved", "Rejected", "Implemented"):
        return jsonify({"error": "decision must be Approved, Rejected, or Implemented."}), 400
    prev = eco.to_dict()
    eco.status = decision
    eco.design_review_notes = data.get("notes") or eco.design_review_notes
    eco.approved_by_id = user.id
    eco.approved_at = utcnow()
    if decision == "Approved" and eco.product and eco.to_revision:
        eco.product.revision = eco.to_revision
    log_audit(user, decision.upper(), "eco", eco.id, eco.customer_id, f"{eco.eco_number} {decision} by {user.full_name}", previous_values=prev, new_values=eco.to_dict())
    notify_users_for_customer(eco.customer_id, "Engineering Change", f"{eco.eco_number} {decision}", f"{eco.title} was {decision.lower()} by {user.full_name}.", "eco", eco.id, "/engineering", priority="High", exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "eco", "action": "decided", "record": eco.to_dict()}, customer_id=eco.customer_id, customer_safe=True)
    return jsonify(eco.to_dict())


# ----------------------------- NPI STAGE-GATE ----------------------------
@npi_bp.get("")
@require_permission("npi", "view")
def list_npi():
    user = get_current_user()
    q = apply_customer_scope(NpiProject.query, NpiProject.customer_id, user)
    status = request.args.get("status")
    if status:
        q = q.filter(NpiProject.status == status)
    q = q.order_by(NpiProject.updated_at.desc())
    return jsonify(paginate_query(q, lambda n: n.to_dict(), default_per_page=25))


@npi_bp.post("")
@require_permission("npi", "create")
def create_npi():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    try:
        cid = resolve_requested_customer_id(user, data.get("customer_id"))
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    npi = NpiProject(
        npi_code=data.get("npi_code") or f"NPI-{2026}-{NpiProject.query.count() + 10}",
        customer_id=cid,
        project_id=data.get("project_id") or None,
        product_id=data.get("product_id") or None,
        name=data.get("name") or "New NPI Program",
        current_gate=data.get("current_gate") or "Gate 1 - Concept",
        status=data.get("status") or "Active",
        readiness_pct=int(data.get("readiness_pct") or 15),
        fai_status=data.get("fai_status") or "Pending",
        ppap_level=data.get("ppap_level") or "Level 3",
        ppap_status=data.get("ppap_status") or "Pending",
        qualification_checklist=data.get("qualification_checklist") or [
            {"item": "DFM / DFT Review", "done": False},
            {"item": "Tooling & Fixture Sign-off", "done": False},
            {"item": "First Article Inspection (FAI)", "done": False},
            {"item": "PPAP Submission Package", "done": False},
        ],
        target_launch_date=_parse_date(data.get("target_launch_date")),
        owner_name=data.get("owner_name") or user.full_name,
    )
    db.session.add(npi)
    db.session.flush()
    log_audit(user, "CREATE", "npi", npi.id, cid, f"Created NPI {npi.npi_code}: {npi.name}", new_values=npi.to_dict())
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "npi", "action": "created", "record": npi.to_dict()}, customer_id=cid, customer_safe=True)
    return jsonify(npi.to_dict()), 201


@npi_bp.put("/<int:npi_id>")
@require_permission("npi", "edit")
def update_npi(npi_id):
    user = get_current_user()
    npi = db.session.get(NpiProject, npi_id)
    if not npi:
        return jsonify({"error": "NPI project not found."}), 404
    try:
        assert_customer_access(user, npi.customer_id)
    except AuthorizationError as e:
        return jsonify({"error": e.message}), e.status_code
    data = request.get_json(silent=True) or {}
    prev = npi.to_dict()
    for field in ("current_gate", "status", "fai_status", "ppap_status", "ppap_level", "owner_name"):
        if field in data:
            setattr(npi, field, data[field])
    if "readiness_pct" in data:
        npi.readiness_pct = max(0, min(100, int(data["readiness_pct"])))
    if "qualification_checklist" in data:
        npi.qualification_checklist = data["qualification_checklist"]
    log_audit(user, "UPDATE", "npi", npi.id, npi.customer_id, f"Updated NPI {npi.npi_code} -> {npi.current_gate} ({npi.readiness_pct}%)", previous_values=prev, new_values=npi.to_dict())
    notify_users_for_customer(npi.customer_id, "NPI Milestone", f"NPI Updated: {npi.npi_code}", f"Gate: {npi.current_gate}, Readiness: {npi.readiness_pct}%", "npi", npi.id, "/npi", exclude_user_id=user.id)
    db.session.commit()
    emit_entity_event("entity_updated", {"entity_type": "npi", "action": "updated", "record": npi.to_dict()}, customer_id=npi.customer_id, customer_safe=True)
    return jsonify(npi.to_dict())
