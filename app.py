from contextlib import closing
import os
import sqlite3
from pathlib import Path
from typing import Optional

from flask import Flask, flash, g, redirect, render_template, request, url_for

VALID_FILTERS = ("all", "active", "completed")


def get_db(app: Flask) -> sqlite3.Connection:
    """Return a per-request SQLite connection with Row access."""
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


def init_db(app: Flask) -> None:
    """Create the tasks table if it does not already exist."""
    db_path = Path(app.config["DATABASE"])
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(app.config["DATABASE"])) as conn:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    completed INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )


def _normalize_filter(value: Optional[str]) -> str:
    return value if value in VALID_FILTERS else "all"


def create_app(test_config: Optional[dict] = None) -> Flask:
    """Create and configure the Flask task manager application."""
    flask_app = Flask(__name__)
    flask_app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-key"),
        DATABASE=os.path.join(flask_app.root_path, "tasks.db"),
    )

    if test_config is not None:
        flask_app.config.update(test_config)

    init_db(flask_app)

    @flask_app.teardown_appcontext
    def close_db(_exception: Optional[BaseException] = None) -> None:
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @flask_app.route("/")
    def index():
        active_filter = _normalize_filter(request.args.get("filter"))
        db = get_db(flask_app)

        query = "SELECT id, title, completed, created_at FROM tasks"
        if active_filter == "active":
            query += " WHERE completed = 0"
        elif active_filter == "completed":
            query += " WHERE completed = 1"
        query += " ORDER BY completed ASC, id DESC"

        tasks = db.execute(query).fetchall()
        counts = db.execute(
            """
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(CASE WHEN completed = 0 THEN 1 ELSE 0 END), 0) AS active,
                COALESCE(SUM(CASE WHEN completed = 1 THEN 1 ELSE 0 END), 0) AS completed
            FROM tasks
            """
        ).fetchone()

        return render_template(
            "index.html",
            tasks=tasks,
            active_filter=active_filter,
            counts=counts,
        )

    @flask_app.route("/add", methods=["POST"])
    def add_task():
        active_filter = _normalize_filter(request.form.get("filter"))
        title = (request.form.get("title") or "").strip()

        if not title:
            flash("Please enter a task before adding.", "error")
        elif len(title) > 200:
            flash("Task title must be 200 characters or fewer.", "error")
        else:
            db = get_db(flask_app)
            db.execute("INSERT INTO tasks (title) VALUES (?)", (title,))
            db.commit()

        return redirect(url_for("index", filter=active_filter))

    @flask_app.route("/toggle/<int:task_id>", methods=["POST"])
    def toggle_task(task_id: int):
        active_filter = _normalize_filter(request.form.get("filter"))
        db = get_db(flask_app)
        db.execute(
            "UPDATE tasks SET completed = CASE WHEN completed = 0 THEN 1 ELSE 0 END WHERE id = ?",
            (task_id,),
        )
        db.commit()
        return redirect(url_for("index", filter=active_filter))

    @flask_app.route("/delete/<int:task_id>", methods=["POST"])
    def delete_task(task_id: int):
        active_filter = _normalize_filter(request.form.get("filter"))
        db = get_db(flask_app)
        db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        db.commit()
        return redirect(url_for("index", filter=active_filter))

    @flask_app.route("/clear-completed", methods=["POST"])
    def clear_completed():
        active_filter = _normalize_filter(request.form.get("filter"))
        db = get_db(flask_app)
        db.execute("DELETE FROM tasks WHERE completed = 1")
        db.commit()
        return redirect(url_for("index", filter=active_filter))

    return flask_app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
