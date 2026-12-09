"""
Unit tests for database persistence, streak engine, Week-1 dropout detection,
Streak Shield economy, and analytics helpers (PY-037).
"""

from __future__ import annotations

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import analytics
import database as db
import streak_engine as engine


class HabitTrackerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "test_habits.db"
        db.init_db(self.db_path)
        self.today = date(2026, 12, 8)

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    def test_crud_and_check_in_upsert(self) -> None:
        hid = db.create_habit(
            name="Solve 2 Python Problems",
            category="Coding",
            target_per_week=7,
            target_minutes=30,
            why_statement="Build problem-solving speed.",
            tiny_version="Write 10 lines of code.",
            created_date=self.today - timedelta(days=3),
            db_path=self.db_path,
        )
        habits = db.list_habits(db_path=self.db_path)
        self.assertEqual(len(habits), 1)
        self.assertEqual(habits[0]["name"], "Solve 2 Python Problems")

        db.log_check_in(hid, self.today, "done", 25, 4, "First pass", db_path=self.db_path)
        db.log_check_in(hid, self.today, "done", 40, 5, "Updated note", db_path=self.db_path)
        logs = db.list_check_ins(hid, db_path=self.db_path)
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]["minutes_spent"], 40)
        self.assertEqual(logs[0]["mood"], 5)

        db.remove_check_in(hid, self.today, db_path=self.db_path)
        self.assertEqual(len(db.list_check_ins(hid, db_path=self.db_path)), 0)

    def test_streak_with_freeze_bridge(self) -> None:
        hid = db.create_habit(
            name="Read 15 Pages",
            category="Reading",
            created_date=self.today - timedelta(days=5),
            db_path=self.db_path,
        )
        # Day -4, -3 done; -2 freeze; -1, 0 done -> 4 'done' days bridged by 1 freeze
        db.log_check_in(hid, self.today - timedelta(days=4), "done", 20, 4, db_path=self.db_path)
        db.log_check_in(hid, self.today - timedelta(days=3), "done", 20, 4, db_path=self.db_path)
        db.log_check_in(hid, self.today - timedelta(days=2), "freeze", 0, 3, db_path=self.db_path)
        db.log_check_in(hid, self.today - timedelta(days=1), "done", 20, 5, db_path=self.db_path)
        db.log_check_in(hid, self.today, "done", 25, 5, db_path=self.db_path)

        habit = db.list_habits(db_path=self.db_path)[0]
        logs = db.list_check_ins(hid, db_path=self.db_path)
        metrics = engine.compute_habit_metrics(habit, logs, reference_date=self.today)

        self.assertEqual(metrics.current_streak, 4)
        self.assertEqual(metrics.longest_streak, 4)
        self.assertEqual(metrics.freezes_in_current_streak, 1)
        self.assertTrue(metrics.done_today)
        self.assertEqual(metrics.risk_level, "Low")

    def test_week1_dropout_risk_detection(self) -> None:
        hid = db.create_habit(
            name="Morning Reading",
            category="Reading",
            tiny_version="Read 2 pages",
            created_date=self.today - timedelta(days=4),
            db_path=self.db_path,
        )
        # Checked in days -4, -3, -2, missed yesterday (-1) and not yet logged today
        for offset in (4, 3, 2):
            db.log_check_in(hid, self.today - timedelta(days=offset), "done", 15, 4, db_path=self.db_path)

        habit = db.list_habits(db_path=self.db_path)[0]
        logs = db.list_check_ins(hid, db_path=self.db_path)
        metrics = engine.compute_habit_metrics(habit, logs, reference_date=self.today)

        self.assertEqual(metrics.current_streak, 0)
        self.assertTrue(metrics.in_week_one)
        self.assertTrue(metrics.missed_yesterday)
        self.assertEqual(metrics.risk_level, "High")
        self.assertIn("Read 2 pages", metrics.rescue_tip)

    def test_shield_balance_and_demo_analytics(self) -> None:
        db.seed_demo_data(reference_date=self.today, db_path=self.db_path)
        habits = db.list_habits(db_path=self.db_path)
        check_ins = db.list_check_ins(db_path=self.db_path)

        self.assertEqual(len(habits), 5)
        shields = engine.compute_shield_balance(check_ins)
        total_done = sum(1 for c in check_ins if c["status"] == "done")
        total_freeze = sum(1 for c in check_ins if c["status"] == "freeze")
        expected_avail = engine.STARTER_SHIELDS + (total_done // engine.CHECKINS_PER_BONUS_SHIELD) - total_freeze
        self.assertEqual(shields.available, expected_avail)

        daily_df = analytics.build_daily_activity_df(habits, check_ins, days=14, reference_date=self.today)
        self.assertEqual(len(daily_df), 14)

        heatmap_html = analytics.render_heatmap_html(habits, check_ins, weeks=8, reference_date=self.today)
        self.assertIn("Shield Used", heatmap_html)


if __name__ == "__main__":
    unittest.main()
