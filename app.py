"""
Habit Streak Tracker (PY-037) — Interactive Streamlit Interface.

Designed for Batch B-02 (Health & Wellness) to solve the student dropout problem:
"Students start habits like reading or coding daily and quit in a week."
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import altair as alt
import streamlit as st

import analytics
import database as db
import streak_engine as engine

st.set_page_config(
    page_title="Habit Streak Tracker | PY-037",
    page_icon="🔥",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
    .hero-banner {
        background: linear-gradient(125deg, #0d4f5c 0%, #146c78 55%, #1e887a 100%);
        color: #ffffff;
        padding: 1.4rem 1.75rem;
        border-radius: 16px;
        margin-bottom: 1.1rem;
        box-shadow: 0 8px 24px rgba(13, 79, 92, 0.18);
    }
    .hero-pill {
        display: inline-block;
        background: rgba(255, 255, 255, 0.16);
        border: 1px solid rgba(255, 255, 255, 0.25);
        border-radius: 999px;
        padding: 0.2rem 0.7rem;
        font-size: 0.78rem;
        font-weight: 600;
        margin-right: 0.45rem;
        margin-top: 0.35rem;
    }
    .kpi-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 14px;
        padding: 1rem 1.15rem;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    }
    .kpi-label {
        font-size: 0.8rem;
        color: #64748b;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.03em;
    }
    .kpi-value {
        font-size: 1.65rem;
        font-weight: 700;
        color: #0f172a;
        margin-top: 0.2rem;
    }
    .kpi-sub {
        font-size: 0.8rem;
        color: #475569;
        margin-top: 0.15rem;
    }
    .habit-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 14px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.75rem;
    }
    .risk-badge {
        display: inline-block;
        padding: 0.15rem 0.6rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 700;
    }
    .risk-low { background: #dcfce7; color: #166534; }
    .risk-watch { background: #fef3c7; color: #92400e; }
    .risk-high { background: #fee2e2; color: #991b1b; }
    .badge-card {
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 0.9rem;
        text-align: center;
        background: #ffffff;
        height: 100%;
    }
    .badge-locked {
        opacity: 0.5;
        background: #f8fafc;
    }
</style>
"""


def _ensure_initialized() -> None:
    """Initialize SQLite schema and seed demo habits on first launch."""
    db.init_db()
    if "seeded_check" not in st.session_state:
        if not db.list_habits(include_archived=True):
            db.seed_demo_data()
        st.session_state["seeded_check"] = True


def _risk_badge_html(risk_level: str) -> str:
    cls = {
        "Low": "risk-low",
        "Watch": "risk-watch",
        "High": "risk-high",
    }.get(risk_level, "risk-watch")
    label = {
        "Low": "Safe",
        "Watch": "Week-1 / Pending",
        "High": "Dropout Risk",
    }.get(risk_level, risk_level)
    return f"<span class='risk-badge {cls}'>{label}</span>"


def _render_kpi_card(label: str, value: str, sub: str) -> None:
    st.markdown(
        f"<div class='kpi-card'>"
        f"<div class='kpi-label'>{label}</div>"
        f"<div class='kpi-value'>{value}</div>"
        f"<div class='kpi-sub'>{sub}</div>"
        f"</div>",
        unsafe_allow_html=True,
    )


