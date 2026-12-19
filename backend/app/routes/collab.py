from pathlib import Path
from flask import Blueprint, request, jsonify, send_file, current_app
from app.extensions import db
from app.models import (
    Comment, Attachment, Notification, NotificationPreference,
    ExportPackage, SavedSearch, SearchHistory, KnowledgeArticle,
    Project, Product, EngineeringChange, NpiProject, ProductionOrder,
    QualityInspection, NonConformance, ComplianceDocument, PurchaseOrder,
    Shipment, ServiceTicket, AuditLog, Supplier, BomItem
)
from app.authz import (
    require_auth, require_permission, get_current_user, apply_customer_scope,
    assert_customer_access, apply_visibility_scope, can_view_visibility,
    can_access_customer, AuthorizationError, paginate_query, has_permission
)
from app.services.audit import log_audit
from app.services.realtime import emit_entity_event, notify_users_for_customer
from app.services.storage import save_uploaded_file, get_attachment_path
from app.services.exports import start_export_job

collab_bp = Blueprint("collaboration", __name__, url_prefix="/api/collaboration")
notifications_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")
search_bp = Blueprint("search", __name__, url_prefix="/api/search")
exports_bp = Blueprint("exports", __name__, url_prefix="/api/exports")


# ----------------------------- COMMENTS ----------------------------------
@collab_bp.get("/comments")
@require_auth
def list_comments():
    user = get_current_user()
    entity_type = request.args.get("entity_type")
    entity_id = request.args.get("entity_id")
    q = apply_customer_scope(Comment.query, Comment.customer_id, user, include_shared=(user.portal_type != "customer"))
    q = apply_visibility_scope(q, Comment.visibility, user)
    if entity_type:
        q = q.filter(Comment.entity_type == entity_type)
    if entity_id:
        q = q.filter(Comment.entity_id == int(entity_id))
    return jsonify({"items": [c.to_dict() for c in q.order_by(Comment.created_at.desc()).limit(100).all()]})


@collab_bp.post("/comments")
@require_auth
def create_comment():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    body = (data.get("body") or "").strip()
    entity_type = data.get("entity_type") or "project"
    entity_id = int(data.get("entity_id") or 0)
    if not body:
        return jsonify({"error": "Comment body is required."}), 400

    cid = data.get("customer_id")
    if user.portal_type == "customer":
        cid = user.primary_customer_id
        visibility = "customer_visible"  # Customers can NEVER create or hijack internal_only threads
    else:
        if cid is not None:
            try:
                assert_customer_access(user, int(cid))
            except AuthorizationError as e:
                return jsonify({"error": e.message}), e.status_code
        visibility = data.get("visibility") if data.get("visibility") in ("internal_only", "customer_visible") else "customer_visible"

    comment = Comment(
        entity_type=entity_type,
        entity_id=entity_id,
        customer_id=int(cid) if cid else None,
        author_id=user.id,
        visibility=visibility,
        body=body,
    )
    db.session.add(comment)
    db.session.flush()
    log_audit(user, "CREATE", "comment", comment.id, comment.customer_id, f"Posted {visibility} comment on {entity_type} #{entity_id}")
    if comment.customer_id:
        notify_users_for_customer(
            comment.customer_id,
            "Customer Comment" if visibility == "customer_visible" else "Internal Discussion",
            f"New comment on {entity_type} #{entity_id}",
            body[:120],
            entity_type,
            entity_id,
            f"/{entity_type}s" if entity_type in ("project", "shipment") else "/collaboration",
            is_customer_safe=(visibility == "customer_visible"),
            exclude_user_id=user.id,
        )
    db.session.commit()
    emit_entity_event("comment_added", comment.to_dict(), customer_id=comment.customer_id, customer_safe=(visibility == "customer_visible"))
    return jsonify(comment.to_dict()), 201


# ----------------------------- ATTACHMENTS -------------------------------
@collab_bp.get("/attachments")
@require_auth
def list_attachments():
    user = get_current_user()
    q = apply_customer_scope(Attachment.query, Attachment.customer_id, user, include_shared=(user.portal_type != "customer"))
    q = apply_visibility_scope(q, Attachment.visibility, user)
    if request.args.get("entity_type"):
        q = q.filter(Attachment.entity_type == request.args.get("entity_type"))
    if request.args.get("entity_id"):
        q = q.filter(Attachment.entity_id == int(request.args.get("entity_id")))
    return jsonify({"items": [a.to_dict() for a in q.order_by(Attachment.created_at.desc()).all()]})


