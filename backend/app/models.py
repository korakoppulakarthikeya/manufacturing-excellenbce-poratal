from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


def iso(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


# ---------------------------------------------------------------------------
# Association / RBAC / Multi-Tenant Access Tables
# ---------------------------------------------------------------------------

class RolePermission(db.Model):
    __tablename__ = "role_permissions"
    id = db.Column(db.Integer, primary_key=True)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True)
    permission_id = db.Column(db.Integer, db.ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False, index=True)
    __table_args__ = (db.UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),)


class UserRole(db.Model):
    __tablename__ = "user_roles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    assigned_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=True)
    is_revoked = db.Column(db.Boolean, default=False, nullable=False)
    revoked_at = db.Column(db.DateTime(timezone=True), nullable=True)
    reason = db.Column(db.String(255), nullable=True)

    user = db.relationship("User", foreign_keys=[user_id], back_populates="user_roles")
    role = db.relationship("Role", back_populates="user_roles")
    assigned_by = db.relationship("User", foreign_keys=[assigned_by_id])

    def is_active(self):
        if self.is_revoked:
            return False
        if self.expires_at is not None:
            exp = self.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            return exp > utcnow()
        return True

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "role_id": self.role_id,
            "role_name": self.role.name if self.role else None,
            "role_display_name": self.role.display_name if self.role else None,
            "assigned_at": iso(self.assigned_at),
            "expires_at": iso(self.expires_at),
            "is_revoked": self.is_revoked,
            "is_active": self.is_active(),
            "reason": self.reason,
        }


class UserCustomerAccess(db.Model):
    __tablename__ = "user_customer_access"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    access_level = db.Column(db.String(32), default="assigned", nullable=False)  # assigned, account_manager, read_only
    granted_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    granted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=True)
    is_revoked = db.Column(db.Boolean, default=False, nullable=False)

    user = db.relationship("User", foreign_keys=[user_id], back_populates="customer_accesses")
    customer = db.relationship("Customer")

    __table_args__ = (db.UniqueConstraint("user_id", "customer_id", name="uq_user_customer"),)

    def is_active(self):
        if self.is_revoked:
            return False
        if self.expires_at is not None:
            exp = self.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            return exp > utcnow()
        return True

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "customer_code": self.customer.customer_code if self.customer else None,
            "access_level": self.access_level,
            "granted_at": iso(self.granted_at),
            "expires_at": iso(self.expires_at),
            "is_revoked": self.is_revoked,
            "is_active": self.is_active(),
        }


class PermissionHistory(db.Model):
    __tablename__ = "permission_history"
    id = db.Column(db.Integer, primary_key=True)
    target_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=True, index=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    change_type = db.Column(db.String(64), nullable=False)
    details = db.Column(db.JSON, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    actor = db.relationship("User", foreign_keys=[actor_id])
    target_user = db.relationship("User", foreign_keys=[target_user_id])
    role = db.relationship("Role", foreign_keys=[role_id])

    def to_dict(self):
        return {
            "id": self.id,
            "target_user_id": self.target_user_id,
            "target_user_name": self.target_user.full_name if self.target_user else None,
            "role_id": self.role_id,
            "role_name": self.role.display_name if self.role else None,
            "actor_name": self.actor.full_name if self.actor else "System",
            "change_type": self.change_type,
            "details": self.details or {},
            "created_at": iso(self.created_at),
        }


class Permission(db.Model):
    __tablename__ = "permissions"
    id = db.Column(db.Integer, primary_key=True)
    module = db.Column(db.String(64), nullable=False, index=True)
    action = db.Column(db.String(32), nullable=False)
    code = db.Column(db.String(100), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "module": self.module,
            "action": self.action,
            "code": self.code,
            "description": self.description,
        }


class Role(db.Model):
    __tablename__ = "roles"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False, index=True)
    display_name = db.Column(db.String(120), nullable=False)
    portal_type = db.Column(db.String(24), nullable=False, index=True)  # customer, internal, admin
    department = db.Column(db.String(64), nullable=True)
    description = db.Column(db.String(255), nullable=True)
    is_system = db.Column(db.Boolean, default=False, nullable=False)
    all_customers = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    permissions = db.relationship("Permission", secondary="role_permissions", lazy="joined")
    user_roles = db.relationship("UserRole", back_populates="role", cascade="all, delete-orphan")

    def to_dict(self, include_permissions=True):
        data = {
            "id": self.id,
            "name": self.name,
            "display_name": self.display_name,
            "portal_type": self.portal_type,
            "department": self.department,
            "description": self.description,
            "is_system": self.is_system,
            "all_customers": self.all_customers,
            "created_at": iso(self.created_at),
        }
        if include_permissions:
            data["permissions"] = [p.code for p in self.permissions]
            data["permission_objects"] = [p.to_dict() for p in self.permissions]
        return data


