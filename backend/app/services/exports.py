import json
import os
import threading
import uuid
import zipfile
from pathlib import Path
from datetime import datetime, timezone
from app.extensions import db
from app.models import (
    ExportPackage, User, Customer, Project, Product, BomItem,
    ProjectMilestone, ComplianceDocument, QualityInspection, NonConformance,
    ProductionOrder, ServiceTicket, RepairRecord, Attachment
)
from app.authz import get_authorized_customer_ids, can_view_visibility
from app.services.storage import get_attachment_path
from app.services.realtime import emit_entity_event


def _json_bytes(data):
    return json.dumps(data, indent=2, default=str).encode("utf-8")


def _build_package_worker(app, package_id):
    with app.app_context():
        pkg = db.session.get(ExportPackage, package_id)
        if not pkg:
            return
        user = db.session.get(User, pkg.requested_by_id)
        if not user:
            pkg.status = "Failed"
            pkg.error_message = "Requesting user not found."
            db.session.commit()
            return

        try:
            pkg.status = "Processing"
            pkg.progress_pct = 15
            db.session.commit()

            allowed_cids = get_authorized_customer_ids(user)
            target_cids = None
            if pkg.customer_id:
                if allowed_cids is not None and pkg.customer_id not in allowed_cids:
                    raise PermissionError("Customer access denied for export.")
                target_cids = [pkg.customer_id]
            else:
                target_cids = allowed_cids  # None means all customers

            os.makedirs(app.config["EXPORTS_DIR"], exist_ok=True)
            zip_filename = f"{pkg.job_code}_{uuid.uuid4().hex[:8]}.zip"
            zip_path = Path(app.config["EXPORTS_DIR"]) / zip_filename

            included = 0
            excluded = 0
            manifest = {
                "job_code": pkg.job_code,
                "package_type": pkg.package_type,
                "title": pkg.title,
                "generated_for": user.full_name,
                "portal_type": user.portal_type,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "files": [],
            }

            def scoped(query, col, include_shared=False):
                if target_cids is None:
                    return query
                if not target_cids:
                    return query.filter(col == -1)
                if include_shared:
                    return query.filter(db.or_(col.in_(target_cids), col.is_(None)))
                return query.filter(col.in_(target_cids))

            selected = pkg.selected_items or {}
            pkg_type = pkg.package_type

            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                def add_json(arcname, obj):
                    nonlocal included
                    zf.writestr(arcname, _json_bytes(obj))
                    manifest["files"].append(arcname)
                    included += 1

                if pkg_type in ("customer_project", "custom"):
                    q = scoped(Project.query, Project.customer_id)
                    if selected.get("project_ids"):
                        q = q.filter(Project.id.in_(selected["project_ids"]))
                    projects = q.all()
                    add_json("01_Projects/projects.json", [p.to_dict(include_details=True) for p in projects])

                    pq = scoped(Product.query, Product.customer_id)
                    products = pq.all()
                    add_json("02_Products_BOM/products.json", [p.to_dict() for p in products])

                    bq = scoped(BomItem.query, BomItem.customer_id)
                    add_json("02_Products_BOM/approved_bom.json", [b.to_dict() for b in bq.all()])

                    mq = scoped(ProjectMilestone.query, ProjectMilestone.customer_id)
                    add_json("03_Milestones/milestones.json", [m.to_dict() for m in mq.all()])

                if pkg_type in ("customer_project", "quality", "custom"):
                    cq = scoped(ComplianceDocument.query, ComplianceDocument.customer_id, include_shared=True)
                    all_docs = cq.all()
                    safe_docs = []
                    for d in all_docs:
                        if can_view_visibility(user, d.visibility):
                            safe_docs.append(d.to_dict())
                        else:
                            excluded += 1
                    add_json("04_Compliance/compliance_documents.json", safe_docs)

                if pkg_type in ("quality", "production", "custom"):
                    iq = scoped(QualityInspection.query, QualityInspection.customer_id)
                    add_json("05_Quality/inspections.json", [i.to_dict() for i in iq.all()])

                if pkg_type in ("quality", "custom"):
                    nq = scoped(NonConformance.query, NonConformance.customer_id)
                    if selected.get("ncr_ids"):
                        nq = nq.filter(NonConformance.id.in_(selected["ncr_ids"]))
                    add_json("05_Quality/ncr_capa_8d_reports.json", [n.to_dict() for n in nq.all()])

                if pkg_type in ("production", "custom"):
                    poq = scoped(ProductionOrder.query, ProductionOrder.customer_id)
                    if selected.get("production_order_ids"):
                        poq = poq.filter(ProductionOrder.id.in_(selected["production_order_ids"]))
                    add_json("06_Production/production_orders.json", [o.to_dict() for o in poq.all()])

                if pkg_type in ("after_sales", "custom"):
                    tq = scoped(ServiceTicket.query, ServiceTicket.customer_id)
                    if selected.get("ticket_ids"):
                        tq = tq.filter(ServiceTicket.id.in_(selected["ticket_ids"]))
                    add_json("07_After_Sales/service_tickets_rma.json", [t.to_dict(include_repairs=True) for t in tq.all()])
                    rq = scoped(RepairRecord.query, RepairRecord.customer_id)
                    add_json("07_After_Sales/repair_records.json", [r.to_dict() for r in rq.all()])

                # Include authorized attachments (STRICTLY excluding internal_only for customer users!)
                aq = scoped(Attachment.query, Attachment.customer_id, include_shared=(user.portal_type != "customer"))
                for att in aq.all():
                    if not can_view_visibility(user, att.visibility):
                        excluded += 1
                        continue
                    fp = get_attachment_path(att.stored_filename)
                    if fp.exists():
                        arcname = f"08_Documents/{att.entity_type}/{att.id}_{att.filename}"
                        zf.write(str(fp), arcname)
                        manifest["files"].append(arcname)
                        included += 1

                manifest["included_count"] = included
                manifest["excluded_restricted_count"] = excluded
                zf.writestr("MANIFEST.json", _json_bytes(manifest))

            pkg.status = "Ready"
            pkg.progress_pct = 100
            pkg.zip_filename = zip_filename
            pkg.file_size = zip_path.stat().st_size
            pkg.included_count = included
            pkg.excluded_restricted_count = excluded
            pkg.completed_at = datetime.now(timezone.utc)
            db.session.commit()

            emit_entity_event(
                "export_ready",
                pkg.to_dict(),
                customer_id=pkg.customer_id,
                customer_safe=(user.portal_type == "customer"),
            )
        except Exception as exc:
            pkg.status = "Failed"
            pkg.error_message = str(exc)
            pkg.progress_pct = 0
            db.session.commit()


def start_export_job(app, package_id, run_async=True):
    if run_async:
        t = threading.Thread(target=_build_package_worker, args=(app, package_id), daemon=True)
        t.start()
    else:
        _build_package_worker(app, package_id)
