# Test Report — Team 04

**Project:** Honey Jar · **Build tested:** `main` at `67e0b25` (sprint 4, after #39 and #40 merged) ·
**Date:** 1 December 2026 · **Environment:** macOS, Python 3.14.7, pytest 9.1.1, pytest-cov, Aiven MySQL

## Summary
Honey Jar is fit to release. Every automated test passes (340 passed, 0 failed, 2 manual checks
skipped), including 19 end-to-end tests against the real Aiven database, and backend coverage
is 97%, well above the test plan's 80% threshold. No defects were found in the application itself. Two areas are only partly verified: the charter's
3-second performance targets have not been timed, and phone-width layout is checked by hand only.

## Results by category
| Level | Cases | Passed | Failed | Notes |
|---|---|---|---|---|
| Unit | 154 | 152 | 0 | Functions in `src/todo.py` and `app.py` helpers, with the database replaced by mocks. 2 skipped: placeholders for manual checks in `test_edited_at.py` (edit in the browser keeps `created_at`; labels show on the featured and "Most Recent Note" cards), not yet run. |
| Integration | 169 | 169 | 0 | Flask test client against every route (sign-up, login/logout, notes, edit, delete, labels, filter, search, show more, open jar, streak, jar visual, layout, database-down 503 page), with the database mocked. One test file uses an in-memory SQLite database to run real search queries. |
| System | 19 | 19 | 0 | Live Aiven MySQL tests (`@needs_db`) in `test_add_notes.py`, `test_daily_note.py`, `test_delete_notes.py`, `test_honey_jar_layout.py`, `test_view_notes.py`: full round trips through the app and database. Test rows are prefixed and removed by the `clean_notes` fixtures. Run time ≈ 35 s; skipped automatically when `SE101_NO_DB` is set. |
| **Total** | **342** | **340** | **0** | Full run: `python -m pytest`. Without the database (`SE101_NO_DB=1`): 321 passed, 21 skipped in 1.4 s. |

How cases were grouped: a test is **integration** if it calls the app through Flask's test
client, **system** if it is marked to need the live database, and **unit** otherwise.
`tests/test_todo.py` (the Lab 5 to-do warm-up) is excluded by `pytest.ini` and not counted.

## Defects outstanding
| ID | Severity | Description | Why it is still open |
|---|---|---|---|
| D-1 | Minor | The 3-second targets in the requirements (QR-P1 to QR-P3; charter objectives 1–3) have no automated or recorded manual measurement. | No test was planned for them. They need one timed manual run (add, edit, home page with about 100 notes) before the final review. |
| D-2 | Minor | Phone-width layout (#24, #32; QR-U6) is checked only by viewing the pages by hand. The automated tests confirm that each page sets the `viewport` meta tag and links the stylesheet, but cannot check that it actually renders well. | Visual checks were scoped as manual in `test_plan.md`. The two manual tests in `test_edited_at.py` are in the same position. |

The requirements were updated in #45 so that note delete has no confirmation dialog, the
delete message is "Note removed from your jar!", and search matches note text only. The code
matches these, so they are not listed as defects.

## Coverage
**97% statement coverage** of the backend (579 statements, 20 missed), measured with
`pytest-cov` on the mocked run:

| File | Statements | Missed | Coverage |
|---|---|---|---|
| `src/app.py` | 235 | 14 | 94% |
| `src/todo.py` | 344 | 6 | 98% |

None of the 20 missed lines matter for release:

- **`app.py` 155, 206, 244, 306, 320, 356, 372, 386:** the `if user_id is None: return redirect(url_for("signup"))` guard repeated in every route. These lines can't run, because the `require_login` hook sends logged-out visitors to `/login` before any route runs, and that hook is tested (`test_logged_out_visitor_is_sent_to_login`). They are dead code and could be deleted.
- **`app.py` 36, 48:** the `utc_iso` and `waterloo_time` filters return `""` for a missing timestamp. The database always sets `created_at`, so this only happens for notes that were never edited, where the template doesn't call the filter anyway.
- **`app.py` 42:** converting a timestamp that already has a timezone. PyMySQL always returns naive datetimes, so this does not happen in practice.
- **`app.py` 64:** the streak falls back to 0 when the database fails during the lookup. The 503 page itself is tested; this inner fallback is not. Low risk: the worst case is the generic 503 page.
- **`app.py` 139:** `?limit=` given a non-number. Flask's `type=int` already returns the default, so this line can't run.
- **`app.py` 401:** `app.run()` under `if __name__ == "__main__"`, used only when starting the server by hand.
- **`todo.py` 444–446, 493–495:** the `except` blocks that log and re-raise database errors in `add_label` and `delete_label`. The same pattern is tested in `add_note`, `delete_note` and `verify_user`, and any re-raised error is turned into the 503 page.

What coverage does not show: templates and CSS are not counted. They are checked by
assertions on rendered HTML (layout, escaping, `aria-label`, jar fill percentage) and by eye.
And 97% coverage means the lines ran, not that every behaviour is right. That is why the
acceptance criteria are tested separately by testers who did not write the code.

## Smoke test
These run in under one second with no database (`SE101_NO_DB=1`). Together they show
the app starts, pages render, users can get in, notes can be saved, and a database failure is handled.

```bash
python -m pytest "tests/test_honey_jar_layout.py::test_layout_links_stylesheet_and_viewport" "tests/test_honey_jar_layout.py::test_stylesheet_is_served_with_honey_palette" tests/test_honey_jar_layout.py::test_index_shows_open_jar_button tests/test_log_in_out.py::test_correct_login_sets_session_and_redirects_home tests/test_log_in_out.py::test_logged_out_visitor_is_sent_to_login tests/test_honey_jar_layout.py::test_create_note_saves_and_redirects_to_notes tests/test_add_notes.py::test_add_note_saves_content tests/test_db_down.py::test_friendly_message_when_database_is_down
```

| Case | Checks |
|---|---|
| `test_layout_links_stylesheet_and_viewport` | Every page renders and links the stylesheet |
| `test_stylesheet_is_served_with_honey_palette` | Static files are served (200) |
| `test_index_shows_open_jar_button` | Home page renders with its main control |
| `test_correct_login_sets_session_and_redirects_home` | Login works and creates a session |
| `test_logged_out_visitor_is_sent_to_login` | Pages are protected |
| `test_create_note_saves_and_redirects_to_notes` | The add-note route works end to end through Flask |
| `test_add_note_saves_content` | The database layer writes a note |
| `test_friendly_message_when_database_is_down` | An outage gives the friendly 503 page, not a crash |

To check the live database connection, also run
`tests/test_add_notes.py::test_add_note_stores_row_with_timestamp` without `SE101_NO_DB`.

## Regression suite
Run the **whole suite** before merging any change, from `Project/` with the live database available:

```bash
python -m pytest --cov=src --cov-report=term-missing
```

That is 342 cases in about 35 seconds, short enough that there is no reason to trim it.
Required to pass: 0 failures, coverage ≥ 80% (test plan). When Aiven is asleep or unreachable,
run with `SE101_NO_DB=1` (1.4 s, 321 cases) and run the 19 live tests once it is back, before
the merge. Overlap between the implementers' and testers' tests (for example `test_signup.py` and
`test_create_user.py`, or `test_login.py` and `test_log_in_out.py`) is intentional: they are
written from different sources (code vs. acceptance criteria), and the cost is under a second.
The two manual checks in `test_edited_at.py` and a phone-width check of any changed page should
be repeated by hand when templates change.

## Recommendation
We would release `v1.0`. Every automated test for the feature stories passes, including the
live database round trips, and no defects are open in the application. We accept D-1 and D-2
because Honey Jar is a single-user journal on a free database tier where the
expected load is tiny. Before the final review, the team should record one timed run of adding,
editing and loading Home, plus a phone-width check of each page, and note the results here.
