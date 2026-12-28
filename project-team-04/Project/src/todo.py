from datetime import datetime, time, timezone
import hashlib
import logging
import pymysql
import os
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash
from werkzeug.security import check_password_hash

logger = logging.getLogger(__name__)
WATERLOO_TIMEZONE = ZoneInfo("America/Toronto")


def waterloo_today():
    return datetime.now(WATERLOO_TIMEZONE).date()


def waterloo_midnight_utc(day):
    local_midnight = datetime.combine(day, time.min).replace(tzinfo=WATERLOO_TIMEZONE)
    return local_midnight.astimezone(timezone.utc).replace(tzinfo=None)

NOTE_MAX_LENGTH = 500
NOTE_TOO_LONG_MESSAGE = "That's a big memory! Keep it under 500 characters."

# Load the variables from your local .env file
load_dotenv()

# ===================
# DATABASE CONNECTION
# ===================
def get_db_connection():
    """
    Establish a database connection with proper credentials,
    Insert proper credentials later after users are made,
    """
    return pymysql.connect(
        host=os.environ.get("DB_HOST", ""),
        port=int(os.environ.get("DB_PORT", "3306")),
        user=os.environ.get("DB_USER", ""),
        password=os.environ.get("DB_PASSWORD", ""),
        database=os.environ.get("DB_NAME", ""),
        ssl={"ssl": {}}, # for Aiven; tells PyMySQL to use SSL encryption
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
        connect_timeout = 5,
    )

# =================
# PROGRAM FUNCTIONS
# =================
def add_note(content, user_id, label_ids=None):
    """
    Add a gratitude note to the notes table.
    Rejects empty notes (None or spaces only count as empty).
    label_ids is an optional list of this user's label ids to attach.
    Returns a success or error message.
    """
    logger.debug("add_note called")

    content = (content or "").strip()
    if content == "":
        logger.warning("cannot add empty note")
        return "Write something sweet first!"
    if len(content) > NOTE_MAX_LENGTH:
        logger.warning("cannot add a note longer than %s characters", NOTE_MAX_LENGTH)
        return NOTE_TOO_LONG_MESSAGE

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            insert_query = "INSERT INTO notes (content, user_id) VALUES (%s, %s)"
            cursor.execute(insert_query, (content, user_id))
            if label_ids:
                _set_note_labels(cursor, cursor.lastrowid, label_ids, user_id)
            conn.commit()
            logger.info("note added")
            return "Note added successfully"
    except Exception:
        logger.exception("error while adding note")
        raise
    finally:
        conn.close()
        logger.debug("database connection closed")


def view_notes_newest(user_id, limit=None, search_term=None):
    """
    Return saved notes ordered newest first, optionally limited to a number.
    """
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            query = """
                SELECT id, content, created_at 
                FROM notes 
                WHERE user_id = %s
            """
            params = [user_id]

            # acount for escape characters in search
            if search_term:
                clean_search_term = (search_term.replace('\\','\\\\')
                                                .replace('%', '\\%')
                                                .replace('_', '\\_')
                )
                query += " AND content LIKE %s"
                params.append(f"%{clean_search_term}%")

            query += " ORDER BY created_at DESC, content ASC, id ASC"

            if limit is not None:
                query += " LIMIT %s"
                params.append(limit)

            cursor.execute(query, tuple(params))
            return cursor.fetchall()
    finally:
        conn.close()

def delete_note(note_id, user_id, confirmed=False):
    """
    Delete a gratitude note from the notes table by its id.
    The note is only removed if the user confirmed the delete;
    a cancelled confirmation leaves the note untouched.
    Returns a success or error message.
    """
    logger.debug("delete_note called")

    if not confirmed:
        logger.info("delete cancelled")
        return "Delete cancelled"

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            delete_query = "DELETE FROM notes WHERE id = %s AND user_id = %s"
            cursor.execute(delete_query, (note_id, user_id))

            # No row matched the id, so there was nothing to delete
            if cursor.rowcount == 0:
                logger.warning("note to delete does not exist")
                return "Error: Note does not exist"

            conn.commit()
            logger.info("note deleted")
            return "Note deleted successfully"
    except Exception:
        logger.exception("error while deleting note")
        raise
    finally:
        conn.close()
        logger.debug("database connection closed")