class Customer(db.Model):
    __tablename__ = "customers"
    id = db.Column(db.Integer, primary_key=True)
    customer_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False, index=True)
    industry = db.Column(db.String(80), nullable=False)
    tier = db.Column(db.String(32), default="Enterprise", nullable=False)
    status = db.Column(db.String(32), default="Active", nullable=False, index=True)  # Onboarding, Active, Escalated, Inactive
    onboarding_stage = db.Column(db.String(64), default="Completed")
    primary_contact_name = db.Column(db.String(120))
    primary_contact_email = db.Column(db.String(150))
    primary_contact_phone = db.Column(db.String(50))
    headquarters = db.Column(db.String(180))
    contract_value = db.Column(db.Float, default=0.0)
    health_score = db.Column(db.Integer, default=90)
    account_manager_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    escalation_notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    account_manager = db.relationship("User", foreign_keys=[account_manager_id])

    def to_dict(self):
        return {
            "id": self.id,
            "customer_code": self.customer_code,
            "name": self.name,
            "industry": self.industry,
            "tier": self.tier,
            "status": self.status,
            "onboarding_stage": self.onboarding_stage,
            "primary_contact_name": self.primary_contact_name,
            "primary_contact_email": self.primary_contact_email,
            "primary_contact_phone": self.primary_contact_phone,
            "headquarters": self.headquarters,
            "contract_value": self.contract_value,
            "health_score": self.health_score,
            "account_manager_id": self.account_manager_id,
            "account_manager_name": self.account_manager.full_name if self.account_manager else None,
            "escalation_notes": self.escalation_notes,
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    job_title = db.Column(db.String(120), nullable=True)
    portal_type = db.Column(db.String(24), nullable=False, index=True)  # customer, internal, admin
    department = db.Column(db.String(80), nullable=True, index=True)
    primary_customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=True, index=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)
    dashboard_preferences = db.Column(db.JSON, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    primary_customer = db.relationship("Customer", foreign_keys=[primary_customer_id])
    user_roles = db.relationship("UserRole", foreign_keys=[UserRole.user_id], back_populates="user", cascade="all, delete-orphan")
    customer_accesses = db.relationship("UserCustomerAccess", foreign_keys=[UserCustomerAccess.user_id], back_populates="user", cascade="all, delete-orphan")

    def set_password(self, raw_password):
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password):
        return check_password_hash(self.password_hash, raw_password)

    def active_roles(self):
        return [ur.role for ur in self.user_roles if ur.is_active() and ur.role]

    def permission_codes(self):
        codes = set()
        for role in self.active_roles():
            for perm in role.permissions:
                codes.add(perm.code)
        return sorted(codes)

    def has_all_customers(self):
        if self.portal_type == "admin":
            return True
        return any(r.all_customers for r in self.active_roles())

    def to_dict(self, include_security=False):
        data = {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "job_title": self.job_title,
            "portal_type": self.portal_type,
            "department": self.department,
            "primary_customer_id": self.primary_customer_id,
            "primary_customer_name": self.primary_customer.name if self.primary_customer else None,
            "primary_customer_code": self.primary_customer.customer_code if self.primary_customer else None,
            "is_active": self.is_active,
            "last_login_at": iso(self.last_login_at),
            "dashboard_preferences": self.dashboard_preferences or {},
            "created_at": iso(self.created_at),
            "roles": [
                {"id": r.id, "name": r.name, "display_name": r.display_name, "department": r.department, "portal_type": r.portal_type}
                for r in self.active_roles()
            ],
        }
        if include_security:
            data["permissions"] = self.permission_codes()
            data["user_roles"] = [ur.to_dict() for ur in self.user_roles]
            data["assigned_customers"] = [ca.to_dict() for ca in self.customer_accesses]
            data["all_customers"] = self.has_all_customers()
        return data


# ---------------------------------------------------------------------------
# Projects, Milestones, Tasks, Risks, Products, BOM, Requirements
# ---------------------------------------------------------------------------

class Project(db.Model):
    __tablename__ = "projects"
    id = db.Column(db.Integer, primary_key=True)
    project_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False, index=True)
    description = db.Column(db.Text)
    phase = db.Column(db.String(48), default="R&D", nullable=False, index=True)  # R&D, NPI, Production, Sustaining, Closed
    status = db.Column(db.String(32), default="On Track", nullable=False, index=True)  # Planning, On Track, At Risk, Delayed, Completed
    priority = db.Column(db.String(20), default="High")
    progress_pct = db.Column(db.Integer, default=0)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    start_date = db.Column(db.Date, nullable=True)
    target_date = db.Column(db.Date, nullable=True)
    budget = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = db.relationship("Customer")
    owner = db.relationship("User", foreign_keys=[owner_id])
    milestones = db.relationship("ProjectMilestone", back_populates="project", cascade="all, delete-orphan")
    tasks = db.relationship("ProjectTask", back_populates="project", cascade="all, delete-orphan")
    risks = db.relationship("ProjectRisk", back_populates="project", cascade="all, delete-orphan")

    def to_dict(self, include_details=False):
        data = {
            "id": self.id,
            "project_code": self.project_code,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "customer_code": self.customer.customer_code if self.customer else None,
            "name": self.name,
            "description": self.description,
            "phase": self.phase,
            "status": self.status,
            "priority": self.priority,
            "progress_pct": self.progress_pct,
            "owner_id": self.owner_id,
            "owner_name": self.owner.full_name if self.owner else None,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "target_date": self.target_date.isoformat() if self.target_date else None,
            "budget": self.budget,
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }
        if include_details:
            data["milestones"] = [m.to_dict() for m in self.milestones]
            data["tasks"] = [t.to_dict() for t in self.tasks]
            data["risks"] = [r.to_dict() for r in self.risks]
        return data


class ProjectMilestone(db.Model):
    __tablename__ = "project_milestones"
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    gate = db.Column(db.String(32), default="G1")
    due_date = db.Column(db.Date, nullable=True)
    completed_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(32), default="Pending", nullable=False)  # Pending, In Progress, Completed, Delayed
    owner_name = db.Column(db.String(120))
    notes = db.Column(db.Text)

    project = db.relationship("Project", back_populates="milestones")

    def to_dict(self):
        return {
            "id": self.id,
            "project_id": self.project_id,
            "customer_id": self.customer_id,
            "title": self.title,
            "gate": self.gate,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "completed_date": self.completed_date.isoformat() if self.completed_date else None,
            "status": self.status,
            "owner_name": self.owner_name,
            "notes": self.notes,
        }


class ProjectTask(db.Model):
    __tablename__ = "project_tasks"
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    department = db.Column(db.String(80))
    assignee_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    status = db.Column(db.String(32), default="Open")  # Open, In Progress, Blocked, Completed
    priority = db.Column(db.String(20), default="Medium")
    due_date = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    project = db.relationship("Project", back_populates="tasks")
    assignee = db.relationship("User", foreign_keys=[assignee_id])

    def to_dict(self):
        return {
            "id": self.id,
            "project_id": self.project_id,
            "customer_id": self.customer_id,
            "title": self.title,
            "department": self.department,
            "assignee_id": self.assignee_id,
            "assignee_name": self.assignee.full_name if self.assignee else None,
            "status": self.status,
            "priority": self.priority,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "created_at": iso(self.created_at),
        }


class ProjectRisk(db.Model):
    __tablename__ = "project_risks"
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    category = db.Column(db.String(48), default="Schedule")  # Technical, Schedule, Supply Chain, Quality, Cost
    severity = db.Column(db.String(20), default="Medium")  # Low, Medium, High, Critical
    status = db.Column(db.String(32), default="Open")  # Open, Mitigating, Closed
    mitigation_plan = db.Column(db.Text)
    visibility = db.Column(db.String(24), default="customer_visible")

    project = db.relationship("Project", back_populates="risks")

    def to_dict(self):
        return {
            "id": self.id,
            "project_id": self.project_id,
            "customer_id": self.customer_id,
            "title": self.title,
            "category": self.category,
            "severity": self.severity,
            "status": self.status,
            "mitigation_plan": self.mitigation_plan,
            "visibility": self.visibility,
        }