def _render_sidebar() -> tuple[date, str]:
    """Render sidebar controls and return (reference_date, category_filter)."""
    with st.sidebar:
        st.markdown("### ⚙️ Student Controls")
        current_name = db.get_meta("student_name", "Team Leader (Batch B-02)")
        new_name = st.text_input("Student / Team Name", value=current_name)
        if new_name.strip() and new_name.strip() != current_name:
            db.set_meta("student_name", new_name.strip())
            st.toast("Profile name updated!")

        ref_date = st.date_input(
            "Active Date (for live or demo check-ins)",
            value=date.today(),
            help="Defaults to today. Change to test streak continuity or backfill.",
        )

        category_filter = st.selectbox(
            "Filter by Category",
            options=["All Categories"] + db.CATEGORIES,
        )

        st.divider()
        st.markdown("### 🧪 Hackathon Demo Tools")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("Load Demo Data", width="stretch"):
                db.seed_demo_data(reference_date=ref_date)
                st.toast("Loaded 21-day student demo dataset!")
                st.rerun()
        with col2:
            if st.button("Clear All", width="stretch"):
                db.clear_all_data()
                st.toast("All habits and logs cleared.")
                st.rerun()

        st.divider()
        st.caption(
            "**Project Code:** PY-037\n\n"
            "**Domain:** Health & Wellness\n\n"
            "**Batch:** B-02 · Guide: Mrs. G. Pravalika"
        )

    return ref_date, category_filter


