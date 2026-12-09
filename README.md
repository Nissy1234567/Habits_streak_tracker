# 🔥 Habit Streak Tracker (PY-037)

**Python Hackathon · A.Y. 2026–27**  
- **Project Code:** `PY-037`  
- **Domain:** Health & Wellness  
- **Batch:** `B-02`  
- **Project Guide:** Mrs. G. Pravalika  

---

## 🎯 Problem Statement
> *"Students start habits like reading or coding daily and quit in a week."*

Most habit trackers simply reset a counter to `0` after a single missed exam day or hectic schedule, causing discouragement and Week-1 dropout.

## 💡 Solution Features
1. **7-Day Dropout Risk Radar:** Automatically flags habits in the Day 1–7 danger zone (`Safe`, `Week-1 / Pending`, or `Dropout Risk`) and surfaces 1-click rescue actions.
2. **2-Minute Tiny Fallback:** Every habit stores a micro-goal (e.g., *"Read 2 pages"* or *"Write 15 lines of Python"*) so tired students keep the habit loop alive instead of quitting.
3. **Streak Shields (Freeze Tokens):** Students start with **2 Starter Shields** and earn **+1 Bonus Shield** every 7 completed check-ins to bridge busy days without losing streaks.
4. **12-Week Consistency Heatmap & Analytics:** Interactive GitHub-style contribution grid, 21-day completion trend chart, mood/time tracking, category breakdown, and CSV export.
5. **Gamification (XP, Levels & Badges):** Earn XP per check-in and unlock milestones like *Week-1 Survivor*, *Zero-Quit Coder*, and *Smart Recovery*.
6. **Persistent SQLite Storage + Demo Mode:** Local `habits.db` database with a 1-click 21-day student demo dataset for instant hackathon evaluation.

---

## 📁 Project Structure
```text
Habits_streak_tracker/
├── app.py                  # Main Streamlit web interface
├── database.py             # SQLite CRUD, schema, and demo dataset seeder
├── streak_engine.py        # Streak math, Streak Shields, Week-1 risk analyzer, XP/badges
├── analytics.py            # Pandas aggregations, CSV export, and HTML contribution heatmap
├── test_habit_tracker.py   # Unit tests for engine, DB, and analytics
├── requirements.txt        # Python dependencies
└── README.md               # Project documentation
```

---

## 🚀 How to Run
1. Install dependencies (if not already installed):
   ```bash
   pip install -r requirements.txt
   ```
2. Run the unit tests:
   ```bash
   python -m unittest test_habit_tracker.py -v
   ```
3. Launch the Streamlit web interface:
   ```bash
   streamlit run app.py
   ```
