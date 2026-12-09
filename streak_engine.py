"""
Core streak calculation, 7-day dropout prevention, Streak Shield economy,
and student gamification engine for Habit Streak Tracker (PY-037).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

STARTER_SHIELDS = 2
CHECKINS_PER_BONUS_SHIELD = 7

LEVEL_TIERS = [
    (0, "Habit Starter", "🌱"),
    (150, "Week-1 Survivor", "🛡️"),
    (350, "Routine Builder", "🧱"),
    (700, "Streak Master", "🔥"),
    (1200, "Habit Architect", "🏆"),
]


@dataclass(frozen=True)
class HabitMetrics:
    habit_id: int
    current_streak: int
    longest_streak: int
    freezes_in_current_streak: int
    total_done: int
    total_freezes: int
    total_minutes: int
    done_today: bool
    frozen_today: bool
    missed_yesterday: bool
    days_since_created: int
    in_week_one: bool
    weekly_done: int
    weekly_consistency_pct: float
    overall_consistency_pct: float
    risk_level: str  # "Low", "Watch", "High"
    risk_reason: str
    rescue_tip: str
    avg_mood: float


@dataclass(frozen=True)
class ShieldBalance:
    starter: int
    earned_bonus: int
    used: int
    available: int
    checkins_to_next_shield: int


@dataclass(frozen=True)
class Badge:
    code: str
    title: str
    icon: str
    description: str
    unlocked: bool


@dataclass(frozen=True)
class GamificationSummary:
    xp: int
    level_number: int
    level_title: str
    level_icon: str
    next_level_xp: int | None
    level_progress_pct: float
    badges: list[Badge]


def _parse_date(value: date | str) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(value)


def _walk_active_chain(
    status_by_date: dict[date, str],
    start_date: date,
) -> tuple[int, int]:
    """Walk backwards day-by-day counting 'done' days bridged by 'freeze' days."""
    done_count = 0
    freeze_count = 0
    cursor = start_date

    while cursor in status_by_date:
        status = status_by_date[cursor]
        if status == "done":
            done_count += 1
        else:
            freeze_count += 1
        cursor -= timedelta(days=1)

    return done_count, freeze_count


def _compute_longest_streak(status_by_date: dict[date, str]) -> int:
    """Compute the longest consecutive run of 'done' days (bridged by 'freeze')."""
    if not status_by_date:
        return 0

    sorted_dates = sorted(status_by_date.keys())
    best = 0
    current_run_done = 0
    prev_date: date | None = None

    for dt in sorted_dates:
        if prev_date is not None and (dt - prev_date).days == 1:
            if status_by_date[dt] == "done":
                current_run_done += 1
        else:
            current_run_done = 1 if status_by_date[dt] == "done" else 0

        if current_run_done > best:
            best = current_run_done
        prev_date = dt

    return best


def _assess_dropout_risk(
    habit: dict[str, Any],
    done_today: bool,
    frozen_today: bool,
    missed_yesterday: bool,
    current_streak: int,
    days_since_created: int,
    in_week_one: bool,
    weekly_consistency_pct: float,
) -> tuple[str, str, str]:
    """
    Detect whether a student is entering or failing the critical 7-day quit window
    and return (risk_level, risk_reason, rescue_tip).
    """
    tiny = habit.get("tiny_version") or f"Spend just 2 minutes on {habit['name']}"

    if done_today or frozen_today:
        if in_week_one:
            return (
                "Low",
                f"Day {days_since_created} of Week 1 secured today.",
                "Great momentum! Protect tomorrow by checking in right after your reminder.",
            )
        return (
            "Low",
            "Checked in today — streak is safe.",
            "Keep stacking days. Every 7 completions earns a Streak Shield.",
        )

    if in_week_one and missed_yesterday:
        return (
            "High",
            f"Week-1 danger zone (Day {days_since_created}): yesterday was missed.",
            f"Never miss twice! Skip the full {habit['target_minutes']}m target and just do the tiny version: \"{tiny}\".",
        )

    if missed_yesterday and current_streak == 0:
        return (
            "High",
            "Streak reset after missing yesterday.",
            f"Restart effortlessly today with your 2-minute fallback: \"{tiny}\".",
        )

    if in_week_one and 3 <= days_since_created <= 7:
        return (
            "Watch",
            f"Day {days_since_created} of 7 — most students quit between Day 3 and Day 7.",
            f"Beat the Week-1 wall! If tired, complete the mini-goal: \"{tiny}\".",
        )

    if weekly_consistency_pct < 60.0 and days_since_created >= 4:
        return (
            "Watch",
            f"Weekly consistency dipped to {weekly_consistency_pct:.0f}%.",
            f"Do a quick 2-minute check-in (\"{tiny}\") or deploy a Streak Shield if swamped.",
        )

    return (
        "Watch",
        "Waiting for today's check-in to extend your streak.",
        f"Lock in today before {habit.get('reminder_time', 'bedtime')} — tiny fallback: \"{tiny}\".",
    )


def compute_habit_metrics(
    habit: dict[str, Any],
    habit_check_ins: list[dict[str, Any]],
    reference_date: date | None = None,
) -> HabitMetrics:
    """Compute streak, consistency, mood, and Week-1 dropout risk metrics for a habit."""
    today = reference_date or date.today()
    created_dt = _parse_date(habit["created_date"])
    days_since_created = max(1, (today - created_dt).days + 1)
    in_week_one = days_since_created <= 7

    status_by_date: dict[date, str] = {}
    total_minutes = 0
    mood_values: list[int] = []
    total_done = 0
    total_freezes = 0

    for row in habit_check_ins:
        dt = _parse_date(row["log_date"])
        if dt > today:
            continue
        status = row["status"]
        status_by_date[dt] = status
        if status == "done":
            total_done += 1
            total_minutes += int(row.get("minutes_spent", 0))
            mood_values.append(int(row.get("mood", 4)))
        else:
            total_freezes += 1

    done_today = status_by_date.get(today) == "done"
    frozen_today = status_by_date.get(today) == "freeze"
    yesterday = today - timedelta(days=1)
    missed_yesterday = (days_since_created >= 2) and (yesterday not in status_by_date)

    if today in status_by_date:
        current_streak, freezes_in_current = _walk_active_chain(status_by_date, today)
    elif yesterday in status_by_date:
        current_streak, freezes_in_current = _walk_active_chain(status_by_date, yesterday)
    else:
        current_streak, freezes_in_current = 0, 0

    longest_streak = _compute_longest_streak(status_by_date)

    # Last 7-day window bounded by created_date
    window_start = max(created_dt, today - timedelta(days=6))
    window_days = max(1, (today - window_start).days + 1)
    weekly_done = sum(
        1
        for dt, st in status_by_date.items()
        if window_start <= dt <= today and st == "done"
    )
    target_per_week = max(1, min(7, int(habit.get("target_per_week", 7))))
    expected_weekly = max(1.0, min(float(window_days), float(target_per_week) * (window_days / 7.0)))
    weekly_consistency_pct = min(100.0, (weekly_done / expected_weekly) * 100.0)

    expected_overall = max(1.0, days_since_created * (target_per_week / 7.0))
    overall_consistency_pct = min(100.0, (total_done / expected_overall) * 100.0)

    avg_mood = sum(mood_values) / len(mood_values) if mood_values else 0.0

    risk_level, risk_reason, rescue_tip = _assess_dropout_risk(
        habit=habit,
        done_today=done_today,
        frozen_today=frozen_today,
        missed_yesterday=missed_yesterday,
        current_streak=current_streak,
        days_since_created=days_since_created,
        in_week_one=in_week_one,
        weekly_consistency_pct=weekly_consistency_pct,
    )

    return HabitMetrics(
        habit_id=int(habit["id"]),
        current_streak=current_streak,
        longest_streak=longest_streak,
        freezes_in_current_streak=freezes_in_current,
        total_done=total_done,
        total_freezes=total_freezes,
        total_minutes=total_minutes,
        done_today=done_today,
        frozen_today=frozen_today,
        missed_yesterday=missed_yesterday,
        days_since_created=days_since_created,
        in_week_one=in_week_one,
        weekly_done=weekly_done,
        weekly_consistency_pct=round(weekly_consistency_pct, 1),
        overall_consistency_pct=round(overall_consistency_pct, 1),
        risk_level=risk_level,
        risk_reason=risk_reason,
        rescue_tip=rescue_tip,
        avg_mood=round(avg_mood, 2),
    )


def compute_shield_balance(all_check_ins: list[dict[str, Any]]) -> ShieldBalance:
    """Calculate starter, earned bonus, used, and remaining Streak Shields."""
    total_done = sum(1 for row in all_check_ins if row["status"] == "done")
    used = sum(1 for row in all_check_ins if row["status"] == "freeze")
    earned_bonus = total_done // CHECKINS_PER_BONUS_SHIELD
    available = max(0, STARTER_SHIELDS + earned_bonus - used)
    remainder = total_done % CHECKINS_PER_BONUS_SHIELD
    to_next = CHECKINS_PER_BONUS_SHIELD - remainder if remainder != 0 else CHECKINS_PER_BONUS_SHIELD

    return ShieldBalance(
        starter=STARTER_SHIELDS,
        earned_bonus=earned_bonus,
        used=used,
        available=available,
        checkins_to_next_shield=to_next,
    )


def compute_gamification(
    habits: list[dict[str, Any]],
    all_check_ins: list[dict[str, Any]],
    metrics_by_habit: dict[int, HabitMetrics],
) -> GamificationSummary:
    """Compute student XP, rank level, and achievement badges."""
    total_done = sum(1 for row in all_check_ins if row["status"] == "done")
    total_freezes = sum(1 for row in all_check_ins if row["status"] == "freeze")
    best_streak = max((m.longest_streak for m in metrics_by_habit.values()), default=0)
    total_minutes = sum(m.total_minutes for m in metrics_by_habit.values())

    xp = (total_done * 20) + sum(m.longest_streak * 5 for m in metrics_by_habit.values())

    level_number = 1
    level_title = LEVEL_TIERS[0][1]
    level_icon = LEVEL_TIERS[0][2]
    current_floor = 0
    next_level_xp: int | None = LEVEL_TIERS[1][0]

    for idx, (threshold, title, icon) in enumerate(LEVEL_TIERS):
        if xp >= threshold:
            level_number = idx + 1
            level_title = title
            level_icon = icon
            current_floor = threshold
            next_level_xp = LEVEL_TIERS[idx + 1][0] if idx + 1 < len(LEVEL_TIERS) else None

    if next_level_xp is None:
        progress_pct = 100.0
    else:
        span = max(1, next_level_xp - current_floor)
        progress_pct = min(100.0, ((xp - current_floor) / span) * 100.0)

    coding_done = any(
        h["category"] == "Coding" and metrics_by_habit.get(int(h["id"])) and metrics_by_habit[int(h["id"])].longest_streak >= 5
        for h in habits
    )
    reading_done = any(
        h["category"] == "Reading" and metrics_by_habit.get(int(h["id"])) and metrics_by_habit[int(h["id"])].total_done >= 3
        for h in habits
    )

    badges = [
        Badge(
            code="first_step",
            title="First Spark",
            icon="✨",
            description="Complete your very first habit check-in.",
            unlocked=total_done >= 1,
        ),
        Badge(
            code="week1_survivor",
            title="Week-1 Survivor",
            icon="🛡️",
            description="Reach a 7-day streak on any habit (beat the 7-day quit wall!).",
            unlocked=best_streak >= 7,
        ),
        Badge(
            code="fortnight_focus",
            title="14-Day Builder",
            icon="🔥",
            description="Maintain a 14-day streak on a habit.",
            unlocked=best_streak >= 14,
        ),
        Badge(
            code="shield_tactician",
            title="Smart Recovery",
            icon="❄️",
            description="Use a Streak Shield instead of quitting on a busy day.",
            unlocked=total_freezes >= 1,
        ),
        Badge(
            code="code_streak",
            title="Zero-Quit Coder",
            icon="💻",
            description="Hit a 5-day streak in a Coding habit.",
            unlocked=coding_done,
        ),
        Badge(
            code="page_turner",
            title="Page Turner",
            icon="📚",
            description="Log at least 3 sessions in a Reading habit.",
            unlocked=reading_done,
        ),
        Badge(
            code="deep_hours",
            title="5-Hour Club",
            icon="⏱️",
            description="Accumulate 300+ minutes across all habits.",
            unlocked=total_minutes >= 300,
        ),
    ]

    return GamificationSummary(
        xp=xp,
        level_number=level_number,
        level_title=level_title,
        level_icon=level_icon,
        next_level_xp=next_level_xp,
        level_progress_pct=round(progress_pct, 1),
        badges=badges,
    )