def _render_hero_and_kpis(
    student_name: str,
    habits: list[dict[str, Any]],
    metrics_map: dict[int, engine.HabitMetrics],
    shields: engine.ShieldBalance,
    gamification: engine.GamificationSummary,
) -> None:
    """Render top hackathon banner and 4 summary KPI cards."""
    st.markdown(
        f"""
        <div class="hero-banner">
            <div style="font-size:0.78rem;letter-spacing:0.06em;text-transform:uppercase;opacity:0.88;">
                Python Hackathon · A.Y. 2026-27 · Project PY-037
            </div>
            <div style="font-size:1.9rem;font-weight:800;margin:0.15rem 0;">
                🔥 Habit Streak Tracker
            </div>
            <div style="font-size:0.95rem;opacity:0.95;">
                Helping students beat the 7-day dropout wall in coding, reading, and wellness.
            </div>
            <div>
                <span class="hero-pill">👤 {student_name}</span>
                <span class="hero-pill">{gamification.level_icon} Lv {gamification.level_number}: {gamification.level_title} ({gamification.xp} XP)</span>
                <span class="hero-pill">🏥 Health &amp; Wellness · Batch B-02</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    total_habits = len(habits)
    done_today = sum(1 for m in metrics_map.values() if m.done_today)
    frozen_today = sum(1 for m in metrics_map.values() if m.frozen_today)
    best_active = max((m.current_streak for m in metrics_map.values()), default=0)
    at_risk_count = sum(1 for m in metrics_map.values() if m.risk_level in ("High", "Watch") and not m.done_today and not m.frozen_today)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        _render_kpi_card(
            "Today's Check-Ins",
            f"{done_today} / {total_habits}",
            f"{frozen_today} shielded today" if frozen_today else "Keep the chain unbroken",
        )
    with c2:
        _render_kpi_card(
            "Top Active Streak",
            f"{best_active} days",
            "Personal best keeps growing",
        )
    with c3:
        _render_kpi_card(
            "Streak Shields",
            f"🛡️ {shields.available}",
            f"{shields.checkins_to_next_shield} check-ins to next shield",
        )
    with c4:
        _render_kpi_card(
            "Needs Attention",
            f"{at_risk_count}",
            "Week-1 or pending today",
        )


def _render_rescue_alerts(
    habits: list[dict[str, Any]],
    metrics_map: dict[int, engine.HabitMetrics],
    shields: engine.ShieldBalance,
    ref_date: date,
) -> None:
    """Highlight habits at risk of quitting in Week 1 with 1-click rescue actions."""
    at_risk = [
        (h, metrics_map[int(h["id"])])
        for h in habits
        if metrics_map[int(h["id"])].risk_level == "High"
        and not metrics_map[int(h["id"])].done_today
        and not metrics_map[int(h["id"])].frozen_today
    ]
    if not at_risk:
        return

    st.warning(
        f"**🚨 7-Day Dropout Rescue Alert ({len(at_risk)} habit{'s' if len(at_risk) > 1 else ''}):** "
        "Students usually quit after missing a day in Week 1. Use a 2-minute tiny win or a Streak Shield right now!"
    )

    for habit, m in at_risk:
        hid = int(habit["id"])
        col_info, col_tiny, col_shield = st.columns([3, 1.3, 1.3])
        with col_info:
            st.markdown(
                f"**{habit['icon']} {habit['name']}** — {m.risk_reason}\n\n"
                f"💡 *{m.rescue_tip}*"
            )
        with col_tiny:
            if st.button("⚡ 2-Min Tiny Win", key=f"rescue_tiny_{hid}", width="stretch"):
                db.log_check_in(
                    habit_id=hid,
                    log_date=ref_date,
                    status="done",
                    minutes_spent=2,
                    mood=4,
                    note="2-minute tiny fallback completed to save streak!",
                )
                st.toast(f"Saved {habit['name']} with a 2-minute win!")
                st.rerun()
        with col_shield:
            disabled = shields.available <= 0
            if st.button(
                f"🛡️ Use Shield ({shields.available})",
                key=f"rescue_shield_{hid}",
                disabled=disabled,
                width="stretch",
            ):
                db.log_check_in(
                    habit_id=hid,
                    log_date=ref_date,
                    status="freeze",
                    minutes_spent=0,
                    mood=3,
                    note="Protected streak with Streak Shield.",
                )
                st.toast(f"Streak Shield applied to {habit['name']}!")
                st.rerun()


def _render_checkin_tab(
    habits: list[dict[str, Any]],
    all_check_ins: list[dict[str, Any]],
    metrics_map: dict[int, engine.HabitMetrics],
    shields: engine.ShieldBalance,
    ref_date: date,
) -> None:
    """Render today's habit cards, check-in actions, and backfill option."""
    if not habits:
        st.info("No active habits yet. Go to **➕ Manage Habits** or click **Load Demo Data** in the sidebar.")
        return

    _render_rescue_alerts(habits, metrics_map, shields, ref_date)

    checkins_by_habit: dict[int, list[dict[str, Any]]] = {}
    for row in all_check_ins:
        checkins_by_habit.setdefault(int(row["habit_id"]), []).append(row)

    for habit in habits:
        hid = int(habit["id"])
        m = metrics_map[hid]
        shield_note = f" (🛡️ {m.freezes_in_current_streak})" if m.freezes_in_current_streak else ""
        week1_tag = f" · Week 1 (Day {m.days_since_created}/7)" if m.in_week_one else ""

        with st.container(border=True):
            top_left, top_right = st.columns([3.5, 1.5])
            with top_left:
                st.markdown(
                    f"### {habit['icon']} {habit['name']} &nbsp; {_risk_badge_html(m.risk_level)}",
                    unsafe_allow_html=True,
                )
                st.caption(
                    f"Category: **{habit['category']}** · Target: **{habit['target_minutes']} min** · "
                    f"Reminder: **{habit['reminder_time']}**{week1_tag}"
                )
                if habit["why_statement"]:
                    st.markdown(f"**Why:** {habit['why_statement']}")
            with top_right:
                st.metric(
                    label="Current Streak",
                    value=f"🔥 {m.current_streak}d{shield_note}",
                    delta=f"Best: {m.longest_streak}d · 7d: {m.weekly_consistency_pct:.0f}%",
                )

            # Action row
            if m.done_today or m.frozen_today:
                status_text = "✅ Completed today!" if m.done_today else "🛡️ Protected by Streak Shield today!"
                c_status, c_undo = st.columns([4, 1])
                with c_status:
                    st.success(f"{status_text} {m.rescue_tip}")
                with c_undo:
                    if st.button("Undo Today", key=f"undo_{hid}", width="stretch"):
                        db.remove_check_in(hid, ref_date)
                        st.toast(f"Removed today's log for {habit['name']}.")
                        st.rerun()
            else:
                st.caption(f"💡 {m.rescue_tip}")
                c_min, c_mood, c_note = st.columns([1, 1, 2.2])
                with c_min:
                    mins = st.number_input(
                        "Minutes",
                        min_value=1,
                        max_value=300,
                        value=int(habit["target_minutes"]),
                        key=f"mins_{hid}",
                    )
                with c_mood:
                    mood = st.selectbox(
                        "Mood (1-5)",
                        options=[5, 4, 3, 2, 1],
                        index=1,
                        format_func=lambda v: {5: "5 😄", 4: "4 🙂", 3: "3 😐", 2: "2 😕", 1: "1 😫"}[v],
                        key=f"mood_{hid}",
                    )
                with c_note:
                    note = st.text_input(
                        "Quick Note (optional)",
                        placeholder="e.g. Solved 2 array problems / Read 10 pages",
                        key=f"note_{hid}",
                    )

                b1, b2, b3 = st.columns([1.4, 1.4, 1.4])
                with b1:
                    if st.button("✅ Complete Today", key=f"done_{hid}", type="primary", width="stretch"):
                        db.log_check_in(hid, ref_date, "done", int(mins), int(mood), note)
                        st.toast(f"Nice! +20 XP for {habit['name']}!")
                        st.rerun()
                with b2:
                    if st.button("⚡ Tiny 2-Min Win", key=f"tiny_{hid}", width="stretch"):
                        db.log_check_in(
                            hid,
                            ref_date,
                            "done",
                            2,
                            int(mood),
                            note or f"Tiny fallback: {habit['tiny_version'] or '2 mins'}",
                        )
                        st.toast(f"Tiny win logged for {habit['name']}!")
                        st.rerun()
                with b3:
                    if st.button(
                        f"🛡️ Use Shield ({shields.available})",
                        key=f"shield_{hid}",
                        disabled=shields.available <= 0,
                        width="stretch",
                    ):
                        db.log_check_in(hid, ref_date, "freeze", 0, 3, note or "Used Streak Shield.")
                        st.toast(f"Streak Shield activated for {habit['name']}!")
                        st.rerun()

            with st.expander("Recent Logs & Backfill Missed Date"):
                recent = checkins_by_habit.get(hid, [])[:7]
                if recent:
                    for log in recent:
                        icon = "✅" if log["status"] == "done" else "🛡️"
                        st.write(
                            f"{icon} **{log['log_date']}** — {log['minutes_spent']} min · "
                            f"Mood {log['mood']}/5"
                            + (f" · _{log['note']}_" if log["note"] else "")
                        )
                else:
                    st.caption("No check-ins logged yet.")

                bf1, bf2, bf3 = st.columns([1.4, 1, 1.2])
                with bf1:
                    backfill_date = st.date_input(
                        "Log past date",
                        value=ref_date - timedelta(days=1),
                        max_value=ref_date,
                        key=f"bf_date_{hid}",
                    )
                with bf2:
                    bf_mins = st.number_input(
                        "Mins",
                        min_value=1,
                        max_value=300,
                        value=int(habit["target_minutes"]),
                        key=f"bf_mins_{hid}",
                    )
                with bf3:
                    st.write("")
                    st.write("")
                    if st.button("Log Past Check-In", key=f"bf_btn_{hid}", width="stretch"):
                        db.log_check_in(hid, backfill_date, "done", int(bf_mins), 4, "Backfilled log.")
                        st.toast(f"Logged {habit['name']} for {backfill_date.isoformat()}!")
                        st.rerun()


def _render_analytics_tab(
    habits: list[dict[str, Any]],
    all_check_ins: list[dict[str, Any]],
    metrics_map: dict[int, engine.HabitMetrics],
    ref_date: date,
) -> None:
    """Render 12-week heatmap, 21-day completion trends, category breakdown, and CSV export."""
    if not habits:
        st.info("Add habits first to view consistency analytics.")
        return

    st.subheader("🗓️ 12-Week Consistency Heatmap")
    heatmap_html = analytics.render_heatmap_html(habits, all_check_ins, weeks=12, reference_date=ref_date)
    st.markdown(heatmap_html, unsafe_allow_html=True)

    st.write("")
    daily_df = analytics.build_daily_activity_df(habits, all_check_ins, days=21, reference_date=ref_date)
    cat_df = analytics.build_category_summary_df(habits, all_check_ins)

    col_left, col_right = st.columns([1.6, 1])
    with col_left:
        st.subheader("📈 21-Day Completion Trend")
        chart = (
            alt.Chart(daily_df)
            .mark_area(
                line={"color": "#0d7377", "strokeWidth": 2.5},
                color=alt.Gradient(
                    gradient="linear",
                    stops=[
                        alt.GradientStop(color="rgba(13,115,119,0.35)", offset=0),
                        alt.GradientStop(color="rgba(13,115,119,0.02)", offset=1),
                    ],
                    x1=1,
                    x2=1,
                    y1=1,
                    y2=0,
                ),
            )
            .encode(
                x=alt.X("Day:N", sort=None, title="Date"),
                y=alt.Y("Completion %:Q", scale=alt.Scale(domain=[0, 100]), title="Completion %"),
                tooltip=["Date", "Completed", "Minutes", "Completion %", "Avg Mood"],
            )
            .properties(height=280)
        )
        st.altair_chart(chart, width="stretch")

    with col_right:
        st.subheader("🧭 Category Breakdown")
        if not cat_df.empty:
            bar = (
                alt.Chart(cat_df)
                .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, color="#146c78")
                .encode(
                    x=alt.X("Check-ins:Q", title="Total Check-ins"),
                    y=alt.Y("Category:N", sort="-x", title=""),
                    tooltip=["Category", "Check-ins", "Total Minutes"],
                )
                .properties(height=280)
            )
            st.altair_chart(bar, width="stretch")

    st.subheader("📋 Habit Health Summary")
    summary_rows = []
    for h in habits:
        m = metrics_map[int(h["id"])]
        summary_rows.append(
            {
                "Habit": f"{h['icon']} {h['name']}",
                "Category": h["category"],
                "Current Streak": f"{m.current_streak}d",
                "Longest Streak": f"{m.longest_streak}d",
                "7-Day %": f"{m.weekly_consistency_pct:.1f}%",
                "Overall %": f"{m.overall_consistency_pct:.1f}%",
                "Total Mins": m.total_minutes,
                "Avg Mood": f"{m.avg_mood}/5" if m.avg_mood else "—",
                "Risk": m.risk_level,
            }
        )
    st.dataframe(summary_rows, width="stretch", hide_index=True)

    export_df = analytics.build_export_df(habits, all_check_ins)
    csv_bytes = export_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Export Check-In History (CSV)",
        data=csv_bytes,
        file_name=f"habit_streak_report_{ref_date.isoformat()}.csv",
        mime="text/csv",
    )


