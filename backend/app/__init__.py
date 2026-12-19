from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException
from config import Config
from app.extensions import db, jwt, cors, socketio, migrate
from app.services.realtime import register_socketio_handlers


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": "*"}},
        supports_credentials=True,
        allow_headers=["Content-Type", "Authorization"],
    )
    socketio.init_app(
        app,
        cors_allowed_origins="*",
        async_mode=app.config.get("SOCKETIO_ASYNC_MODE", "threading"),
    )
    register_socketio_handlers()

    # Register blueprints
    from app.routes.auth import auth_bp
    from app.routes.admin import admin_users_bp, admin_roles_bp
    from app.routes.dashboard import dashboard_bp, reports_bp, audit_bp
    from app.routes.customers import customers_bp
    from app.routes.projects import projects_bp, engineering_bp, npi_bp
    from app.routes.supply_chain import procurement_bp, inventory_bp, logistics_bp, shipments_bp
    from app.routes.production import production_bp, manufacturing_bp
    from app.routes.quality import quality_bp, compliance_bp
    from app.routes.service import service_bp
    from app.routes.collab import collab_bp, notifications_bp, search_bp, exports_bp

    for bp in [
        auth_bp, admin_users_bp, admin_roles_bp, dashboard_bp, reports_bp, audit_bp,
        customers_bp, projects_bp, engineering_bp, npi_bp,
        procurement_bp, inventory_bp, logistics_bp, shipments_bp,
        production_bp, manufacturing_bp, quality_bp, compliance_bp,
        service_bp, collab_bp, notifications_bp, search_bp, exports_bp,
    ]:
        app.register_blueprint(bp)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "Enterprise Lifecycle Management & Collaboration Portal"}), 200

    # JWT error handlers
    @jwt.unauthorized_loader
    def handle_missing_token(err):
        return jsonify({"error": "Authorization token missing.", "detail": err}), 401

    @jwt.invalid_token_loader
    def handle_invalid_token(err):
        return jsonify({"error": "Invalid authorization token.", "detail": err}), 401

    @jwt.expired_token_loader
    def handle_expired_token(jwt_header, jwt_payload):
        return jsonify({"error": "Session expired. Please log in again."}), 401

    @app.errorhandler(HTTPException)
    def handle_http_exception(e):
        return jsonify({"error": e.description, "code": e.code}), e.code

    @app.errorhandler(Exception)
    def handle_unexpected(e):
        app.logger.exception("Unhandled error")
        return jsonify({"error": "Internal server error."}), 500

    return app
