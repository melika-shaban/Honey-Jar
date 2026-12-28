import os
from datetime import datetime, timezone

import pymysql
from dotenv import load_dotenv
from flask import Flask, flash, render_template, request, redirect, session, url_for
from todo import add_note, view_notes_newest, delete_note, get_daily_note, get_latest_note
import todo as todo
import logging

# ==================================================
# 1. Imports and configuration
# ==================================================

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

logger = logging.getLogger(__name__)


@app.errorhandler(pymysql.err.OperationalError)
@app.errorhandler(pymysql.err.InterfaceError)
def database_unavailable(error):
    # Full details go to the server log only, never to the page
    logger.exception("database unavailable")
    return render_template("db_down.html"), 503

NOTES_PAGE_SIZE = 10


@app.template_filter("utc_iso")
def utc_iso(value):
    if value is None:
        return ""
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")

@app.template_filter("waterloo_time")
def waterloo_time(value):
    if value is None:
        return ""
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(todo.WATERLOO_TIMEZONE).strftime("%Y-%m-%d %H:%M:%S")

def current_user_id():
    return session.get("user_id")

@app.context_processor
def inject_writing_streak():
    if request.endpoint not in ("display_notes", "open_jar"):
        return {}
    user_id = current_user_id()
    if user_id is None:
        return {"streak": 0}
    try:
        return {"streak": todo.get_writing_streak(user_id)}
    except (pymysql.err.OperationalError, pymysql.err.InterfaceError):
        # Database is down: don't let the streak lookup break the error page
        return {"streak": 0}
    return {"streak": todo.get_writing_streak(user_id)}

# Pages a logged-out visitor may open. Every other page needs a login.
PUBLIC_ENDPOINTS = {"login", "signup", "static"}

@app.before_request
def require_login():
    if request.endpoint in PUBLIC_ENDPOINTS:
        return None
    if current_user_id() is None:
        return redirect(url_for("login"))
    return None

def attach_labels(notes, user_id):
    """Add a "labels" list to each note dict (skips None entries)."""
    present = [note for note in notes if note]
    if not present:
        return
    labels_by_note = todo.get_labels_for_notes([note["id"] for note in present], user_id)
    for note in present:
        note["labels"] = labels_by_note.get(note["id"], [])

def selected_label(user_id):
    """
    Return the label picked in the ?label= filter, or None for "All labels".
    Ids that aren't one of this user's labels are ignored.
    """
    raw = request.args.get("label", "").strip()
    if not raw:
        return None
    return todo.get_label(raw, user_id)

def notes_search():
    """Return the ?search= text, or "" when there is none."""
    return request.args.get("search", "").strip()

def notes_offset():
    """Return the ?offset= value for filtered notes (0 if missing, invalid or negative)."""
    return max(request.args.get("offset", default=0, type=int), 0)

def load_filtered_notes(user_id, label_id, display_limit):
    """
    Load notes with the given label, using the page's search and offset.
    Asks for one note more than display_limit so the page knows whether to offer "Show more".
    """
    return todo.view_notes_by_label(
        user_id,
        label_id,
        search=notes_search(),
        limit=display_limit + 1,
        offset=notes_offset(),
    )

def attach_edited_at(notes, user_id):
    """Add an "edited_at" value to each note dict (None if never edited; skips None entries)."""
    present = [note for note in notes if note]
    if not present:
        return
    edited_by_note = todo.get_edited_times([note["id"] for note in present], user_id)
    for note in present:
        note["edited_at"] = edited_by_note.get(note["id"])

def attach_note_details(notes, user_id):
    attach_labels(notes, user_id)
    attach_edited_at(notes, user_id)

def notes_display_limit():
    requested_limit = request.args.get("limit", default=NOTES_PAGE_SIZE, type=int)
    if requested_limit is None:
        requested_limit = NOTES_PAGE_SIZE
    return max(
        NOTES_PAGE_SIZE,
        ((requested_limit + NOTES_PAGE_SIZE - 1) // NOTES_PAGE_SIZE) * NOTES_PAGE_SIZE,
    )

def next_notes_url(endpoint, display_limit, show_more):
    if not show_more:
        return None
    next_query = request.args.to_dict()
    next_query["limit"] = str(display_limit + NOTES_PAGE_SIZE)
    return url_for(endpoint, **next_query)

def display_notes(jar_note=None, jar_empty=False):
    user_id = current_user_id()
    if user_id is None:
        return redirect(url_for("signup"))

    display_limit = notes_display_limit()
    active_label = selected_label(user_id)
    connection = todo.get_db_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS total FROM notes WHERE user_id = %s",
                (user_id,),
            )
            total_note_count = cursor.fetchone()["total"]
            if active_label is None:
                cursor.execute(
                    "SELECT id, content, created_at FROM notes "
                    "WHERE user_id = %s "
                    "ORDER BY created_at DESC, content ASC, id ASC "
                    "LIMIT %s",
                    (user_id, display_limit + 1),
                )
                notes = cursor.fetchall()
    finally:
        connection.close()

    if active_label is not None:
        notes = load_filtered_notes(user_id, active_label["id"], display_limit)

    show_more = len(notes) > display_limit
    notes = notes[:display_limit]
    featured_note = get_daily_note(user_id)
    notes = list(notes)
    attach_note_details(notes + [featured_note, jar_note], user_id)

    return render_template(
        "index.html",
        featured_note=featured_note,
        notes=notes,
        total_note_count=total_note_count,
        show_more=show_more,
        next_url=next_notes_url("display_notes", display_limit, show_more),
        jar_note=jar_note,
        jar_empty=jar_empty,
        labels=todo.get_labels(user_id),
        active_label=active_label,
        search_query=notes_search(),
    )