def _render_manage_tab(all_habits: list[dict[str, Any]], ref_date: date) -> None:
    """Render habit creation form and edit/archive/delete management controls."""
    st.subheader("➕ Create a Dropout-Proof Habit")
    with st.form("create_habit_form", clear_on_submit=True):
        c1, c2, c3 = st.columns([2.2, 1.3, 0.8])
        with c1:
            name = st.text_input("Habit Name", placeholder="e.g. Solve 2 LeetCode Problems")
        with c2:
            category = st.selectbox("Category", options=db.CATEGORIES)
        with c3:
            icon = st.text_input("Emoji Icon", value="🔥")

        c4, c5, c6 = st.columns(3)
        with c4:
            target_week = st.slider("Target Days / Week", min_value=1, max_value=7, value=7)
        with c5:
            target_mins = st.number_input("Daily Target (Minutes)", min_value=1, max_value=240, value=25)
        with c6:
            reminder = st.text_input("Preferred Time", value="20:00")

        why_stmt = st.text_input(
            "Personal 'Why' Statement",
            placeholder="Why does this matter when Week-1 motivation fades?",
        )
        tiny_ver = st.text_input(
            "2-Minute Tiny Fallback (for busy/tired days)",
            placeholder="e.g. Open IDE and write 5 lines of Python, or read 2 pages",
        )

        submitted = st.form_submit_button("Create Habit", type="primary")
        if submitted:
            if not name.strip():
                st.error("Please enter a habit name.")
            else:
                db.create_habit(
                    name=name,
                    category=category,
                    target_per_week=target_week,
                    target_minutes=int(target_mins),
                    reminder_time=reminder,
                    why_statement=why_stmt,
                    tiny_version=tiny_ver,
                    icon=icon.strip() or db.CATEGORY_ICONS.get(category, "🔥"),
                    created_date=ref_date,
                )
                st.toast(f"Created habit '{name.strip()}'!")
                st.rerun()

    st.divider()
    st.subheader("🛠️ Existing Habits")
    if not all_habits:
        st.caption("No habits created yet.")
        return

    for habit in all_habits:
        hid = int(habit["id"])
        archived = bool(habit["is_archived"])
        label = f"{habit['icon']} {habit['name']} ({habit['category']})" + (" [Archived]" if archived else "")
        with st.expander(label):
            with st.form(f"edit_form_{hid}"):
                ec1, ec2, ec3 = st.columns([2, 1.2, 0.8])
                with ec1:
                    e_name = st.text_input("Name", value=habit["name"])
                with ec2:
                    cat_idx = db.CATEGORIES.index(habit["category"]) if habit["category"] in db.CATEGORIES else 0
                    e_cat = st.selectbox("Category", options=db.CATEGORIES, index=cat_idx)
                with ec3:
                    e_icon = st.text_input("Icon", value=habit["icon"])

                ec4, ec5, ec6 = st.columns(3)
                with ec4:
                    e_week = st.slider("Days/Week", 1, 7, int(habit["target_per_week"]))
                with ec5:
                    e_mins = st.number_input("Minutes", 1, 240, int(habit["target_minutes"]))
                with ec6:
                    e_rem = st.text_input("Reminder", value=habit["reminder_time"])

                e_why = st.text_input("Why Statement", value=habit["why_statement"])
                e_tiny = st.text_input("2-Minute Tiny Fallback", value=habit["tiny_version"])

                if st.form_submit_button("Save Changes"):
                    db.update_habit(
                        hid,
                        e_name,
                        e_cat,
                        e_week,
                        int(e_mins),
                        e_rem,
                        e_why,
                        e_tiny,
                        e_icon.strip() or "🔥",
                    )
                    st.toast("Habit updated!")
                    st.rerun()

            ac1, ac2 = st.columns(2)
            with ac1:
                if archived:
                    if st.button("Unarchive Habit", key=f"unarch_{hid}", width="stretch"):
                        db.set_habit_archived(hid, False)
                        st.rerun()
                else:
                    if st.button("Archive Habit", key=f"arch_{hid}", width="stretch"):
                        db.set_habit_archived(hid, True)
                        st.rerun()
            with ac2:
                if st.button("🗑️ Delete Permanently", key=f"del_{hid}", width="stretch"):
                    db.delete_habit(hid)
                    st.toast(f"Deleted '{habit['name']}'.")
                    st.rerun()


