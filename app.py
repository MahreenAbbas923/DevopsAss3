import os
import secrets
from datetime import date

import psycopg
from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from psycopg.rows import dict_row


SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title varchar(120) NOT NULL,
    description varchar(2000) NOT NULL DEFAULT '',
    due_date date NOT NULL,
    completed boolean NOT NULL DEFAULT false
)
"""


def create_app():
    load_dotenv()
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Set DATABASE_URL in .env or in the environment.")

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_FORM_MEMORY_SIZE=32 * 1024,
    )

    def connect():
        return psycopg.connect(database_url, row_factory=dict_row, connect_timeout=10)

    with connect() as db:
        db.execute("SELECT pg_advisory_xact_lock(384274118)")
        db.execute(SCHEMA)

    @app.before_request
    def protect_forms():
        token = session.setdefault("csrf_token", secrets.token_urlsafe(32))
        if request.method == "POST":
            submitted = request.form.get("csrf_token", "")
            if not secrets.compare_digest(token.encode(), submitted.encode()):
                abort(400, "This form has expired. Reload the dashboard and try again.")

    def dashboard(edit_id=None, values=None, errors=None, status=200):
        with connect() as db:
            tasks = db.execute("SELECT * FROM tasks ORDER BY due_date, id").fetchall()
        editing = next((task for task in tasks if task["id"] == edit_id), None)
        if edit_id is not None and editing is None:
            abort(404)
        completed = sum(task["completed"] for task in tasks)
        return render_template(
            "index.html",
            tasks=tasks,
            editing=editing,
            values=values if values is not None else (editing or {}),
            errors=errors or {},
            completed=completed,
            pending=len(tasks) - completed,
        ), status

    @app.get("/")
    def index():
        return dashboard()

    @app.get("/tasks/<int:task_id>/edit")
    def edit(task_id):
        return dashboard(edit_id=task_id)

    @app.post("/tasks")
    @app.post("/tasks/<int:task_id>/edit")
    def save(task_id=None):
        values = {
            field: request.form.get(field, "").strip()
            for field in ("title", "description", "due_date")
        }
        errors = {}
        if not 1 <= len(values["title"]) <= 120:
            errors["title"] = "Enter a title between 1 and 120 characters."
        if len(values["description"]) > 2000:
            errors["description"] = "Use 2,000 characters or fewer."
        for field in ("title", "description"):
            if "\x00" in values[field]:
                errors[field] = "Remove invalid characters from this field."
        try:
            due_date = date.fromisoformat(values["due_date"])
            if due_date.isoformat() != values["due_date"]:
                raise ValueError
        except ValueError:
            errors["due_date"] = "Enter a valid due date."
        if errors:
            return dashboard(task_id, values, errors, status=422)

        fields = (values["title"], values["description"], due_date)
        with connect() as db:
            if task_id is None:
                db.execute(
                    "INSERT INTO tasks (title, description, due_date) VALUES (%s, %s, %s)",
                    fields,
                )
            else:
                result = db.execute(
                    "UPDATE tasks SET title = %s, description = %s, due_date = %s WHERE id = %s",
                    (*fields, task_id),
                )
                if result.rowcount == 0:
                    abort(404)
        flash("Task added." if task_id is None else "Changes saved.")
        return redirect(url_for("index"), code=303)

    @app.post("/tasks/<int:task_id>/status")
    def set_status(task_id):
        status = request.form.get("status")
        if status not in ("pending", "completed"):
            abort(400, "Select a valid task status.")
        with connect() as db:
            result = db.execute(
                "UPDATE tasks SET completed = %s WHERE id = %s",
                (status == "completed", task_id),
            )
            if result.rowcount == 0:
                abort(404)
        flash(f"Task marked {status}.")
        return redirect(url_for("index"), code=303)

    @app.post("/tasks/<int:task_id>/delete")
    def delete(task_id):
        with connect() as db:
            result = db.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
            if result.rowcount == 0:
                abort(404)
        flash("Task deleted.")
        return redirect(url_for("index"), code=303)

    return app