def update_note(note_id, content, user_id, label_ids=None):
    """
    Update the text of an existing note and keep its original created_at.
    edited_at is set to the time of this edit (it stays NULL for unedited notes).
    Rejects empty notes (None or spaces only count as empty).
    If label_ids is a list, the note's labels are replaced with it
    (an empty list removes them all). None leaves the labels as they are.
    Returns a success or error message.
    """
    logger.debug("update_note called")

    content = (content or "").strip()
    if content == "":
        logger.warning("cannot save an empty edit")
        return "A note can't be empty, add something sweet!"
    if len(content) > NOTE_MAX_LENGTH:
        logger.warning("cannot save an edit longer than %s characters", NOTE_MAX_LENGTH)
        return NOTE_TOO_LONG_MESSAGE

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # Check the note exists first. MySQL reports 0 changed rows when
            # the new text is identical, which would look like "not found".
            cursor.execute(
                "SELECT id FROM notes WHERE id = %s AND user_id = %s",
                (note_id, user_id),
            )
            if cursor.fetchone() is None:
                logger.warning("note %s not found", note_id)
                return "That note doesn't exist."

            # created_at = created_at guarantees the date never changes, even
            # if the column was set up with ON UPDATE CURRENT_TIMESTAMP.
            # NOW() uses the database clock, the same one that sets created_at.
            cursor.execute(
                "UPDATE notes SET content = %s, created_at = created_at, edited_at = NOW() "
                "WHERE id = %s AND user_id = %s",
                (content, note_id, user_id),
            )
            if label_ids is not None:
                _set_note_labels(cursor, note_id, label_ids, user_id)
            conn.commit()
            logger.info("note %s updated", note_id)
            return "Note updated successfully"
    except Exception:
        logger.exception("error while updating note")
        raise
    finally:
        conn.close()
        logger.debug("database connection closed")

def get_edited_times(note_ids, user_id):
    """
    Return {note_id: edited_at} for the given notes that have been edited.
    Notes that were never edited are left out of the dict.
    """
    ids = _clean_ids(note_ids)
    if not ids:
        return {}

    placeholders = ", ".join(["%s"] * len(ids))
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, edited_at FROM notes "
                f"WHERE user_id = %s AND edited_at IS NOT NULL AND id IN ({placeholders})",
                (user_id, *ids),
            )
            return {row["id"]: row["edited_at"] for row in cursor.fetchall()}
    finally:
        conn.close()

def get_note(note_id, user_id):
    """
    Return one note as a dict (id, content, created_at),
    or None if no note has that id.
    """
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, content, created_at FROM notes WHERE id = %s AND user_id = %s",
                (note_id, user_id),
            )
            return cursor.fetchone()
    finally:
        conn.close()

def get_latest_note(user_id):
    """
    Return the most recently saved note as (id, content, created_at),
    or None if the jar is empty.
    """
    logger.debug("get_latest_note called")
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, content, created_at "
                "FROM notes "
                "WHERE user_id = %s "
                "ORDER BY created_at DESC, id DESC "
                "LIMIT 1",
                (user_id,),
            )
            row = cursor.fetchone()
            if row is None:
                logger.info("jar is empty")
                return None
            return (row["id"], row["content"], row["created_at"])
    except Exception:
        logger.exception("error while fetching latest note")
        raise
    finally:
        conn.close()
        logger.debug("database connection closed")

def get_daily_note(user_id, day=None):
    """Return the date-based note selected from notes saved before that day."""
    selected_day = day or waterloo_today()
    start_of_day = waterloo_midnight_utc(selected_day)
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, content, created_at "
                "FROM notes "
                "WHERE created_at < %s AND user_id = %s "
                "ORDER BY id",
                (start_of_day, user_id),
            )
            candidates = cursor.fetchall()
            if not candidates:
                return None

            digest = hashlib.sha256(selected_day.isoformat().encode()).hexdigest()
            return candidates[int(digest, 16) % len(candidates)]
    finally:
        connection.close()

WRONG_LOGIN_MESSAGE = "Wrong username or password."


