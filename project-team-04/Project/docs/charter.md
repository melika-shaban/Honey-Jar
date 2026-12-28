# Project Charter — Team <04>


## Project title
Honey Jar


## Description
A journaling app that allows the user to write messages and positive memories to save, similar to a gratitude jar. The user can also edit and delete existing gratitude notes. The app returns one message daily or upon request by the user and lets you look at a log of your saved gratitude notes.


## Objectives and goals
1. The app saves a new gratitude note to the database and displays it in the list under 3 seconds.
2. The user can edit and save an existing gratitude note to the list which displays in under 3 seconds.
3. A gratitude note from some previous day in the year is displayed in the center of the page in under 3 seconds.


## Scope


**In scope**
- logs messages entered and records both the date and time
- displays one message daily, where the message is saved before the current date
- displays gratitude notes in reverse chronological order with saved dates and times
- lets users create per-user labels, tag notes, search note text, and filter notes by label


**Out of scope**
- displaying more than one message every day
- fetching messages from a specific day
- sorting messages in chronological order (oldest first)
- mood diagnostics based on messages
- messages with titles
- user profile (beyond name and password)

**Scope change history**
- 2 December 2026: With some time remaining within the project constraints, added per-user labels, note tags, text search, and label filtering to improve how users organize and find saved notes.


## Definition of done
- Charter and backlog complete.
- All chores and features have an issue on GitLab that has been closed upon completion of the chore/feature.
- All features described in the project description have been added to the project, and all objectives and goals are met.
- All features have been thoroughly tested by a tester who did not write the code, and all tests pass.
- All code and tests are reviewed through a merge request by the designated reviewer (who did not write or test the code). All code is carefully integrated without merge conflicts, and merge requests are ultimately closed.
- All necessary documentation, comments, instructions, etc., are updated and correct.
- The program successfully runs with no bugs, and the result must be a fully functional journal gratitude application.


## Team and roles
| Member | GitLab userid | Role for Sprint 1 |
|---|---|---|
|Vienna|v28zhao1|Scrum Master, Developer|
|Shreya|s54sinha|Product Owner, Developer|
|Melika|m23shaba1|Developer|
|Tolly|t562zhan1|Developer|
|Nghia|n28hoang1|Developer|


## Assumptions
- the free Aiven tier is sufficient for this project
- we can meet outside the lab slot on Tuesdays after class


## Constraints
- Time: All team members are aiming to commit 2 hours per week to development and organisation. With the 5 weeks of the project, the total time used for the project should be around 50-60 hours; the project will be planned to fit into this time frame.
- Skills: database management and functions with SQL and Python, web development with Flask, troubleshooting with Pytest
- Tooling: most team members have minimal experience with Flask
- Unit workload: SE 101 is a 0.25 credit course and thus the time commitment per student is less than a 0.5 credit course. The project should be planned accordingly to accommodate the expected 2 hours per week, per student.


## Risks
| Risk | How likely | How bad | What we will do about it |
|---|---|---|---|
|Aiven server shutdown due to inactivity|Medium likelihood|High severity|Restart per each occurrence. Ensure the server is running prior to any demonstrations.|
|Team member is unavailable close to or during a review round|Medium likelihood|Medium severity|Assign a backup person for each issue.|Ensure issues have necessary documentation for someone else to take over.|
|Merge conflicts|High likelihood|High severity|Keep feature branches short-lived and always communicate with team before merging to main.|Failure to complete requirements before deadline|Medium likelihood| High severity|Keep feature simple first. Prioritize MVP over features.|
|Higher than expected workload per member|Medium likelihood|Medium severity|Ensure work is properly distributed and each sprint has a small feature set.|


## Sign-off
Vienna 5 November 2026
Shreya 5 November 2026
Melika 5 November 2026
Tolly 5 November 2026
Nghia 5 November 2026