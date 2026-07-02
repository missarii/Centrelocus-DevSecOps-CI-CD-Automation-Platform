from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from dotenv import load_dotenv
from .config import Config
from .models import db

def create_app(config_class=Config):
    load_dotenv()
    app = Flask(__name__)
    app.config.from_object(config_class)
    CORS(app)
    JWTManager(app)
    db.init_app(app)
    from .routes import api
    app.register_blueprint(api)
    @app.get("/health")
    def health(): return jsonify({"status": "ok", "service": "securedevops"})
    with app.app_context():
        # Take an advisory lock so that parallel workers (gunicorn) do not
        # race on table creation. The lock is released on commit/rollback
        # or when the connection closes. SQLite ignores this (no-op path).
        try:
            from sqlalchemy import text
            db.session.execute(text("SELECT pg_advisory_xact_lock(424242)"))
            db.session.commit()
        except Exception:
            db.session.rollback()
        db.create_all()
        # Create the first users on an empty database. Seeding is a no-op
        # when users already exist. Set SEED_DEMO=0/false for a clean install.
        from .seed import seed
        seed()
    return app