def verify_user(username, password):
    """
    Check a username and password against the users table.
    Returns (user_id, message). user_id is None if the login failed.
    The same message is used for an unknown username and a wrong password,
    so the page never reveals which usernames exist.
    """
    logger.debug("verify_user called")

    username = (username or "").strip()
    password = password or ""
    if username == "" or password == "":
        logger.warning("login with empty field")
        return None, WRONG_LOGIN_MESSAGE

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, password FROM users WHERE username = %s", (username,)
            )
            row = cursor.fetchone()
    except Exception:
        logger.exception("error while checking login")
        raise
    finally:
        conn.close()
        logger.debug("database connection closed")

    if row is None or not check_password_hash(row["password"], password):
        logger.warning("failed login")
        return None, WRONG_LOGIN_MESSAGE

    logger.info("user logged in")
    return row["id"], "Logged in"

def create_user(username, password):
    """
    Create a new user with a hashed password.
    Returns (user_id, message). user_id is None if the user was not created.
    """
    logger.debug("create_user called")

    username = (username or "").strip()
    password = password or ""
    if username == "" or password == "":
        logger.warning("sign-up with empty field")
        return None, "Please enter a username and a password."

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id FROM users WHERE username = %s", (username,))
            if cursor.fetchone() is not None:
                logger.warning("username taken")
                return None, "That username is taken. Try another!"

            cursor.execute(
                "INSERT INTO users (username, password) VALUES (%s, %s)",
                (username, generate_password_hash(password)),
            )
            user_id = cursor.lastrowid
            logger.info("user created")
            return user_id, "Account created"
    except Exception:
        logger.exception("error while creating user")
        raise
    finally:
        conn.close()
        logger.debug("database connection closed")


# ======
# LABELS
# ======
LABEL_NAME_MAX_LENGTH = 50


def _clean_ids(label_ids):
    """Turn form values (label or note ids) into a list of unique ints, skipping anything invalid."""
    cleaned = []
    for value in label_ids or []:
        try:
            label_id = int(value)
        except (TypeError, ValueError):
            continue
        if label_id not in cleaned:
            cleaned.append(label_id)
    return cleaned


def _set_note_labels(cursor, note_id, label_ids, user_id):
    """
    Replace a note's labels using an open cursor.
    Only labels that belong to user_id are attached; other ids are ignored.
    """
    cursor.execute("DELETE FROM note_labels WHERE note_id = %s", (note_id,))
    ids = _clean_ids(label_ids)
    if not ids:
        return
    placeholders = ", ".join(["%s"] * len(ids))
    cursor.execute(
        "INSERT INTO note_labels (note_id, label_id) "
        "SELECT %s, id FROM labels "
        f"WHERE user_id = %s AND id IN ({placeholders})",
        (note_id, user_id, *ids),
    )


def add_label(name, user_id):
    """
    Create a label that only this user sees.
    Rejects empty, too-long and duplicate names (duplicates ignore case).
    Returns (label_id, message). label_id is None if no label was created.
    """
    logger.debug("add_label called")

    name = (name or "").strip()
    if name == "":
        logger.warning("cannot add empty label")
        return None, "Give your label a name first!"
    if len(name) > LABEL_NAME_MAX_LENGTH:
        logger.warning("label name too long")
        return None, f"Label names can be at most {LABEL_NAME_MAX_LENGTH} characters."

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM labels WHERE user_id = %s AND LOWER(name) = LOWER(%s)",
                (user_id, name),
            )
            if cursor.fetchone() is not None:
                logger.warning("duplicate label")
                return None, f'You already have a label called "{name}".'

            cursor.execute(
                "INSERT INTO labels (user_id, name) VALUES (%s, %s)",
                (user_id, name),
            )
            label_id = cursor.lastrowid
            conn.commit()
            logger.info("label added")
            return label_id, "Label added"
    except Exception:
        logger.exception("error while adding label")
        raise
    finally:
        conn.close()
        logger.debug("database connection closed")


