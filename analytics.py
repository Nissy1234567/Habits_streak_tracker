"""
Analytics, trend aggregation, CSV export, and GitHub-style consistency
heatmap rendering for Habit Streak Tracker (PY-037).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

import pandas as pd


def build_daily_activity_df(
    habits: list[dict[str, Any]],
    check_ins: list[dict[str, Any]],
    days: int = 21,
    reference_date: date | None = None,
) -> pd.DataFrame:
    """Return a day-by-day DataFrame of completed habits, minutes spent, and mood."""
    today = reference_date or date.today()
    start = today - timedelta(days=days - 1)
    active_count = max(1, len(habits))

    done_by_day: dict[date, int] = defaultdict(int)
    minutes_by_day: dict[date, int] = defaultdict(int)
    moods_by_day: dict[date, list[int]] = defaultdict(list)

    for row in check_ins:
        dt = date.fromisoformat(row["log_date"])
        if start <= dt <= today and row["status"] == "done":
            done_by_day[dt] += 1
            minutes_by_day[dt] += int(row.get("minutes_spent", 0))
            moods_by_day[dt].append(int(row.get("mood", 4)))

    records = []
    for offset in range(days):
        dt = start + timedelta(days=offset)
        completed = done_by_day[dt]
        moods = moods_by_day[dt]
        avg_mood = round(sum(moods) / len(moods), 2) if moods else None
        records.append(
            {
                "Date": dt.isoformat(),
                "Day": dt.strftime("%b %d"),
                "Completed": completed,
                "Minutes": minutes_by_day[dt],
                "Completion %": round(min(100.0, (completed / active_count) * 100.0), 1),
                "Avg Mood": avg_mood,
            }
        )

    return pd.DataFrame(records)


def build_category_summary_df(
    habits: list[dict[str, Any]],
    check_ins: list[dict[str, Any]],
) -> pd.DataFrame:
    """Summarize total completions and minutes spent per habit category."""
    habit_cat = {int(h["id"]): h["category"] for h in habits}
    done_counts: dict[str, int] = defaultdict(int)
    minutes_counts: dict[str, int] = defaultdict(int)

    for h in habits:
        done_counts.setdefault(h["category"], 0)
        minutes_counts.setdefault(h["category"], 0)

    for row in check_ins:
        if row["status"] != "done":
            continue
        cat = habit_cat.get(int(row["habit_id"]))
        if cat:
            done_counts[cat] += 1
            minutes_counts[cat] += int(row.get("minutes_spent", 0))

    rows = [
        {
            "Category": cat,
            "Check-ins": done_counts[cat],
            "Total Minutes": minutes_counts[cat],
        }
        for cat in sorted(done_counts.keys())
    ]
    return pd.DataFrame(rows)


def build_export_df(
    habits: list[dict[str, Any]],
    check_ins: list[dict[str, Any]],
) -> pd.DataFrame:
    """Join habits with check-ins into a clean DataFrame for CSV download."""
    habit_map = {int(h["id"]): h for h in habits}
    rows = []
    for row in check_ins:
        h = habit_map.get(int(row["habit_id"]), {})
        rows.append(
            {
                "log_date": row["log_date"],
                "habit_name": h.get("name", f"Habit #{row['habit_id']}"),
                "category": h.get("category", ""),
                "status": row["status"],
                "minutes_spent": row["minutes_spent"],
                "mood": row["mood"],
                "note": row["note"],
            }
        )
    return pd.DataFrame(rows)


def render_heatmap_html(
    habits: list[dict[str, Any]],
    check_ins: list[dict[str, Any]],
    weeks: int = 12,
    reference_date: date | None = None,
) -> str:
    """
    Generate a clean GitHub-style HTML contribution heatmap for the past `weeks`
    weeks (Monday -> Sunday columns).
    """
    today = reference_date or date.today()
    # Align grid start to Monday of (weeks - 1) weeks ago
    current_monday = today - timedelta(days=today.weekday())
    grid_start = current_monday - timedelta(weeks=weeks - 1)

    active_total = max(1, len(habits))
    done_by_day: dict[date, int] = defaultdict(int)
    freeze_by_day: dict[date, int] = defaultdict(int)

    for row in check_ins:
        dt = date.fromisoformat(row["log_date"])
        if grid_start <= dt <= today:
            if row["status"] == "done":
                done_by_day[dt] += 1
            elif row["status"] == "freeze":
                freeze_by_day[dt] += 1

    def _cell_color(dt: date) -> tuple[str, str]:
        if dt > today:
            return ("#f1f5f9", "Future")
        count = done_by_day[dt]
        freezes = freeze_by_day[dt]
        if count == 0 and freezes > 0:
            return ("#bae6fd", f"{dt.isoformat()}: {freezes} Streak Shield(s) used")
        if count == 0:
            return ("#e2e8f0", f"{dt.isoformat()}: 0 check-ins")
        ratio = count / active_total
        if ratio <= 0.34:
            color = "#86efac"
        elif ratio <= 0.67:
            color = "#22c55e"
        else:
            color = "#15803d"
        return (color, f"{dt.isoformat()}: {count}/{active_total} completed")

    day_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    columns_html = []

    for w in range(weeks):
        week_start = grid_start + timedelta(weeks=w)
        month_tag = week_start.strftime("%b") if week_start.day <= 7 or w == 0 else "&nbsp;"
        cells = [
            f"<div style='font-size:10px;color:#64748b;height:14px;line-height:14px;text-align:center;'>{month_tag}</div>"
        ]
        for d in range(7):
            cell_dt = week_start + timedelta(days=d)
            color, tooltip = _cell_color(cell_dt)
            border = "2px solid #0f766e" if cell_dt == today else "1px solid rgba(15,23,42,0.06)"
            cells.append(
                f"<div title='{tooltip}' style='width:18px;height:18px;border-radius:4px;"
                f"background:{color};border:{border};margin:2px auto;'></div>"
            )
        columns_html.append(
            "<div style='display:flex;flex-direction:column;align-items:center;'>"
            + "".join(cells)
            + "</div>"
        )

    label_col = (
        "<div style='display:flex;flex-direction:column;margin-right:6px;'>"
        "<div style='height:14px;'></div>"
        + "".join(
            f"<div style='height:18px;line-height:18px;font-size:10px;color:#64748b;margin:2px 0;'>{lbl}</div>"
            for lbl in day_labels
        )
        + "</div>"
    )

    legend = (
        "<div style='display:flex;align-items:center;gap:8px;margin-top:10px;font-size:11px;color:#475569;flex-wrap:wrap;'>"
        "<span>Less</span>"
        "<span style='width:12px;height:12px;border-radius:3px;background:#e2e8f0;display:inline-block;'></span>"
        "<span style='width:12px;height:12px;border-radius:3px;background:#86efac;display:inline-block;'></span>"
        "<span style='width:12px;height:12px;border-radius:3px;background:#22c55e;display:inline-block;'></span>"
        "<span style='width:12px;height:12px;border-radius:3px;background:#15803d;display:inline-block;'></span>"
        "<span>More</span>"
        "<span style='margin-left:12px;width:12px;height:12px;border-radius:3px;background:#bae6fd;display:inline-block;'></span>"
        "<span>Shield Used</span>"
        "</div>"
    )

    return (
        "<div style='background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;padding:14px 16px;'>"
        "<div style='display:flex;align-items:flex-start;overflow-x:auto;'>"
        + label_col
        + "".join(columns_html)
        + "</div>"
        + legend
        + "</div>"
    )
