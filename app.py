"""DealMind Flask application factory and entry point."""

import os
from flask import Flask, jsonify

from config import Config
from backend.assistant_service import AssistantService
from backend.db import close_db, init_db
from backend.groq_service import GroqService
from backend.hindsight_service import HindsightService
from backend.routes.assistant_routes import assistant_bp
from backend.routes.auth_routes import auth_bp
from backend.routes.customer_routes import customers_bp
from backend.routes.dashboard_routes import dashboard_bp
from backend.routes.deal_routes import deals_bp
from backend.routes.followup_routes import followups_bp
from backend.routes.memory_routes import memory_bp
from backend.routes.page_routes import pages_bp
from backend.routes.settings_routes import settings_bp
from scripts.seed_data import ensure_demo_account, seed_demo_data_for_user


def create_app(test_config: dict | None = None, hindsight_service=None, groq_service=None) -> Flask:
    """Create and configure the DealMind Flask application."""
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    init_db(app.config["DATABASE_PATH"])

    hs = hindsight_service or HindsightService(
        base_url=app.config["HINDSIGHT_BASE_URL"],
        api_key=app.config["HINDSIGHT_API_KEY"],
        timeout=app.config["HINDSIGHT_TIMEOUT"],
        db_path=app.config["DATABASE_PATH"],
    )
    groq = groq_service or GroqService(
        api_key=app.config["GROQ_API_KEY"],
        model=app.config["GROQ_MODEL"],
        timeout=app.config["GROQ_TIMEOUT"],
    )
    assistant = AssistantService(hindsight_service=hs, groq_service=groq)

    app.extensions["hindsight"] = hs
    app.extensions["groq"] = groq
    app.extensions["assistant"] = assistant

    app.teardown_appcontext(close_db)

    # Register blueprints
    app.register_blueprint(pages_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(customers_bp)
    app.register_blueprint(deals_bp)
    app.register_blueprint(assistant_bp)
    app.register_blueprint(memory_bp)
    app.register_blueprint(followups_bp)
    app.register_blueprint(settings_bp)

    @app.errorhandler(404)
    def not_found(_err):
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(500)
    def internal_error(_err):
        return jsonify({"error": "Internal server error."}), 500

    # Ensure demo user exists on first launch (only in non-testing mode)
    if not app.config.get("TESTING"):
        demo_id = ensure_demo_account(app.config["DATABASE_PATH"])
        seed_demo_data_for_user(
            user_id=demo_id,
            db_path=app.config["DATABASE_PATH"],
            hindsight_service=hs if hs.is_configured() else None,
        )

    return app


if __name__ == "__main__":
    application = create_app()
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    application.run(host="0.0.0.0", port=port, debug=debug)
