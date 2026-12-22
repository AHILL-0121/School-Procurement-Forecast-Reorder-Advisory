from pathlib import Path
from flask import Flask, jsonify
from config import Config
from app.extensions import db, jwt, migrate, cors


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )

    # Import models so SQLAlchemy metadata is complete
    from app import models  # noqa: F401

    # Register blueprints
    from app.routes.auth import auth_bp
    from app.routes.catalogue import catalogue_bp
    from app.routes.inventory import inventory_bp
    from app.routes.procurement import procurement_bp
    from app.routes.analytics import analytics_bp

    app.register_blueprint(auth_bp, url_prefix="/api")
    app.register_blueprint(catalogue_bp, url_prefix="/api")
    app.register_blueprint(inventory_bp, url_prefix="/api")
    app.register_blueprint(procurement_bp, url_prefix="/api")
    app.register_blueprint(analytics_bp, url_prefix="/api")

    @app.route("/api/health", methods=["GET"])
    def health():
        dialect = db.engine.dialect.name
        return jsonify({
            "status": "ok",
            "service": "School Procurement Forecast & Reorder Advisory Workbench API",
            "db_dialect": dialect,
            "po_approval_threshold": app.config["PO_APPROVAL_THRESHOLD"],
        })

    @jwt.unauthorized_loader
    def _missing_jwt(err):
        return jsonify({"error": "Authentication token is required", "detail": err}), 401

    @jwt.invalid_token_loader
    def _invalid_jwt(err):
        return jsonify({"error": "Invalid authentication token", "detail": err}), 401

    @jwt.expired_token_loader
    def _expired_jwt(header, payload):
        return jsonify({"error": "Authentication token has expired"}), 401

    @app.errorhandler(413)
    def _file_too_large(e):
        return jsonify({
            "error": f"Uploaded file exceeds the maximum allowed size of {app.config['MAX_UPLOAD_SIZE_MB']} MB."
        }), 413

    @app.errorhandler(404)
    def _not_found(e):
        return jsonify({"error": "Resource not found"}), 404

    @app.errorhandler(500)
    def _server_error(e):
        db.session.rollback()
        return jsonify({"error": "Internal server error"}), 500

    return app