class Product(db.Model):
    __tablename__ = "products"
    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(48), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True, index=True)
    name = db.Column(db.String(160), nullable=False, index=True)
    category = db.Column(db.String(80))
    revision = db.Column(db.String(20), default="Rev A")
    lifecycle_stage = db.Column(db.String(48), default="Development", index=True)  # Concept, Development, NPI, Production, EOL
    description = db.Column(db.Text)
    specifications = db.Column(db.JSON, default=dict)
    unit_cost = db.Column(db.Float, default=0.0)
    eol_date = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    customer = db.relationship("Customer")
    project = db.relationship("Project")

    def to_dict(self):
        return {
            "id": self.id,
            "sku": self.sku,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "project_id": self.project_id,
            "project_code": self.project.project_code if self.project else None,
            "name": self.name,
            "category": self.category,
            "revision": self.revision,
            "lifecycle_stage": self.lifecycle_stage,
            "description": self.description,
            "specifications": self.specifications or {},
            "unit_cost": self.unit_cost,
            "eol_date": self.eol_date.isoformat() if self.eol_date else None,
            "created_at": iso(self.created_at),
        }


class BomItem(db.Model):
    __tablename__ = "bom_items"
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    part_number = db.Column(db.String(64), nullable=False, index=True)
    description = db.Column(db.String(200), nullable=False)
    revision = db.Column(db.String(20), default="A")
    quantity = db.Column(db.Float, default=1.0)
    unit = db.Column(db.String(16), default="EA")
    manufacturer = db.Column(db.String(120))
    unit_cost = db.Column(db.Float, default=0.0)
    obsolescence_status = db.Column(db.String(24), default="Active")  # Active, NRND, EOL
    alternate_part = db.Column(db.String(64), nullable=True)

    product = db.relationship("Product")

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "product_sku": self.product.sku if self.product else None,
            "customer_id": self.customer_id,
            "part_number": self.part_number,
            "description": self.description,
            "revision": self.revision,
            "quantity": self.quantity,
            "unit": self.unit,
            "manufacturer": self.manufacturer,
            "unit_cost": self.unit_cost,
            "obsolescence_status": self.obsolescence_status,
            "alternate_part": self.alternate_part,
        }


class Requirement(db.Model):
    __tablename__ = "requirements"
    id = db.Column(db.Integer, primary_key=True)
    req_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    category = db.Column(db.String(48), default="Functional")  # Functional, Safety, Regulatory, Performance
    verification_method = db.Column(db.String(48), default="Test")
    status = db.Column(db.String(32), default="Approved")  # Draft, Reviewed, Approved, Verified
    trace_ref = db.Column(db.String(80), nullable=True)

    project = db.relationship("Project")

    def to_dict(self):
        return {
            "id": self.id,
            "req_code": self.req_code,
            "project_id": self.project_id,
            "project_code": self.project.project_code if self.project else None,
            "product_id": self.product_id,
            "customer_id": self.customer_id,
            "title": self.title,
            "category": self.category,
            "verification_method": self.verification_method,
            "status": self.status,
            "trace_ref": self.trace_ref,
        }


# ---------------------------------------------------------------------------
# Engineering Changes (ECO/ECR) & NPI Stage-Gate Projects
# ---------------------------------------------------------------------------

class EngineeringChange(db.Model):
    __tablename__ = "engineering_changes"
    id = db.Column(db.Integer, primary_key=True)
    eco_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=True)
    change_type = db.Column(db.String(16), default="ECO", nullable=False)  # ECR, ECO
    title = db.Column(db.String(180), nullable=False, index=True)
    description = db.Column(db.Text)
    reason = db.Column(db.String(180))
    from_revision = db.Column(db.String(20))
    to_revision = db.Column(db.String(20))
    impact_assessment = db.Column(db.Text)
    design_review_notes = db.Column(db.Text)
    status = db.Column(db.String(32), default="Pending Review", nullable=False, index=True)  # Draft, Pending Review, Approved, Rejected, Implemented
    priority = db.Column(db.String(20), default="High")
    requested_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    approved_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    approved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = db.relationship("Customer")
    project = db.relationship("Project")
    product = db.relationship("Product")
    requested_by = db.relationship("User", foreign_keys=[requested_by_id])
    approved_by = db.relationship("User", foreign_keys=[approved_by_id])

    def to_dict(self):
        return {
            "id": self.id,
            "eco_number": self.eco_number,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "project_id": self.project_id,
            "project_code": self.project.project_code if self.project else None,
            "product_id": self.product_id,
            "product_sku": self.product.sku if self.product else None,
            "change_type": self.change_type,
            "title": self.title,
            "description": self.description,
            "reason": self.reason,
            "from_revision": self.from_revision,
            "to_revision": self.to_revision,
            "impact_assessment": self.impact_assessment,
            "design_review_notes": self.design_review_notes,
            "status": self.status,
            "priority": self.priority,
            "requested_by_name": self.requested_by.full_name if self.requested_by else None,
            "approved_by_name": self.approved_by.full_name if self.approved_by else None,
            "approved_at": iso(self.approved_at),
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }


class NpiProject(db.Model):
    __tablename__ = "npi_projects"
    id = db.Column(db.Integer, primary_key=True)
    npi_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=True)
    name = db.Column(db.String(160), nullable=False)
    current_gate = db.Column(db.String(48), default="Gate 2 - Prototype", nullable=False)
    status = db.Column(db.String(32), default="Active", nullable=False, index=True)
    readiness_pct = db.Column(db.Integer, default=0)
    fai_status = db.Column(db.String(32), default="Pending")  # Pending, In Progress, Approved
    ppap_level = db.Column(db.String(20), default="Level 3")
    ppap_status = db.Column(db.String(32), default="In Progress")
    qualification_checklist = db.Column(db.JSON, default=list)
    target_launch_date = db.Column(db.Date, nullable=True)
    owner_name = db.Column(db.String(120))
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = db.relationship("Customer")
    project = db.relationship("Project")
    product = db.relationship("Product")

    def to_dict(self):
        return {
            "id": self.id,
            "npi_code": self.npi_code,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "project_id": self.project_id,
            "project_code": self.project.project_code if self.project else None,
            "product_id": self.product_id,
            "product_sku": self.product.sku if self.product else None,
            "name": self.name,
            "current_gate": self.current_gate,
            "status": self.status,
            "readiness_pct": self.readiness_pct,
            "fai_status": self.fai_status,
            "ppap_level": self.ppap_level,
            "ppap_status": self.ppap_status,
            "qualification_checklist": self.qualification_checklist or [],
            "target_launch_date": self.target_launch_date.isoformat() if self.target_launch_date else None,
            "owner_name": self.owner_name,
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }


# ---------------------------------------------------------------------------
# Supply Chain, Procurement & Inventory
# ---------------------------------------------------------------------------

class Supplier(db.Model):
    __tablename__ = "suppliers"
    id = db.Column(db.Integer, primary_key=True)
    supplier_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False, index=True)
    category = db.Column(db.String(80))
    country = db.Column(db.String(80))
    contact_email = db.Column(db.String(150))
    status = db.Column(db.String(32), default="Approved")  # Approved, Preferred, Conditional, Probation
    quality_score = db.Column(db.Float, default=92.0)
    delivery_score = db.Column(db.Float, default=90.0)
    cost_score = db.Column(db.Float, default=85.0)
    responsiveness_score = db.Column(db.Float, default=88.0)
    certifications = db.Column(db.String(200))
    lead_time_days = db.Column(db.Integer, default=21)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    def overall_score(self):
        return round((self.quality_score + self.delivery_score + self.cost_score + self.responsiveness_score) / 4.0, 1)

    def to_dict(self):
        return {
            "id": self.id,
            "supplier_code": self.supplier_code,
            "name": self.name,
            "category": self.category,
            "country": self.country,
            "contact_email": self.contact_email,
            "status": self.status,
            "quality_score": self.quality_score,
            "delivery_score": self.delivery_score,
            "cost_score": self.cost_score,
            "responsiveness_score": self.responsiveness_score,
            "overall_score": self.overall_score(),
            "certifications": self.certifications,
            "lead_time_days": self.lead_time_days,
        }


class PurchaseOrder(db.Model):
    __tablename__ = "purchase_orders"
    id = db.Column(db.Integer, primary_key=True)
    po_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True, index=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=False, index=True)
    part_description = db.Column(db.String(200), nullable=False)
    quantity = db.Column(db.Integer, default=0)
    unit_price = db.Column(db.Float, default=0.0)
    total_amount = db.Column(db.Float, default=0.0)
    status = db.Column(db.String(32), default="Issued", nullable=False, index=True)  # Draft, Issued, Confirmed, In Transit, Delayed, Received, Closed
    incoming_inspection_status = db.Column(db.String(32), default="Pending")  # Pending, Passed, Conditional, Failed
    order_date = db.Column(db.Date, nullable=True)
    expected_delivery = db.Column(db.Date, nullable=True)
    actual_delivery = db.Column(db.Date, nullable=True)
    forecast_qty = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = db.relationship("Customer")
    project = db.relationship("Project")
    supplier = db.relationship("Supplier")

    def to_dict(self):
        return {
            "id": self.id,
            "po_number": self.po_number,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "project_id": self.project_id,
            "project_code": self.project.project_code if self.project else None,
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier.name if self.supplier else None,
            "part_description": self.part_description,
            "quantity": self.quantity,
            "unit_price": self.unit_price,
            "total_amount": self.total_amount,
            "status": self.status,
            "incoming_inspection_status": self.incoming_inspection_status,
            "order_date": self.order_date.isoformat() if self.order_date else None,
            "expected_delivery": self.expected_delivery.isoformat() if self.expected_delivery else None,
            "actual_delivery": self.actual_delivery.isoformat() if self.actual_delivery else None,
            "forecast_qty": self.forecast_qty,
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }


class InventoryItem(db.Model):
    __tablename__ = "inventory"
    id = db.Column(db.Integer, primary_key=True)
    part_number = db.Column(db.String(64), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=True, index=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=True)
    description = db.Column(db.String(200), nullable=False)
    site = db.Column(db.String(80), nullable=False, index=True)
    location = db.Column(db.String(64), default="A-01")
    on_hand_qty = db.Column(db.Integer, default=0)
    allocated_qty = db.Column(db.Integer, default=0)
    min_threshold = db.Column(db.Integer, default=50)
    max_threshold = db.Column(db.Integer, default=500)
    unit_cost = db.Column(db.Float, default=0.0)
    obsolescence_alert = db.Column(db.String(24), default="None")  # None, Watch, NRND, EOL
    alternate_part = db.Column(db.String(64), nullable=True)
    forecast_90d = db.Column(db.Integer, default=0)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = db.relationship("Customer")
    supplier = db.relationship("Supplier")

    def available_qty(self):
        return max(0, (self.on_hand_qty or 0) - (self.allocated_qty or 0))

    def stock_status(self):
        avail = self.available_qty()
        if avail <= self.min_threshold * 0.5:
            return "Critical"
        if avail < self.min_threshold:
            return "Low"
        if self.on_hand_qty > self.max_threshold:
            return "Overstock"
        return "Healthy"

    def to_dict(self):
        return {
            "id": self.id,
            "part_number": self.part_number,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else "Shared Stock",
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier.name if self.supplier else None,
            "description": self.description,
            "site": self.site,
            "location": self.location,
            "on_hand_qty": self.on_hand_qty,
            "allocated_qty": self.allocated_qty,
            "available_qty": self.available_qty(),
            "min_threshold": self.min_threshold,
            "max_threshold": self.max_threshold,
            "stock_status": self.stock_status(),
            "unit_cost": self.unit_cost,
            "obsolescence_alert": self.obsolescence_alert,
            "alternate_part": self.alternate_part,
            "forecast_90d": self.forecast_90d,
            "updated_at": iso(self.updated_at),
        }


# ---------------------------------------------------------------------------
# Production Planning & Manufacturing Operations
# ---------------------------------------------------------------------------

class WorkCenter(db.Model):
    __tablename__ = "work_centers"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(32), unique=True, nullable=False)
    site = db.Column(db.String(80), nullable=False)
    line_name = db.Column(db.String(80), nullable=False)
    capability = db.Column(db.String(120))
    capacity_per_shift = db.Column(db.Integer, default=200)
    utilization_pct = db.Column(db.Float, default=75.0)
    status = db.Column(db.String(32), default="Running")  # Running, Changeover, Maintenance, Idle

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "site": self.site,
            "line_name": self.line_name,
            "capability": self.capability,
            "capacity_per_shift": self.capacity_per_shift,
            "utilization_pct": self.utilization_pct,
            "status": self.status,
        }