@collab_bp.post("/attachments")
@require_auth
def upload_attachment():
    user = get_current_user()
    if "file" not in request.files:
        return jsonify({"error": "No file provided."}), 400
    f = request.files["file"]
    if not f.filename:
        return jsonify({"error": "Empty filename."}), 400

    cid = request.form.get("customer_id")
    if user.portal_type == "customer":
        cid = user.primary_customer_id
        visibility = "customer_visible"
    else:
        cid = int(cid) if cid else None
        if cid:
            try:
                assert_customer_access(user, cid)
            except AuthorizationError as e:
                return jsonify({"error": e.message}), e.status_code
        visibility = request.form.get("visibility") if request.form.get("visibility") in ("internal_only", "customer_visible") else "customer_visible"

    try:
        orig, stored, size = save_uploaded_file(f)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    att = Attachment(
        entity_type=request.form.get("entity_type") or "project",
        entity_id=int(request.form.get("entity_id") or 1),
        customer_id=cid,
        uploaded_by_id=user.id,
        filename=orig,
        stored_filename=stored,
        content_type=f.content_type or "application/octet-stream",
        file_size=size,
        version=request.form.get("version") or "v1.0",
        doc_category=request.form.get("doc_category") or "Technical Document",
        visibility=visibility,
    )
    db.session.add(att)
    db.session.flush()
    log_audit(user, "CREATE", "attachment", att.id, cid, f"Uploaded {orig} ({visibility})")
    db.session.commit()
    return jsonify(att.to_dict()), 201


@collab_bp.get("/attachments/<int:att_id>/download")
@require_auth
def download_attachment(att_id):
    user = get_current_user()
    att = db.session.get(Attachment, att_id)
    if not att:
        return jsonify({"error": "Document not found."}), 404
    if not can_access_customer(user, att.customer_id):
        return jsonify({"error": "Forbidden: customer access denied."}), 403
    if not can_view_visibility(user, att.visibility):
        return jsonify({"error": "Forbidden: restricted internal document."}), 403
    path = get_attachment_path(att.stored_filename)
    if not path.exists():
        return jsonify({"error": "File not found in storage."}), 404
    log_audit(user, "DOWNLOAD", "attachment", att.id, att.customer_id, f"Downloaded {att.filename}", commit=True)
    return send_file(str(path), as_attachment=True, download_name=att.filename)


# ----------------------------- KNOWLEDGE BASE ----------------------------
@collab_bp.get("/knowledge")
@require_auth
def list_knowledge():
    user = get_current_user()
    q = apply_visibility_scope(KnowledgeArticle.query, KnowledgeArticle.visibility, user)
    category = request.args.get("category")
    search = (request.args.get("search") or "").strip()
    if category:
        q = q.filter(KnowledgeArticle.category == category)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(KnowledgeArticle.title.ilike(like), KnowledgeArticle.summary.ilike(like), KnowledgeArticle.content.ilike(like)))
    return jsonify({"items": [k.to_dict() for k in q.order_by(KnowledgeArticle.updated_at.desc()).all()]})


@collab_bp.post("/knowledge")
@require_permission("collaboration", "create")
def create_knowledge():
    user = get_current_user()
    if user.portal_type == "customer":
        return jsonify({"error": "Customers cannot author knowledge articles."}), 403
    data = request.get_json(silent=True) or {}
    art = KnowledgeArticle(
        article_code=f"KB-{KnowledgeArticle.query.count() + 101}",
        title=data.get("title") or "Untitled Article",
        category=data.get("category") or "Process",
        summary=data.get("summary"),
        content=data.get("content") or "",
        version=data.get("version") or "v1.0",
        visibility=data.get("visibility") or "customer_visible",
        author_name=user.full_name,
    )
    db.session.add(art)
    db.session.commit()
    return jsonify(art.to_dict()), 201


# ----------------------------- NOTIFICATIONS -----------------------------
@notifications_bp.get("")
@require_auth
def list_notifications():
    user = get_current_user()
    q = Notification.query.filter_by(user_id=user.id)
    if user.portal_type == "customer":
        q = q.filter(Notification.is_customer_safe == True)
    if request.args.get("unread_only") == "true":
        q = q.filter(Notification.is_read == False)
    if request.args.get("category"):
        q = q.filter(Notification.category == request.args.get("category"))
    if request.args.get("priority"):
        q = q.filter(Notification.priority == request.args.get("priority"))
    unread_count = Notification.query.filter_by(user_id=user.id, is_read=False).count()
    data = paginate_query(q.order_by(Notification.created_at.desc()), lambda n: n.to_dict(), default_per_page=30)
    data["unread_count"] = unread_count
    return jsonify(data)


