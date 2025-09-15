import os
import logging
from flask import Flask
from flask_login import LoginManager
from flask_mail import Mail
from werkzeug.middleware.proxy_fix import ProxyFix

# Configure logging
logging.basicConfig(level=logging.DEBUG)

# Import db from models to avoid circular imports
from models import db
login_manager = LoginManager()
mail = Mail()

# Create the app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "dev-secret-key-change-in-production")
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# Configure the database
# Use an absolute path to avoid issues with spaces in directory names
import tempfile
_db_path = os.path.join(tempfile.gettempdir(), "moaqa.db")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", f"sqlite:///{_db_path}")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}

# Mail configuration
app.config['MAIL_SERVER'] = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
app.config['MAIL_PORT'] = int(os.environ.get('MAIL_PORT', '587'))
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD')
app.config['MAIL_DEFAULT_SENDER'] = os.environ.get('MAIL_DEFAULT_SENDER', 'noreply@moaqa.com')

# File upload configuration
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Initialize extensions
db.init_app(app)
login_manager.init_app(app)
mail.init_app(app)

login_manager.login_view = 'auth.jobseeker_login'
login_manager.login_message = 'Please log in to access this page.'

@login_manager.user_loader
def load_user(user_id):
    from models import User
    return User.query.get(int(user_id))

# Create upload directory
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Import and register blueprints
from routes import main_bp
from auth import auth_bp

app.register_blueprint(main_bp)
app.register_blueprint(auth_bp)

# Try to initialize database, but don't fail if it doesn't work
try:
    with app.app_context():
        # Import models to ensure tables are created
        import models
        db.create_all()
        
        # Lightweight SQLite migration: add avatar columns if missing
        try:
            from sqlalchemy import text
            def add_column_if_missing(table_name, column_name, column_type_sql):
                info = db.session.execute(text(f"PRAGMA table_info({table_name})")).all()
                existing_cols = [row[1] for row in info]
                if column_name not in existing_cols:
                    db.session.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type_sql}"))
                    db.session.commit()
            add_column_if_missing('job_seeker_profile', 'avatar_filename', 'VARCHAR(255)')
            add_column_if_missing('job_seeker_profile', 'avatar_path', 'VARCHAR(500)')
        except Exception as e:
            logging.warning(f"Schema migration check failed: {e}")
        
        # Create default superadmin if not exists
        from models import User
        from werkzeug.security import generate_password_hash
        
        superadmin = User.query.filter_by(email='admin@moaqa.com').first()
        if not superadmin:
            superadmin = User(
                username='superadmin',
                email='admin@moaqa.com',
                password_hash=generate_password_hash('admin123'),
                user_type='superadmin',
                active=True
            )
            db.session.add(superadmin)
            db.session.commit()
            logging.info("Default superadmin created: admin@moaqa.com / admin123")
except Exception as e:
    logging.error(f"Database initialization failed: {e}")
    logging.warning("Application will start without database functionality")
