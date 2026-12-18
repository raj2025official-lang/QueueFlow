from flask import Flask, render_template, jsonify, request, redirect, url_for, session, abort
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import secrets
import os
import hmac
import sqlite3
from database import init_db, DB_PATH

app = Flask(__name__)
app.secret_key = os.environ.get("QUEUEFLOW_SECRET") or secrets.token_hex(32)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

ADMIN_USERNAME = "admin"

ADMIN_PASSWORD_HASH = generate_password_hash(
    os.environ.get("QUEUEFLOW_ADMIN_PASSWORD") or secrets.token_urlsafe(32)
)
init_db()

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/generate", methods=["POST"])
def generate_token():
    conn = get_db()
    conn.execute("BEGIN IMMEDIATE")

    last = conn.execute(
        "SELECT MAX(id) FROM tokens"
    ).fetchone()[0]

    number = (last or 0) + 1
    token = f"Q{number:03d}"

    conn.execute(
        "INSERT INTO tokens (token_number) VALUES (?)",
        (token,)
    )

    conn.commit()
    conn.close()

    return jsonify({"token": token})

@app.route("/next", methods=["POST"])
def next_token():
    conn = get_db()
    conn.execute("BEGIN IMMEDIATE")

    token = conn.execute(
        "SELECT * FROM tokens WHERE status = 'Waiting' ORDER BY id LIMIT 1"
    ).fetchone()

    if token is None:
        conn.close()
        return jsonify({"message": "No customers waiting."})

    conn.execute(
        "UPDATE tokens SET status = 'Completed' WHERE status = 'Serving'"
    )

    conn.execute(
        "UPDATE tokens SET status = 'Serving' WHERE id = ?",
        (token["id"],)
    )

    conn.commit()
    conn.close()

    return jsonify({"token": token["token_number"]})

@app.route("/status")
def status():
    conn = get_db()

    waiting = conn.execute(
        "SELECT COUNT(*) FROM tokens WHERE status = 'Waiting'"
    ).fetchone()[0]

    serving = conn.execute(
        "SELECT token_number FROM tokens WHERE status = 'Serving' LIMIT 1"
    ).fetchone()

    conn.close()

    return jsonify({
        "waiting": waiting,
        "serving": serving["token_number"] if serving else "--",
        "wait_time": waiting * 5
    })
@app.route("/history")
def history():
    conn = get_db()

    tokens = conn.execute(
        "SELECT * FROM tokens ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return jsonify([dict(token) for token in tokens])
@app.route("/complete", methods=["POST"])
def complete_token():
    conn = get_db()

    result = conn.execute(
        "UPDATE tokens SET status = 'Completed' WHERE status = 'Serving'"
    )

    conn.commit()
    count = result.rowcount
    conn.close()

    if count == 0:
        return jsonify({"message": "No active customer."})

    return jsonify({"message": "Service completed successfully."})
@app.route("/statistics")
def statistics():
    conn = get_db()

    total = conn.execute(
        "SELECT COUNT(*) FROM tokens"
    ).fetchone()[0]

    completed = conn.execute(
        "SELECT COUNT(*) FROM tokens WHERE status = 'Completed'"
    ).fetchone()[0]

    conn.close()

    rate = round(completed / total * 100, 1) if total else 0

    return jsonify({
        "total": total,
        "completed": completed,
        "rate": rate
    })
@app.route("/cancel/<int:token_id>", methods=["POST"])
def cancel_token(token_id):
    conn = get_db()

    result = conn.execute(
        "UPDATE tokens SET status = 'Cancelled' WHERE id = ? AND status = 'Waiting'",
        (token_id,)
    )

    conn.commit()
    count = result.rowcount
    conn.close()

    if count == 0:
        return jsonify({"message": "Token cannot be cancelled."}), 400

    return jsonify({"message": "Token cancelled successfully."})
@app.before_request
def protect_admin_operations():
    protected_routes = [
        "next_token",
        "complete_token",
        "cancel_token",
        "history",
        "statistics"
    ]

    if request.endpoint in protected_routes:

        if not session.get("admin"):
            return jsonify({
                "message": "Unauthorized access"
            }), 401

        if request.method == "POST":

            submitted_token = request.headers.get(
                "X-CSRF-Token", ""
            )

            saved_token = session.get("csrf_token", "")

            if not saved_token or not hmac.compare_digest(
                submitted_token, saved_token
            ):
                return jsonify({
                    "message": "Invalid security token"
                }), 403

    protected_routes = [
        "next_token",
        "complete_token",
        "cancel_token",
        "history",
        "statistics"
    ]

    if request.endpoint in protected_routes:
        if not session.get("admin"):
            return jsonify({
                "message": "Unauthorized access"
            }), 401
@app.route("/admin")
def admin():
    if not session.get("admin"):
        return redirect(url_for("login"))

    return render_template("admin.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None

    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)

    if request.method == "POST":
        submitted_token = request.form.get("csrf_token", "")

        if not hmac.compare_digest(
            submitted_token, session["csrf_token"]
        ):
            abort(400)

        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if username == ADMIN_USERNAME and check_password_hash(
            ADMIN_PASSWORD_HASH, password
        ):
            session.clear()
            session["admin"] = True
            session["csrf_token"] = secrets.token_hex(32)

            return redirect(url_for("admin"))

        error = "Invalid username or password."

    return render_template(
        "login.html",
        error=error,
        csrf_token=session["csrf_token"]
    )
@app.route("/logout", methods=["POST"])
def logout():
    submitted_token = request.form.get("csrf_token", "")
    saved_token = session.get("csrf_token", "")

    if not saved_token or not hmac.compare_digest(
        submitted_token, saved_token
    ):
        abort(400)

    session.clear()
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(debug=True)