class ProductionOrder(db.Model):
    __tablename__ = "production_orders"
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=True)
    work_center_id = db.Column(db.Integer, db.ForeignKey("work_centers.id"), nullable=True)
    site = db.Column(db.String(80), default="Plant Austin-1", nullable=False, index=True)
    line_name = db.Column(db.String(80), default="SMT-Line 1")
    shift = db.Column(db.String(20), default="Shift A")
    planned_qty = db.Column(db.Integer, nullable=False, default=100)
    completed_qty = db.Column(db.Integer, nullable=False, default=0)
    wip_qty = db.Column(db.Integer, nullable=False, default=0)
    rework_qty = db.Column(db.Integer, nullable=False, default=0)
    scrap_qty = db.Column(db.Integer, nullable=False, default=0)
    yield_pct = db.Column(db.Float, default=98.5)
    material_ready = db.Column(db.Boolean, default=True)
    changeover_status = db.Column(db.String(48), default="Completed")
    status = db.Column(db.String(32), default="Scheduled", nullable=False, index=True)  # Scheduled, In Progress, Hold, Delayed, Completed
    start_date = db.Column(db.Date, nullable=True)
    due_date = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = db.relationship("Customer")
    project = db.relationship("Project")
    product = db.relationship("Product")
    work_center = db.relationship("WorkCenter")
    updates = db.relationship("ProductionUpdate", back_populates="production_order", cascade="all, delete-orphan")

    def completion_pct(self):
        if not self.planned_qty:
            return 0
        return min(100, round((self.completed_qty / self.planned_qty) * 100, 1))

    def to_dict(self):
        return {
            "id": self.id,
            "order_number": self.order_number,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "project_id": self.project_id,
            "project_code": self.project.project_code if self.project else None,
            "product_id": self.product_id,
            "product_name": self.product.name if self.product else None,
            "product_sku": self.product.sku if self.product else None,
            "work_center_id": self.work_center_id,
            "site": self.site,
            "line_name": self.line_name,
            "shift": self.shift,
            "planned_qty": self.planned_qty,
            "completed_qty": self.completed_qty,
            "wip_qty": self.wip_qty,
            "rework_qty": self.rework_qty,
            "scrap_qty": self.scrap_qty,
            "yield_pct": self.yield_pct,
            "completion_pct": self.completion_pct(),
            "material_ready": self.material_ready,
            "changeover_status": self.changeover_status,
            "status": self.status,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }


