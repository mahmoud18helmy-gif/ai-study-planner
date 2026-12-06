"""Plotly chart builders."""
import pandas as pd
import plotly.express as px

NAVY = "#101a2c"
BLUE = "#4f8cff"


def _layout(fig):
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=10, r=10, t=35, b=10), font=dict(family="Inter, sans-serif"),
                      legend_title_text="")
    return fig


def subject_hours_chart(subjects, sessions):
    completed = {}
    for s in sessions:
        completed[s["subject"]] = completed.get(s["subject"], 0) + (s["actual_hours"] if s["status"] == "Completed" else 0)
    data = [{"Subject": s["name"], "Hours": float(s["estimated_hours"]), "Type": "Estimated"} for s in subjects]
    data += [{"Subject": n, "Hours": h, "Type": "Completed"} for n, h in completed.items()]
    if not data:
        fig = px.bar(pd.DataFrame({"Subject": [], "Hours": [], "Type": []}), x="Subject", y="Hours", color="Type")
    else:
        fig = px.bar(pd.DataFrame(data), x="Subject", y="Hours", color="Type", barmode="group", color_discrete_sequence=[BLUE, "#36c9a5"])
    return _layout(fig)


def weekly_progress_chart(sessions):
    rows = [{"Date": s["session_date"], "Hours": s["actual_hours"] if s["status"] == "Completed" else 0,
             "Planned": s["duration"]} for s in sessions]
    df = pd.DataFrame(rows, columns=["Date", "Hours", "Planned"])
    if df.empty:
        df = pd.DataFrame({"Date": [], "Hours": [], "Planned": []})
    else:
        df = df.groupby("Date", as_index=False)[["Hours", "Planned"]].sum()
    fig = px.bar(df, x="Date", y=["Hours", "Planned"], barmode="group", color_discrete_sequence=["#36c9a5", BLUE])
    fig.update_layout(yaxis_title="Study hours")
    return _layout(fig)


def priority_chart(subjects):
    df = pd.DataFrame([{"Subject": s["name"], "Priority": s["priority"], "Difficulty": s["difficulty"]} for s in subjects])
    return _layout(px.scatter(df, x="Priority", y="Subject", color="Difficulty", size="Priority", size_max=24,
                              color_discrete_map={"Easy": "#36c9a5", "Medium": "#f4b860", "Hard": "#ff6b77"}))


def hours_split_chart(subjects, sessions):
    done = {}
    for s in sessions:
        if s["status"] == "Completed":
            done[s["subject_id"]] = done.get(s["subject_id"], 0) + float(s["actual_hours"])
    completed = sum(done.values())
    remaining = sum(max(0, float(s["estimated_hours"]) - done.get(s["id"], 0)) for s in subjects)
    return _layout(px.pie(pd.DataFrame({"Status": ["Completed", "Remaining"], "Hours": [completed, remaining]}),
                          names="Status", values="Hours", hole=0.65, color="Status",
                          color_discrete_map={"Completed": "#36c9a5", "Remaining": BLUE}))
