import os
import sqlite3
import csv
import io
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, request, jsonify, session, redirect, url_for, render_template, make_response
from werkzeug.security import generate_password_hash, check_password_hash

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("SOLAR_DB", os.path.join(APP_DIR, "solar_tracker.db"))

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-deployment")
app.config["JSON_SORT_KEYS"] = False

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('User','Technician','Admin')),
        phone TEXT, address TEXT
    );
    CREATE TABLE IF NOT EXISTS solar_panels (
        panel_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        location TEXT NOT NULL,
        model TEXT,
        capacity_kw REAL NOT NULL DEFAULT 1.0,
        installation_date TEXT,
        status TEXT NOT NULL DEFAULT 'Active',
        FOREIGN KEY(user_id) REFERENCES users(user_id)
    );
    CREATE TABLE IF NOT EXISTS sensors (
        sensor_id INTEGER PRIMARY KEY AUTOINCREMENT,
        panel_id INTEGER NOT NULL,
        sensor_type TEXT NOT NULL,
        unit TEXT NOT NULL,
        location TEXT,
        status TEXT NOT NULL DEFAULT 'Active',
        FOREIGN KEY(panel_id) REFERENCES solar_panels(panel_id)
    );
    CREATE TABLE IF NOT EXISTS thresholds (
        threshold_id INTEGER PRIMARY KEY AUTOINCREMENT,
        panel_id INTEGER NOT NULL,
        metric TEXT NOT NULL,
        min_value REAL,
        max_value REAL,
        FOREIGN KEY(panel_id) REFERENCES solar_panels(panel_id),
        UNIQUE(panel_id, metric)
    );
    CREATE TABLE IF NOT EXISTS energy_data (
        data_id INTEGER PRIMARY KEY AUTOINCREMENT,
        panel_id INTEGER NOT NULL,
        sensor_id INTEGER,
        timestamp TEXT NOT NULL,
        voltage REAL, current REAL, power REAL,
        efficiency REAL, temperature REAL,
        energy_generated REAL, energy_consumed REAL,
        battery_charge REAL,
        status TEXT DEFAULT 'Normal',
        FOREIGN KEY(panel_id) REFERENCES solar_panels(panel_id),
        FOREIGN KEY(sensor_id) REFERENCES sensors(sensor_id)
    );
    CREATE TABLE IF NOT EXISTS alerts (
        alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
        panel_id INTEGER NOT NULL,
        threshold_id INTEGER,
        message TEXT NOT NULL,
        timestamp TEXT NOT NULL,
        severity TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Open',
        FOREIGN KEY(panel_id) REFERENCES solar_panels(panel_id),
        FOREIGN KEY(threshold_id) REFERENCES thresholds(threshold_id)
    );
    CREATE TABLE IF NOT EXISTS maintenance (
        maintenance_id INTEGER PRIMARY KEY AUTOINCREMENT,
        panel_id INTEGER NOT NULL,
        technician_id INTEGER,
        scheduled_date TEXT NOT NULL,
        description TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Scheduled',
        created_at TEXT NOT NULL,
        FOREIGN KEY(panel_id) REFERENCES solar_panels(panel_id),
        FOREIGN KEY(technician_id) REFERENCES users(user_id)
    );
    CREATE TABLE IF NOT EXISTS system_settings (
        setting_id INTEGER PRIMARY KEY AUTOINCREMENT,
        setting_key TEXT NOT NULL UNIQUE,
        setting_value TEXT NOT NULL,
        description TEXT
    );
    CREATE TABLE IF NOT EXISTS reports (
        report_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        panel_id INTEGER,
        period TEXT NOT NULL,
        generated_on TEXT NOT NULL,
        data_summary TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(user_id),
        FOREIGN KEY(panel_id) REFERENCES solar_panels(panel_id)
    );
    """)
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if count == 0:
        users = [
            ("Demo User", "user@solar.test", generate_password_hash("User@123"), "User"),
            ("Demo Technician", "technician@solar.test", generate_password_hash("Tech@123"), "Technician"),
            ("Demo Admin", "admin@solar.test", generate_password_hash("Admin@123"), "Admin"),
        ]
        conn.executemany("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)", users)
        uid = conn.execute("SELECT user_id FROM users WHERE email='user@solar.test'").fetchone()[0]
        conn.execute("""INSERT INTO solar_panels(user_id,location,model,capacity_kw,installation_date)
                        VALUES(?,?,?,?,?)""",
                     (uid, "College Rooftop", "SPT-Demo-450W", 2.0, datetime.now().date().isoformat()))
        pid = conn.execute("SELECT panel_id FROM solar_panels LIMIT 1").fetchone()[0]
        conn.executemany("INSERT INTO sensors(panel_id,sensor_type,unit,location) VALUES(?,?,?,?)", [
            (pid, "Voltage", "V", "Panel output"),
            (pid, "Current", "A", "Panel output"),
            (pid, "Temperature", "°C", "Panel surface"),
            (pid, "Battery", "%", "Battery bank"),
        ])
        conn.executemany("INSERT INTO thresholds(panel_id,metric,min_value,max_value) VALUES(?,?,?,?)", [
            (pid, "voltage", 0, 60),
            (pid, "current", 0, 20),
            (pid, "temperature", 0, 75),
            (pid, "battery_charge", 20, 100),
        ])
        conn.execute("INSERT INTO system_settings(setting_key,setting_value,description) VALUES(?,?,?)",
                     ("alert_temperature_c", "75", "Temperature alert threshold in Celsius"))
        # Demo readings: clearly labelled sample data
        for i in range(7):
            ts = (datetime.now() - timedelta(days=6-i)).isoformat(timespec="seconds")
            voltage, current, temp, battery = 36 + i * 0.2, 5.1 + i * 0.1, 38 + i, 82 - i
            power = voltage * current
            conn.execute("""INSERT INTO energy_data(panel_id,timestamp,voltage,current,power,efficiency,
                          temperature,energy_generated,energy_consumed,battery_charge,status)
                          VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                         (pid, ts, voltage, current, power, 18.5, temp, 8.2+i*0.3, 5.1+i*0.2, battery, "Normal"))
    conn.commit()
    conn.close()