class ProductionUpdate(db.Model):
    __tablename__ = "production_updates"
    id = db.Column(db.Integer, primary_key=True)
    production_order_id = db.Column(db.Integer, db.ForeignKey("production_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    recorded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    shift = db.Column(db.String(20), default="Shift A")
    produced_qty = db.Column(db.Integer, default=0)
    rework_qty = db.Column(db.Integer, default=0)
    downtime_minutes = db.Column(db.Integer, default=0)
    downtime_reason = db.Column(db.String(160), nullable=True)
    inspection_stage = db.Column(db.String(32), default="AOI")  # AOI, X-Ray, Visual, ICT, FCT
    inspection_result = db.Column(db.String(24), default="Pass")
    defect_category = db.Column(db.String(80), nullable=True)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    production_order = db.relationship("ProductionOrder", back_populates="updates")
    recorded_by = db.relationship("User", foreign_keys=[recorded_by_id])

    def to_dict(self):
        return {
            "id": self.id,
            "production_order_id": self.production_order_id,
            "order_number": self.production_order.order_number if self.production_order else None,
            "customer_id": self.customer_id,
            "recorded_by_name": self.recorded_by.full_name if self.recorded_by else None,
            "shift": self.shift,
            "produced_qty": self.produced_qty,
            "rework_qty": self.rework_qty,
            "downtime_minutes": self.downtime_minutes,
            "downtime_reason": self.downtime_reason,
            "inspection_stage": self.inspection_stage,
            "inspection_result": self.inspection_result,
            "defect_category": self.defect_category,
            "notes": self.notes,
            "created_at": iso(self.created_at),
        }


# ---------------------------------------------------------------------------
# Quality, CAPA, Compliance & Audits
# ---------------------------------------------------------------------------

class QualityInspection(db.Model):
    __tablename__ = "quality_inspections"
    id = db.Column(db.Integer, primary_key=True)
    inspection_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    production_order_id = db.Column(db.Integer, db.ForeignKey("production_orders.id"), nullable=True, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=True)
    inspector_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    inspection_type = db.Column(db.String(48), default="Final")  # Incoming, In-Process, AOI, X-Ray, Final, FAI
    lot_number = db.Column(db.String(48))
    sample_size = db.Column(db.Integer, default=30)
    defects_found = db.Column(db.Integer, default=0)
    result = db.Column(db.String(32), default="Pending", nullable=False, index=True)  # Pending, Passed, Failed, Conditional
    # SPC Analytics
    parameter_name = db.Column(db.String(100), nullable=True)
    sample_mean = db.Column(db.Float, nullable=True)
    lsl = db.Column(db.Float, nullable=True)
    usl = db.Column(db.Float, nullable=True)
    cp = db.Column(db.Float, nullable=True)
    cpk = db.Column(db.Float, nullable=True)
    oos_alert = db.Column(db.Boolean, default=False)
    notes = db.Column(db.Text)
    inspection_date = db.Column(db.Date, nullable=True)
    approved_by_name = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    customer = db.relationship("Customer")
    production_order = db.relationship("ProductionOrder")
    product = db.relationship("Product")
    inspector = db.relationship("User", foreign_keys=[inspector_id])

    def to_dict(self):
        return {
            "id": self.id,
            "inspection_code": self.inspection_code,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "production_order_id": self.production_order_id,
            "order_number": self.production_order.order_number if self.production_order else None,
            "product_id": self.product_id,
            "product_sku": self.product.sku if self.product else None,
            "inspector_name": self.inspector.full_name if self.inspector else None,
            "inspection_type": self.inspection_type,
            "lot_number": self.lot_number,
            "sample_size": self.sample_size,
            "defects_found": self.defects_found,
            "result": self.result,
            "parameter_name": self.parameter_name,
            "sample_mean": self.sample_mean,
            "lsl": self.lsl,
            "usl": self.usl,
            "cp": self.cp,
            "cpk": self.cpk,
            "oos_alert": self.oos_alert,
            "notes": self.notes,
            "inspection_date": self.inspection_date.isoformat() if self.inspection_date else None,
            "approved_by_name": self.approved_by_name,
            "created_at": iso(self.created_at),
        }


class NonConformance(db.Model):
    __tablename__ = "non_conformances"
    id = db.Column(db.Integer, primary_key=True)
    ncr_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True)
    inspection_id = db.Column(db.Integer, db.ForeignKey("quality_inspections.id"), nullable=True)
    production_order_id = db.Column(db.Integer, db.ForeignKey("production_orders.id"), nullable=True)
    title = db.Column(db.String(180), nullable=False)
    defect_category = db.Column(db.String(80), default="Dimensional")
    severity = db.Column(db.String(20), default="Major", index=True)  # Minor, Major, Critical
    status = db.Column(db.String(32), default="Open", nullable=False, index=True)  # Open, Containment, RCA, CAPA Active, Verification, Closed
    capa_number = db.Column(db.String(40), nullable=True)
    containment_action = db.Column(db.Text)
    root_cause_5why = db.Column(db.JSON, default=list)
    fishbone = db.Column(db.JSON, default=dict)
    eight_d_report = db.Column(db.JSON, default=dict)
    corrective_action = db.Column(db.Text)
    preventive_action = db.Column(db.Text)
    effectiveness_verified = db.Column(db.Boolean, default=False)
    owner_name = db.Column(db.String(120))
    due_date = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = db.relationship("Customer")
    project = db.relationship("Project")
    production_order = db.relationship("ProductionOrder")

    def to_dict(self):
        return {
            "id": self.id,
            "ncr_number": self.ncr_number,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "project_id": self.project_id,
            "project_code": self.project.project_code if self.project else None,
            "inspection_id": self.inspection_id,
            "production_order_id": self.production_order_id,
            "order_number": self.production_order.order_number if self.production_order else None,
            "title": self.title,
            "defect_category": self.defect_category,
            "severity": self.severity,
            "status": self.status,
            "capa_number": self.capa_number,
            "containment_action": self.containment_action,
            "root_cause_5why": self.root_cause_5why or [],
            "fishbone": self.fishbone or {},
            "eight_d_report": self.eight_d_report or {},
            "corrective_action": self.corrective_action,
            "preventive_action": self.preventive_action,
            "effectiveness_verified": self.effectiveness_verified,
            "owner_name": self.owner_name,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }


class ComplianceDocument(db.Model):
    __tablename__ = "compliance_documents"
    id = db.Column(db.Integer, primary_key=True)
    doc_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=True, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True)
    standard = db.Column(db.String(40), nullable=False, index=True)  # ISO9001, IATF16949, AS9100, EN9100, IRIS, NADCAP, FDA21CFR820, RoHS
    title = db.Column(db.String(180), nullable=False)
    version = db.Column(db.String(20), default="v1.0")
    status = db.Column(db.String(32), default="Valid", nullable=False, index=True)  # Valid, Expiring Soon, Expired, Pending Renewal
    visibility = db.Column(db.String(24), default="customer_visible", nullable=False)  # customer_visible, internal_only
    issued_date = db.Column(db.Date, nullable=True)
    expiry_date = db.Column(db.Date, nullable=True)
    issuing_body = db.Column(db.String(120))
    doc_metadata = db.Column(db.JSON, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    customer = db.relationship("Customer")
    project = db.relationship("Project")

    def to_dict(self):
        return {
            "id": self.id,
            "doc_code": self.doc_code,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else "Corporate / Multi-Site",
            "project_id": self.project_id,
            "standard": self.standard,
            "title": self.title,
            "version": self.version,
            "status": self.status,
            "visibility": self.visibility,
            "issued_date": self.issued_date.isoformat() if self.issued_date else None,
            "expiry_date": self.expiry_date.isoformat() if self.expiry_date else None,
            "issuing_body": self.issuing_body,
            "metadata": self.doc_metadata or {},
            "created_at": iso(self.created_at),
        }


class QualityAudit(db.Model):
    __tablename__ = "quality_audits"
    id = db.Column(db.Integer, primary_key=True)
    audit_code = db.Column(db.String(40), unique=True, nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=True, index=True)
    title = db.Column(db.String(160), nullable=False)
    standard = db.Column(db.String(40), default="AS9100")
    auditor = db.Column(db.String(120))
    scheduled_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(32), default="Scheduled")  # Scheduled, In Progress, Findings Open, Closed
    findings_count = db.Column(db.Integer, default=0)
    findings_closed = db.Column(db.Integer, default=0)
    summary = db.Column(db.Text)

    customer = db.relationship("Customer")

    def to_dict(self):
        return {
            "id": self.id,
            "audit_code": self.audit_code,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else "Corporate",
            "title": self.title,
            "standard": self.standard,
            "auditor": self.auditor,
            "scheduled_date": self.scheduled_date.isoformat() if self.scheduled_date else None,
            "status": self.status,
            "findings_count": self.findings_count,
            "findings_closed": self.findings_closed,
            "summary": self.summary,
        }


# ---------------------------------------------------------------------------
# Logistics & Shipments
# ---------------------------------------------------------------------------

