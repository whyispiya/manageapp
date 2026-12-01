import mysql.connector
from mysql.connector import Error
from flask import current_app, g

def get_db():
    """One MySQL connection per request."""
    if "db" not in g:
        cfg = current_app.config
        g.db = mysql.connector.connect(
            host=cfg["MYSQL_HOST"],
            port=cfg["MYSQL_PORT"],
            user=cfg["MYSQL_USER"],
            password=cfg["MYSQL_PASSWORD"],
            database=cfg["MYSQL_DATABASE"],
            charset="utf8mb4",
            use_unicode=True,
        )
    return g.db

def close_db(_error=None):
    conn = g.pop("db", None)
    if conn is not None and conn.is_connected():
        conn.close()

def query(sql, params=(), one=False):
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(sql, params)
        result = cur.fetchone() if one else cur.fetchall()
        return result
    finally:
        cur.close()

def execute(sql, params=()):
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(sql, params)
        conn.commit()
        return cur.lastrowid, cur.rowcount
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()

def column_exists(table, column):
    row = query(
        """SELECT COUNT(*) AS n FROM information_schema.COLUMNS
           WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND COLUMN_NAME=%s""",
        (current_app.config["MYSQL_DATABASE"], table, column), one=True
    )
    return bool(row and row["n"])

def index_exists(table, index_name):
    row = query(
        """SELECT COUNT(*) AS n FROM information_schema.STATISTICS
           WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND INDEX_NAME=%s""",
        (current_app.config["MYSQL_DATABASE"], table, index_name), one=True
    )
    return bool(row and row["n"])

def migrate_database():
    """
    Safe, additive migration for the schema shipped with the previous app.
    Existing rows and columns are not dropped or rewritten.
    """
    # Create original tables only when absent.
    execute("""CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
    execute("""CREATE TABLE IF NOT EXISTS personal_data (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(100) NOT NULL,
        gender VARCHAR(20),
        address TEXT,
        birth_date DATE NULL,
        phone VARCHAR(30),
        photo VARCHAR(255)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")

    # Older schema used VARCHAR(64), sufficient for SHA-256 but not modern hashes.
    execute("ALTER TABLE users MODIFY password_hash VARCHAR(255) NOT NULL")
    if not column_exists("users", "email"):
        execute("ALTER TABLE users ADD COLUMN email VARCHAR(120) NULL")
    if not index_exists("users", "uq_users_email"):
        execute("ALTER TABLE users ADD UNIQUE INDEX uq_users_email (email)")
    if not column_exists("personal_data", "user_id"):
        execute("ALTER TABLE personal_data ADD COLUMN user_id INT NULL")
    # Deliberately no FK: legacy personal records may not belong to a user.