def _render_badges_and_project_tab(gamification: engine.GamificationSummary) -> None:
    """Render student rank progress, achievement badges, and Hackathon PY-037 summary."""
    st.subheader(f"{gamification.level_icon} Level {gamification.level_number}: {gamification.level_title}")
    if gamification.next_level_xp is not None:
        st.progress(gamification.level_progress_pct / 100.0)
        st.caption(f"{gamification.xp} XP earned · Next rank at {gamification.next_level_xp} XP")
    else:
        st.progress(1.0)
        st.caption(f"{gamification.xp} XP earned · Maximum rank reached!")

    st.write("")
    st.subheader("🏅 Achievement Badges")
    cols = st.columns(4)
    for idx, badge in enumerate(gamification.badges):
        with cols[idx % 4]:
            cls = "badge-card" if badge.unlocked else "badge-card badge-locked"
            status_txt = "Unlocked" if badge.unlocked else "Locked"
            st.markdown(
                f"<div class='{cls}'>"
                f"<div style='font-size:2rem;'>{badge.icon}</div>"
                f"<div style='font-weight:700;margin-top:0.35rem;'>{badge.title}</div>"
                f"<div style='font-size:0.78rem;color:#475569;margin:0.3rem 0;'>{badge.description}</div>"
                f"<div style='font-size:0.72rem;font-weight:700;color:#0f766e;'>{status_txt}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )

    st.divider()
    st.subheader("🎓 Hackathon Project Overview (PY-037)")
    st.markdown(
        """
        - **Problem Statement:** *Students start habits like reading or coding daily and quit in a week.*
        - **Why Students Quit in Week 1:** Over-ambitious targets (e.g., 60 mins on Day 1), all-or-nothing streak resets after a single exam/busy day, and invisible progress.
        - **How This App Solves It:**
          1. **2-Minute Tiny Fallback:** Every habit stores a micro-version (e.g., *2 pages* or *15 lines of Python*) for low-energy days so the habit loop never breaks.
          2. **Streak Shields (Freeze Tokens):** Students start with 2 shields and earn +1 shield every 7 completed check-ins, preventing one missed day from wiping out progress.
          3. **Week-1 Dropout Risk Radar:** Automatically flags Day 1–7 habits in danger and surfaces 1-click rescue actions.
          4. **Visual Feedback & Gamification:** 12-week contribution heatmap, mood/consistency tracking, XP levels, and milestone badges.
        """
    )


def main() -> None:
    """Main Streamlit entry point."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    _ensure_initialized()

    ref_date, category_filter = _render_sidebar()
    student_name = db.get_meta("student_name", "Team Leader (Batch B-02)")

    all_habits = db.list_habits(include_archived=True)
    active_habits = [h for h in all_habits if not h["is_archived"]]
    if category_filter != "All Categories":
        filtered_habits = [h for h in active_habits if h["category"] == category_filter]
    else:
        filtered_habits = active_habits

    all_check_ins = db.list_check_ins()
    checkins_by_habit: dict[int, list[dict[str, Any]]] = {}
    for row in all_check_ins:
        checkins_by_habit.setdefault(int(row["habit_id"]), []).append(row)

    all_metrics_map = {
        int(h["id"]): engine.compute_habit_metrics(
            h, checkins_by_habit.get(int(h["id"]), []), reference_date=ref_date
        )
        for h in active_habits
    }
    filtered_metrics_map = {
        int(h["id"]): all_metrics_map[int(h["id"])] for h in filtered_habits
    }

    shields = engine.compute_shield_balance(all_check_ins)
    gamification = engine.compute_gamification(active_habits, all_check_ins, all_metrics_map)

    _render_hero_and_kpis(student_name, filtered_habits, filtered_metrics_map, shields, gamification)

    tab_checkin, tab_analytics, tab_manage, tab_badges = st.tabs(
        [
            "🔥 Today's Check-In",
            "📊 Analytics & Heatmap",
            "➕ Manage Habits",
            "🏆 Badges & PY-037 Info",
        ]
    )

    with tab_checkin:
        _render_checkin_tab(filtered_habits, all_check_ins, filtered_metrics_map, shields, ref_date)
    with tab_analytics:
        _render_analytics_tab(filtered_habits, all_check_ins, filtered_metrics_map, ref_date)
    with tab_manage:
        _render_manage_tab(all_habits, ref_date)
    with tab_badges:
        _render_badges_and_project_tab(gamification)


if __name__ == "__main__":
    main()