class Shipment(db.Model):
    __tablename__ = "shipments"
    id = db.Column(db.Integer, primary_key=True)
    shipment_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True)
    production_order_id = db.Column(db.Integer, db.ForeignKey("production_orders.id"), nullable=True)
    po_number = db.Column(db.String(40), nullable=True)
    carrier = db.Column(db.String(80), default="DHL Express")
    tracking_number = db.Column(db.String(80))
    origin_site = db.Column(db.String(100), default="Plant Austin-1")
    destination = db.Column(db.String(150))
    quantity = db.Column(db.Integer, default=0)
    status = db.Column(db.String(32), default="Preparing", nullable=False, index=True)  # Preparing, In Transit, Customs Hold, Delayed, Delivered
    ship_date = db.Column(db.Date, nullable=True)
    eta_date = db.Column(db.Date, nullable=True)
    delivered_date = db.Column(db.Date, nullable=True)
    is_delayed = db.Column(db.Boolean, default=False, index=True)
    delay_reason = db.Column(db.String(200), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = db.relationship("Customer")
    project = db.relationship("Project")
    production_order = db.relationship("ProductionOrder")

    def to_dict(self):
        return {
            "id": self.id,
            "shipment_number": self.shipment_number,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "project_id": self.project_id,
            "project_code": self.project.project_code if self.project else None,
            "production_order_id": self.production_order_id,
            "order_number": self.production_order.order_number if self.production_order else None,
            "po_number": self.po_number,
            "carrier": self.carrier,
            "tracking_number": self.tracking_number,
            "origin_site": self.origin_site,
            "destination": self.destination,
            "quantity": self.quantity,
            "status": self.status,
            "ship_date": self.ship_date.isoformat() if self.ship_date else None,
            "eta_date": self.eta_date.isoformat() if self.eta_date else None,
            "delivered_date": self.delivered_date.isoformat() if self.delivered_date else None,
            "is_delayed": self.is_delayed,
            "delay_reason": self.delay_reason,
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }


# ---------------------------------------------------------------------------
# After-Sales Service, RMAs, Repairs & Spare Parts
# ---------------------------------------------------------------------------

class ServiceTicket(db.Model):
    __tablename__ = "service_tickets"
    id = db.Column(db.Integer, primary_key=True)
    ticket_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    rma_number = db.Column(db.String(40), nullable=True, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True)
    assigned_tech_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    ticket_type = db.Column(db.String(32), default="RMA", nullable=False)  # RMA, Warranty Claim, Complaint, Technical Support
    subject = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text)
    serial_number = db.Column(db.String(80))
    return_reason_code = db.Column(db.String(40), default="RC-FUNC")
    triage_level = db.Column(db.String(32), default="Tier 2 - Hardware Lab")
    warranty_status = db.Column(db.String(32), default="In Warranty")  # In Warranty, Out of Warranty, Extended
    priority = db.Column(db.String(20), default="High")
    status = db.Column(db.String(32), default="Open", nullable=False, index=True)  # Open, Triage, Received, In Repair, Testing, Shipped Back, Closed
    return_tracking = db.Column(db.String(80), nullable=True)
    eol_notice = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = db.relationship("Customer")
    product = db.relationship("Product")
    project = db.relationship("Project")
    assigned_tech = db.relationship("User", foreign_keys=[assigned_tech_id])
    repairs = db.relationship("RepairRecord", back_populates="service_ticket", cascade="all, delete-orphan")

    def to_dict(self, include_repairs=False):
        data = {
            "id": self.id,
            "ticket_number": self.ticket_number,
            "rma_number": self.rma_number,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "product_id": self.product_id,
            "product_name": self.product.name if self.product else None,
            "product_sku": self.product.sku if self.product else None,
            "project_id": self.project_id,
            "assigned_tech_id": self.assigned_tech_id,
            "assigned_tech_name": self.assigned_tech.full_name if self.assigned_tech else None,
            "ticket_type": self.ticket_type,
            "subject": self.subject,
            "description": self.description,
            "serial_number": self.serial_number,
            "return_reason_code": self.return_reason_code,
            "triage_level": self.triage_level,
            "warranty_status": self.warranty_status,
            "priority": self.priority,
            "status": self.status,
            "return_tracking": self.return_tracking,
            "eol_notice": self.eol_notice,
            "repair_count": len(self.repairs),
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }
        if include_repairs:
            data["repairs"] = [r.to_dict() for r in self.repairs]
        return data


class RepairRecord(db.Model):
    __tablename__ = "repair_records"
    id = db.Column(db.Integer, primary_key=True)
    service_ticket_id = db.Column(db.Integer, db.ForeignKey("service_tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    technician_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    diagnostics = db.Column(db.Text)
    repair_actions = db.Column(db.Text)
    spare_parts_used = db.Column(db.String(255))
    final_test_result = db.Column(db.String(32), default="Pending")  # Pending, Passed, Failed
    labor_hours = db.Column(db.Float, default=0.0)
    status = db.Column(db.String(32), default="In Progress")
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    service_ticket = db.relationship("ServiceTicket", back_populates="repairs")
    technician = db.relationship("User", foreign_keys=[technician_id])

    def to_dict(self):
        return {
            "id": self.id,
            "service_ticket_id": self.service_ticket_id,
            "ticket_number": self.service_ticket.ticket_number if self.service_ticket else None,
            "customer_id": self.customer_id,
            "technician_name": self.technician.full_name if self.technician else None,
            "diagnostics": self.diagnostics,
            "repair_actions": self.repair_actions,
            "spare_parts_used": self.spare_parts_used,
            "final_test_result": self.final_test_result,
            "labor_hours": self.labor_hours,
            "status": self.status,
            "completed_at": iso(self.completed_at),
            "created_at": iso(self.created_at),
        }


class SparePart(db.Model):
    __tablename__ = "spare_parts"
    id = db.Column(db.Integer, primary_key=True)
    part_number = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False)
    compatible_sku = db.Column(db.String(120))
    cross_reference = db.Column(db.String(120))
    stock_qty = db.Column(db.Integer, default=0)
    reorder_point = db.Column(db.Integer, default=10)
    unit_price = db.Column(db.Float, default=0.0)
    lifecycle_status = db.Column(db.String(24), default="Active")  # Active, Last Time Buy, EOL

    def to_dict(self):
        return {
            "id": self.id,
            "part_number": self.part_number,
            "name": self.name,
            "compatible_sku": self.compatible_sku,
            "cross_reference": self.cross_reference,
            "stock_qty": self.stock_qty,
            "reorder_point": self.reorder_point,
            "unit_price": self.unit_price,
            "lifecycle_status": self.lifecycle_status,
        }


# ---------------------------------------------------------------------------
# Collaboration, Attachments, Notifications, Exports, Search, KB, Audit
# ---------------------------------------------------------------------------

class Comment(db.Model):
    __tablename__ = "comments"
    id = db.Column(db.Integer, primary_key=True)
    entity_type = db.Column(db.String(48), nullable=False, index=True)  # project, eco, npi, production, ncr, shipment, ticket
    entity_id = db.Column(db.Integer, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=True, index=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    visibility = db.Column(db.String(24), default="customer_visible", nullable=False, index=True)  # customer_visible, internal_only
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    author = db.relationship("User", foreign_keys=[author_id])

    def to_dict(self):
        return {
            "id": self.id,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "customer_id": self.customer_id,
            "author_id": self.author_id,
            "author_name": self.author.full_name if self.author else "Unknown",
            "author_portal": self.author.portal_type if self.author else None,
            "author_department": self.author.department if self.author else None,
            "visibility": self.visibility,
            "body": self.body,
            "created_at": iso(self.created_at),
        }


class Attachment(db.Model):
    __tablename__ = "attachments"
    id = db.Column(db.Integer, primary_key=True)
    entity_type = db.Column(db.String(48), nullable=False, index=True)
    entity_id = db.Column(db.Integer, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=True, index=True)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    content_type = db.Column(db.String(120))
    file_size = db.Column(db.Integer, default=0)
    version = db.Column(db.String(20), default="v1.0")
    doc_category = db.Column(db.String(64), default="General")
    visibility = db.Column(db.String(24), default="customer_visible", nullable=False, index=True)  # customer_visible, internal_only
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    uploaded_by = db.relationship("User", foreign_keys=[uploaded_by_id])

    def to_dict(self):
        return {
            "id": self.id,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "customer_id": self.customer_id,
            "uploaded_by_name": self.uploaded_by.full_name if self.uploaded_by else "System",
            "filename": self.filename,
            "content_type": self.content_type,
            "file_size": self.file_size,
            "version": self.version,
            "doc_category": self.doc_category,
            "visibility": self.visibility,
            "created_at": iso(self.created_at),
        }


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=True, index=True)
    category = db.Column(db.String(48), nullable=False, index=True)
    priority = db.Column(db.String(20), default="Medium")  # Low, Medium, High, Critical
    title = db.Column(db.String(180), nullable=False)
    message = db.Column(db.Text, nullable=False)
    entity_type = db.Column(db.String(48), nullable=True)
    entity_id = db.Column(db.Integer, nullable=True)
    link_path = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, default=False, nullable=False, index=True)
    is_customer_safe = db.Column(db.Boolean, default=True, nullable=False)
    email_status = db.Column(db.String(32), default="Queued")  # Queued, Disabled, Sent
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "customer_id": self.customer_id,
            "category": self.category,
            "priority": self.priority,
            "title": self.title,
            "message": self.message,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "link_path": self.link_path,
            "is_read": self.is_read,
            "is_customer_safe": self.is_customer_safe,
            "email_status": self.email_status,
            "created_at": iso(self.created_at),
        }


