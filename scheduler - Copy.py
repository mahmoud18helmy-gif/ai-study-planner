"""Deterministic rule-based planner using urgency, difficulty, priority and remaining work."""
from __future__ import annotations

from datetime import date, timedelta

DIFFICULTY_WEIGHT = {"Easy": 1.0, "Medium": 1.25, "Hard": 1.5}


def priority_score(subject: dict, day: date, remaining_hours: float) -> float:
    """Score = 35% urgency + 25% student priority + 25% difficulty + 15% remaining work.

    Each component is normalized to 0..1. Urgency rises as an exam approaches;
    expired exams receive a small floor so their work is not silently ignored.
    """
    days_left = max(0, (date.fromisoformat(subject["exam_date"]) - day).days)
    urgency = 1 / (1 + days_left / 7)
    priority = max(0, min(1, (int(subject["priority"]) - 1) / 4))
    difficulty = (DIFFICULTY_WEIGHT[subject["difficulty"]] - 1) / 0.5
    remaining = max(0, min(1, remaining_hours / max(float(subject["estimated_hours"]), 1)))
    expired_floor = 0.15 if days_left == 0 else 0
    return 0.35 * max(urgency, expired_floor) + 0.25 * priority + 0.25 * difficulty + 0.15 * remaining


def generate_schedule(subjects, start: date, planning_days: int, daily_hours: float,
                      completed_by_subject: dict[int, float] | None = None) -> list[tuple[int, date, float]]:
    """Greedily allocate short blocks across days, never exceeding daily capacity.

    A bounded day load and tie-breaking toward the least-loaded subject-day pair
    avoid stacking the entire plan onto one course. No randomness is used.
    """
    completed_by_subject = completed_by_subject or {}
    remaining = {int(s["id"]): max(0.0, float(s["estimated_hours"]) - completed_by_subject.get(int(s["id"]), 0.0)) for s in subjects}
    lookup = {int(s["id"]): s for s in subjects}
    planned: list[tuple[int, date, float]] = []
    block = min(1.0, daily_hours)
    if block <= 0:
        return planned
    for offset in range(max(0, planning_days)):
        day = start + timedelta(days=offset)
        day_left = daily_hours
        per_subject_today: dict[int, float] = {}
        while day_left > 1e-8:
            eligible = [sid for sid, left in remaining.items() if left > 1e-8]
            if not eligible:
                break
            sid = max(eligible, key=lambda x: (priority_score(lookup[x], day, remaining[x]) - 0.08 * per_subject_today.get(x, 0),
                                               -per_subject_today.get(x, 0), -x))
            amount = min(block, day_left, remaining[sid])
            planned.append((sid, day, round(amount, 2)))
            remaining[sid] -= amount
            day_left -= amount
            per_subject_today[sid] = per_subject_today.get(sid, 0) + amount
    return planned
