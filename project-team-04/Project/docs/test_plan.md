# Test Plan — Team 04

## Honey Jar
* **Authors:**
    * Nghia Hoang
    * Melika Shaban
    * Shreya Sinha
    * Tolly Zhang
    * Vienna Zhao  
* **Due Date:** 2 December 2026

---

## Introduction
**Honey Jar** is a personal gratitude journaling web application designed for users to securely capture, organize, and reflect on their notes. This test plan outlines the verification and validation strategies implemented for Honey Jar which was built with Python Flask, PyMySQL, and Jinja2 templates. The app should cover the following core capabilities:
* **Intuitive Navigation & Visual Design:** A clean, responsive, honey-themed GUI with clear navigation across Home, Notes, Labels, and Jar views.
* **Authenticated Access & Password Security:** User registration and login using hashed passwords and per-user session management.
* **Complete Note Lifecycle:** Creating, editing, and deleting gratitude notes with a strict 500-character limit with automatic timestamps.
* **Organization & Retrieval:** Custom per-user labels, label tagging, case-insensitive text searching with wildcard protection, and label-based filtering.
* **Engagement & Reflection:** Daily streak tracking, featured "Note of the Day" selection, latest note retrieval ("Open the jar"), and visual jar fill progress.
* **Pagination:** Incremental 10-note batch loading via a "Show more" mechanism.

---

## Scope: What is Covered
* **HTML, CSS & Visual Layout (System & Manual Inspection):**
  * **Automated UI Verification:** Integration tests (`test_honey_jar_layout.py`, `test_filling_jar_visual.py`) verify structural DOM elements, active navigation states, XSS HTML escaping, CSS palette inclusion, accessibility attributes (`aria-label`), and jar fill percentage calculations.
  * **Manual Inspection:** Purely aesthetic changes (such as color tuning, spacing adjustments, or layout repositioning) cannot be validated by automated assertions. Testers perform manual visual inspection and record verification comments for reviewer.
* **User Authentication & Session Security (Unit & Integration):**
  * **Unit Level:** Tests (`test_create_user.py`, `test_signup.py`, `test_login.py`, `test_log_in_out.py`) verify `create_user` and `verify_user` in isolation, ensuring passwords are salted and hashed via Werkzeug, usernames are trimmed, duplicate registrations are rejected, and empty inputs do not trigger database queries.
  * **Integration Level:** Flask test client suites verify `/signup`, `/login`, and `/logout` routes, session creation/clearing, environment-based `SECRET_KEY` loading, and middleware protection redirecting unauthenticated visitors to `/login`.
* **Note Management & Lifecycle (Unit, Integration & Live DB):**
  * **Unit & Integration:** Tests (`test_add_notes.py`, `test_update_note.py`, `test_delete_notes.py`, `test_edited_at.py`, `test_note_length.py`, `test_honey_jar_layout.py`) validate creating, updating, and deleting notes, enforcing the 500-character cap after whitespace trimming, preserving `created_at` timestamps while setting `edited_at`, and scoping database operations to the logged-in `user_id`. `test_delete_notes.py` checks the deletion helper's confirmed/cancelled flag; `test_honey_jar_layout.py` covers the delete route. No user-facing confirmation dialog is currently tested.
  * **End-to-End:** Live database integration tests run unless `SE101_NO_DB` is set. They verify round-trip persistence and special-character/emoji storage.
