# AI Study Planner

A Streamlit study planning dashboard with SQLite persistence and a deterministic, rule based timetable generator. The scheduler scores each subject using exam urgency (35%), student priority (25%), difficulty (25%), and remaining estimated work (15%). It allocates sessions in bounded blocks and respects the configured daily study limit. It uses no machine learning.

## Run

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The SQLite database is created as `study_planner.db` in this folder. If that database has no subjects, the app inserts three clearly labelled demo subjects; edit or delete them from Subjects. Your data remains in the local database between launches.
