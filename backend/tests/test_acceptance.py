import io
import json
import zipfile
import pytest
from config import TestConfig
from app import create_app
from app.extensions import db
from app.models import (
    Customer, Project, Attachment, ProductionOrder, Product,
    EngineeringChange, Comment, AuditLog
)
from seed import seed_database


@pytest.fixture()
def app():
    application = create_app(TestConfig)
    with application.app_context():
        seed_database()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def login_token(client, email, password="Password@123"):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.get_json()
    return res.get_json()["access_token"], res.get_json()["user"]


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_01_customer_a_cannot_access_customer_b(client, app):
    tok_apex, _ = login_token(client, "apex.pm@apexaero.com")
    with app.app_context():
        nova = Customer.query.filter_by(customer_code="CUST-NOVA").first()
        nova_proj = Project.query.filter_by(customer_id=nova.id).first()
        nova_proj_id = nova_proj.id

    # Listing projects only returns Apex
    res = client.get("/api/projects", headers=auth_headers(tok_apex))
    assert res.status_code == 200
    items = res.get_json()["items"]
    assert len(items) > 0
    assert all(p["customer_code"] == "CUST-APEX" for p in items)

    # Direct ID fetch of Nova's project is forbidden
    r_direct = client.get(f"/api/projects/{nova_proj_id}", headers=auth_headers(tok_apex))
    assert r_direct.status_code == 403

    # Direct customer filter override is forbidden
    r_filter = client.get(f"/api/projects?customer_id={nova.id}", headers=auth_headers(tok_apex))
    assert r_filter.status_code == 403


def test_02_internal_employee_cannot_access_unassigned_customer(client, app):
    tok_csm, _ = login_token(client, "csm@elcp.com")
    with app.app_context():
        orbit = Customer.query.filter_by(customer_code="CUST-ORBIT").first()
        orbit_proj = Project.query.filter_by(customer_id=orbit.id).first()
        orbit_id, orbit_proj_id = orbit.id, orbit_proj.id

    # CSM assigned to Apex & Nova — NOT Orbit
    res = client.get("/api/customers", headers=auth_headers(tok_csm))
    assert res.status_code == 200
    codes = {c["customer_code"] for c in res.get_json()["items"]}
    assert "CUST-APEX" in codes and "CUST-NOVA" in codes
    assert "CUST-ORBIT" not in codes

    assert client.get(f"/api/customers/{orbit_id}", headers=auth_headers(tok_csm)).status_code == 403
    assert client.get(f"/api/projects/{orbit_proj_id}", headers=auth_headers(tok_csm)).status_code == 403

    # Admin CAN see Orbit
    tok_admin, _ = login_token(client, "admin@elcp.com")
    res_admin = client.get("/api/customers", headers=auth_headers(tok_admin))
    assert "CUST-ORBIT" in {c["customer_code"] for c in res_admin.get_json()["items"]}


def test_03_rbac_prevents_direct_api_bypass(client):
    tok_cust, _ = login_token(client, "apex.pm@apexaero.com")
    assert client.get("/api/users", headers=auth_headers(tok_cust)).status_code == 403
    assert client.get("/api/roles", headers=auth_headers(tok_cust)).status_code == 403
    assert client.post("/api/customers", json={"customer_code": "X", "name": "X"}, headers=auth_headers(tok_cust)).status_code == 403
    assert client.post("/api/quality/inspections", json={"customer_id": 1}, headers=auth_headers(tok_cust)).status_code == 403

    # Customer service role cannot access engineering ECO creation
    tok_svc, _ = login_token(client, "apex.service@apexaero.com")
    assert client.post("/api/engineering/ecos", json={"title": "Bypass"}, headers=auth_headers(tok_svc)).status_code == 403


def test_04_restricted_internal_documents_blocked_for_customers(client, app):
    tok_apex, _ = login_token(client, "apex.pm@apexaero.com")
    with app.app_context():
        internal_att = Attachment.query.filter_by(visibility="internal_only").first()
        pub_att = Attachment.query.filter_by(visibility="customer_visible", customer_id=internal_att.customer_id).first()
        int_id, pub_id = internal_att.id, pub_att.id

    # Listing excludes internal_only
    res = client.get("/api/collaboration/attachments", headers=auth_headers(tok_apex))
    assert res.status_code == 200
    ids = {a["id"] for a in res.get_json()["items"]}
    assert pub_id in ids
    assert int_id not in ids

    # Direct download of internal_only is forbidden (403)
    assert client.get(f"/api/collaboration/attachments/{int_id}/download", headers=auth_headers(tok_apex)).status_code == 403
    # Public customer-visible attachment downloads cleanly (200)
    assert client.get(f"/api/collaboration/attachments/{pub_id}/download", headers=auth_headers(tok_apex)).status_code == 200


