"""
HamSCI Contesting and DXing Dashboard - Application Factory

Creates and configures the Flask application with all extensions,
database connections, and route registrations.

Author: Owen Ruzanski (KD3ALD)
Organization: University of Scranton (W3USR), Frankford Radio Club
Project: HamSCI Personal Space Weather Station Dashboard Development
"""

import os

from flask import Flask
from dotenv import load_dotenv


def create_app():
    """
    Flask application factory.

    Creates and configures the Flask application with:
    - Spots database path (SQLite, from the FRC_SPOTS_DB environment variable)
    - CQ zone geographic data (loaded from GeoJSON)
    - Route blueprints (views and API)

    Returns:
        Flask: Configured Flask application instance
    """
    # Load environment variables from .env file
    load_dotenv()

    # Create Flask app
    app = Flask(__name__,
                static_folder='static',
                template_folder='templates')

    # Behind the station's nginx the app lives at /frc/.  nginx sends
    # X-Forwarded-Prefix: /frc; ProxyFix turns it into SCRIPT_NAME so that
    # url_for() makes /frc/... links.  With no proxy the header is absent and
    # the app answers at /.  The one gunicorn socket is reachable only on this
    # host, so these headers are trusted.
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_prefix=1)

    # --- Database Configuration ---
    # SQLite spots database written by frc-spot-store (or storedb/storedb.py).
    # services.spots opens it read-only, one connection per query.
    app.config['SPOTS_DB'] = os.getenv('FRC_SPOTS_DB', '/var/lib/frc/spots.db')

    # --- Receiver Configuration ---
    # Loaded from .env (see .env.example for variable names)
    app.config['RECEIVER_GRIDSQUARE'] = os.getenv('RECEIVER_GRIDSQUARE', 'FN21ni')
    app.config['RECEIVER_CALLSIGN'] = os.getenv('RECEIVER_CALLSIGN', 'Unknown')

    # --- Load CQ Zone Data ---
    from services.geo import load_cq_zones
    app.config['CQ_ZONES'] = load_cq_zones(
        os.path.join(app.static_folder, 'js', 'cqzones.geojson')
    )

    # --- Register Blueprints ---
    from routes import register_blueprints
    register_blueprints(app)

    return app
