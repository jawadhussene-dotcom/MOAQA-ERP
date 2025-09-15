import os
import sys

# Ensure the app's directory is on the Python path
APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

# Optionally ensure instance/uploads exist (writable on cPanel)
os.makedirs(os.path.join(APP_DIR, "instance"), exist_ok=True)
os.makedirs(os.path.join(APP_DIR, "uploads"), exist_ok=True)

# Expose the WSGI callable as "application" for Passenger
from app import app as application  # noqa: E402

# You can set defaults for environment variables here if desired, e.g.:
# os.environ.setdefault("DATABASE_URL", "sqlite:///instance/moaqa.db")


