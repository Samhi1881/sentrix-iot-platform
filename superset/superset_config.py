import os

import pymysql

pymysql.install_as_MySQLdb()  # Superset expects the MySQLdb module for MySQL

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
SQLALCHEMY_DATABASE_URI = "sqlite:////app/superset_home/superset.db"


def FLASK_APP_MUTATOR(app):
    from sentrix_api import bp
    app.register_blueprint(bp)