def current_user():
    if "user_id" not in session:
        return None
    conn = db()
    user = conn.execute("SELECT user_id,name,email,role FROM users WHERE user_id=?",
                        (session["user_id"],)).fetchone()
    conn.close()
    return user

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            user = current_user()
            if user["role"] not in roles:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "You do not have permission for this action"}), 403
                return "Forbidden", 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator

def owned_panel(conn, panel_id, user):
    panel = conn.execute("SELECT * FROM solar_panels WHERE panel_id=?", (panel_id,)).fetchone()
    if not panel:
        return None
    if user["role"] == "User" and panel["user_id"] != user["user_id"]:
        return None
    return panel

def evaluate_reading(conn, panel_id, metric, value):
    row = conn.execute("SELECT * FROM thresholds WHERE panel_id=? AND metric=?",
                       (panel_id, metric)).fetchone()
    if not row:
        return
    problem = None
    if row["min_value"] is not None and value < row["min_value"]:
        problem = f"{metric} is below minimum ({value} < {row['min_value']})"
    elif row["max_value"] is not None and value > row["max_value"]:
        problem = f"{metric} is above maximum ({value} > {row['max_value']})"
    if problem:
        severity = "Critical" if metric in ("temperature", "voltage") else "Warning"
        conn.execute("""INSERT INTO alerts(panel_id,threshold_id,message,timestamp,severity,status)
                        VALUES(?,?,?,?,?,'Open')""",
                     (panel_id, row["threshold_id"], problem, datetime.now().isoformat(timespec="seconds"), severity))

@app.route("/")
def home():
    if current_user():
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = db()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["user_id"]
            return redirect(url_for("dashboard"))
        error = "Invalid email or password."
    return render_template("login.html", error=error)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    conn = db()
    if user["role"] == "User":
        panels = conn.execute("SELECT * FROM solar_panels WHERE user_id=?", (user["user_id"],)).fetchall()
    else:
        panels = conn.execute("SELECT * FROM solar_panels ORDER BY panel_id").fetchall()
    panel_ids = [p["panel_id"] for p in panels]
    readings, alerts, tasks = [], [], []
    if panel_ids:
        marks = ",".join("?" for _ in panel_ids)
        readings = conn.execute(f"SELECT * FROM energy_data WHERE panel_id IN ({marks}) ORDER BY timestamp DESC LIMIT 20", panel_ids).fetchall()
        alerts = conn.execute(f"SELECT a.*,p.location FROM alerts a JOIN solar_panels p ON p.panel_id=a.panel_id WHERE a.panel_id IN ({marks}) ORDER BY timestamp DESC LIMIT 10", panel_ids).fetchall()
        tasks = conn.execute(f"SELECT m.*,p.location FROM maintenance m JOIN solar_panels p ON p.panel_id=m.panel_id WHERE m.panel_id IN ({marks}) ORDER BY scheduled_date DESC LIMIT 10", panel_ids).fetchall()
    conn.close()
    return render_template("dashboard.html", user=user, panels=panels, readings=readings, alerts=alerts, tasks=tasks)