* **Search, Labels & Filtering (Unit & Integration):**
  * **Unit & Integration:** Tests (`test_search_filter_database.py`, `test_search_notes.py`, `test_labels.py`, `test_filter.py`) validate case-insensitive substring matching, proper escaping of SQL wildcards (`\`, `%`, `_`), empty-result messaging (`No memories match "..." yet.`), user-scoped label CRUD (`add_label`, `delete_label`), and combined label/search pagination. The SQL-injection search case is exercised by `test_search_notes.py` using its in-memory SQLite test database, not by the live-MySQL tests.
* **Advanced Features & Quality-of-Life (Unit & Integration):**
  * **Unit & Integration:** Tests (`test_daily_note.py`, `test_open_jar.py`, `test_streak.py`, `test_show_more_notes.py`, `test_success_messages.py`) verify Waterloo local time vs. UTC midnight conversions (including Daylight Saving Time) for `get_daily_note`, consecutive day streak calculations via database `CURDATE()`, pagination limits (`notes_display_limit`), and user-friendly flash feedback (`Added to your jar!`, `Note updated!`, `Note removed from your jar!`).
* **Error Handling & Resilience (Integration):**
  * **Integration:** Tests (`test_db_down.py`) simulate PyMySQL `OperationalError` and `InterfaceError` exceptions to verify that the application gracefully serves HTTP `503` error pages without exposing stack traces, hostnames, or database credentials, and recovers automatically once connectivity returns.

---

## Scope: What is NOT Covered, and Why
* **High-Concurrency Load and Stress Testing:**
  * Simulated high-traffic benchmarks of thousands of simultaneous requests are excluded. Honey Jar is scoped as a small, lightweight personal journaling application for individual use; this makes high-concurrency infrastructure testing disproportionate to project risk and timeline.
* **Complete Database Server Failure & Data Recovery:**
  * Automated disaster recovery, replication failover, and point-in-time backup restoration are omitted. Database hosting and infrastructure durability are managed externally by the cloud provider (Aiven MySQL), placing server-level recovery outside the ownership of the application codebase.
* **Cross-Browser & Mobile Device Compatibility:**
  * Automated visual regression testing across legacy browsers (e.g., Internet Explorer) and exhaustive mobile viewport matrices is excluded due to time and resource constraints. Visual testing is limited to common desktop browsers (eg. Chrome, Firefox, Safari).
* **User-controlled Profile Settings:**
  * No profile customization have been introduced yet due to time and resource constraint; this includes: recovering username/password recovery and data recovery in case of accidental note edit/deletion.

---

## Pass and Fail Criteria
* **Code Coverage Threshold:**
  * Core backend logic and routing modules (`src/todo.py` and `src/app.py`) must achieve a minimum of **80% automated code coverage**, measured from the `Project/` directory with Coverage.py:
    `python -m coverage run --source=src -m pytest`
    `python -m coverage report --include='src/app.py,src/todo.py' --fail-under=80`
    Coverage.py must be available in the test environment. Purely declarative HTML/CSS templates are excluded and verified via route assertions and manual inspection.
* **Defect and Error Acceptance:**
  * **Critical Function Defects:** Zero known defects are acceptable in core functional flows including: Authentication bypasses, cross-user data leaks, SQL injection vulnerabilities, data loss during creation/edits/deletes, broken search/filter behavior, etc.
  * **Database Connectivity Failures:** While external database outages cannot be prevented by the application, 100% of simulated database-down tests must pass by rendering friendly error pages without leaking sensitive tracebacks.
  * **Minor Visual / Cosmetic Defects (Low Severity Allowed):** Minor CSS defects or rendering artifacts on untested legacy browsers or narrow mobile viewports are acceptable at release, provided all essential interactive elements remain functional on standard desktop viewports.
* **Test Suite Pass Rate:**
  * **100% of test suites** (`pytest`) must pass with zero errors or failures prior to each merge request being approved (unless specified to be skipped). This is tested again at the end of each sprint and prior to release to ensure everything works together.

---

## Entry Criteria
1. **Environment & Dependencies:** Python 3.x is installed alongside all required packages (`flask`, `pymysql`, `pytest`, `werkzeug`, `python-dotenv`) in the local virtual environment, and database credentials are configured in `.env` (refer to `HOW-TO-RUN.md` for setup instructions).
2. **Database Schema Ready:** Core relational tables (`users`, `notes`, `labels`, `note_labels`) and columns are defined in `Project/schema.sql`.
3. **Feature Implementation Complete:** Target user stories and acceptance criteria are implemented in `src/todo.py`, `src/app.py`, and `src/templates/`.

---

## Exit Criteria
1. **100% Test Suite Assertion:** All automated tests pass cleanly via `pytest`.
2. **Coverage & Quality Verification:** Backend coverage meets or exceeds the **80% threshold**, and manual UI checks confirm visual correctness across updated templates.
3. **Peer Review & Clean Merge:** All code and test files have passed team peer review, merge conflicts with `main` are resolved, and branches are cleanly merged into the main repository through an approved merge request.

---

## Environment
* **Test Runner & Language:** `pytest` running on Python 3.x. Coverage.py is used for the coverage threshold above (managed via local/virtual environments; execution details documented in `HOW-TO-RUN.md`).
* **Database Isolation:**
  * **Mocked Unit & Route Tests:** The primary test suite uses `unittest.mock` (`MagicMock`, `patch`, `monkeypatch`) to intercept `get_db_connection` and `pymysql.connect`, ensuring zero external network or database side effects.
  * **In-Memory SQLite Simulation:** End-to-end search tests (`test_search_notes.py`) execute real SQL queries against an temporary `:memory:` SQLite database configured with custom MySQL-compatible `LIKE` escaping and case-insensitive collations, destroying the database immediately after each test.
  * **Scoped Live-Database Fixtures:** Optional live MySQL integration tests (`@needs_db`) prefix all test records (e.g., `test-gratitude-`, `test-daily-note-`) and utilize `pytest` teardown fixtures (`clean_notes`) to delete only test-generated rows before and after execution, leaving shared database state completely intact and never comitting.
* **Application Runtime:** Local Flask development server connecting to the remote Aiven MySQL database via `PyMySQL` with parameterized queries and connection timeouts.