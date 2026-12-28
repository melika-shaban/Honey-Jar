# Requirements — Team 04

**Project:** Honey Jar, a private gratitude journal (web app: Flask, PyMySQL, MySQL on Aiven)

Honey Jar lets a person write short gratitude notes, keep them private behind an account, and
look back on them: a "note of the day" from an earlier day, the most recent note on request, a
jar that fills as they write, and tools to label, search and filter their notes.

Each story below is a feature issue from the GitLab backlog; the number in brackets is its issue
number, and the acceptance criteria are the ones written on that issue. Chores (repository setup
#14, Aiven database #15) and sprint retrospectives are not user stories and are not listed here.

---

## User stories

### Notes

**US-1. Add a gratitude note (#16)**
As a user, I want to write something I'm grateful for or a happy memory and save it, so that I
can look back on it later.

- [ ] Saving a note stores it in the database with the current date and time.
- [ ] An empty note is rejected with a friendly message ("Write something sweet first!").

**US-2. View notes, newest first (#17)**
As a user, I want to see every saved note with the most recent at the top, so that my latest
memories are easiest to find.

- [ ] Notes appear newest first, each with its date and time.
- [ ] An empty list is handled (the page shows a message instead of an empty list).

**US-3. Edit a gratitude note (#20)**
As a user, I want to edit a note I've already saved, so that I can fix typos or add details I forgot.

- [ ] Each note in the list has an Edit option; the edit form is prefilled with the existing note text.
- [ ] Saving an edit updates the note in the database and the list shows the new text.
- [ ] An empty edit is rejected with a friendly message ("A note can't be empty, add something sweet!").
- [ ] The original date and time are unchanged after editing.
- [ ] Editing a note id that doesn't exist is handled with a message and changes nothing.

**US-4. Delete a gratitude note (#21, #43)**
As a user, I want to delete a note I no longer want, so that my jar only holds memories I care about.

- [ ] Each note in the list has a delete option.
- [ ] Clicking delete removes the note from the database and the list.
- [ ] Deleting a note id that doesn't exist is handled with a message and deletes nothing.
- [ ] Note actions (edit, delete) look and behave the same on the Home and Notes pages (#43).

**US-5. Note of the day (#22, #41)**
As a user, I want to see one past note when I open the app each day, so that I'm reminded of
something good from before.

- [ ] The home page shows one note, in the center of the page, that was saved before the current date, with its date and time.
- [ ] Refreshing the page on the same day shows the same note.
- [ ] If there are no notes from before today, a friendly message appears ("Your jar is still filling up. Come back tomorrow!") and the text "Placeholder" never appears.
- [ ] A user whose notes are all from today sees the friendly message.
- [ ] "Today" is the Waterloo calendar day (America/Toronto), including across daylight-saving changes.

**US-6. Open the jar on request (#23)**
As a user, I want to open the jar whenever I like, so that I can revisit my latest happy memory
without waiting until tomorrow.

- [ ] Clicking "Open the jar" shows the most recent saved note in the center of the page.
- [ ] With an empty jar, it shows the same friendly message as US-5.

**US-7. Note length limit (#35)**
As a user, I want to know when a note is too long, so that my notes stay short and easy to reread.

- [ ] A note over 500 characters is rejected with "That's a big memory! Keep it under 500 characters."
- [ ] A note of exactly 500 characters saves.
- [ ] The limit applies to both adding and editing.

**US-8. Show when a note was edited (#37)**
As a user, I want to see when I last edited a note, so that I know which memories I've changed
since writing them.

- [ ] After an edit, the note shows "Edited" with the edit's date and time, beside the original date.
- [ ] The original date and time stay unchanged.
- [ ] Notes that were never edited show no label.

**US-9. Friendly success messages (#34)**
As a user, I want a short confirmation after I save, edit or delete a note, so that I know it worked.

- [ ] Saving a note shows "Added to your jar!"
- [ ] Editing a note shows "Note updated!"
- [ ] Deleting a note shows "Note removed from your jar!"
- [ ] Messages use the shared message style (#25).

**US-10. Show more notes (#38)**
As a user, I want my list to load a few notes at a time, so that the page stays easy to read as
my jar fills up.

- [ ] With more than 10 notes, the list shows the 10 newest and a "Show more" button.
- [ ] "Show more" loads the next 10, still newest first.
- [ ] With 10 or fewer notes, the button doesn't appear.

### Accounts and privacy

**US-11. Sign up and private notes (#27, #42)**
As a new user, I want to create an account with a username and password, so that my jar and its
memories are my own.

- [ ] A new username and password creates an account, logs the user in and goes to the home page.
- [ ] A taken username returns a normal page (HTTP 200) showing "That username is taken. Try another!" (no 500 error).
- [ ] Empty fields are rejected with a friendly message, not an error.
- [ ] Passwords are stored hashed, never as plain text.
- [ ] Two users each see only their own notes in the list, the note of the day and the jar.
- [ ] Trying to edit or delete another user's note by its id is refused.
- [ ] No error trace appears on the page.

**US-12. Log in and log out (#28)**
As a user, I want to log in and out, so that only I can see my notes.

- [ ] The correct username and password log the user in and open the home page.
- [ ] A wrong username or password shows "Wrong username or password."
- [ ] Log out ends the session and returns to the login page.
- [ ] Logged-out visitors trying to open any other page are sent to the login page.
- [ ] The session secret key comes from an environment variable.

### Looking back and motivation

**US-13. Writing streak (#29)**
As a user, I want to see how many days in a row I've added a note, so that I'm encouraged to keep
up my gratitude habit.

- [ ] Adding notes on 3 days in a row shows "3-day streak!"
- [ ] Missing a day resets the streak to 0, shown as "Start a new streak today!"
- [ ] Several notes on one day count as one day.
- [ ] Editing a note doesn't change the streak.
- [ ] Each user sees only their own streak.

**US-14. Filling jar visual (#31)**
As a user, I want to see my jar fill with honey as I add notes, so that I can see my collection
of happy memories grow.

- [ ] With no notes, the jar is empty.
- [ ] Each note raises the honey level, and the jar stays full from 30 notes on.
- [ ] The level goes up after adding a note and down after deleting one.
- [ ] Each user's jar reflects only their own notes.
- [ ] The jar has alt text giving the fill level, e.g. "Your jar is 40% full".

### Organising

**US-15. Custom labels (#30)**
As a user, I want to make my own labels, like "joy", "calm" or "family", and add them to my
notes, so that I can group my memories in a way that means something to me.

- [ ] Adding a name creates a label that only this user sees.
- [ ] An empty or duplicate label name is rejected with a friendly message.
- [ ] A note can be saved with zero, one or several labels.
- [ ] Labels show on the note's card in the list and on the note of the day.
- [ ] Editing a note can add or remove labels.
- [ ] Deleting a label removes it from every note that had it, and the notes stay.

**US-16. Search notes (#39)**
As a user, I want to search my notes for a word or phrase, so that I can find a specific
memory quickly.

- [ ] Searching shows only notes whose text contains the search words, ignoring capital letters.
- [ ] Search matches note text only; to find notes by label, use the label filter (US-17).
- [ ] Results stay newest first, with their date, time and labels.
- [ ] No matches shows `No memories match "beach" yet.` (with the searched text).
- [ ] Clearing the search shows all notes again.
- [ ] Search only looks through the logged-in user's notes.

**US-17. Filter notes by label (#40)**
As a user, I want to filter my notes by label, so that I can see all my memories of one kind
together, like everything tagged "family".

- [ ] Picking a label shows only notes with that label, newest first, with their date, time and labels.
- [ ] Clearing the filter shows all notes again.
- [ ] A label with no notes shows "No memories with this label yet."
- [ ] The filter only lists the logged-in user's labels and notes.
- [ ] The filter works together with search and "Show more".

### Reliability

**US-18. Friendly message when the database is down (#36)**
As a user, I want a friendly message if the app can't reach my notes, so that I'm not shown a
confusing error page.

- [ ] With the database unavailable, pages show "We can't reach your jar right now. Please try again in a moment."
- [ ] No error trace or credentials appear on the page.
- [ ] Once the database is back, the app works without a restart.

### Look and feel

**US-19. Honey Jar look and layout (#24)**
As a user, I want every page to look consistent and be easy to move between, so that the app
feels calm and simple to use on my phone or laptop.

- [ ] Every page extends the base template and loads the stylesheet (stylesheet returns 200).
- [ ] The header shows the app name, and its navigation links work from every page.
- [ ] Pages are readable at phone and laptop widths.

**US-20. Style the jar, notes and messages (#25)**
As a user, I want my notes and the note of the day to appear as clear, warm cards, so that
reading my memories feels like pulling them from a real jar.

- [ ] The note of the day and the "Open the jar" button are centered on the home page.
- [ ] Each note in the list shows its text, date and time, and edit and delete buttons in a consistent card.
- [ ] Friendly messages (empty note, empty jar) look the same on every page where they appear.

**US-21. Sprint 3 pages and styling (#32)**
As a user, I want the new account, label, streak and jar features to look and feel like the rest
of Honey Jar, so that the app is easy and pleasant to use.

- [ ] Sign-up and login pages have username and password fields, show errors in the shared message style, and link to each other.
- [ ] The header shows a log out button only when logged in.
- [ ] The labels page lists the user's labels, with an add form and a delete button for each.
- [ ] The add and edit forms let the user pick labels, and labels appear as tags on note cards and the note of the day.
- [ ] The home page shows the streak ("3-day streak!" or "Start a new streak today!").
- [ ] The home page shows the jar filled to the user's level, with alt text such as "Your jar is 40% full".
- [ ] All new pages are readable at phone and laptop widths.

---

## Domain model

| Entity | Attributes | Notes |
|---|---|---|
| **User** | `id` (PK), `username` (unique, ≤ 50 chars), `password` (hash, ≤ 255 chars), `created_at` | Owner of notes and labels. |
| **Note** | `id` (PK), `content` (text, ≤ 500 chars after trimming), `created_at` (set on insert, never changed), `edited_at` (NULL until first edit), `user_id` | One gratitude note. |
| **Label** | `id` (PK), `user_id`, `name` (≤ 50 chars), `created_at` | Unique per user (`user_id`, `name`); duplicates are also blocked ignoring case. |
| **NoteLabel** | `note_id` (FK → Note, cascade delete), `label_id` (FK → Label, cascade delete) | Join table; PK is (`note_id`, `label_id`). |

Relationships:

```
User 1 ──── * Note
User 1 ──── * Label
Note * ──── * Label      (through NoteLabel)
```

Derived values (computed, not stored):

- **Note of the day:** one of the user's notes from before today (Waterloo time), chosen from a hash of today's date, so it is the same all day.
- **Latest note:** the user's note with the newest `created_at`.
- **Jar fill:** `min(note count, 30) / 30`.
- **Writing streak:** consecutive days with at least one note, ending today or yesterday.

All times are stored in UTC by the database and displayed in Waterloo time (America/Toronto).

*(The `ToDoData` table in `schema.sql` is left over from the Lab 5 warm-up and is not part of Honey Jar.)*

---

## Use cases

### UC-1. Sign up
- **Actor:** Visitor
- **Goal:** Create an account and start writing.
- **Preconditions:** Visitor is not logged in; database is reachable.
- **Main flow:**
  1. Visitor opens `/signup` and enters a username and password.
  2. System trims the username, checks it is not taken, hashes the password and saves the user.
  3. System logs the visitor in and shows Home.
- **Alternative flows:**
  - 2a. Username or password is empty → "Please enter a username and a password."; stays on sign-up.
  - 2b. Username is taken → "That username is taken. Try another!"; stays on sign-up (HTTP 200).
  - 1a. Visitor already has an account → follows the link to log in (UC-2).
- **Exceptions:** Database unreachable → friendly 503 page (UC-9).
- **Postconditions:** A new user row exists with a hashed password; the session holds the user's id.

### UC-2. Log in / log out
- **Actor:** Registered user
- **Goal:** Get to their own notes, and leave safely.
- **Preconditions:** User has an account.
- **Main flow:**
  1. User opens `/login`, enters username and password.
  2. System verifies the password hash, clears any old session, stores the user id, shows Home.
  3. Later, user clicks Log out; system clears the session and shows `/login`.
- **Alternative flows:**
  - 2a. Wrong password, unknown username or empty field → "Wrong username or password."; stays on login.
  - 1a. User is already logged in → redirected to Home.
- **Exceptions:** Database unreachable → 503 page.
- **Postconditions:** Logged in: session has user id. Logged out: session is empty and every protected page redirects to `/login`.

### UC-3. Write a note
- **Actor:** Logged-in user
- **Goal:** Save a gratitude note to the jar.
- **Preconditions:** User is logged in.
- **Main flow:**
  1. User opens Notes, types a note, optionally picks labels, clicks save.
  2. System trims the text, checks it is 1–500 characters, saves it with the current time and the user's id, attaches the picked labels.
  3. System shows "Added to your jar!" and the note at the top of the list; the jar fill and streak update.
- **Alternative flows:**
  - 2a. Text is empty or only spaces → "Write something sweet first!"; nothing saved.
  - 2b. Text is over 500 characters → "That's a big memory! Keep it under 500 characters."; nothing saved.
  - 2c. A picked label id is not the user's → that label is ignored; the note is still saved.
- **Exceptions:** Database unreachable → 503 page; the note is not saved.
- **Postconditions:** One new note row owned by the user, with its label links.

### UC-4. Edit a note
- **Actor:** Logged-in user
- **Goal:** Change the text or labels of an existing note.
- **Preconditions:** User is logged in and owns the note.
- **Main flow:**
  1. User clicks Edit on a note; system shows a form prefilled with the note's text and its labels selected.
  2. User changes the text and/or labels and saves.
  3. System checks the note exists for this user, validates the text, updates the content, sets `edited_at` to now, keeps `created_at`, and replaces the labels.
  4. System shows "Note updated!" and the note with an "Edited" date and time.
- **Alternative flows:**
  - 3a. Empty text → "A note can't be empty, add something sweet!"; note unchanged.
  - 3b. Over 500 characters → length message; note unchanged.
  - 3c. Text unchanged → still saved successfully.
- **Exceptions:**
  - Note id does not exist or belongs to another user → "That note doesn't exist."; nothing changes.
  - Database unreachable → 503 page.
- **Postconditions:** Note content and labels updated; `created_at` unchanged; `edited_at` set; streak unchanged.

### UC-5. Delete a note
- **Actor:** Logged-in user
- **Goal:** Remove a note from the jar.
- **Preconditions:** User is logged in and owns the note.
- **Main flow:**
  1. User clicks Delete on a note (Home or Notes page).
  2. System deletes the note where id and user id match.
  3. System shows "Note removed from your jar!" and returns to Home.
- **Alternative flows:** none.
- **Exceptions:**
  - Note id does not exist or belongs to another user → error message; nothing deleted.
  - Database unreachable → 503 page.
- **Postconditions:** Note and its label links are gone; labels remain; jar level drops.

### UC-6. Look back (note of the day, open the jar)
- **Actor:** Logged-in user
- **Goal:** Be reminded of a past memory.
- **Preconditions:** User is logged in.
- **Main flow:**
  1. User opens Home.
  2. System picks the note of the day from the user's notes saved before today (Waterloo time) and shows it in the center with its date, time and labels, plus the streak and jar.
  3. User clicks "Open the jar"; system shows the user's most recent note in the center.
- **Alternative flows:**
  - 2a. No notes before today → "Your jar is still filling up. Come back tomorrow!".
  - 3a. No notes at all → the same message.
- **Exceptions:** Database unreachable → 503 page.
- **Postconditions:** No data changes.

### UC-7. Manage labels
- **Actor:** Logged-in user
- **Goal:** Create and remove labels for grouping notes.
- **Preconditions:** User is logged in.
- **Main flow:**
  1. User opens Labels, types a name, clicks add.
  2. System trims the name, checks it is not empty, not over 50 characters, and not a duplicate (ignoring case), then saves it for this user.
  3. To delete, user clicks Delete on a label and confirms; system removes it from all notes and deletes it.
- **Alternative flows:**
  - 2a. Empty name → "Give your label a name first!".
  - 2b. Name over 50 characters → "Label names can be at most 50 characters."
  - 2c. Duplicate name → `You already have a label called "<name>".`
  - 3a. User cancels the confirmation → nothing happens.
- **Exceptions:** Label id is not the user's → "That label doesn't exist."; database unreachable → 503 page.
- **Postconditions:** Label created or deleted; notes are never deleted by a label delete.

### UC-8. Find notes (search, filter, show more)
- **Actor:** Logged-in user
- **Goal:** Find particular memories.
- **Preconditions:** User is logged in.
- **Main flow:**
  1. User types a search term and/or picks a label on the Notes page.
  2. System returns the user's notes whose text contains the term (ignoring case) and that have the picked label, newest first, 10 at a time.
  3. User clicks "Show more" to load the next 10 with the same search and label.
- **Alternative flows:**
  - 2a. No matches for the search → `No memories match "<term>" yet.`
  - 2b. Label with no notes → "No memories with this label yet."
  - 2c. Search or filter cleared → all notes shown.
  - 3a. No more notes → "Show more" is hidden.
- **Exceptions:** Label id unknown or another user's → ignored; database unreachable → 503 page.
- **Postconditions:** No data changes.

### UC-9. Database unavailable
- **Actor:** Any user; external system (Aiven MySQL)
- **Goal:** Fail safely when the database cannot be reached.
- **Preconditions:** The database is down, shut down for inactivity, or the network is unavailable.
- **Main flow:**
  1. User requests any page that needs the database.
  2. Connection attempt fails within the 5-second timeout.
  3. System logs the details server-side and returns HTTP 503 with "We can't reach your jar right now. Please try again in a moment."
- **Alternative flows:** 3a. Database comes back → next request succeeds with no restart.
- **Postconditions:** No partial data written; no trace or credentials shown to the user.

---

## Quality requirements

### Performance
- **QR-P1.** Saving a new note and showing it in the list completes in under **3 seconds**, measured from clicking save to the page finishing loading, on a team laptop running the app locally against the Aiven database. *(Charter objective 1.)*
- **QR-P2.** Saving an edit and showing the updated note completes in under **3 seconds** under the same conditions. *(Charter objective 2.)*
- **QR-P3.** Home, with the note of the day in the center, loads in under **3 seconds** for a user with 100 notes under the same conditions. *(Charter objective 3.)*
- **QR-P4.** A list page shows at most **10 notes** per load; each "Show more" adds 10.
- **QR-P5.** If the database does not respond, the user sees the friendly 503 page within about **5 seconds** (the connection timeout), not a hanging page.

### Dependability
- **QR-D1.** When the database is unreachable, **100%** of pages return the friendly 503 page instead of a 500 or a stack trace.
- **QR-D2.** After the database recovers, the next request succeeds without restarting the app.
- **QR-D3.** Editing a note never changes its original date and time.
- **QR-D4.** Invalid input (empty, too long, duplicate, taken username, unknown id) never causes an HTTP 500; it shows a friendly message and leaves data unchanged.
- **QR-D5.** Before release, **100%** of the `pytest` suite passes and backend coverage of `src/todo.py` and `src/app.py` is at least **80%** (see `test_plan.md`).

### Security
- **QR-S1.** Passwords are stored only as salted hashes (Werkzeug); no plain-text password is stored or logged.
- **QR-S2.** Every page except `/login`, `/signup` and static files requires a logged-in session.
- **QR-S3.** All SQL uses parameterised queries; a note or search containing SQL such as `'; DROP TABLE notes; --` is stored or searched as plain text.
- **QR-S4.** User-entered text is HTML-escaped on display; a note containing `<script>` is shown as text and not run.
- **QR-S5.** The session secret key and database credentials come from environment variables (`.env`) and are never committed to the repository.
- **QR-S6.** The connection to the database uses SSL.
- **QR-S7.** Login failures show one message for both unknown usernames and wrong passwords.

### Privacy
- **QR-PR1.** A user can never see, edit, delete, search, filter or count another user's notes or labels; every query on notes and labels is scoped to the logged-in user.
- **QR-PR2.** Error pages and messages never show database host names, usernames, passwords or stack traces.
- **QR-PR3.** The app collects only a username and password; no email or other personal data.

### Usability
- **QR-U1.** Every add, edit and delete shows a one-line success or error message on the next page, in the shared message style.
- **QR-U2.** Every empty list or no-result search shows a friendly message explaining why it is empty.
- **QR-U3.** Dates and times are shown in Waterloo local time (`YYYY-MM-DD HH:MM:SS`).
- **QR-U4.** The note text box limits input to 500 characters in the browser, and the server enforces the same limit.
- **QR-U5.** The jar visual has alt text describing its fill level, and status messages are announced to screen readers (`role="status"` / `role="alert"`).
- **QR-U6.** Every page is readable at phone (375 px) and laptop (1280 px) widths in current Chrome, Firefox and Safari. Older browsers are not supported.
