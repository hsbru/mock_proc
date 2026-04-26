from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message_category = 'warning'


def create_app(config_name='default'):
    app = Flask(__name__)

    from config import config as app_config
    app.config.from_object(app_config[config_name])

    db.init_app(app)
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        from app.models.user import User
        return User.query.get(int(user_id))

    from app.routes.auth import bp as auth_bp
    from app.routes.workflow import bp as workflow_bp
    from app.routes.process import bp as process_bp
    from app.routes.engagement import bp as engagement_bp
    from app.routes.user_mgmt import bp as user_mgmt_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(workflow_bp)
    app.register_blueprint(process_bp)
    app.register_blueprint(engagement_bp)
    app.register_blueprint(user_mgmt_bp)

    with app.app_context():
        import app.models.domain as _d  # noqa: F401
        import app.models.process as _p  # noqa: F401
        import app.models.user as _u  # noqa: F401
        db.create_all()
        _migrate_sqlite()
        _seed_admin()

    return app


def _migrate_sqlite():
    """Add columns introduced after the initial schema (SQLite-safe)."""
    with db.engine.connect() as conn:
        for stmt in [
            'ALTER TABLE workflows ADD COLUMN object_type VARCHAR(50)',
            'ALTER TABLE edges ADD COLUMN state_updates TEXT',
            'ALTER TABLE steps ADD COLUMN impl_type VARCHAR(20)',
            'ALTER TABLE steps ADD COLUMN entity_type VARCHAR(50)',
            'ALTER TABLE engagements ADD COLUMN reference VARCHAR(255)',
            'ALTER TABLE tasks ADD COLUMN uis TEXT',
            'ALTER TABLE steps ADD COLUMN ui_name VARCHAR(100)',
            'ALTER TABLE engagements ADD COLUMN note TEXT',
            'ALTER TABLE tasks ADD COLUMN assigned_to_id INTEGER REFERENCES users(id)',
            'ALTER TABLE tasks ADD COLUMN token VARCHAR(64)',
            'ALTER TABLE tasks ADD COLUMN process_token VARCHAR(64)',
            'ALTER TABLE tasks ADD COLUMN ready_at DATETIME',
            'ALTER TABLE engagements ADD COLUMN last_process_token VARCHAR(256)',
            'ALTER TABLE sleep_studies ADD COLUMN last_process_token VARCHAR(256)',
        ]:
            try:
                conn.execute(db.text(stmt))
                conn.commit()
            except Exception:
                pass  # column already exists


def _seed_admin():
    """Create a default admin account if no users exist yet."""
    from app.models.user import User
    if User.query.count() == 0:
        admin = User(username='admin', role=User.ROLE_ADMIN)
        admin.set_password('admin')
        db.session.add(admin)
        db.session.commit()