def get_labels(user_id):
    """Return this user's labels as a list of dicts (id, name), sorted by name."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, name FROM labels WHERE user_id = %s ORDER BY name ASC, id ASC",
                (user_id,),
            )
            return list(cursor.fetchall())
    finally:
        conn.close()


def delete_label(label_id, user_id):
    """
    Delete one of this user's labels and remove it from every note.
    The notes themselves are kept.
    Returns a success or error message.
    """
    logger.debug("delete_label called")

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM labels WHERE id = %s AND user_id = %s",
                (label_id, user_id),
            )
            if cursor.fetchone() is None:
                logger.warning("label to delete does not exist")
                return "That label doesn't exist."

            cursor.execute("DELETE FROM note_labels WHERE label_id = %s", (label_id,))
            cursor.execute(
                "DELETE FROM labels WHERE id = %s AND user_id = %s",
                (label_id, user_id),
            )
            conn.commit()
            logger.info("label deleted")
            return "Label deleted"
    except Exception:
        logger.exception("error while deleting label")
        raise
    finally:
        conn.close()
        logger.debug("database connection closed")


def get_labels_for_notes(note_ids, user_id):
    """
    Return {note_id: [{"id": ..., "name": ...}, ...]} for the given notes.
    Notes without labels are left out of the dict.
    """
    ids = _clean_ids(note_ids)
    if not ids:
        return {}

    placeholders = ", ".join(["%s"] * len(ids))
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT nl.note_id, l.id, l.name "
                "FROM note_labels nl JOIN labels l ON l.id = nl.label_id "
                f"WHERE l.user_id = %s AND nl.note_id IN ({placeholders}) "
                "ORDER BY l.name ASC, l.id ASC",
                (user_id, *ids),
            )
            labels_by_note = {}
            for row in cursor.fetchall():
                labels_by_note.setdefault(row["note_id"], []).append(
                    {"id": row["id"], "name": row["name"]}
                )
            return labels_by_note
    finally:
        conn.close()


def get_label(label_id, user_id):
    """Return one of this user's labels as a dict (id, name), or None."""
    ids = _clean_ids([label_id])
    if not ids:
        return None

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, name FROM labels WHERE id = %s AND user_id = %s",
                (ids[0], user_id),
            )
            return cursor.fetchone()
    finally:
        conn.close()


def view_notes_by_label(user_id, label_id, search=None, limit=None, offset=0):
    """
    Return this user's notes that have the given label, newest first,
    as a list of dicts (id, content, created_at). Empty list if none match.
    Only labels owned by user_id match, so another user's label id finds nothing.
    search (optional) keeps notes whose text contains it, ignoring case.
    limit/offset (optional) return one page of results for "Show more".
    """
    logger.debug("view_notes_by_label called")

    ids = _clean_ids([label_id])
    if not ids:
        return []

    query = (
        "SELECT n.id, n.content, n.created_at "
        "FROM notes n "
        "JOIN note_labels nl ON nl.note_id = n.id "
        "JOIN labels l ON l.id = nl.label_id "
        "WHERE n.user_id = %s AND l.user_id = %s AND l.id = %s"
    )
    params = [user_id, user_id, ids[0]]

    search = (search or "").strip()
    if search:
        escaped = search.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query += " AND LOWER(n.content) LIKE %s"
        params.append(f"%{escaped}%")

    query += " ORDER BY n.created_at DESC, n.id DESC"

    if limit is not None:
        query += " LIMIT %s OFFSET %s"
        params.extend([int(limit), max(int(offset or 0), 0)])

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(query, tuple(params))
            return list(cursor.fetchall())
    except Exception:
        logger.exception("error while filtering notes by label")
        raise
    finally:
        conn.close()
        logger.debug("database connection closed")


def get_writing_streak(user_id):
    """Return consecutive note days ending today or yesterday for one user."""
    from datetime import timedelta

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT CURDATE() AS today")
            today = cursor.fetchone()["today"]
            cursor.execute(
                "SELECT DISTINCT DATE(created_at) AS note_date "
                "FROM notes WHERE user_id = %s",
                (user_id,),
            )
            note_dates = {row["note_date"] for row in cursor.fetchall()}
    finally:
        conn.close()

    yesterday = today - timedelta(days=1)
    if today in note_dates:
        streak_date = today
    elif yesterday in note_dates:
        streak_date = yesterday
    else:
        return 0

    streak = 0
    while streak_date in note_dates:
        streak += 1
        streak_date -= timedelta(days=1)
    return streak