@notifications_bp.post("/<int:notif_id>/read")
@require_auth
def mark_read(notif_id):
    user = get_current_user()
    n = Notification.query.filter_by(id=notif_id, user_id=user.id).first()
    if not n:
        return jsonify({"error": "Notification not found."}), 404
    n.is_read = True
    db.session.commit()
    return jsonify(n.to_dict())


@notifications_bp.post("/read-all")
@require_auth
def mark_all_read():
    user = get_current_user()
    Notification.query.filter_by(user_id=user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify({"message": "All notifications marked as read."})


@notifications_bp.get("/preferences")
@require_auth
def get_notif_prefs():
    user = get_current_user()
    pref = NotificationPreference.query.filter_by(user_id=user.id).first()
    if not pref:
        pref = NotificationPreference(user_id=user.id, email_enabled=False, muted_categories=[], min_priority="Low")
        db.session.add(pref)
        db.session.commit()
    return jsonify(pref.to_dict())


@notifications_bp.put("/preferences")
@require_auth
def update_notif_prefs():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    pref = NotificationPreference.query.filter_by(user_id=user.id).first()
    if not pref:
        pref = NotificationPreference(user_id=user.id)
        db.session.add(pref)
    if "email_enabled" in data:
        pref.email_enabled = bool(data["email_enabled"])
    if "muted_categories" in data:
        pref.muted_categories = list(data["muted_categories"])
    if "min_priority" in data:
        pref.min_priority = data["min_priority"]
    db.session.commit()
    return jsonify(pref.to_dict())


# ----------------------------- GLOBAL & HISTORICAL SEARCH ----------------
@search_bp.get("")
@require_auth
def global_search():
    user = get_current_user()
    qtext = (request.args.get("q") or "").strip()
    entity_filter = (request.args.get("entity_type") or "").strip()
    cid_filter = request.args.get("customer_id")
    status_filter = (request.args.get("status") or "").strip()
    like = f"%{qtext}%" if qtext else "%"

    if cid_filter:
        try:
            assert_customer_access(user, int(cid_filter))
        except AuthorizationError as e:
            return jsonify({"error": e.message}), e.status_code

    results = []

    def add_hits(etype, items, code_fn, title_fn, status_fn, link_fn, cid_fn):
        if entity_filter and entity_filter != etype:
            return
        for obj in items:
            results.append({
                "entity_type": etype,
                "id": obj.id,
                "code": code_fn(obj),
                "title": title_fn(obj),
                "status": status_fn(obj),
                "customer_id": cid_fn(obj),
                "customer_name": obj.customer.name if hasattr(obj, "customer") and obj.customer else None,
                "link_path": link_fn(obj),
            })

    def scoped_model(model, cid_col, include_shared=False):
        q = apply_customer_scope(model.query, cid_col, user, include_shared=include_shared)
        if cid_filter:
            q = q.filter(cid_col == int(cid_filter))
        return q

    if has_permission(user, "projects", "view"):
        pq = scoped_model(Project, Project.customer_id).filter(db.or_(Project.name.ilike(like), Project.project_code.ilike(like)))
        if status_filter:
            pq = pq.filter(Project.status == status_filter)
        add_hits("project", pq.limit(12).all(), lambda x: x.project_code, lambda x: x.name, lambda x: x.status, lambda x: f"/projects/{x.id}", lambda x: x.customer_id)

    if has_permission(user, "engineering", "view"):
        eq = scoped_model(EngineeringChange, EngineeringChange.customer_id).filter(db.or_(EngineeringChange.title.ilike(like), EngineeringChange.eco_number.ilike(like)))
        add_hits("eco", eq.limit(12).all(), lambda x: x.eco_number, lambda x: x.title, lambda x: x.status, lambda x: "/engineering", lambda x: x.customer_id)
        prq = scoped_model(Product, Product.customer_id).filter(db.or_(Product.name.ilike(like), Product.sku.ilike(like)))
        add_hits("product", prq.limit(10).all(), lambda x: x.sku, lambda x: x.name, lambda x: x.lifecycle_stage, lambda x: "/engineering", lambda x: x.customer_id)

    if has_permission(user, "npi", "view"):
        nq = scoped_model(NpiProject, NpiProject.customer_id).filter(db.or_(NpiProject.name.ilike(like), NpiProject.npi_code.ilike(like)))
        add_hits("npi", nq.limit(8).all(), lambda x: x.npi_code, lambda x: x.name, lambda x: x.current_gate, lambda x: "/npi", lambda x: x.customer_id)

    if has_permission(user, "production", "view"):
        woq = scoped_model(ProductionOrder, ProductionOrder.customer_id).filter(db.or_(ProductionOrder.order_number.ilike(like), ProductionOrder.line_name.ilike(like)))
        add_hits("production", woq.limit(12).all(), lambda x: x.order_number, lambda x: f"{x.site} / {x.line_name}", lambda x: x.status, lambda x: "/production", lambda x: x.customer_id)

    if has_permission(user, "quality", "view"):
        qiq = scoped_model(QualityInspection, QualityInspection.customer_id).filter(db.or_(QualityInspection.inspection_code.ilike(like), QualityInspection.lot_number.ilike(like)))
        add_hits("inspection", qiq.limit(10).all(), lambda x: x.inspection_code, lambda x: f"{x.inspection_type} ({x.lot_number})", lambda x: x.result, lambda x: "/quality", lambda x: x.customer_id)
        ncrq = scoped_model(NonConformance, NonConformance.customer_id).filter(db.or_(NonConformance.ncr_number.ilike(like), NonConformance.title.ilike(like)))
        add_hits("ncr", ncrq.limit(10).all(), lambda x: x.ncr_number, lambda x: x.title, lambda x: x.status, lambda x: "/quality", lambda x: x.customer_id)

    if has_permission(user, "compliance", "view"):
        cdq = scoped_model(ComplianceDocument, ComplianceDocument.customer_id, include_shared=True)
        cdq = apply_visibility_scope(cdq, ComplianceDocument.visibility, user).filter(db.or_(ComplianceDocument.title.ilike(like), ComplianceDocument.doc_code.ilike(like), ComplianceDocument.standard.ilike(like)))
        add_hits("compliance", cdq.limit(10).all(), lambda x: x.doc_code, lambda x: x.title, lambda x: x.status, lambda x: "/compliance", lambda x: x.customer_id)

    if has_permission(user, "procurement", "view"):
        poq = scoped_model(PurchaseOrder, PurchaseOrder.customer_id).filter(db.or_(PurchaseOrder.po_number.ilike(like), PurchaseOrder.part_description.ilike(like)))
        add_hits("purchase_order", poq.limit(10).all(), lambda x: x.po_number, lambda x: x.part_description, lambda x: x.status, lambda x: "/procurement", lambda x: x.customer_id)

    if has_permission(user, "shipments", "view"):
        sq = scoped_model(Shipment, Shipment.customer_id).filter(db.or_(Shipment.shipment_number.ilike(like), Shipment.tracking_number.ilike(like), Shipment.carrier.ilike(like)))
        add_hits("shipment", sq.limit(10).all(), lambda x: x.shipment_number, lambda x: f"{x.carrier} -> {x.destination}", lambda x: x.status, lambda x: "/shipments", lambda x: x.customer_id)

    if has_permission(user, "service", "view"):
        tq = scoped_model(ServiceTicket, ServiceTicket.customer_id).filter(db.or_(ServiceTicket.ticket_number.ilike(like), ServiceTicket.subject.ilike(like), ServiceTicket.rma_number.ilike(like)))
        add_hits("service_ticket", tq.limit(10).all(), lambda x: x.ticket_number, lambda x: x.subject, lambda x: x.status, lambda x: "/service", lambda x: x.customer_id)

    # Historical change records (authorized audit logs)
    hist_q = apply_customer_scope(AuditLog.query, AuditLog.customer_id, user, include_shared=(user.portal_type != "customer"))
    if cid_filter:
        hist_q = hist_q.filter(AuditLog.customer_id == int(cid_filter))
    if user.portal_type == "customer":
        hist_q = hist_q.filter(AuditLog.action.notin_(["PERMISSION_CHANGE", "LOGIN", "LOGOUT"]))
    if qtext:
        hist_q = hist_q.filter(db.or_(AuditLog.summary.ilike(like), AuditLog.entity_type.ilike(like), AuditLog.action.ilike(like)))
    history_records = [a.to_dict() for a in hist_q.order_by(AuditLog.created_at.desc()).limit(25).all()]

    if qtext:
        db.session.add(SearchHistory(user_id=user.id, query_text=qtext, filters={"entity_type": entity_filter, "customer_id": cid_filter}, result_count=len(results)))
        db.session.commit()

    return jsonify({"results": results, "history_records": history_records, "total": len(results)})


@search_bp.get("/saved")
@require_auth
def list_saved_searches():
    user = get_current_user()
    saved = SavedSearch.query.filter_by(user_id=user.id).order_by(SavedSearch.created_at.desc()).all()
    recent = SearchHistory.query.filter_by(user_id=user.id).order_by(SearchHistory.created_at.desc()).limit(15).all()
    return jsonify({"saved": [s.to_dict() for s in saved], "recent": [r.to_dict() for r in recent]})


@search_bp.post("/saved")
@require_auth
def create_saved_search():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    s = SavedSearch(
        user_id=user.id,
        name=data.get("name") or "Saved Search",
        query_text=data.get("query_text") or "",
        filters=data.get("filters") or {},
    )
    db.session.add(s)
    db.session.commit()
    return jsonify(s.to_dict()), 201


@search_bp.delete("/saved/<int:search_id>")
@require_auth
def delete_saved_search(search_id):
    user = get_current_user()
    s = SavedSearch.query.filter_by(id=search_id, user_id=user.id).first()
    if not s:
        return jsonify({"error": "Saved search not found."}), 404
    db.session.delete(s)
    db.session.commit()
    return jsonify({"message": "Deleted."})


# ----------------------------- BULK EXPORTS (ZIP PACKAGES) ---------------
@exports_bp.get("")
@require_permission("exports", "view")
def list_exports():
    user = get_current_user()
    q = ExportPackage.query
    if user.portal_type != "admin":
        q = q.filter(ExportPackage.requested_by_id == user.id)
    return jsonify({"items": [p.to_dict() for p in q.order_by(ExportPackage.created_at.desc()).limit(50).all()]})


@exports_bp.post("")
@require_permission("exports", "export")
def create_export():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    cid = data.get("customer_id")
    if user.portal_type == "customer":
        if cid is not None and int(cid) != user.primary_customer_id:
            return jsonify({"error": "Customers can only export their own data."}), 403
        cid = user.primary_customer_id
    elif cid:
        try:
            assert_customer_access(user, int(cid))
        except AuthorizationError as e:
            return jsonify({"error": e.message}), e.status_code
        cid = int(cid)

    pkg_type = data.get("package_type") or "customer_project"
    if pkg_type not in ("customer_project", "quality", "production", "after_sales", "custom"):
        return jsonify({"error": "Invalid package_type."}), 400

    pkg = ExportPackage(
        job_code=f"PKG-{ExportPackage.query.count() + 1001}",
        requested_by_id=user.id,
        customer_id=cid,
        package_type=pkg_type,
        title=data.get("title") or f"{pkg_type.replace('_', ' ').title()} Package",
        selected_items=data.get("selected_items") or {},
        status="Queued",
        progress_pct=5,
    )
    db.session.add(pkg)
    db.session.flush()
    log_audit(user, "EXPORT", "export_package", pkg.id, cid, f"Requested bulk ZIP package {pkg.job_code} ({pkg_type})")
    db.session.commit()

    run_sync = bool(data.get("sync", False))
    start_export_job(current_app._get_current_object(), pkg.id, run_async=not run_sync)
    db.session.refresh(pkg)
    return jsonify(pkg.to_dict()), 202 if not run_sync else 201


@exports_bp.get("/<int:export_id>")
@require_permission("exports", "view")
def get_export(export_id):
    user = get_current_user()
    pkg = db.session.get(ExportPackage, export_id)
    if not pkg:
        return jsonify({"error": "Export job not found."}), 404
    if user.portal_type != "admin" and pkg.requested_by_id != user.id:
        return jsonify({"error": "Forbidden."}), 403
    return jsonify(pkg.to_dict())


@exports_bp.get("/<int:export_id>/download")
@require_permission("exports", "download")
def download_export(export_id):
    user = get_current_user()
    pkg = db.session.get(ExportPackage, export_id)
    if not pkg:
        return jsonify({"error": "Export job not found."}), 404
    if user.portal_type != "admin" and pkg.requested_by_id != user.id:
        return jsonify({"error": "Forbidden: you cannot download another user's export package."}), 403
    if pkg.status != "Ready" or not pkg.zip_filename:
        return jsonify({"error": f"Package is not ready (status: {pkg.status})."}), 400
    zip_path = Path(current_app.config["EXPORTS_DIR"]) / pkg.zip_filename
    if not zip_path.exists():
        return jsonify({"error": "Export archive missing."}), 404
    log_audit(user, "DOWNLOAD", "export_package", pkg.id, pkg.customer_id, f"Downloaded ZIP package {pkg.job_code}", commit=True)
    return send_file(str(zip_path), as_attachment=True, download_name=f"{pkg.job_code}.zip")