class NotificationPreference(db.Model):
    __tablename__ = "notification_preferences"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    email_enabled = db.Column(db.Boolean, default=False)
    muted_categories = db.Column(db.JSON, default=list)
    min_priority = db.Column(db.String(20), default="Low")

    def to_dict(self):
        return {
            "email_enabled": self.email_enabled,
            "muted_categories": self.muted_categories or [],
            "min_priority": self.min_priority,
        }


class ExportPackage(db.Model):
    __tablename__ = "export_packages"
    id = db.Column(db.Integer, primary_key=True)
    job_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    requested_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=True, index=True)
    package_type = db.Column(db.String(48), nullable=False)  # customer_project, quality, production, after_sales, custom
    title = db.Column(db.String(180), nullable=False)
    selected_items = db.Column(db.JSON, default=dict)
    status = db.Column(db.String(32), default="Queued", nullable=False)  # Queued, Processing, Ready, Failed
    progress_pct = db.Column(db.Integer, default=0)
    zip_filename = db.Column(db.String(255), nullable=True)
    file_size = db.Column(db.Integer, default=0)
    included_count = db.Column(db.Integer, default=0)
    excluded_restricted_count = db.Column(db.Integer, default=0)
    error_message = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    requested_by = db.relationship("User", foreign_keys=[requested_by_id])
    customer = db.relationship("Customer")

    def to_dict(self):
        return {
            "id": self.id,
            "job_code": self.job_code,
            "requested_by_id": self.requested_by_id,
            "requested_by_name": self.requested_by.full_name if self.requested_by else None,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else "Authorized Multi-Customer",
            "package_type": self.package_type,
            "title": self.title,
            "selected_items": self.selected_items or {},
            "status": self.status,
            "progress_pct": self.progress_pct,
            "file_size": self.file_size,
            "included_count": self.included_count,
            "excluded_restricted_count": self.excluded_restricted_count,
            "error_message": self.error_message,
            "created_at": iso(self.created_at),
            "completed_at": iso(self.completed_at),
        }


class SavedSearch(db.Model):
    __tablename__ = "saved_searches"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    query_text = db.Column(db.String(255), default="")
    filters = db.Column(db.JSON, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "query_text": self.query_text,
            "filters": self.filters or {},
            "created_at": iso(self.created_at),
        }


class SearchHistory(db.Model):
    __tablename__ = "search_history"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    query_text = db.Column(db.String(255), nullable=False)
    filters = db.Column(db.JSON, default=dict)
    result_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "query_text": self.query_text,
            "filters": self.filters or {},
            "result_count": self.result_count,
            "created_at": iso(self.created_at),
        }


class KnowledgeArticle(db.Model):
    __tablename__ = "knowledge_articles"
    id = db.Column(db.Integer, primary_key=True)
    article_code = db.Column(db.String(40), unique=True, nullable=False)
    title = db.Column(db.String(180), nullable=False, index=True)
    category = db.Column(db.String(64), default="Process")  # Process, Training, FAQ, Engineering, Quality
    summary = db.Column(db.String(255))
    content = db.Column(db.Text, nullable=False)
    version = db.Column(db.String(20), default="v1.0")
    visibility = db.Column(db.String(24), default="customer_visible", nullable=False)  # customer_visible, internal_only
    author_name = db.Column(db.String(120))
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "article_code": self.article_code,
            "title": self.title,
            "category": self.category,
            "summary": self.summary,
            "content": self.content,
            "version": self.version,
            "visibility": self.visibility,
            "author_name": self.author_name,
            "updated_at": iso(self.updated_at),
        }


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=True, index=True)
    entity_type = db.Column(db.String(64), nullable=False, index=True)
    entity_id = db.Column(db.String(64), nullable=True, index=True)
    action = db.Column(db.String(64), nullable=False, index=True)  # CREATE, UPDATE, DELETE, APPROVE, REJECT, DOWNLOAD, EXPORT, LOGIN, PERMISSION_CHANGE
    summary = db.Column(db.String(255))
    previous_values = db.Column(db.JSON, nullable=True)
    new_values = db.Column(db.JSON, nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    user = db.relationship("User", foreign_keys=[user_id])
    customer = db.relationship("Customer", foreign_keys=[customer_id])

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "user_name": self.user.full_name if self.user else "System",
            "user_portal": self.user.portal_type if self.user else None,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "action": self.action,
            "summary": self.summary,
            "previous_values": self.previous_values,
            "new_values": self.new_values,
            "ip_address": self.ip_address,
            "created_at": iso(self.created_at),
        }