def test_05_internal_and_customer_comments_separated(client, app):
    tok_apex, _ = login_token(client, "apex.pm@apexaero.com")
    tok_csm, _ = login_token(client, "csm@elcp.com")

    res_apex = client.get("/api/collaboration/comments?entity_type=project&entity_id=1", headers=auth_headers(tok_apex))
    assert all(c["visibility"] == "customer_visible" for c in res_apex.get_json()["items"])

    res_csm = client.get("/api/collaboration/comments?entity_type=project&entity_id=1", headers=auth_headers(tok_csm))
    assert any(c["visibility"] == "internal_only" for c in res_csm.get_json()["items"])

    # Even if a customer forces visibility=internal_only, backend enforces customer_visible
    post = client.post(
        "/api/collaboration/comments",
        json={"entity_type": "project", "entity_id": 1, "visibility": "internal_only", "body": "Attempted override"},
        headers=auth_headers(tok_apex),
    )
    assert post.status_code == 201
    assert post.get_json()["visibility"] == "customer_visible"


def test_06_global_search_and_history_scoped(client):
    tok_apex, _ = login_token(client, "apex.pm@apexaero.com")
    res = client.get("/api/search?q=", headers=auth_headers(tok_apex))
    assert res.status_code == 200
    data = res.get_json()
    for hit in data["results"]:
        if hit["customer_name"]:
            assert hit["customer_name"] == "Apex Aerospace Systems"


def test_07_bulk_zip_export_excludes_internal_docs_and_logs_audit(client, app):
    tok_apex, _ = login_token(client, "apex.pm@apexaero.com")
    create = client.post(
        "/api/exports",
        json={"package_type": "customer_project", "title": "Apex Full Package", "sync": True},
        headers=auth_headers(tok_apex),
    )
    assert create.status_code == 201
    pkg = create.get_json()
    assert pkg["status"] == "Ready"
    assert pkg["excluded_restricted_count"] >= 1

    dl = client.get(f"/api/exports/{pkg['id']}/download", headers=auth_headers(tok_apex))
    assert dl.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(dl.data))
    names = zf.namelist()
    assert "MANIFEST.json" in names
    assert all("INTERNAL_COST_MARGIN" not in n for n in names)
    manifest = json.loads(zf.read("MANIFEST.json"))
    assert manifest["excluded_restricted_count"] >= 1

    # Nova user cannot download Apex's export package
    tok_nova, _ = login_token(client, "nova.pm@novaauto.com")
    assert client.get(f"/api/exports/{pkg['id']}/download", headers=auth_headers(tok_nova)).status_code == 403

    # Audit log recorded EXPORT & DOWNLOAD
    with app.app_context():
        actions = {a.action for a in AuditLog.query.filter_by(entity_type="export_package", entity_id=str(pkg["id"])).all()}
        assert "EXPORT" in actions and "DOWNLOAD" in actions


def test_08_connected_workflows_manufacturing_and_eco(client, app):
    tok_mfg, _ = login_token(client, "mfg@elcp.com")
    tok_qual, _ = login_token(client, "quality@elcp.com")

    with app.app_context():
        wo = ProductionOrder.query.filter_by(order_number="WO-2026-501").first()
        before_qty = wo.completed_qty
        wo_id = wo.id
        eco = EngineeringChange.query.filter_by(eco_number="ECR-2026-102").first()
        eco_id, target_rev, prod_id = eco.id, eco.to_revision, eco.product_id

    # Manufacturing update propagates directly to ProductionOrder
    r_upd = client.post(
        "/api/manufacturing/updates",
        json={"production_order_id": wo_id, "produced_qty": 14, "inspection_stage": "AOI", "inspection_result": "Pass"},
        headers=auth_headers(tok_mfg),
    )
    assert r_upd.status_code == 201
    assert r_upd.get_json()["order"]["completed_qty"] == before_qty + 14

    # ECO approval updates linked Product revision
    r_eco = client.post(
        f"/api/engineering/ecos/{eco_id}/decision",
        json={"decision": "Approved", "notes": "Qualified for space-grade build"},
        headers=auth_headers(tok_qual),
    )
    assert r_eco.status_code == 200
    assert r_eco.get_json()["status"] == "Approved"
    with app.app_context():
        assert db.session.get(Product, prod_id).revision == target_rev


def test_09_dashboard_and_permissions_dynamic(client):
    _, u_admin = login_token(client, "admin@elcp.com")
    _, u_svc = login_token(client, "apex.service@apexaero.com")
    assert "admin.view" in u_admin["permissions"]
    assert "admin.view" not in u_svc["permissions"]
    assert "service.view" in u_svc["permissions"]
    assert "procurement.view" not in u_svc["permissions"]

    tok_admin, _ = login_token(client, "admin@elcp.com")
    d = client.get("/api/dashboard/summary", headers=auth_headers(tok_admin))
    assert d.status_code == 200
    assert d.get_json()["kpis"]["total_customers"] == 3


def test_10_notifications_customer_safe(client):
    tok_apex, _ = login_token(client, "apex.pm@apexaero.com")
    res = client.get("/api/notifications", headers=auth_headers(tok_apex))
    assert res.status_code == 200
    assert all(n["is_customer_safe"] for n in res.get_json()["items"])
