# How to Run — Team 04


The code lives in `Project/`. The to-do logic is in `Project/src/todo.py` and the tests are in
`Project/tests/test_todo.py`. Data is stored in a MySQL database (hosted on Aiven, over SSL),
and the app reads it through PyMySQL.


## 1. Requirements


- Python 3.10 or newer (the team's virtual environment uses 3.14)
- Access to the team's MySQL database (host, port, user, password, database name)
- These Python packages: `PyMySQL`, `python-dotenv`, `pytest`, `flask`


## 2. Set up a virtual environment


From the repository root (`project-team-04/`):


```bash
python3 -m venv .venv
```


```bash
source .venv/bin/activate
```


On Windows, run `.venv\Scripts\activate` instead.


Then install the dependencies:


```bash
pip install PyMySQL python-dotenv pytest flask
```


## 3. Configure database credentials


Credentials are **never** committed. Each member keeps their own in a `.env` file, and
`.gitignore` keeps it out of git. Create `.env` in the repository root:


```
DB_HOST=<your Aiven host>
DB_PORT=<port>
DB_USER=<your username>
DB_PASSWORD=<your password>
DB_NAME=<database name>
```

**Refer to docs/db-connection.md for public credentials and use the above format in your .env**

`todo.py` calls `load_dotenv()` on import. That finds the `.env` file by searching upward
from the working directory, so a `.env` in the repository root works when you run from `Project/`.


The code expects a table called `ToDoData` with the columns `item`, `type`, `started`, `due`
and `done`. The `done` column is `NULL` while a task is still unfinished.


## 4. Use the functions


The entire app is reachable via a web interface layout mapping to all 6 core functions. To start the local development server, run the following commands from the `Project/` directory:


```bash
cd Project
export FLASK_APP=src/app.py
python3 src/app.py
```


Open your browser and navigate to: **`http://127.0.0.1`** to interact with the dashboard.


## 5. Run the tests


> **Warning:** the tests run against the real database configured in `.env`. They clear
> `ToDoData` before each test and **drop the table** after each one. Point `.env` at a test
> database, not one whose data you want to keep.


From `Project/`, which holds `pytest.ini` (it sets `pythonpath = . src` and `testpaths = tests`):


```bash
cd Project
```


```bash
python -m pytest -v
```


To run one group of tests, filter by name:


```bash
python -m pytest -v -k tomorrow
```


The `add` and `tomorrow` tests use mocks. The `update`, `delete`, `today` and `next_task`
tests need a live database connection.