def render_notes():
    user_id = current_user_id()
    if user_id is None:
        return redirect(url_for("signup"))

    search_query = notes_search()
    display_limit = notes_display_limit()
    active_label = selected_label(user_id)
    if active_label is not None:
        notes = load_filtered_notes(user_id, active_label["id"], display_limit)
    else:
        raw_notes = view_notes_newest(
            user_id,
            limit=display_limit + 1,
            search_term=search_query if search_query else None,
        ) or []
        notes = [
            {"id": row["id"], "content": row["content"], "created_at": row["created_at"]}
            for row in raw_notes
        ]
    show_more = len(notes) > display_limit
    notes = notes[:display_limit]
    attach_note_details(notes, user_id)
    return render_template(
        "notes.html",
        notes=notes,
        labels=todo.get_labels(user_id),
        active_label=active_label,
        search_query=search_query,
        show_more=show_more,
        next_url=next_notes_url("render_notes", display_limit, show_more),
    )

app.add_url_rule("/", view_func=display_notes)
app.add_url_rule("/notes", view_func=render_notes)

@app.route("/open-jar")
def open_jar():
    """Show the most recent saved note, or a friendly message if there are none."""
    user_id = current_user_id()
    if user_id is None:
        return redirect(url_for("signup"))

    latest = todo.get_latest_note(user_id)
    if latest is None:
        return display_notes(jar_empty=True)
    note = {"id": latest[0], "content": latest[1], "created_at": latest[2]}
    return display_notes(jar_note=note)

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        user_id, message = todo.create_user(
            request.form.get("username"), request.form.get("password")
        )
        if user_id is None:
            flash(message, "error")
            return render_template("signup.html")
        session["user_id"] = user_id
        return redirect(url_for("display_notes"))
    return render_template("signup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user_id() is not None:
        return redirect(url_for("display_notes"))

    if request.method == "POST":
        user_id, message = todo.verify_user(
            request.form.get("username"), request.form.get("password")
        )
        if user_id is None:
            flash(message)
            return render_template("login.html")
        session.clear()
        session["user_id"] = user_id
        return redirect(url_for("display_notes"))
    return render_template("login.html")

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))

# ==================================================
# 1. Imports and configuration
# ==================================================

# Flask, PyMySQL, dotenv, environment settings


# ==================================================
# 2. Database connection helpers
# ==================================================

# ==================================================
# 3. Database operations
# ==================================================

@app.route('/delete-note/<int:note_id>', methods=['POST'])
def delete_note(note_id):
    user_id = current_user_id()
    if user_id is None:
        return redirect(url_for("signup"))

    message = todo.delete_note(note_id=note_id, user_id=user_id, confirmed=True)
    if message == "Note deleted successfully":
        flash("Note removed from your jar!", "success")
    else:
        flash(message, "error")

    return redirect(url_for('display_notes'))

@app.route('/edit-note/<int:note_id>', methods=['GET', 'POST'])
def edit_note(note_id):
    user_id = current_user_id()
    if user_id is None:
        return redirect(url_for("signup"))

    if request.method == 'POST':
        content = request.form.get('content')
        label_ids = request.form.getlist('label_ids')

        message = todo.update_note(note_id, content, user_id, label_ids=label_ids)
        if message == "Note updated successfully":
            flash("Note updated!", "success")
        else:
            flash(message, "error")

        return redirect(url_for('render_notes'))

    note = todo.get_note(note_id, user_id)

    if note is None:
        flash("Note does not exist")
        return redirect(url_for('render_notes'))

    attach_labels([note], user_id)
    selected_ids = [label["id"] for label in note["labels"]]
    return render_template(
        'edit.html', note=note, labels=todo.get_labels(user_id), selected_ids=selected_ids
    )


# ==================================================
# 4. Page and feature routes
# ==================================================

# POST /notes — add a note
@app.route("/notes", methods=["POST"])
def create_note():
    user_id = current_user_id()
    if user_id is None:
        return redirect(url_for("signup"))

    content = request.form.get("content", "")
    label_ids = request.form.getlist("label_ids")
    message = add_note(content, user_id, label_ids=label_ids)
    if message == "Note added successfully":
        flash("Added to your jar!", "success")
    else:
        flash(message, "error")
    return redirect(url_for("render_notes"))

# GET /labels — list the user's labels; POST /labels — add one
@app.route("/labels", methods=["GET", "POST"])
def labels():
    user_id = current_user_id()
    if user_id is None:
        return redirect(url_for("signup"))

    if request.method == "POST":
        _, message = todo.add_label(request.form.get("name"), user_id)
        flash(message)
        return redirect(url_for("labels"))

    return render_template("labels.html", labels=todo.get_labels(user_id))

# POST /labels/<id>/delete — delete a label (its notes stay)
@app.route("/labels/<int:label_id>/delete", methods=["POST"])
def delete_label(label_id):
    user_id = current_user_id()
    if user_id is None:
        return redirect(url_for("signup"))

    flash(todo.delete_label(label_id, user_id))
    return redirect(url_for("labels"))

# GET /notes/<id>/edit — display a note for editing

# POST /notes/<id>/edit — save an edit


# ==================================================
# 5. Start the application
# ==================================================

if __name__ == "__main__":
    app.run()