@app.route("/api/panels", methods=["GET"])
@login_required
def api_panels():
    user = current_user()
    conn = db()
    if user["role"] == "User":
        rows = conn.execute("SELECT * FROM solar_panels WHERE user_id=?", (user["user_id"],)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM solar_panels ORDER BY panel_id").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route("/api/telemetry", methods=["POST"])
@login_required
def ingest_telemetry():
    user = current_user()
    data = request.get_json(silent=True) or {}
    required = ["panel_id", "voltage", "current", "temperature"]
    missing = [k for k in required if k not in data]
    if missing:
        return jsonify({"error": "Missing required fields", "fields": missing}), 400
    try:
        panel_id = int(data["panel_id"])
        voltage, current = float(data["voltage"]), float(data["current"])
        temperature = float(data["temperature"])
        energy_generated = float(data.get("energy_generated", 0))
        energy_consumed = float(data.get("energy_consumed", 0))
        battery_charge = float(data.get("battery_charge", 0))
        if not (0 <= battery_charge <= 100):
            return jsonify({"error": "battery_charge must be between 0 and 100"}), 400
    except (TypeError, ValueError):
        return jsonify({"error": "Telemetry values must be numeric"}), 400
    conn = db()
    panel = owned_panel(conn, panel_id, user)
    if not panel:
        conn.close()
        return jsonify({"error": "Panel not found or access denied"}), 404
    power = voltage * current
    efficiency = (power / (panel["capacity_kw"] * 1000) * 100) if panel["capacity_kw"] else 0
    timestamp = data.get("timestamp") or datetime.now().isoformat(timespec="seconds")
    conn.execute("""INSERT INTO energy_data(panel_id,timestamp,voltage,current,power,efficiency,
                  temperature,energy_generated,energy_consumed,battery_charge,status)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                 (panel_id, timestamp, voltage, current, power, efficiency, temperature,
                  energy_generated, energy_consumed, battery_charge, "Normal"))
    for metric, value in [("voltage", voltage), ("current", current),
                          ("temperature", temperature), ("battery_charge", battery_charge)]:
        evaluate_reading(conn, panel_id, metric, value)
    conn.commit()
    data_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.close()
    return jsonify({"message": "Telemetry stored", "data_id": data_id,
                    "calculated_power_w": round(power, 2),
                    "calculated_efficiency_percent": round(efficiency, 2)}), 201

@app.route("/api/telemetry/<int:panel_id>", methods=["GET"])
@login_required
def get_telemetry(panel_id):
    user = current_user()
    conn = db()
    if not owned_panel(conn, panel_id, user):
        conn.close()
        return jsonify({"error": "Panel not found or access denied"}), 404
    rows = conn.execute("SELECT * FROM energy_data WHERE panel_id=? ORDER BY timestamp DESC LIMIT 100",
                        (panel_id,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route("/api/alerts", methods=["GET"])
@login_required
def get_alerts():
    user = current_user()
    conn = db()
    if user["role"] == "User":
        rows = conn.execute("""SELECT a.* FROM alerts a JOIN solar_panels p ON p.panel_id=a.panel_id
                               WHERE p.user_id=? ORDER BY a.timestamp DESC""", (user["user_id"],)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM alerts ORDER BY timestamp DESC").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route("/api/alerts/<int:alert_id>/resolve", methods=["PATCH"])
@roles_required("Technician", "Admin")
def resolve_alert(alert_id):
    conn = db()
    cur = conn.execute("UPDATE alerts SET status='Resolved' WHERE alert_id=?", (alert_id,))
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        return jsonify({"error": "Alert not found"}), 404
    return jsonify({"message": "Alert resolved"})

@app.route("/api/maintenance", methods=["GET", "POST"])
@login_required
def maintenance():
    user = current_user()
    conn = db()
    if request.method == "GET":
        if user["role"] == "User":
            rows = conn.execute("""SELECT m.* FROM maintenance m JOIN solar_panels p ON p.panel_id=m.panel_id
                                   WHERE p.user_id=? ORDER BY scheduled_date""", (user["user_id"],)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM maintenance ORDER BY scheduled_date").fetchall()
        conn.close()
        return jsonify([dict(r) for r in rows])
    if user["role"] not in ("Technician", "Admin"):
        conn.close()
        return jsonify({"error": "Only technicians or admins can schedule maintenance"}), 403
    data = request.get_json(silent=True) or {}
    if not data.get("panel_id") or not data.get("scheduled_date") or not data.get("description"):
        conn.close()
        return jsonify({"error": "panel_id, scheduled_date and description are required"}), 400
    panel = conn.execute("SELECT panel_id FROM solar_panels WHERE panel_id=?", (data["panel_id"],)).fetchone()
    if not panel:
        conn.close()
        return jsonify({"error": "Panel not found"}), 404
    conn.execute("""INSERT INTO maintenance(panel_id,technician_id,scheduled_date,description,status,created_at)
                    VALUES(?,?,?,?, 'Scheduled', ?)""",
                 (data["panel_id"], user["user_id"], data["scheduled_date"], data["description"],
                  datetime.now().isoformat(timespec="seconds")))
    conn.commit()
    task_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.close()
    return jsonify({"message": "Maintenance scheduled", "maintenance_id": task_id}), 201

@app.route("/api/maintenance/<int:task_id>", methods=["PATCH"])
@roles_required("Technician", "Admin")
def update_maintenance(task_id):
    data = request.get_json(silent=True) or {}
    status = data.get("status")
    if status not in ("Scheduled", "In Progress", "Completed", "Cancelled"):
        return jsonify({"error": "Invalid status"}), 400
    conn = db()
    cur = conn.execute("UPDATE maintenance SET status=? WHERE maintenance_id=?", (status, task_id))
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        return jsonify({"error": "Maintenance task not found"}), 404
    return jsonify({"message": "Maintenance status updated"})

@app.route("/api/admin/users", methods=["GET", "POST"])
@roles_required("Admin")
def admin_users():
    conn = db()
    if request.method == "GET":
        rows = conn.execute("SELECT user_id,name,email,role,phone,address FROM users ORDER BY user_id").fetchall()
        conn.close()
        return jsonify([dict(r) for r in rows])
    data = request.get_json(silent=True) or {}
    if not all(data.get(k) for k in ("name", "email", "password", "role")):
        conn.close()
        return jsonify({"error": "name, email, password and role are required"}), 400
    if data["role"] not in ("User", "Technician", "Admin"):
        conn.close()
        return jsonify({"error": "role must be User, Technician or Admin"}), 400
    try:
        conn.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                     (data["name"], data["email"].lower(), generate_password_hash(data["password"]), data["role"]))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "Email already exists"}), 409
    conn.close()
    return jsonify({"message": "User created"}), 201

@app.route("/api/admin/thresholds/<int:panel_id>", methods=["GET", "PUT"])
@roles_required("Admin")
def admin_thresholds(panel_id):
    conn = db()
    if request.method == "GET":
        rows = conn.execute("SELECT * FROM thresholds WHERE panel_id=?", (panel_id,)).fetchall()
        conn.close()
        return jsonify([dict(r) for r in rows])
    data = request.get_json(silent=True) or {}
    if not data.get("metric"):
        conn.close()
        return jsonify({"error": "metric is required"}), 400
    conn.execute("""INSERT INTO thresholds(panel_id,metric,min_value,max_value) VALUES(?,?,?,?)
                    ON CONFLICT(panel_id,metric) DO UPDATE SET min_value=excluded.min_value,max_value=excluded.max_value""",
                 (panel_id, data["metric"], data.get("min_value"), data.get("max_value")))
    conn.commit()
    conn.close()
    return jsonify({"message": "Threshold saved"})

@app.route("/api/reports/<int:panel_id>.csv", methods=["GET"])
@login_required
def export_report(panel_id):
    user = current_user()
    conn = db()
    if not owned_panel(conn, panel_id, user):
        conn.close()
        return jsonify({"error": "Panel not found or access denied"}), 404
    rows = conn.execute("""SELECT timestamp,voltage,current,power,efficiency,temperature,
                           energy_generated,energy_consumed,battery_charge,status
                           FROM energy_data WHERE panel_id=? ORDER BY timestamp""", (panel_id,)).fetchall()
    panel = conn.execute("SELECT location FROM solar_panels WHERE panel_id=?", (panel_id,)).fetchone()
    summary = f"{len(rows)} telemetry records for {panel['location']}"
    conn.execute("INSERT INTO reports(user_id,panel_id,period,generated_on,data_summary) VALUES(?,?,?,?,?)",
                 (user["user_id"], panel_id, "All available records", datetime.now().isoformat(timespec="seconds"), summary))
    conn.commit()
    conn.close()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["timestamp","voltage_v","current_a","power_w","efficiency_percent","temperature_c",
                     "energy_generated_kwh","energy_consumed_kwh","battery_charge_percent","status"])
    for row in rows:
        writer.writerow([row[k] for k in row.keys()])
    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv"
    response.headers["Content-Disposition"] = f"attachment; filename=solar_panel_{panel_id}_report.csv"
    return response

@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "Solar Panel Performance Tracker API"})

if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=True)
