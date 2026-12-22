"""Security-officer authentication and browser-scoped visitor status."""
import functools
import os
import re
import secrets
import time
from datetime import timedelta

import click
from flask import abort, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db_connection

DUMMY_HASH = generate_password_hash(secrets.token_urlsafe(32))
OFFICER_LIFETIME = 8 * 60 * 60
ATTEMPT_WINDOW = 10 * 60


def csrf_token():
    if "security_csrf" not in session:
        session["security_csrf"] = secrets.token_urlsafe(32)
    return session["security_csrf"]


def require_csrf():
    expected = session.get("security_csrf", "")
    received = request.form.get("csrf_token", "")
    if not expected or not secrets.compare_digest(expected.encode(), received.encode()):
        abort(400, "Invalid security form token. Refresh the page and try again.")


def current_officer():
    officer_id = session.get("officer_id")
    if not officer_id:
        return None
    if time.time() - session.get("officer_login_at", 0) > OFFICER_LIFETIME:
        return None
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT id, username FROM security_officers WHERE id = ? AND active = 1",
            (officer_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def officer_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not current_officer():
            if request.method == "GET":
                return redirect(url_for("security_login"))
            abort(403, "Security officer login required.")
        if request.method == "POST":
            require_csrf()
        return view(*args, **kwargs)
    return wrapped


def remember_visitor(pass_code):
    # Flask signs the session cookie; pass codes alone do not authorize access.
    passes = [code for code in session.get("visitor_passes", []) if code != pass_code]
    session["visitor_passes"] = (passes + [pass_code])[-20:]


def own_visitor(pass_code):
    if pass_code not in session.get("visitor_passes", []):
        abort(404)
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT pass_code, status, department, language, host_name, purpose FROM visitors WHERE pass_code = ?",
            (pass_code,),
        ).fetchone()
        if row is None:
            abort(404)
        return dict(row)
    finally:
        conn.close()


def configure_security(app):
    key = os.environ.get("CAMPUSCONNECT_SECRET_KEY", "")
    secure_cookie = os.environ.get("CAMPUSCONNECT_SECURE_COOKIE", "0") == "1"
    if key and (len(key) < 32 or key == "campusconnect-ai-stage1-dev-key"):
        raise RuntimeError("CAMPUSCONNECT_SECRET_KEY must be a strong, private key of at least 32 characters.")
    if secure_cookie and not key:
        raise RuntimeError("Configure CAMPUSCONNECT_SECRET_KEY before enabling HTTPS cookies.")
    app.config.update(
        SECRET_KEY=key or secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=secure_cookie,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=24),
    )
    app.jinja_env.globals["security_csrf_token"] = csrf_token
    app.jinja_env.globals["current_security_officer"] = current_officer

    @app.after_request
    def private_response_headers(response):
        path = request.path
        if path.startswith(("/security", "/visitor", "/api/visitor")):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
            response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.cli.command("create-security-officer")
    def create_security_officer():
        """Create a security officer with a password entered privately at the prompt."""
        username = click.prompt("Security username").strip().lower()
        if not re.fullmatch(r"[a-z0-9_.-]{3,40}", username):
            raise click.ClickException("Use 3–40 letters, numbers, dots, underscores or hyphens.")
        password = click.prompt("Security password (at least 12 characters)", hide_input=True, confirmation_prompt=True)
        if not 12 <= len(password) <= 128:
            raise click.ClickException("Use a password between 12 and 128 characters.")
        conn = get_db_connection()
        try:
            if conn.execute("SELECT 1 FROM security_officers WHERE username = ?", (username,)).fetchone():
                raise click.ClickException("That username already exists. Choose a different username.")
            conn.execute(
                "INSERT INTO security_officers(username, password_hash) VALUES (?, ?)",
                (username, generate_password_hash(password)),
            )
            conn.commit()
        finally:
            conn.close()
        click.echo("Security officer created successfully. Use your username and private password to log in.")

    @app.route("/security/login", methods=["GET", "POST"])
    def security_login():
        if request.method == "GET":
            if current_officer():
                return redirect(url_for("security_dashboard"))
            return render_template("security_login.html")
        require_csrf()
        username = request.form.get("username", "").strip().lower()[:40]
        password = request.form.get("password", "")
        now = time.time()
        # Simple SQLite-backed per-client limit. Do not trust arbitrary forwarded headers.
        client = request.remote_addr or "unknown"
        conn = get_db_connection()
        try:
            conn.execute("DELETE FROM security_login_attempts WHERE attempted_at < ?", (now - ATTEMPT_WINDOW,))
            attempts = conn.execute(
                "SELECT COUNT(*) FROM security_login_attempts WHERE client = ? AND attempted_at >= ?",
                (client, now - ATTEMPT_WINDOW),
            ).fetchone()[0]
            if attempts >= 5:
                conn.commit()
                flash("Too many login attempts. Try again in 10 minutes.", "error")
                return render_template("security_login.html"), 429
            # Consume an attempt before doing expensive hash verification.
            conn.execute("INSERT INTO security_login_attempts(client, attempted_at) VALUES (?, ?)", (client, now))
            conn.commit()
            officer = conn.execute(
                "SELECT id, password_hash, active FROM security_officers WHERE username = ?",
                (username,),
            ).fetchone()
            valid = len(password) <= 128 and check_password_hash(
                officer["password_hash"] if officer else DUMMY_HASH, password
            )
            if not officer or not officer["active"] or not valid:
                flash("Invalid username or password.", "error")
                return render_template("security_login.html"), 401
            conn.execute("DELETE FROM security_login_attempts WHERE client = ?", (client,))
            conn.commit()
        finally:
            conn.close()
        passes = session.get("visitor_passes", [])
        session.clear()
        session["visitor_passes"] = passes
        session["officer_id"] = officer["id"]
        session["officer_login_at"] = time.time()
        csrf_token()
        flash("Security login successful.", "success")
        return redirect(url_for("security_dashboard"), code=303)

    @app.post("/security/logout")
    @officer_required
    def security_logout():
        session.clear()
        return redirect(url_for("security_login"), code=303)

    @app.get("/visitor/status/<pass_code>")
    def visitor_status_page(pass_code):
        return render_template("visitor_status.html", visitor=own_visitor(pass_code))

    @app.get("/api/visitor/status/<pass_code>")
    def visitor_status_api(pass_code):
        visitor = own_visitor(pass_code)
        # Only this pass's browser may receive its approved route.
        visitor["route_url"] = (
            url_for("visitor_route", pass_code=pass_code)
            if visitor["status"] in ("Approved", "Checked In") else None
        )
        return jsonify(visitor)
