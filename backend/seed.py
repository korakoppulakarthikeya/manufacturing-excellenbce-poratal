from datetime import date, timedelta
from app.extensions import db
from app.models import (
    Permission, Role, Customer, User, UserRole, UserCustomerAccess,
    Project, ProjectMilestone, ProjectTask, ProjectRisk,
    Product, BomItem, Requirement, EngineeringChange, NpiProject,
    Supplier, PurchaseOrder, InventoryItem, WorkCenter, ProductionOrder,
    ProductionUpdate, QualityInspection, NonConformance, ComplianceDocument,
    QualityAudit, Shipment, ServiceTicket, RepairRecord, SparePart,
    Comment, Attachment, Notification, KnowledgeArticle, AuditLog
)
from app.services.storage import write_synthetic_file

MODULES = [
    "customers", "projects", "engineering", "npi", "procurement",
    "inventory", "production", "manufacturing", "quality", "compliance",
    "shipments", "service", "collaboration", "reports", "exports", "audit", "admin"
]
ACTIONS = ["view", "create", "edit", "delete", "approve", "reject", "download", "export", "share", "assign", "escalate"]


def _grant(role, perm_map, spec):
    """spec: dict of {module: [actions]}"""
    perms = []
    for mod, acts in spec.items():
        for act in acts:
            code = f"{mod}.{act}"
            if code in perm_map:
                perms.append(perm_map[code])
    role.permissions = perms


