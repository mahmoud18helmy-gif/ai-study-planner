"""AI Study Planner — Streamlit entry point."""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

import analytics
import database as db
from scheduler import generate_schedule, priority_score

st.set_page_config(page_title="AI Study Planner", page_icon="📘", layout="wide", initial_sidebar_state="expanded")
db.init_db()
seeded_now = db.seed_demo_if_empty()

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
:root { --navy:#101a2c; --blue:#4f8cff; --mint:#36c9a5; }
.stApp { background: radial-gradient(ellipse at 82% 0%, #172946 0%, #0b1220 44%); color:#edf3ff; }
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
h1,h2,h3 { font-family:'Manrope',sans-serif; letter-spacing:-.035em; }
[data-testid="stSidebar"] { background:#0d1728; border-right:1px solid #25344d; }
[data-testid="stMetric"] { background:linear-gradient(145deg,#16243a,#111d30); border:1px solid #273953; padding:18px 20px; border-radius:16px; }
[data-testid="stMetricLabel"] { color:#9dafca; }
[data-testid="stMetricValue"] { color:#f2f6ff; font-family:'Manrope',sans-serif; }
.eyebrow { color:#7fa9ff; font-size:.75rem; text-transform:uppercase; letter-spacing:.14em; font-weight:700; }
.muted { color:#9dafca; }
div.stButton > button { border-radius:10px; font-weight:600; }
div[data-testid="stForm"] { background:#111d30; border:1px solid #263852; padding:20px; border-radius:15px; }
[data-testid="stDataFrame"] { border:1px solid #263852; border-radius:12px; overflow:hidden; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def records(rows):
    return [dict(r) for r in rows]


def load_data():
    subjects = records(db.list_subjects())
    sessions = records(db.list_sessions())
    return subjects, sessions


def completed_by_subject(sessions):
    result = {}
    for session in sessions:
        if session["status"] == "Completed":
            result[session["subject_id"]] = result.get(session["subject_id"], 0) + float(session["actual_hours"])
    return result


def show_dashboard(subjects, sessions):
    st.markdown('<p class="eyebrow">Your semester, in focus</p>', unsafe_allow_html=True)
    st.title("Study overview")
    st.caption(f"A clear view of your workload and what comes next · {date.today().strftime('%A, %d %B %Y')}")
    completed = sum(float(s["actual_hours"]) for s in sessions if s["status"] == "Completed")
    remaining = sum(max(0, float(s["estimated_hours"]) - completed_by_subject(sessions).get(s["id"], 0)) for s in subjects)
    planned_week = [s for s in sessions if date.today() <= date.fromisoformat(s["session_date"]) <= date.today() + timedelta(days=6)]
    week_done = sum(float(s["actual_hours"]) for s in planned_week if s["status"] == "Completed")
    exams = [s for s in subjects if date.today() <= date.fromisoformat(s["exam_date"]) <= date.today() + timedelta(days=14)]
    total = sum(float(s["estimated_hours"]) for s in subjects)
    progress = (completed / total * 100) if total else 0
    cols = st.columns(4)
    for col, label, value, delta in [
        (cols[0], "SUBJECTS", len(subjects), "In your plan"),
        (cols[1], "ESTIMATED HOURS", f"{total:.1f} h", "Across all subjects"),
        (cols[2], "COMPLETED", f"{completed:.1f} h", f"{progress:.0f}% of estimated workload"),
        (cols[3], "REMAINING", f"{remaining:.1f} h", f"{len(exams)} exam(s) in 14 days"),
    ]:
        col.metric(label, value, delta)
    st.progress(min(progress / 100, 1.0), text=f"Overall study progress · {progress:.1f}%")
    left, right = st.columns([1.35, 1])
    with left:
        st.subheader("This week")
        st.metric("Hours completed this week", f"{week_done:.1f} h", f"{sum(x['duration'] for x in planned_week):.1f} h scheduled")
        st.plotly_chart(analytics.weekly_progress_chart([s for s in sessions if date.today() - timedelta(days=6) <= date.fromisoformat(s["session_date"]) <= date.today()]), use_container_width=True)
    with right:
        st.subheader("Upcoming exams")
        if exams:
            for subject in sorted(exams, key=lambda x: x["exam_date"]):
                days = (date.fromisoformat(subject["exam_date"]) - date.today()).days
                st.markdown(f"**{subject['name']}**  \n<span class='muted'>{date.fromisoformat(subject['exam_date']).strftime('%d %b')} · {days} day{'s' if days != 1 else ''} left</span>", unsafe_allow_html=True)
                st.progress(max(0, min(1, 1 - days / 30)))
        else:
            st.info("No exams scheduled in the next two weeks.")
        st.subheader("Workload snapshot")
        st.plotly_chart(analytics.hours_split_chart(subjects, sessions), use_container_width=True)


def show_subjects(subjects):
    st.markdown('<p class="eyebrow">Build your workload</p>', unsafe_allow_html=True)
    st.title("Subjects")
    st.caption("Track exam dates, effort estimates, and your personal priorities.")
    with st.expander("＋ Add a subject", expanded=not subjects):
        with st.form("add_subject", clear_on_submit=True):
            name = st.text_input("Subject name", max_chars=80, placeholder="e.g. Introduction to AI")
            c1, c2 = st.columns(2)
            difficulty = c1.selectbox("Difficulty", ["Easy", "Medium", "Hard"])
            exam_date = c2.date_input("Exam date", value=date.today() + timedelta(days=14), min_value=date.today())
            c3, c4 = st.columns(2)
            hours = c3.number_input("Estimated study hours", min_value=0.5, max_value=500.0, value=8.0, step=0.5)
            priority = c4.slider("Priority", 1, 5, 3, help="1 = normal, 5 = essential")
            submitted = st.form_submit_button("Add subject", type="primary")
        if submitted:
            if not name.strip():
                st.error("Enter a subject name.")
            elif exam_date < date.today():
                st.error("Exam date must be today or later.")
            else:
                try:
                    db.add_subject(name, difficulty, exam_date, hours, priority)
                    st.success(f"{name.strip()} added.")
                    st.rerun()
                except Exception as exc:
                    st.error("Could not save the subject. Names must be unique. " + str(exc))
    if not subjects:
        st.info("Add a subject to start building your study plan.")
        return
    for subject in subjects:
        with st.container(border=True):
            c1, c2, c3, c4, c5 = st.columns([2.1, 1, 1.15, 1, .9])
            c1.markdown(f"**{subject['name']}**")
            c2.write(subject["difficulty"])
            c3.write(date.fromisoformat(subject["exam_date"]).strftime("%d %b %Y"))
            c4.write(f"{subject['estimated_hours']:g} h · priority {subject['priority']}/5")
            with c5.popover("Edit"):
                with st.form(f"edit_{subject['id']}"):
                    ename = st.text_input("Name", value=subject["name"], max_chars=80)
                    ediff = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=["Easy", "Medium", "Hard"].index(subject["difficulty"]), key=f"ed_{subject['id']}")
                    edate = st.date_input("Exam date", value=max(date.today(), date.fromisoformat(subject["exam_date"])), min_value=date.today(), key=f"et_{subject['id']}")
                    ehours = st.number_input("Estimated hours", min_value=.5, max_value=500.0, value=float(subject["estimated_hours"]), step=.5, key=f"eh_{subject['id']}")
                    epriority = st.slider("Priority", 1, 5, int(subject["priority"]), key=f"ep_{subject['id']}")
                    if st.form_submit_button("Save changes"):
                        try:
                            if not ename.strip():
                                st.error("Subject name is required.")
                            else:
                                db.update_subject(subject["id"], ename, ediff, edate, ehours, epriority)
                                st.success("Subject updated.")
                                st.rerun()
                        except Exception as exc:
                            st.error(f"Could not update subject: {exc}")
            with c1:
                st.caption(f"{subject['difficulty']} · exam {date.fromisoformat(subject['exam_date']).strftime('%b %d')}")
            with c5:
                if st.button("Delete", key=f"del_{subject['id']}", help="Delete subject and its sessions"):
                    db.delete_subject(subject["id"])
                    st.rerun()


def regenerate(subjects, sessions):
    if not subjects:
        st.warning("Add at least one subject before generating a timetable.")
        return
    start = date.today()
    days = int(db.get_setting("planning_days", "14"))
    daily = float(db.get_setting("daily_hours", "3"))
    previous_done = completed_by_subject(sessions)
    plan = generate_schedule(subjects, start, days, daily, previous_done)
    try:
        db.replace_future_sessions(start, start + timedelta(days=days - 1), plan)
        st.success(f"Timetable generated: {len(plan)} sessions across {days} days, capped at {daily:g} h/day.")
        st.rerun()
    except Exception as exc:
        st.error(f"Could not generate the timetable: {exc}")


def show_timetable(subjects, sessions):
    st.markdown('<p class="eyebrow">Make time for what matters</p>', unsafe_allow_html=True)
    st.title("Weekly timetable")
    st.caption("Sessions are distributed by exam urgency, difficulty, your priority, and remaining estimated effort.")
    if st.button("↻ Regenerate timetable", type="primary"):
        regenerate(subjects, sessions)
    today = date.today()
    week_start = st.date_input("Week starting", value=today - timedelta(days=today.weekday()))
    week_end = week_start + timedelta(days=6)
    rows = [s for s in sessions if week_start.isoformat() <= s["session_date"] <= week_end.isoformat()]
    if not rows:
        st.info("No sessions for this week. Generate a timetable to get started.")
        return
    for day in sorted(set(s["session_date"] for s in rows)):
        st.subheader(date.fromisoformat(day).strftime("%A · %d %B"))
        day_rows = [s for s in rows if s["session_date"] == day]
        for session in day_rows:
            with st.container(border=True):
                a, b, c = st.columns([2, 1, 2])
                a.markdown(f"**{session['subject']}**")
                b.write(f"{session['duration']:g} h")
                with c:
                    with st.form(f"session_{session['id']}"):
                        done = st.checkbox("Completed", value=session["status"] == "Completed")
                        actual = st.number_input("Actual hours", min_value=0.0, max_value=24.0,
                                                 value=float(session["actual_hours"] if session["status"] == "Completed" else session["duration"]),
                                                 step=.25, disabled=not done, key=f"actual_{session['id']}")
                        if st.form_submit_button("Save session"):
                            db.update_session(session["id"], done, actual)
                            st.success("Session updated.")
                            st.rerun()


def show_analytics(subjects, sessions):
    st.markdown('<p class="eyebrow">See your momentum</p>', unsafe_allow_html=True)
    st.title("Analytics")
    st.caption("Live summaries calculated from your subjects and tracked sessions.")
    a, b = st.columns(2)
    with a:
        st.subheader("Study hours by subject")
        st.plotly_chart(analytics.subject_hours_chart(subjects, sessions), use_container_width=True)
        st.subheader("Completed vs remaining workload")
        st.plotly_chart(analytics.hours_split_chart(subjects, sessions), use_container_width=True)
    with b:
        st.subheader("Weekly study progress")
        since = date.today() - timedelta(days=27)
        st.plotly_chart(analytics.weekly_progress_chart([s for s in sessions if s["session_date"] >= since.isoformat()]), use_container_width=True)
        st.subheader("Subject priority")
        if subjects:
            st.plotly_chart(analytics.priority_chart(subjects), use_container_width=True)
        else:
            st.info("Add subjects to see priority comparisons.")


def show_settings():
    st.markdown('<p class="eyebrow">Shape a sustainable routine</p>', unsafe_allow_html=True)
    st.title("Settings")
    st.caption("Choose the planning horizon and a daily workload that works for you.")
    current_daily = float(db.get_setting("daily_hours", "3"))
    current_days = int(db.get_setting("planning_days", "14"))
    with st.form("settings"):
        daily = st.number_input("Maximum study hours per day", min_value=.5, max_value=16.0, value=current_daily, step=.5)
        horizon = st.slider("Planning horizon (days)", min_value=7, max_value=60, value=current_days, step=1)
        st.caption("The scheduler respects the daily cap and distributes remaining estimated hours over this horizon.")
        if st.form_submit_button("Save settings", type="primary"):
            db.save_settings(daily, horizon)
            st.success("Settings saved. Regenerate the timetable to apply them.")


st.sidebar.markdown("## 📘 Study Planner")
st.sidebar.caption("AI assisted · rule based")
page = st.sidebar.radio("NAVIGATION", ["Dashboard", "Subjects", "Timetable", "Analytics", "Settings"], label_visibility="visible")
st.sidebar.divider()
st.sidebar.caption("Planner score: 35% exam urgency · 25% priority · 25% difficulty · 15% remaining work")
if seeded_now:
    st.info("Demo data is active. Sample subject names begin with ‘Demo ·’; you can edit or delete them anytime.")

try:
    subjects, sessions = load_data()
    {"Dashboard": show_dashboard, "Subjects": show_subjects, "Timetable": show_timetable,
     "Analytics": show_analytics, "Settings": lambda _s, _x: show_settings()}[page](subjects, sessions)
except Exception as exc:
    st.error(f"A database or display error occurred: {exc}")
    st.caption("Check that the application folder is writable so SQLite can save your study data.")