def seed_database():
    db.create_all()
    if User.query.first():
        print("Database already seeded.")
        return

    # 1. Permissions
    perm_map = {}
    for mod in MODULES:
        for act in ACTIONS:
            code = f"{mod}.{act}"
            p = Permission(module=mod, action=act, code=code, description=f"{act.title()} access on {mod}")
            db.session.add(p)
            perm_map[code] = p
    db.session.flush()

    all_spec = {m: ACTIONS for m in MODULES}

    # 2. Roles
    def make_role(name, display_name, portal_type, department, desc, spec, all_customers=False):
        r = Role(
            name=name,
            display_name=display_name,
            portal_type=portal_type,
            department=department,
            description=desc,
            is_system=True,
            all_customers=all_customers,
        )
        _grant(r, perm_map, spec)
        db.session.add(r)
        return r

    r_admin = make_role("admin", "System Administrator", "admin", "IT / Security", "Full enterprise administration and unrestricted RBAC", all_spec, all_customers=True)

    # Customer Roles
    r_cust_eng = make_role("cust_engineering", "Customer Engineering", "customer", "Engineering", "Product dev, specs, BOM, ECR/ECO review", {
        "projects": ["view"], "engineering": ["view", "create", "approve", "reject", "download"],
        "npi": ["view"], "compliance": ["view", "download"], "collaboration": ["view", "create", "download"],
        "exports": ["view", "export", "download"], "reports": ["view"],
    })
    r_cust_supply = make_role("cust_supply_chain", "Customer Supply Chain", "customer", "Supply Chain", "PO tracking, material availability, delivery schedules", {
        "projects": ["view"], "procurement": ["view", "download"], "inventory": ["view"],
        "shipments": ["view", "download"], "production": ["view"],
        "collaboration": ["view", "create"], "exports": ["view", "export", "download"], "reports": ["view"],
    })
    r_cust_qual = make_role("cust_quality", "Customer Quality / Compliance", "customer", "Quality", "Inspections, NCRs, compliance certs, approvals", {
        "projects": ["view"], "quality": ["view", "approve", "download"], "compliance": ["view", "download"],
        "production": ["view"], "collaboration": ["view", "create"],
        "exports": ["view", "export", "download"], "reports": ["view"],
    })
    r_cust_pm = make_role("cust_pm", "Customer Program Manager", "customer", "Program Management", "End-to-end project overview, milestones, risks, reports", {
        "customers": ["view"], "projects": ["view", "create", "edit"], "engineering": ["view", "approve", "download"],
        "npi": ["view"], "production": ["view"], "quality": ["view", "download"], "compliance": ["view", "download"],
        "procurement": ["view"], "shipments": ["view"], "service": ["view", "create"],
        "collaboration": ["view", "create", "download"], "exports": ["view", "export", "download"], "reports": ["view"],
    })
    r_cust_svc = make_role("cust_service", "Customer After-Sales / Service", "customer", "After-Sales", "Service requests, RMAs, warranty claims, repair status", {
        "service": ["view", "create", "download"], "shipments": ["view"],
        "engineering": ["view"], "collaboration": ["view", "create"],
        "exports": ["view", "export", "download"],
    })

    # Internal Roles
    r_int_csm = make_role("int_csm", "Customer Success / Account Team", "internal", "Customer Success", "Customer onboarding, account health, escalations", {
        "customers": ["view", "create", "edit", "escalate"], "projects": ["view", "create", "edit"],
        "engineering": ["view"], "npi": ["view"], "production": ["view"], "quality": ["view"],
        "compliance": ["view", "download"], "procurement": ["view"], "shipments": ["view"],
        "service": ["view", "escalate"], "collaboration": ["view", "create", "download"],
        "reports": ["view"], "exports": ["view", "export", "download"], "audit": ["view"],
    })
    r_int_plan = make_role("int_planning", "Production Planning", "internal", "Production Planning", "Production schedules, work orders, capacity & materials", {
        "customers": ["view"], "projects": ["view"], "engineering": ["view"], "npi": ["view", "create", "edit"],
        "production": ["view", "create", "edit", "assign"], "manufacturing": ["view"],
        "inventory": ["view", "edit"], "procurement": ["view", "create"], "shipments": ["view"],
        "collaboration": ["view", "create"], "reports": ["view"], "exports": ["view", "export", "download"],
    })
    r_int_mfg = make_role("int_manufacturing", "Manufacturing Operations", "internal", "Manufacturing", "Production execution, AOI/X-Ray, downtime tracking", {
        "customers": ["view"], "projects": ["view"], "production": ["view", "edit"],
        "manufacturing": ["view", "create", "edit"], "inventory": ["view"],
        "quality": ["view", "create"], "collaboration": ["view", "create"],
        "reports": ["view"], "exports": ["view", "export", "download"],
    })
    r_int_qual = make_role("int_quality", "Quality Engineering", "internal", "Quality Engineering", "Inspections, SPC, NCR/CAPA, 8D, compliance & audits", {
        "customers": ["view"], "projects": ["view"], "engineering": ["view", "approve"], "npi": ["view", "edit"],
        "production": ["view"], "manufacturing": ["view"], "quality": ["view", "create", "edit", "approve", "reject", "download"],
        "compliance": ["view", "create", "edit", "approve", "download"],
        "collaboration": ["view", "create", "download"], "reports": ["view"], "exports": ["view", "export", "download"], "audit": ["view"],
    })
    r_int_log = make_role("int_logistics", "Logistics / Supply Chain", "internal", "Supply Chain", "Inventory, suppliers, POs, shipments & ETA tracking", {
        "customers": ["view"], "projects": ["view"], "procurement": ["view", "create", "edit", "approve"],
        "inventory": ["view", "create", "edit"], "shipments": ["view", "create", "edit"],
        "production": ["view"], "collaboration": ["view", "create"],
        "reports": ["view"], "exports": ["view", "export", "download"],
    })
    r_int_svc = make_role("int_service", "Service / Repair Technician", "internal", "After-Sales Service", "Service tickets, RMA triage, repairs & spare parts", {
        "customers": ["view"], "service": ["view", "create", "edit", "assign", "approve"],
        "shipments": ["view", "create", "edit"], "inventory": ["view"], "engineering": ["view"],
        "collaboration": ["view", "create", "download"], "reports": ["view"], "exports": ["view", "export", "download"],
    })
    db.session.flush()

    # 3. Customers (Multi-Tenant Segregation)
    c_apex = Customer(
        customer_code="CUST-APEX", name="Apex Aerospace Systems", industry="Aerospace & Defense",
        tier="Strategic", status="Active", onboarding_stage="Completed",
        primary_contact_name="Elena Rostova", primary_contact_email="apex.pm@apexaero.com",
        primary_contact_phone="+1-512-555-0142", headquarters="Seattle, WA, USA",
        contract_value=4850000.0, health_score=94,
    )
    c_nova = Customer(
        customer_code="CUST-NOVA", name="Nova Automotive Group", industry="Automotive EV",
        tier="Enterprise", status="Escalated", onboarding_stage="Completed",
        primary_contact_name="Marcus Vance", primary_contact_email="nova.pm@novaauto.com",
        primary_contact_phone="+1-313-555-0188", headquarters="Detroit, MI, USA",
        contract_value=3120000.0, health_score=76,
        escalation_notes="Battery inverter PCB yield dipped to 93.4% on Line 2; CAPA-2026-202 active.",
    )
    c_orbit = Customer(
        customer_code="CUST-ORBIT", name="Orbit MedTech Devices", industry="Medical Devices",
        tier="Enterprise", status="Active", onboarding_stage="Pilot Validation",
        primary_contact_name="Dr. Hannah Patel", primary_contact_email="h.patel@orbitmed.com",
        primary_contact_phone="+1-617-555-0194", headquarters="Boston, MA, USA",
        contract_value=1980000.0, health_score=89,
    )
    db.session.add_all([c_apex, c_nova, c_orbit])
    db.session.flush()

    # 4. Users
    def make_user(email, full_name, job_title, portal_type, department, roles, primary_cid=None, assigned_cids=None):
        u = User(
            email=email, full_name=full_name, job_title=job_title,
            portal_type=portal_type, department=department,
            primary_customer_id=primary_cid, is_active=True,
        )
        u.set_password("Password@123")
        db.session.add(u)
        db.session.flush()
        for r in roles:
            db.session.add(UserRole(user_id=u.id, role_id=r.id, reason="Seeded default role"))
        for cid in (assigned_cids or []):
            db.session.add(UserCustomerAccess(user_id=u.id, customer_id=cid, access_level="assigned"))
        return u

    u_admin = make_user("admin@elcp.com", "Alex Mercer", "Platform Administrator", "admin", "IT / Security", [r_admin])

    # Internal Ops Users (assigned to Apex & Nova — NOT Orbit, so RBAC segregation tests work naturally!)
    u_csm = make_user("csm@elcp.com", "Claire Bennett", "Senior Account Manager", "internal", "Customer Success", [r_int_csm], assigned_cids=[c_apex.id, c_nova.id])
    u_plan = make_user("planning@elcp.com", "David Park", "Production Planner", "internal", "Production Planning", [r_int_plan], assigned_cids=[c_apex.id, c_nova.id])
    u_mfg = make_user("mfg@elcp.com", "Sofia Rodriguez", "Manufacturing Supervisor", "internal", "Manufacturing", [r_int_mfg], assigned_cids=[c_apex.id, c_nova.id])
    u_qual = make_user("quality@elcp.com", "Dr. Robert Chen", "Lead Quality Engineer", "internal", "Quality Engineering", [r_int_qual], assigned_cids=[c_apex.id, c_nova.id])
    u_log = make_user("logistics@elcp.com", "Priya Nair", "Supply Chain Lead", "internal", "Supply Chain", [r_int_log], assigned_cids=[c_apex.id, c_nova.id])
    u_tech = make_user("tech@elcp.com", "Liam O'Connor", "Lead Service Technician", "internal", "After-Sales Service", [r_int_svc], assigned_cids=[c_apex.id, c_nova.id])

    # Customer A Users (Apex Aerospace ONLY)
    u_apex_pm = make_user("apex.pm@apexaero.com", "Elena Rostova", "Program Director", "customer", "Program Management", [r_cust_pm], primary_cid=c_apex.id)
    u_apex_eng = make_user("apex.eng@apexaero.com", "Daniel Foster", "Principal Hardware Engineer", "customer", "Engineering", [r_cust_eng], primary_cid=c_apex.id)
    make_user("apex.supply@apexaero.com", "Maya Lin", "Procurement Manager", "customer", "Supply Chain", [r_cust_supply], primary_cid=c_apex.id)
    make_user("apex.quality@apexaero.com", "Samuel Wright", "Supplier Quality Lead", "customer", "Quality", [r_cust_qual], primary_cid=c_apex.id)
    make_user("apex.service@apexaero.com", "Nora Hayes", "Fleet Support Manager", "customer", "After-Sales", [r_cust_svc], primary_cid=c_apex.id)

    # Customer B Users (Nova Automotive ONLY)
    u_nova_pm = make_user("nova.pm@novaauto.com", "Marcus Vance", "VP EV Programs", "customer", "Program Management", [r_cust_pm], primary_cid=c_nova.id)
    make_user("nova.eng@novaauto.com", "Chloe Kim", "BMS Systems Engineer", "customer", "Engineering", [r_cust_eng], primary_cid=c_nova.id)

    c_apex.account_manager_id = u_csm.id
    c_nova.account_manager_id = u_csm.id
    c_orbit.account_manager_id = u_admin.id
    db.session.flush()

    today = date.today()

    # 5. Projects
    p1 = Project(
        project_code="PRJ-APX-01", customer_id=c_apex.id, name="Aether Flight Control Avionics v3",
        description="Next-generation triple-redundant flight control computer board assembly with AS9100 traceability.",
        phase="Production", status="On Track", priority="Critical", progress_pct=78,
        owner_id=u_csm.id, start_date=today - timedelta(days=120), target_date=today + timedelta(days=45), budget=1450000.0,
    )
    p2 = Project(
        project_code="PRJ-APX-02", customer_id=c_apex.id, name="Helios Satellite Power Regulator",
        description="Radiation-hardened DC-DC converter module undergoing Stage-Gate NPI qualification.",
        phase="NPI", status="At Risk", priority="High", progress_pct=52,
        owner_id=u_csm.id, start_date=today - timedelta(days=75), target_date=today + timedelta(days=80), budget=980000.0,
    )
    p3 = Project(
        project_code="PRJ-NOV-01", customer_id=c_nova.id, name="Vortex 800V EV Inverter Controller",
        description="High-efficiency silicon carbide inverter control unit for Nova GT platform.",
        phase="Production", status="Delayed", priority="Critical", progress_pct=61,
        owner_id=u_csm.id, start_date=today - timedelta(days=160), target_date=today + timedelta(days=25), budget=2100000.0,
    )
    p4 = Project(
        project_code="PRJ-ORB-01", customer_id=c_orbit.id, name="PulseCare Infusion Pump Mainboard",
        description="FDA Class II medical infusion controller PCB with redundant safety watchdog.",
        phase="R&D", status="On Track", priority="High", progress_pct=38,
        owner_id=u_admin.id, start_date=today - timedelta(days=50), target_date=today + timedelta(days=130), budget=760000.0,
    )
    db.session.add_all([p1, p2, p3, p4])
    db.session.flush()

    # Milestones, Tasks, Risks
    db.session.add_all([
        ProjectMilestone(project_id=p1.id, customer_id=c_apex.id, title="Critical Design Review (CDR)", gate="G2", due_date=today - timedelta(days=60), completed_date=today - timedelta(days=58), status="Completed", owner_name="Daniel Foster"),
        ProjectMilestone(project_id=p1.id, customer_id=c_apex.id, title="First Article Inspection (FAI)", gate="G4", due_date=today - timedelta(days=20), completed_date=today - timedelta(days=18), status="Completed", owner_name="Dr. Robert Chen"),
        ProjectMilestone(project_id=p1.id, customer_id=c_apex.id, title="Lot 3 Final Acceptance Shipment", gate="G5", due_date=today + timedelta(days=18), status="In Progress", owner_name="Priya Nair"),
        ProjectMilestone(project_id=p2.id, customer_id=c_apex.id, title="Thermal Vacuum Qualification", gate="G3", due_date=today + timedelta(days=12), status="Delayed", owner_name="Dr. Robert Chen"),
        ProjectMilestone(project_id=p3.id, customer_id=c_nova.id, title="PPAP Level 3 Approval", gate="G4", due_date=today + timedelta(days=10), status="In Progress", owner_name="Dr. Robert Chen"),
        ProjectMilestone(project_id=p4.id, customer_id=c_orbit.id, title="Biocompatibility & EMC Pre-Scan", gate="G2", due_date=today + timedelta(days=40), status="Pending", owner_name="Dr. Hannah Patel"),

        ProjectTask(project_id=p1.id, customer_id=c_apex.id, title="Validate conformal coating thickness logs", department="Quality", assignee_id=u_qual.id, status="In Progress", priority="High", due_date=today + timedelta(days=5)),
        ProjectTask(project_id=p2.id, customer_id=c_apex.id, title="Expedite rad-hard FPGA lot from Texas", department="Supply Chain", assignee_id=u_log.id, status="Blocked", priority="Critical", due_date=today + timedelta(days=3)),
        ProjectTask(project_id=p3.id, customer_id=c_nova.id, title="Re-profile reflow oven Zone 5", department="Manufacturing", assignee_id=u_mfg.id, status="In Progress", priority="Critical", due_date=today + timedelta(days=2)),

        ProjectRisk(project_id=p2.id, customer_id=c_apex.id, title="Single-source FPGA lead time extended to 14 weeks", category="Supply Chain", severity="Critical", status="Mitigating", mitigation_plan="Dual-source evaluation triggered with Microchip RTG4.", visibility="customer_visible"),
        ProjectRisk(project_id=p1.id, customer_id=c_apex.id, title="Internal labor overtime constraint on Shift C", category="Schedule", severity="Medium", status="Open", mitigation_plan="Cross-train 3 technicians from Austin-2.", visibility="internal_only"),
        ProjectRisk(project_id=p3.id, customer_id=c_nova.id, title="SiC gate driver solder voiding above 8% threshold", category="Quality", severity="High", status="Mitigating", mitigation_plan="Vacuum reflow trial running under CAPA-2026-202.", visibility="customer_visible"),
    ])

    # 6. Products, BOM, Requirements
    pr1 = Product(sku="APX-FCC-300", customer_id=c_apex.id, project_id=p1.id, name="Flight Control Computer v3", category="Avionics PCB", revision="Rev C", lifecycle_stage="Production", description="DO-254 compliant 12-layer rigid-flex flight controller.", specifications={"layers": 12, "temp_range": "-55C to +85C", "standard": "AS9100D"}, unit_cost=4250.0)
    pr2 = Product(sku="APX-PWR-110", customer_id=c_apex.id, project_id=p2.id, name="Radiation-Hardened Power Regulator", category="Power Electronics", revision="Rev B", lifecycle_stage="NPI", description="28V/5V isolated space-grade converter.", specifications={"efficiency": "92%", "rad_tol": "100 krad"}, unit_cost=2890.0)
    pr3 = Product(sku="NOV-INV-800", customer_id=c_nova.id, project_id=p3.id, name="800V SiC Inverter Controller", category="EV Powertrain", revision="Rev D", lifecycle_stage="Production", description="Automotive AEC-Q100 inverter control module.", specifications={"voltage": "800V", "iso": "ISO 26262 ASIL-D"}, unit_cost=1180.0)
    pr4 = Product(sku="ORB-INF-200", customer_id=c_orbit.id, project_id=p4.id, name="Infusion Pump Mainboard", category="Medical PCB", revision="Rev A", lifecycle_stage="Development", description="Dual-MCU infusion control assembly.", specifications={"class": "FDA Class II", "standard": "IEC 60601-1"}, unit_cost=640.0)
    db.session.add_all([pr1, pr2, pr3, pr4])
    db.session.flush()

    db.session.add_all([
        BomItem(product_id=pr1.id, customer_id=c_apex.id, part_number="IC-FPGA-X900", description="Aerospace FPGA Controller", revision="B", quantity=1, manufacturer="Xilinx", unit_cost=680.0, obsolescence_status="Active"),
        BomItem(product_id=pr1.id, customer_id=c_apex.id, part_number="CON-MIL-38999", description="MIL-DTL-38999 Circular Connector", revision="A", quantity=2, manufacturer="Amphenol", unit_cost=145.0, obsolescence_status="Active"),
        BomItem(product_id=pr2.id, customer_id=c_apex.id, part_number="PWR-RAD-442", description="Rad-Hard PWM Controller IC", revision="A", quantity=1, manufacturer="Texas Instruments", unit_cost=410.0, obsolescence_status="NRND", alternate_part="PWR-RAD-445X"),
        BomItem(product_id=pr3.id, customer_id=c_nova.id, part_number="DRV-SIC-800", description="Isolated SiC Gate Driver", revision="C", quantity=6, manufacturer="Infineon", unit_cost=38.5, obsolescence_status="Active"),
        BomItem(product_id=pr3.id, customer_id=c_nova.id, part_number="MCU-AUTO-397", description="TriCore ASIL-D Microcontroller", revision="B", quantity=1, manufacturer="Infineon", unit_cost=64.0, obsolescence_status="EOL", alternate_part="MCU-AUTO-399"),
        BomItem(product_id=pr4.id, customer_id=c_orbit.id, part_number="MCU-MED-204", description="Ultra-Low-Power Medical MCU", revision="A", quantity=2, manufacturer="STMicro", unit_cost=14.2, obsolescence_status="Active"),

        Requirement(req_code="REQ-APX-001", project_id=p1.id, product_id=pr1.id, customer_id=c_apex.id, title="Operating temperature range -55°C to +85°C continuous", category="Environmental", verification_method="Test", status="Verified", trace_ref="TEST-ENV-04"),
        Requirement(req_code="REQ-APX-002", project_id=p1.id, product_id=pr1.id, customer_id=c_apex.id, title="Triple-modular redundancy failover under 2ms", category="Safety", verification_method="Demonstration", status="Approved", trace_ref="SIM-TMR-12"),
        Requirement(req_code="REQ-NOV-001", project_id=p3.id, product_id=pr3.id, customer_id=c_nova.id, title="Thermal cycling survival 1000 cycles per LV124", category="Reliability", verification_method="Test", status="Verified", trace_ref="LV124-T08"),
    ])

    # 7. Engineering Changes (ECO / ECR)
    db.session.add_all([
        EngineeringChange(
            eco_number="ECO-2026-101", customer_id=c_apex.id, project_id=p1.id, product_id=pr1.id,
            change_type="ECO", title="Upgrade conformal coating spec to IPC-CC-830C",
            description="Transition silicone coating to high-reliability parylene barrier for humid environments.",
            reason="Reliability enhancement", from_revision="Rev B", to_revision="Rev C",
            impact_assessment="Adds 4 min/unit cure cycle; zero BOM cost delta.", status="Approved", priority="High",
            requested_by_id=u_apex_eng.id, approved_by_id=u_qual.id,
        ),
        EngineeringChange(
            eco_number="ECR-2026-102", customer_id=c_apex.id, project_id=p2.id, product_id=pr2.id,
            change_type="ECR", title="Approve alternate rad-hard PWM IC PWR-RAD-445X",
            description="Qualify pin-compatible alternate due to NRND notice on PWR-RAD-442.",
            reason="Obsolescence mitigation", from_revision="Rev B", to_revision="Rev C",
            impact_assessment="Requires delta thermal test; prevents 9-week line stop.", status="Pending Review", priority="Critical",
            requested_by_id=u_apex_eng.id,
        ),
        EngineeringChange(
            eco_number="ECO-2026-103", customer_id=c_nova.id, project_id=p3.id, product_id=pr3.id,
            change_type="ECO", title="Optimize SiC gate driver thermal pad stencil aperture",
            description="Reduce stencil aperture from 85% to 72% window-pane to eliminate solder voiding.",
            reason="Yield improvement", from_revision="Rev D", to_revision="Rev E",
            impact_assessment="Projected yield lift from 93.4% to 98.1%.", status="Pending Review", priority="Critical",
            requested_by_id=u_nova_pm.id,
        ),
        EngineeringChange(
            eco_number="ECR-2026-104", customer_id=c_orbit.id, project_id=p4.id, product_id=pr4.id,
            change_type="ECR", title="Add secondary optical occlusion sensor header",
            description="Medical safety team requested redundant occlusion sensing interface.",
            reason="Regulatory compliance", from_revision="Rev A", to_revision="Rev B",
            impact_assessment="Minor PCB layout revision.", status="Pending Review", priority="High",
            requested_by_id=u_admin.id,
        ),
    ])

    # 8. NPI Stage-Gate Projects
    db.session.add_all([
        NpiProject(
            npi_code="NPI-2026-10", customer_id=c_apex.id, project_id=p2.id, product_id=pr2.id,
            name="Helios Regulator Space-Grade Launch", current_gate="Gate 3 - Qualification",
            status="Active", readiness_pct=68, fai_status="In Progress", ppap_level="AS9102 FAI", ppap_status="In Progress",
            qualification_checklist=[
                {"item": "DFM / DFT Review", "done": True},
                {"item": "Tooling & Fixture Sign-off", "done": True},
                {"item": "Thermal Vacuum Qualification", "done": False},
                {"item": "AS9102 First Article Inspection", "done": False},
            ],
            target_launch_date=today + timedelta(days=55), owner_name="David Park",
        ),
        NpiProject(
            npi_code="NPI-2026-11", customer_id=c_nova.id, project_id=p3.id, product_id=pr3.id,
            name="Vortex 800V Inverter Rev E Ramp", current_gate="Gate 4 - Pilot Run",
            status="Active", readiness_pct=84, fai_status="Approved", ppap_level="Level 3", ppap_status="In Progress",
            qualification_checklist=[
                {"item": "PFMEA & Control Plan", "done": True},
                {"item": "MSA / Gage R&R Study", "done": True},
                {"item": "PPAP Run-at-Rate (300 pcs)", "done": True},
                {"item": "Customer PSW Sign-off", "done": False},
            ],
            target_launch_date=today + timedelta(days=20), owner_name="David Park",
        ),
        NpiProject(
            npi_code="NPI-2026-12", customer_id=c_orbit.id, project_id=p4.id, product_id=pr4.id,
            name="PulseCare Pump Pilot Introduction", current_gate="Gate 2 - Prototype",
            status="Active", readiness_pct=42, fai_status="Pending", ppap_level="IQ/OQ/PQ", ppap_status="Pending",
            qualification_checklist=[
                {"item": "Design Controls Freeze", "done": True},
                {"item": "Biocompatibility Verification", "done": False},
                {"item": "FDA 510(k) DHF Package", "done": False},
            ],
            target_launch_date=today + timedelta(days=110), owner_name="Alex Mercer",
        ),
    ])

    # 9. Suppliers, POs, Inventory
    sup1 = Supplier(supplier_code="SUP-101", name="Precision Microelectronics GmbH", category="Semiconductors", country="Germany", contact_email="orders@pme-semi.de", status="Preferred", quality_score=96.5, delivery_score=91.0, cost_score=84.0, responsiveness_score=92.0, certifications="ISO 9001, IATF 16949", lead_time_days=28)
    sup2 = Supplier(supplier_code="SUP-102", name="AeroConnect Precision Inc.", category="Connectors", country="USA", contact_email="sales@aeroconnect.com", status="Approved", quality_score=94.0, delivery_score=95.5, cost_score=88.0, responsiveness_score=90.0, certifications="AS9100, NADCAP", lead_time_days=18)
    sup3 = Supplier(supplier_code="SUP-103", name="Apex MultiLayer PCB Ltd.", category="Bare Boards", country="Japan", contact_email="supply@apexpcb.jp", status="Preferred", quality_score=98.2, delivery_score=93.0, cost_score=82.5, responsiveness_score=95.0, certifications="ISO 9001, ISO 13485, AS9100", lead_time_days=21)
    db.session.add_all([sup1, sup2, sup3])
    db.session.flush()

    db.session.add_all([
        PurchaseOrder(po_number="PO-2026-401", customer_id=c_apex.id, project_id=p1.id, supplier_id=sup2.id, part_description="MIL-DTL-38999 Circular Connectors", quantity=400, unit_price=145.0, total_amount=58000.0, status="In Transit", incoming_inspection_status="Pending", order_date=today - timedelta(days=14), expected_delivery=today + timedelta(days=4), forecast_qty=600),
        PurchaseOrder(po_number="PO-2026-402", customer_id=c_apex.id, project_id=p2.id, supplier_id=sup1.id, part_description="Rad-Hard PWM Controller IC", quantity=150, unit_price=410.0, total_amount=61500.0, status="Delayed", incoming_inspection_status="Pending", order_date=today - timedelta(days=30), expected_delivery=today + timedelta(days=16), forecast_qty=300),
        PurchaseOrder(po_number="PO-2026-403", customer_id=c_nova.id, project_id=p3.id, supplier_id=sup1.id, part_description="Isolated SiC Gate Driver IC", quantity=3000, unit_price=38.5, total_amount=115500.0, status="Received", incoming_inspection_status="Passed", order_date=today - timedelta(days=25), expected_delivery=today - timedelta(days=3), actual_delivery=today - timedelta(days=2), forecast_qty=5000),
        PurchaseOrder(po_number="PO-2026-404", customer_id=c_orbit.id, project_id=p4.id, supplier_id=sup3.id, part_description="Medical 8-Layer Bare PCB", quantity=500, unit_price=48.0, total_amount=24000.0, status="Confirmed", incoming_inspection_status="Pending", order_date=today - timedelta(days=7), expected_delivery=today + timedelta(days=14), forecast_qty=1200),
    ])

    db.session.add_all([
        InventoryItem(part_number="IC-FPGA-X900", customer_id=c_apex.id, supplier_id=sup1.id, description="Aerospace FPGA Controller", site="Plant Austin-1", location="ESD-A12", on_hand_qty=140, allocated_qty=95, min_threshold=60, max_threshold=250, unit_cost=680.0, obsolescence_alert="None", forecast_90d=180),
        InventoryItem(part_number="PWR-RAD-442", customer_id=c_apex.id, supplier_id=sup1.id, description="Rad-Hard PWM Controller IC", site="Plant Austin-1", location="ESD-B04", on_hand_qty=28, allocated_qty=20, min_threshold=40, max_threshold=150, unit_cost=410.0, obsolescence_alert="NRND", alternate_part="PWR-RAD-445X", forecast_90d=90),
        InventoryItem(part_number="DRV-SIC-800", customer_id=c_nova.id, supplier_id=sup1.id, description="Isolated SiC Gate Driver", site="Plant Detroit-2", location="SMT-C08", on_hand_qty=2200, allocated_qty=1100, min_threshold=600, max_threshold=4000, unit_cost=38.5, obsolescence_alert="None", forecast_90d=3500),
        InventoryItem(part_number="MCU-AUTO-397", customer_id=c_nova.id, supplier_id=sup1.id, description="TriCore ASIL-D MCU", site="Plant Detroit-2", location="ESD-D01", on_hand_qty=85, allocated_qty=65, min_threshold=100, max_threshold=500, unit_cost=64.0, obsolescence_alert="EOL", alternate_part="MCU-AUTO-399", forecast_90d=450),
        InventoryItem(part_number="MCU-MED-204", customer_id=c_orbit.id, supplier_id=sup3.id, description="Ultra-Low-Power Medical MCU", site="Plant Boston-1", location="ISO7-M03", on_hand_qty=410, allocated_qty=120, min_threshold=100, max_threshold=800, unit_cost=14.2, obsolescence_alert="None", forecast_90d=300),
    ])

    # 10. Work Centers & Production Orders
    wc1 = WorkCenter(code="WC-AUS-SMT1", site="Plant Austin-1", line_name="SMT-Line 1", capability="High-Reliability Aerospace SMT", capacity_per_shift=180, utilization_pct=86.5, status="Running")
    wc2 = WorkCenter(code="WC-DET-SMT2", site="Plant Detroit-2", line_name="SMT-Line 2", capability="Automotive Vacuum Reflow + AOI", capacity_per_shift=320, utilization_pct=92.0, status="Changeover")
    wc3 = WorkCenter(code="WC-BOS-CLN1", site="Plant Boston-1", line_name="Cleanroom-Line 1", capability="ISO Class 7 Medical Assembly", capacity_per_shift=150, utilization_pct=64.0, status="Running")
    db.session.add_all([wc1, wc2, wc3])
    db.session.flush()

    wo1 = ProductionOrder(order_number="WO-2026-501", customer_id=c_apex.id, project_id=p1.id, product_id=pr1.id, work_center_id=wc1.id, site="Plant Austin-1", line_name="SMT-Line 1", shift="Shift A", planned_qty=200, completed_qty=156, wip_qty=32, rework_qty=4, scrap_qty=1, yield_pct=96.9, material_ready=True, changeover_status="Completed", status="In Progress", start_date=today - timedelta(days=10), due_date=today + timedelta(days=7))
    wo2 = ProductionOrder(order_number="WO-2026-502", customer_id=c_apex.id, project_id=p2.id, product_id=pr2.id, work_center_id=wc1.id, site="Plant Austin-1", line_name="SMT-Line 1", shift="Shift B", planned_qty=50, completed_qty=12, wip_qty=10, rework_qty=1, scrap_qty=0, yield_pct=92.3, material_ready=False, changeover_status="Scheduled", status="Hold", start_date=today - timedelta(days=4), due_date=today + timedelta(days=18))
    wo3 = ProductionOrder(order_number="WO-2026-503", customer_id=c_nova.id, project_id=p3.id, product_id=pr3.id, work_center_id=wc2.id, site="Plant Detroit-2", line_name="SMT-Line 2", shift="Shift A", planned_qty=600, completed_qty=340, wip_qty=85, rework_qty=24, scrap_qty=5, yield_pct=92.1, material_ready=True, changeover_status="In Progress", status="Delayed", start_date=today - timedelta(days=12), due_date=today + timedelta(days=4))
    wo4 = ProductionOrder(order_number="WO-2026-504", customer_id=c_orbit.id, project_id=p4.id, product_id=pr4.id, work_center_id=wc3.id, site="Plant Boston-1", line_name="Cleanroom-Line 1", shift="Shift A", planned_qty=120, completed_qty=120, wip_qty=0, rework_qty=1, scrap_qty=0, yield_pct=99.2, material_ready=True, changeover_status="Completed", status="Completed", start_date=today - timedelta(days=20), due_date=today - timedelta(days=2))
    db.session.add_all([wo1, wo2, wo3, wo4])
    db.session.flush()

    db.session.add_all([
        ProductionUpdate(production_order_id=wo1.id, customer_id=c_apex.id, recorded_by_id=u_mfg.id, shift="Shift A", produced_qty=48, rework_qty=1, downtime_minutes=15, downtime_reason="Feeder Reload", inspection_stage="AOI", inspection_result="Pass", defect_category="Solder Bridge", notes="Lot running smoothly."),
        ProductionUpdate(production_order_id=wo3.id, customer_id=c_nova.id, recorded_by_id=u_mfg.id, shift="Shift A", produced_qty=72, rework_qty=11, downtime_minutes=55, downtime_reason="Reflow Profile Tuning", inspection_stage="X-Ray", inspection_result="Conditional", defect_category="Solder Voiding", notes="Voiding observed under thermal pad Q1-Q6."),
        ProductionUpdate(production_order_id=wo3.id, customer_id=c_nova.id, recorded_by_id=u_mfg.id, shift="Shift B", produced_qty=65, rework_qty=7, downtime_minutes=20, downtime_reason="Stencil Wipe", inspection_stage="Visual", inspection_result="Pass", defect_category="Insufficient Paste", notes="Paste transfer stabilized after wipe cycle."),
    ])

    # 11. Quality Inspections (SPC), NCR/CAPA/8D, Compliance & Audits
    qi1 = QualityInspection(inspection_code="QI-2026-301", customer_id=c_apex.id, production_order_id=wo1.id, product_id=pr1.id, inspector_id=u_qual.id, inspection_type="AOI", lot_number="LOT-APX-882", sample_size=50, defects_found=0, result="Passed", parameter_name="Coating Thickness (µm)", sample_mean=42.3, lsl=35.0, usl=50.0, cp=1.62, cpk=1.58, oos_alert=False, inspection_date=today - timedelta(days=3), approved_by_name="Dr. Robert Chen")
    qi2 = QualityInspection(inspection_code="QI-2026-302", customer_id=c_apex.id, production_order_id=wo1.id, product_id=pr1.id, inspector_id=u_qual.id, inspection_type="Final", lot_number="LOT-APX-883", sample_size=30, defects_found=1, result="Pending", parameter_name="BGA Pitch Offset (µm)", sample_mean=18.2, lsl=0.0, usl=25.0, cp=1.35, cpk=1.18, oos_alert=False, inspection_date=today)
    qi3 = QualityInspection(inspection_code="QI-2026-303", customer_id=c_nova.id, production_order_id=wo3.id, product_id=pr3.id, inspector_id=u_qual.id, inspection_type="X-Ray", lot_number="LOT-NOV-541", sample_size=40, defects_found=9, result="Failed", parameter_name="Solder Void %", sample_mean=11.4, lsl=0.0, usl=8.0, cp=0.92, cpk=0.71, oos_alert=True, notes="Out-of-specification voiding on SiC gate driver thermal pads.", inspection_date=today - timedelta(days=2))
    qi4 = QualityInspection(inspection_code="QI-2026-304", customer_id=c_orbit.id, production_order_id=wo4.id, product_id=pr4.id, inspector_id=u_admin.id, inspection_type="FAI", lot_number="LOT-ORB-110", sample_size=25, defects_found=0, result="Passed", parameter_name="Leakage Current (µA)", sample_mean=12.1, lsl=0.0, usl=50.0, cp=2.1, cpk=1.95, oos_alert=False, inspection_date=today - timedelta(days=5), approved_by_name="Dr. Robert Chen")
    db.session.add_all([qi1, qi2, qi3, qi4])
    db.session.flush()

    db.session.add_all([
        NonConformance(
            ncr_number="NCR-2026-201", customer_id=c_apex.id, project_id=p1.id, inspection_id=qi2.id, production_order_id=wo1.id,
            title="Minor conformal coating bubble on connector keep-out", defect_category="Coating",
            severity="Minor", status="Verification", capa_number="CAPA-2026-201",
            containment_action="100% UV visual inspection on Lot 883.",
            root_cause_5why=["Bubble trapped during spray", "Nozzle pressure dropped 8 psi", "Regulator filter clogged", "PM interval exceeded by 4 days", "PM alert threshold missing in MES"],
            fishbone={"Machine": ["Nozzle wear", "Pressure drop"], "Method": ["Missing purge step"], "Material": ["Viscosity shift"], "Man": ["Rushed changeover"]},
            eight_d_report={"D1": "Quality + Mfg Team", "D2": "Coating bubble on 1 of 30 units", "D3": "100% UV screen", "D4": "Clogged air regulator filter", "D5": "Replace filter + add digital pressure gauge", "D6": "Implemented on Line 1", "D7": "Updated PM checklist", "D8": "Pending 30-day verification"},
            corrective_action="Replaced filter and recalibrated spray valve.", preventive_action="Automated PM alert added.",
            owner_name="Dr. Robert Chen", due_date=today + timedelta(days=6),
        ),
        NonConformance(
            ncr_number="NCR-2026-202", customer_id=c_nova.id, project_id=p3.id, inspection_id=qi3.id, production_order_id=wo3.id,
            title="SiC gate driver solder voiding exceeds 8% limit", defect_category="Solder Voiding",
            severity="Critical", status="CAPA Active", capa_number="CAPA-2026-202",
            containment_action="Hold LOT-NOV-541; 100% X-ray screening implemented.",
            root_cause_5why=["Voiding > 11% under thermal pad", "Flux outgassing trapped", "Solid stencil aperture 85%", "Legacy paste release profile", "Thermal pad design lacked window-pane segmentation"],
            fishbone={"Machine": ["Reflow vacuum pump timing"], "Method": ["Solid 85% aperture"], "Material": ["Solder paste flux chemistry"], "Measurement": ["X-ray threshold drift"]},
            eight_d_report={"D1": "Cross-functional Nova/ELCP Taskforce", "D2": "9/40 boards failed >8% voiding", "D3": "Hold & 100% X-ray", "D4": "Stencil aperture + vacuum dwell", "D5": "ECO-2026-103 window-pane stencil 72%", "D6": "Pilot run scheduled", "D7": "Update DFM guideline", "D8": "Open"},
            corrective_action="Implement 72% window-pane stencil per ECO-2026-103.", preventive_action="Add X-Ray SPC rule at Cpk < 1.33.",
            owner_name="Dr. Robert Chen", due_date=today + timedelta(days=9),
        ),
    ])

    db.session.add_all([
        ComplianceDocument(doc_code="CMP-2026-101", customer_id=c_apex.id, project_id=p1.id, standard="AS9100", title="AS9100D Aerospace Quality Management Certificate", version="v4.2", status="Valid", visibility="customer_visible", issued_date=today - timedelta(days=300), expiry_date=today + timedelta(days=430), issuing_body="PRI Registrar", doc_metadata={"site": "Plant Austin-1"}),
        ComplianceDocument(doc_code="CMP-2026-102", customer_id=c_apex.id, standard="NADCAP", title="NADCAP Electronics Merit Accreditation", version="v2.1", status="Expiring Soon", visibility="customer_visible", issued_date=today - timedelta(days=330), expiry_date=today + timedelta(days=25), issuing_body="PRI", doc_metadata={"scope": "Conformal Coating"}),
        ComplianceDocument(doc_code="CMP-2026-103", customer_id=c_nova.id, standard="IATF16949", title="IATF 16949 Automotive QMS Certificate", version="v3.0", status="Valid", visibility="customer_visible", issued_date=today - timedelta(days=200), expiry_date=today + timedelta(days=520), issuing_body="TÜV SÜD"),
        ComplianceDocument(doc_code="CMP-2026-104", customer_id=c_apex.id, standard="ISO9001", title="Internal Gap Audit Draft (Confidential)", version="v0.9", status="Pending Renewal", visibility="internal_only", issued_date=today - timedelta(days=10), expiry_date=today + timedelta(days=60), issuing_body="Internal Audit Team"),
        ComplianceDocument(doc_code="CMP-2026-105", customer_id=c_orbit.id, standard="FDA21CFR820", title="FDA 21 CFR 820 Design History Compliance Pack", version="v1.0", status="Valid", visibility="customer_visible", issued_date=today - timedelta(days=60), expiry_date=today + timedelta(days=305), issuing_body="Internal QA"),
    ])

    db.session.add_all([
        QualityAudit(audit_code="AUD-2026-01", customer_id=c_apex.id, title="Annual AS9100D Surveillance Audit", standard="AS9100", auditor="PRI Registrar", scheduled_date=today + timedelta(days=22), status="Scheduled", findings_count=0, findings_closed=0),
        QualityAudit(audit_code="AUD-2026-02", customer_id=c_nova.id, title="Nova Customer Process Audit — Line 2", standard="IATF16949", auditor="Nova SQE Team", scheduled_date=today - timedelta(days=14), status="Findings Open", findings_count=3, findings_closed=1, summary="2 open findings tied to reflow vacuum dwell logging."),
    ])

    # 12. Shipments
    db.session.add_all([
        Shipment(shipment_number="SHP-2026-701", customer_id=c_apex.id, project_id=p1.id, production_order_id=wo1.id, po_number="PO-APX-9901", carrier="FedEx Custom Critical", tracking_number="FXCC88492011", origin_site="Plant Austin-1", destination="Seattle, WA — Hangar 4", quantity=100, status="Delivered", ship_date=today - timedelta(days=15), eta_date=today - timedelta(days=11), delivered_date=today - timedelta(days=11), is_delayed=False),
        Shipment(shipment_number="SHP-2026-702", customer_id=c_apex.id, project_id=p1.id, production_order_id=wo1.id, po_number="PO-APX-9904", carrier="DHL Aerospace", tracking_number="DHL77320918", origin_site="Plant Austin-1", destination="Seattle, WA — Hangar 4", quantity=56, status="In Transit", ship_date=today - timedelta(days=2), eta_date=today + timedelta(days=2), is_delayed=False),
        Shipment(shipment_number="SHP-2026-703", customer_id=c_nova.id, project_id=p3.id, production_order_id=wo3.id, po_number="PO-NOV-3310", carrier="UPS Supply Chain", tracking_number="UPS55019283", origin_site="Plant Detroit-2", destination="Detroit, MI — Assembly B", quantity=180, status="Delayed", ship_date=today - timedelta(days=5), eta_date=today + timedelta(days=4), is_delayed=True, delay_reason="Held pending X-Ray re-inspection of Lot 541"),
        Shipment(shipment_number="SHP-2026-704", customer_id=c_orbit.id, project_id=p4.id, production_order_id=wo4.id, po_number="PO-ORB-112", carrier="FedEx Priority", tracking_number="FX22019488", origin_site="Plant Boston-1", destination="Boston, MA — MedPark", quantity=120, status="Delivered", ship_date=today - timedelta(days=6), eta_date=today - timedelta(days=4), delivered_date=today - timedelta(days=4), is_delayed=False),
    ])

    # 13. Service Tickets, Repairs, Spare Parts
    t1 = ServiceTicket(ticket_number="SRV-2026-801", rma_number="RMA-2026-801", customer_id=c_apex.id, product_id=pr1.id, project_id=p1.id, assigned_tech_id=u_tech.id, ticket_type="RMA", subject="Intermittent CAN bus dropout on Unit SN-30042", description="Observed during cold-soak ground testing at -40°C.", serial_number="SN-30042", return_reason_code="RC-COMM", triage_level="Tier 2 - Hardware Lab", warranty_status="In Warranty", priority="High", status="In Repair", return_tracking="FXR9918203")
    t2 = ServiceTicket(ticket_number="SRV-2026-802", rma_number="RMA-2026-802", customer_id=c_nova.id, product_id=pr3.id, project_id=p3.id, assigned_tech_id=u_tech.id, ticket_type="Warranty Claim", subject="Inverter thermal alert under peak dyno load", description="Driver channel B tripped over-temp fault at 95% load.", serial_number="SN-NOV-8012", return_reason_code="RC-THERM", triage_level="Tier 3 - Engineering", warranty_status="In Warranty", priority="Critical", status="Triage")
    t3 = ServiceTicket(ticket_number="SRV-2026-803", customer_id=c_orbit.id, product_id=pr4.id, project_id=p4.id, ticket_type="Technical Support", subject="Firmware bootloader checksum verification inquiry", description="Need SHA-256 verification vector for hospital validation.", serial_number="SN-ORB-0019", return_reason_code="RC-SW", triage_level="Tier 1 - Support", warranty_status="In Warranty", priority="Medium", status="Open")
    db.session.add_all([t1, t2, t3])
    db.session.flush()

    db.session.add(RepairRecord(service_ticket_id=t1.id, customer_id=c_apex.id, technician_id=u_tech.id, diagnostics="Found marginal solder joint on CAN transceiver U14 pin 3 under cold chamber cycling.", repair_actions="Reflowed U14, cleaned flux residue, re-applied conformal coating.", spare_parts_used="SP-CAN-104 (1x)", final_test_result="Pending", labor_hours=3.5, status="In Progress"))

    db.session.add_all([
        SparePart(part_number="SP-CAN-104", name="Isolated CAN Transceiver Module", compatible_sku="APX-FCC-300", cross_reference="TI-ISO1042DWVR", stock_qty=45, reorder_point=15, unit_price=18.5, lifecycle_status="Active"),
        SparePart(part_number="SP-CON-389", name="Connector Gasket Repair Kit", compatible_sku="APX-FCC-300", cross_reference="AMP-GASK-38", stock_qty=8, reorder_point=10, unit_price=32.0, lifecycle_status="Last Time Buy"),
        SparePart(part_number="SP-DRV-800", name="SiC Gate Driver Replacement Pack", compatible_sku="NOV-INV-800", cross_reference="INF-1EDC20I12", stock_qty=120, reorder_point=30, unit_price=42.0, lifecycle_status="Active"),
    ])

    # 14. Comments (strictly testing customer_visible vs internal_only!)
    db.session.add_all([
        Comment(entity_type="project", entity_id=p1.id, customer_id=c_apex.id, author_id=u_csm.id, visibility="customer_visible", body="Lot 3 final acceptance testing is on track for dispatch next week. Tracking numbers will post automatically."),
        Comment(entity_type="project", entity_id=p1.id, customer_id=c_apex.id, author_id=u_mfg.id, visibility="internal_only", body="INTERNAL ONLY: Shift C overtime budget approved by VP Ops; do not share labor cost variance with Apex."),
        Comment(entity_type="project", entity_id=p3.id, customer_id=c_nova.id, author_id=u_qual.id, visibility="customer_visible", body="Vacuum reflow trial with 72% window-pane stencil reduced voiding below 4.5% on first 10 test boards."),
        Comment(entity_type="project", entity_id=p3.id, customer_id=c_nova.id, author_id=u_csm.id, visibility="internal_only", body="INTERNAL ONLY: Escalation call with Nova execs scheduled Friday — prepare commercial concession options."),
    ])

    # 15. Real Attachments on disk (customer_visible AND internal_only!)
    f1, s1, sz1 = write_synthetic_file("APX-FCC-300_Spec_RevC.txt", "Apex Aerospace Systems\nProduct: Flight Control Computer v3 (APX-FCC-300)\nRevision: Rev C\nStandard: AS9100D / DO-254\nOperating Temp: -55C to +85C\n")
    f2, s2, sz2 = write_synthetic_file("INTERNAL_COST_MARGIN_ANALYSIS_APEX.txt", "CONFIDENTIAL INTERNAL DOCUMENT\nDO NOT DISTRIBUTE TO CUSTOMER\nUnit Margin: 34.2%\nShift C Overtime Reserve: $18,400\n")
    f3, s3, sz3 = write_synthetic_file("NOV-INV-800_PPAP_Summary.txt", "Nova Automotive Group\nProduct: 800V SiC Inverter Controller (NOV-INV-800)\nPPAP Level 3 Status: In Progress\nVacuum Reflow CAPA: CAPA-2026-202\n")
    f4, s4, sz4 = write_synthetic_file("ORB-INF-200_DHF_Checklist.txt", "Orbit MedTech Devices\nFDA 21 CFR 820 Design History File Checklist\nStatus: Pilot Validation\n")

    db.session.add_all([
        Attachment(entity_type="project", entity_id=p1.id, customer_id=c_apex.id, uploaded_by_id=u_qual.id, filename=f1, stored_filename=s1, content_type="text/plain", file_size=sz1, version="v3.0", doc_category="Product Specification", visibility="customer_visible"),
        Attachment(entity_type="project", entity_id=p1.id, customer_id=c_apex.id, uploaded_by_id=u_csm.id, filename=f2, stored_filename=s2, content_type="text/plain", file_size=sz2, version="v1.0", doc_category="Internal Margin Report", visibility="internal_only"),
        Attachment(entity_type="project", entity_id=p3.id, customer_id=c_nova.id, uploaded_by_id=u_qual.id, filename=f3, stored_filename=s3, content_type="text/plain", file_size=sz3, version="v2.1", doc_category="PPAP Package", visibility="customer_visible"),
        Attachment(entity_type="project", entity_id=p4.id, customer_id=c_orbit.id, uploaded_by_id=u_admin.id, filename=f4, stored_filename=s4, content_type="text/plain", file_size=sz4, version="v1.0", doc_category="Regulatory DHF", visibility="customer_visible"),
    ])

    # 16. Knowledge Base Articles
    db.session.add_all([
        KnowledgeArticle(article_code="KB-101", title="ECO / ECR Approval Workflow Guide", category="Process", summary="Step-by-step instructions for submitting and approving engineering changes.", content="1. Submit an ECR with revision deltas and impact assessment.\n2. Quality and Engineering review within 48 hours.\n3. Upon approval, BOM revisions auto-increment and notifications broadcast in real time to authorized stakeholders.", version="v2.0", visibility="customer_visible", author_name="Claire Bennett"),
        KnowledgeArticle(article_code="KB-102", title="RMA Return & Triage SLA Matrix", category="Training", summary="Standard return reason codes, triage tiers, and warranty turnaround times.", content="Tier 1 Intake: 24h response.\nTier 2 Hardware Lab: 5 business days diagnostics.\nTier 3 Engineering Root Cause: 10 business days with 8D summary.", version="v1.4", visibility="customer_visible", author_name="Liam O'Connor"),
        KnowledgeArticle(article_code="KB-103", title="Internal Margin & Escalation Playbook", category="Process", summary="Confidential internal playbook for strategic customer escalations.", content="Escalate to VP Ops whenever yield drops below 94% for two consecutive shifts or a Strategic account drops below 80 health score.", version="v1.1", visibility="internal_only", author_name="Claire Bennett"),
        KnowledgeArticle(article_code="KB-104", title="Bulk ZIP Document Package FAQ", category="FAQ", summary="How permissions and customer isolation apply to bulk exports.", content="All ZIP packages are generated asynchronously and filtered by your active RBAC permissions and customer access scope. Internal-only documents are automatically excluded from customer packages.", version="v1.0", visibility="customer_visible", author_name="Alex Mercer"),
    ])

    # 17. Seed Notifications & Audit Logs
    db.session.add_all([
        Notification(user_id=u_apex_pm.id, customer_id=c_apex.id, category="Shipment Update", priority="Medium", title="Shipment SHP-2026-702 In Transit", message="56 units of APX-FCC-300 departed Plant Austin-1 via DHL Aerospace.", entity_type="shipment", entity_id=2, link_path="/shipments", is_customer_safe=True),
        Notification(user_id=u_apex_pm.id, customer_id=c_apex.id, category="Compliance Expiry", priority="High", title="NADCAP Certificate Expiring in 25 Days", message="CMP-2026-102 renewal audit scheduled with PRI.", entity_type="compliance", entity_id=2, link_path="/compliance", is_customer_safe=True),
        Notification(user_id=u_csm.id, customer_id=c_nova.id, category="Quality Alert", priority="Critical", title="OOS Alert on QI-2026-303 (LOT-NOV-541)", message="Solder voiding measured 11.4% (USL 8.0%, Cpk 0.71). CAPA-2026-202 active.", entity_type="quality", entity_id=qi3.id, link_path="/quality", is_customer_safe=True),
        Notification(user_id=u_admin.id, customer_id=c_nova.id, category="Escalation", priority="Critical", title="Nova Automotive Account Escalated", message="Health score at 76 due to Line 2 yield dip and delayed SHP-2026-703.", entity_type="customer", entity_id=c_nova.id, link_path="/customers", is_customer_safe=False),

        AuditLog(user_id=u_qual.id, customer_id=c_apex.id, entity_type="eco", entity_id="1", action="APPROVE", summary="Approved ECO-2026-101 conformal coating upgrade to IPC-CC-830C", previous_values={"status": "Pending Review"}, new_values={"status": "Approved", "to_revision": "Rev C"}),
        AuditLog(user_id=u_qual.id, customer_id=c_nova.id, entity_type="ncr", entity_id="2", action="CREATE", summary="Opened NCR-2026-202 for SiC gate driver solder voiding (>8%)", new_values={"severity": "Critical", "capa_number": "CAPA-2026-202"}),
        AuditLog(user_id=u_mfg.id, customer_id=c_apex.id, entity_type="production_order", entity_id=str(wo1.id), action="UPDATE", summary="WO-2026-501 progressed to 156/200 (78.0%) on SMT-Line 1", previous_values={"completed_qty": 108}, new_values={"completed_qty": 156}),
    ])

    db.session.commit()
    print("Seed completed successfully.")


if __name__ == "__main__":
    from app import create_app
    app = create_app()
    with app.app_context():
        seed_database()
