
import csv
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure


APP_NAME = "FitTrack Pro"
DB_PATH = Path(__file__).with_name("fitness_tracker.db")

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class FitnessDatabase:
    """All SQLite operations are kept in one class."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.execute("PRAGMA journal_mode = WAL")
        self.create_tables()

    def create_tables(self):
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                name TEXT NOT NULL DEFAULT 'Akshat',
                age INTEGER NOT NULL DEFAULT 19,
                height_cm REAL NOT NULL DEFAULT 175,
                gender TEXT NOT NULL DEFAULT 'Male',
                activity_level TEXT NOT NULL DEFAULT 'Moderately Active',
                calorie_goal INTEGER NOT NULL DEFAULT 2200,
                protein_goal INTEGER NOT NULL DEFAULT 140,
                water_goal REAL NOT NULL DEFAULT 3.0,
                steps_goal INTEGER NOT NULL DEFAULT 10000
            );

            CREATE TABLE IF NOT EXISTS daily_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                log_date TEXT NOT NULL UNIQUE,
                weight_kg REAL,
                calories INTEGER DEFAULT 0,
                protein_g REAL DEFAULT 0,
                water_l REAL DEFAULT 0,
                sleep_hours REAL DEFAULT 0,
                steps INTEGER DEFAULT 0,
                mood TEXT DEFAULT 'Good',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS workouts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workout_date TEXT NOT NULL,
                exercise TEXT NOT NULL,
                muscle_group TEXT NOT NULL,
                sets INTEGER NOT NULL,
                reps INTEGER NOT NULL,
                weight_kg REAL DEFAULT 0,
                duration_min INTEGER DEFAULT 0,
                calories_burned INTEGER DEFAULT 0,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                target_value REAL NOT NULL,
                current_value REAL NOT NULL DEFAULT 0,
                unit TEXT NOT NULL,
                target_date TEXT,
                status TEXT NOT NULL DEFAULT 'Active',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        self.connection.execute("INSERT OR IGNORE INTO profile (id) VALUES (1)")
        self.connection.commit()

    def fetch_one(self, query, params=()):
        return self.connection.execute(query, params).fetchone()

    def fetch_all(self, query, params=()):
        return self.connection.execute(query, params).fetchall()

    def execute(self, query, params=()):
        cursor = self.connection.execute(query, params)
        self.connection.commit()
        return cursor

    def get_profile(self):
        return self.fetch_one("SELECT * FROM profile WHERE id = 1")

    def update_profile(self, values):
        self.execute(
            """
            UPDATE profile
            SET name=?, age=?, height_cm=?, gender=?, activity_level=?,
                calorie_goal=?, protein_goal=?, water_goal=?, steps_goal=?
            WHERE id=1
            """,
            values,
        )

    def upsert_daily_log(self, values):
        self.execute(
            """
            INSERT INTO daily_logs
                (log_date, weight_kg, calories, protein_g, water_l,
                 sleep_hours, steps, mood, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(log_date) DO UPDATE SET
                weight_kg=excluded.weight_kg,
                calories=excluded.calories,
                protein_g=excluded.protein_g,
                water_l=excluded.water_l,
                sleep_hours=excluded.sleep_hours,
                steps=excluded.steps,
                mood=excluded.mood,
                notes=excluded.notes
            """,
            values,
        )

    def close(self):
        self.connection.close()


class MetricCard(ctk.CTkFrame):
    def __init__(self, master, title, value="0", subtitle="", icon="●", **kwargs):
        super().__init__(master, corner_radius=18, border_width=1, **kwargs)
        self.grid_columnconfigure(1, weight=1)

        self.icon_label = ctk.CTkLabel(
            self,
            text=icon,
            width=46,
            height=46,
            corner_radius=14,
            fg_color=("#DCEBFF", "#173A63"),
            text_color=("#0F5EA8", "#64AFFF"),
            font=ctk.CTkFont(size=22, weight="bold"),
        )
        self.icon_label.grid(row=0, column=0, rowspan=2, padx=(16, 12), pady=18)

        self.title_label = ctk.CTkLabel(
            self,
            text=title,
            anchor="w",
            text_color=("gray35", "gray70"),
            font=ctk.CTkFont(size=13),
        )
        self.title_label.grid(row=0, column=1, sticky="sw", pady=(14, 0))

        self.value_label = ctk.CTkLabel(
            self,
            text=value,
            anchor="w",
            font=ctk.CTkFont(size=24, weight="bold"),
        )
        self.value_label.grid(row=1, column=1, sticky="nw", pady=(0, 14))

        self.subtitle_label = ctk.CTkLabel(
            self,
            text=subtitle,
            text_color=("gray45", "gray65"),
            font=ctk.CTkFont(size=11),
        )
        self.subtitle_label.grid(row=0, column=2, rowspan=2, padx=14)

    def set_value(self, value, subtitle=None):
        self.value_label.configure(text=value)
        if subtitle is not None:
            self.subtitle_label.configure(text=subtitle)


class FitnessTrackerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.db = FitnessDatabase(DB_PATH)
        self.current_page = None
        self.current_nav_button = None
        self.chart_canvas = None

        self.title(APP_NAME)
        self.geometry("1440x900")
        self.minsize(1180, 760)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self.setup_treeview_style()
        self.build_sidebar()
        self.build_main_area()
        self.show_dashboard()

    # ------------------------------- UI shell -------------------------------

    def setup_treeview_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background="#171A21",
            foreground="#F4F5F7",
            fieldbackground="#171A21",
            rowheight=34,
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Treeview.Heading",
            background="#20242D",
            foreground="#F4F5F7",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
        )
        style.map("Treeview", background=[("selected", "#1F6AA5")])
        style.map("Treeview.Heading", background=[("active", "#2B303B")])

    def build_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=240, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(9, weight=1)
        self.sidebar.grid_propagate(False)

        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, padx=20, pady=(28, 24), sticky="ew")

        ctk.CTkLabel(
            brand,
            text="FT",
            width=48,
            height=48,
            corner_radius=15,
            fg_color="#1F6AA5",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).grid(row=0, column=0, rowspan=2, padx=(0, 10))

        ctk.CTkLabel(
            brand,
            text="FitTrack",
            font=ctk.CTkFont(size=22, weight="bold"),
            anchor="w",
        ).grid(row=0, column=1, sticky="sw")

        ctk.CTkLabel(
            brand,
            text="PRO FITNESS",
            text_color=("gray45", "gray65"),
            font=ctk.CTkFont(size=10, weight="bold"),
            anchor="w",
        ).grid(row=1, column=1, sticky="nw")

        self.nav_buttons = {}
        nav_items = [
            ("Dashboard", "▦", self.show_dashboard),
            ("Daily Log", "＋", self.show_daily_log),
            ("Workouts", "🏋", self.show_workouts),
            ("Analytics", "⌁", self.show_analytics),
            ("Goals", "◎", self.show_goals),
            ("History", "≡", self.show_history),
            ("Profile", "⚙", self.show_profile),
        ]

        for row, (name, icon, command) in enumerate(nav_items, start=1):
            button = ctk.CTkButton(
                self.sidebar,
                text=f"  {icon}   {name}",
                anchor="w",
                height=48,
                corner_radius=12,
                fg_color="transparent",
                hover_color=("#D9E8F5", "#263140"),
                text_color=("gray15", "gray90"),
                font=ctk.CTkFont(size=14, weight="bold"),
                command=lambda n=name, c=command: self.navigate(n, c),
            )
            button.grid(row=row, column=0, padx=14, pady=4, sticky="ew")
            self.nav_buttons[name] = button

        bottom = ctk.CTkFrame(self.sidebar, corner_radius=16)
        bottom.grid(row=10, column=0, padx=14, pady=18, sticky="ew")

        ctk.CTkLabel(
            bottom,
            text="Appearance",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(anchor="w", padx=14, pady=(12, 4))

        self.theme_switch = ctk.CTkSwitch(
            bottom,
            text="Dark mode",
            command=self.toggle_theme,
        )
        self.theme_switch.select()
        self.theme_switch.pack(anchor="w", padx=14, pady=(0, 12))

    def build_main_area(self):
        self.main = ctk.CTkFrame(self, corner_radius=0, fg_color=("gray95", "#101216"))
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_rowconfigure(1, weight=1)
        self.main.grid_columnconfigure(0, weight=1)

        self.topbar = ctk.CTkFrame(self.main, height=84, corner_radius=0, fg_color="transparent")
        self.topbar.grid(row=0, column=0, sticky="ew", padx=28)
        self.topbar.grid_columnconfigure(0, weight=1)

        self.page_title = ctk.CTkLabel(
            self.topbar,
            text="Dashboard",
            font=ctk.CTkFont(size=28, weight="bold"),
        )
        self.page_title.grid(row=0, column=0, sticky="w", pady=(18, 0))

        self.page_subtitle = ctk.CTkLabel(
            self.topbar,
            text="Your fitness overview for today",
            text_color=("gray40", "gray65"),
            font=ctk.CTkFont(size=13),
        )
        self.page_subtitle.grid(row=1, column=0, sticky="w", pady=(0, 16))

        today_text = date.today().strftime("%A, %d %B %Y")
        ctk.CTkLabel(
            self.topbar,
            text=today_text,
            corner_radius=12,
            fg_color=("white", "#1A1E25"),
            font=ctk.CTkFont(size=12, weight="bold"),
            padx=16,
            pady=10,
        ).grid(row=0, column=1, rowspan=2, padx=(10, 0))

        self.page_container = ctk.CTkFrame(self.main, fg_color="transparent")
        self.page_container.grid(row=1, column=0, sticky="nsew", padx=28, pady=(0, 26))
        self.page_container.grid_rowconfigure(0, weight=1)
        self.page_container.grid_columnconfigure(0, weight=1)

    def navigate(self, page_name, command):
        if self.current_nav_button:
            self.current_nav_button.configure(fg_color="transparent")
        self.current_nav_button = self.nav_buttons[page_name]
        self.current_nav_button.configure(fg_color=("#CFE7FA", "#173A63"))
        command()

    def set_active_page(self, page_name, subtitle):
        self.page_title.configure(text=page_name)
        self.page_subtitle.configure(text=subtitle)
        if self.current_nav_button is not self.nav_buttons.get(page_name):
            if self.current_nav_button:
                self.current_nav_button.configure(fg_color="transparent")
            self.current_nav_button = self.nav_buttons.get(page_name)
            if self.current_nav_button:
                self.current_nav_button.configure(fg_color=("#CFE7FA", "#173A63"))

        if self.current_page:
            self.current_page.destroy()
        self.current_page = ctk.CTkScrollableFrame(
            self.page_container,
            fg_color="transparent",
            corner_radius=0,
        )
        self.current_page.grid(row=0, column=0, sticky="nsew")
        return self.current_page

    def section_card(self, master, title, row, column, columnspan=1, sticky="nsew"):
        card = ctk.CTkFrame(master, corner_radius=18, border_width=1)
        card.grid(
            row=row,
            column=column,
            columnspan=columnspan,
            sticky=sticky,
            padx=8,
            pady=8,
        )
        ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(size=17, weight="bold"),
        ).pack(anchor="w", padx=20, pady=(18, 8))
        return card

    # ------------------------------- Dashboard -------------------------------

    def show_dashboard(self):
        page = self.set_active_page("Dashboard", "Your fitness overview for today")
        page.grid_columnconfigure((0, 1, 2, 3), weight=1)

        profile = self.db.get_profile()
        today = self.db.fetch_one(
            "SELECT * FROM daily_logs WHERE log_date=?",
            (date.today().isoformat(),),
        )
        latest_weight = self.db.fetch_one(
            "SELECT weight_kg FROM daily_logs WHERE weight_kg IS NOT NULL ORDER BY log_date DESC LIMIT 1"
        )

        calories = int(today["calories"]) if today else 0
        protein = float(today["protein_g"]) if today else 0
        water = float(today["water_l"]) if today else 0
        steps = int(today["steps"]) if today else 0
        weight = latest_weight["weight_kg"] if latest_weight else 0

        cards = [
            ("Weight", f"{weight:.1f} kg" if weight else "-- kg", "latest", "⚖"),
            ("Calories", f"{calories:,}", f"/ {profile['calorie_goal']}", "🔥"),
            ("Protein", f"{protein:.0f} g", f"/ {profile['protein_goal']} g", "P"),
            ("Water", f"{water:.1f} L", f"/ {profile['water_goal']:.1f} L", "💧"),
        ]

        for col, values in enumerate(cards):
            MetricCard(
                page,
                title=values[0],
                value=values[1],
                subtitle=values[2],
                icon=values[3],
            ).grid(row=0, column=col, padx=8, pady=8, sticky="nsew")

        # Progress card
        progress_card = self.section_card(page, "Today's Progress", 1, 0, 2)
        progress_inner = ctk.CTkFrame(progress_card, fg_color="transparent")
        progress_inner.pack(fill="both", expand=True, padx=20, pady=(2, 20))
        progress_inner.grid_columnconfigure(1, weight=1)

        progress_items = [
            ("Calories", calories, profile["calorie_goal"], "kcal"),
            ("Protein", protein, profile["protein_goal"], "g"),
            ("Water", water, profile["water_goal"], "L"),
            ("Steps", steps, profile["steps_goal"], ""),
        ]

        for row, (label, current, goal, unit) in enumerate(progress_items):
            percent = min((current / goal) if goal else 0, 1)
            ctk.CTkLabel(
                progress_inner,
                text=label,
                width=75,
                anchor="w",
                font=ctk.CTkFont(size=12, weight="bold"),
            ).grid(row=row, column=0, sticky="w", pady=9)
            bar = ctk.CTkProgressBar(progress_inner, height=13, corner_radius=8)
            bar.grid(row=row, column=1, sticky="ew", padx=10)
            bar.set(percent)
            ctk.CTkLabel(
                progress_inner,
                text=f"{current:g}/{goal:g} {unit}".strip(),
                width=115,
                anchor="e",
                text_color=("gray40", "gray65"),
            ).grid(row=row, column=2, sticky="e")

        # Coach card
        coach_card = self.section_card(page, "Smart Coach", 1, 2, 2)
        coach_text = self.generate_coach_message(today, profile)
        ctk.CTkLabel(
            coach_card,
            text="AI",
            width=48,
            height=48,
            corner_radius=15,
            fg_color="#1F6AA5",
            font=ctk.CTkFont(size=18, weight="bold"),
        ).pack(anchor="w", padx=20, pady=(4, 8))
        ctk.CTkLabel(
            coach_card,
            text=coach_text,
            justify="left",
            anchor="nw",
            wraplength=510,
            font=ctk.CTkFont(size=14),
        ).pack(fill="both", expand=True, padx=20, pady=(0, 18))

        # Weight chart
        chart_card = self.section_card(page, "Weight Trend — Last 14 Entries", 2, 0, 3)
        chart_frame = ctk.CTkFrame(chart_card, fg_color="transparent")
        chart_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.draw_weight_chart(chart_frame, compact=True)

        # Quick actions
        action_card = self.section_card(page, "Quick Actions", 2, 3)
        actions = [
            ("Add Daily Log", self.show_daily_log),
            ("Log Workout", self.show_workouts),
            ("View Analytics", self.show_analytics),
            ("Export Data", self.export_all_data),
        ]
        for text, command in actions:
            ctk.CTkButton(
                action_card,
                text=text,
                height=42,
                corner_radius=12,
                command=command,
            ).pack(fill="x", padx=18, pady=6)
        ctk.CTkLabel(action_card, text="").pack(pady=2)

        # Recent workouts
        recent = self.section_card(page, "Recent Workouts", 3, 0, 4)
        rows = self.db.fetch_all(
            """
            SELECT workout_date, exercise, muscle_group, sets, reps, weight_kg
            FROM workouts ORDER BY workout_date DESC, id DESC LIMIT 5
            """
        )

        if not rows:
            ctk.CTkLabel(
                recent,
                text="No workouts yet. Add your first workout to begin tracking.",
                text_color=("gray40", "gray65"),
            ).pack(anchor="w", padx=20, pady=(6, 22))
        else:
            for row in rows:
                line = ctk.CTkFrame(recent, corner_radius=12)
                line.pack(fill="x", padx=18, pady=5)
                ctk.CTkLabel(
                    line,
                    text=row["exercise"],
                    font=ctk.CTkFont(size=13, weight="bold"),
                    width=210,
                    anchor="w",
                ).pack(side="left", padx=14, pady=11)
                ctk.CTkLabel(
                    line,
                    text=row["muscle_group"],
                    text_color=("gray40", "gray65"),
                    width=120,
                    anchor="w",
                ).pack(side="left")
                ctk.CTkLabel(
                    line,
                    text=f"{row['sets']} × {row['reps']} @ {row['weight_kg']:g} kg",
                    width=170,
                ).pack(side="left")
                ctk.CTkLabel(
                    line,
                    text=self.format_date(row["workout_date"]),
                    text_color=("gray40", "gray65"),
                ).pack(side="right", padx=14)

    def generate_coach_message(self, today, profile):
        if not today:
            return (
                "Start by adding today's log. Tracking weight, calories, protein, "
                "water, sleep and steps gives you a clear weekly progress picture."
            )

        tips = []
        if today["protein_g"] < profile["protein_goal"] * 0.8:
            tips.append(
                f"Protein is below target. Add about "
                f"{max(profile['protein_goal'] - today['protein_g'], 0):.0f} g more today."
            )
        if today["water_l"] < profile["water_goal"] * 0.75:
            tips.append("Hydration is low. Spread the remaining water across the day.")
        if today["sleep_hours"] and today["sleep_hours"] < 7:
            tips.append("Sleep is under 7 hours; recovery and training performance may suffer.")
        if today["steps"] < profile["steps_goal"] * 0.6:
            tips.append("A 20–30 minute walk will help you move closer to your step goal.")
        if today["calories"] > profile["calorie_goal"] * 1.1:
            tips.append("Calories are above target. Keep the next meal lean and high-protein.")

        return " ".join(tips[:3]) if tips else (
            "Strong day. Your key metrics are close to target—stay consistent and "
            "focus on training quality, recovery and weekly trends."
        )

    # ------------------------------- Daily log -------------------------------

    def show_daily_log(self):
        page = self.set_active_page(
            "Daily Log",
            "Record nutrition, recovery and body metrics",
        )
        page.grid_columnconfigure(0, weight=3)
        page.grid_columnconfigure(1, weight=2)

        form_card = self.section_card(page, "Daily Health Entry", 0, 0)
        form = ctk.CTkFrame(form_card, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=20, pady=(4, 20))
        form.grid_columnconfigure((0, 1), weight=1)

        self.daily_vars = {
            "date": tk.StringVar(value=date.today().isoformat()),
            "weight": tk.StringVar(),
            "calories": tk.StringVar(),
            "protein": tk.StringVar(),
            "water": tk.StringVar(),
            "sleep": tk.StringVar(),
            "steps": tk.StringVar(),
            "mood": tk.StringVar(value="Good"),
        }

        fields = [
            ("Date (YYYY-MM-DD)", "date"),
            ("Weight (kg)", "weight"),
            ("Calories eaten", "calories"),
            ("Protein (g)", "protein"),
            ("Water (L)", "water"),
            ("Sleep (hours)", "sleep"),
            ("Steps", "steps"),
        ]

        for index, (label, key) in enumerate(fields):
            row, col = divmod(index, 2)
            box = ctk.CTkFrame(form, fg_color="transparent")
            box.grid(row=row, column=col, sticky="ew", padx=8, pady=8)
            ctk.CTkLabel(
                box,
                text=label,
                anchor="w",
                font=ctk.CTkFont(size=12, weight="bold"),
            ).pack(fill="x", pady=(0, 5))
            ctk.CTkEntry(
                box,
                textvariable=self.daily_vars[key],
                height=42,
                corner_radius=11,
            ).pack(fill="x")

        mood_box = ctk.CTkFrame(form, fg_color="transparent")
        mood_box.grid(row=3, column=1, sticky="ew", padx=8, pady=8)
        ctk.CTkLabel(
            mood_box,
            text="Mood",
            anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(fill="x", pady=(0, 5))
        ctk.CTkOptionMenu(
            mood_box,
            values=["Excellent", "Good", "Okay", "Low", "Stressed"],
            variable=self.daily_vars["mood"],
            height=42,
        ).pack(fill="x")

        notes_box = ctk.CTkFrame(form, fg_color="transparent")
        notes_box.grid(row=4, column=0, columnspan=2, sticky="ew", padx=8, pady=8)
        ctk.CTkLabel(
            notes_box,
            text="Notes",
            anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(fill="x", pady=(0, 5))
        self.daily_notes = ctk.CTkTextbox(notes_box, height=100, corner_radius=11)
        self.daily_notes.pack(fill="x")

        buttons = ctk.CTkFrame(form, fg_color="transparent")
        buttons.grid(row=5, column=0, columnspan=2, sticky="ew", padx=8, pady=(12, 0))
        ctk.CTkButton(
            buttons,
            text="Save Daily Log",
            height=46,
            corner_radius=12,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.save_daily_log,
        ).pack(side="left", fill="x", expand=True, padx=(0, 5))
        ctk.CTkButton(
            buttons,
            text="Load Date",
            height=46,
            corner_radius=12,
            fg_color=("gray75", "#2B303B"),
            hover_color=("gray65", "#383F4B"),
            command=self.load_daily_log,
        ).pack(side="left", fill="x", expand=True, padx=(5, 0))

        insight_card = self.section_card(page, "Body Insights", 0, 1)
        profile = self.db.get_profile()

        self.bmi_value = ctk.CTkLabel(
            insight_card,
            text="BMI: --",
            font=ctk.CTkFont(size=28, weight="bold"),
        )
        self.bmi_value.pack(anchor="w", padx=20, pady=(12, 4))

        self.bmi_status = ctk.CTkLabel(
            insight_card,
            text="Enter your weight to calculate BMI.",
            text_color=("gray40", "gray65"),
            wraplength=360,
            justify="left",
        )
        self.bmi_status.pack(anchor="w", padx=20, pady=(0, 16))

        ctk.CTkLabel(
            insight_card,
            text="Your daily goals",
            font=ctk.CTkFont(size=15, weight="bold"),
        ).pack(anchor="w", padx=20, pady=(8, 8))

        goals_text = (
            f"Calories: {profile['calorie_goal']} kcal\n"
            f"Protein: {profile['protein_goal']} g\n"
            f"Water: {profile['water_goal']:.1f} L\n"
            f"Steps: {profile['steps_goal']:,}"
        )
        ctk.CTkLabel(
            insight_card,
            text=goals_text,
            justify="left",
            anchor="w",
            font=ctk.CTkFont(size=14),
        ).pack(anchor="w", padx=20, pady=(0, 18))

        ctk.CTkButton(
            insight_card,
            text="Calculate BMI",
            command=self.calculate_live_bmi,
        ).pack(fill="x", padx=20, pady=(0, 20))

        self.load_daily_log(silent=True)

    def save_daily_log(self):
        try:
            log_date = self.validate_date(self.daily_vars["date"].get())
            weight = self.optional_float(self.daily_vars["weight"].get(), "Weight")
            calories = self.optional_int(self.daily_vars["calories"].get(), "Calories")
            protein = self.optional_float(self.daily_vars["protein"].get(), "Protein")
            water = self.optional_float(self.daily_vars["water"].get(), "Water")
            sleep = self.optional_float(self.daily_vars["sleep"].get(), "Sleep")
            steps = self.optional_int(self.daily_vars["steps"].get(), "Steps")

            if weight is not None and not 20 <= weight <= 400:
                raise ValueError("Weight must be between 20 and 400 kg.")
            if water is not None and not 0 <= water <= 20:
                raise ValueError("Water must be between 0 and 20 litres.")
            if sleep is not None and not 0 <= sleep <= 24:
                raise ValueError("Sleep must be between 0 and 24 hours.")

            self.db.upsert_daily_log(
                (
                    log_date,
                    weight,
                    calories or 0,
                    protein or 0,
                    water or 0,
                    sleep or 0,
                    steps or 0,
                    self.daily_vars["mood"].get(),
                    self.daily_notes.get("1.0", "end").strip(),
                )
            )
            self.calculate_live_bmi()
            messagebox.showinfo(APP_NAME, "Daily log saved successfully.")
        except ValueError as exc:
            messagebox.showerror("Invalid input", str(exc))

    def load_daily_log(self, silent=False):
        try:
            log_date = self.validate_date(self.daily_vars["date"].get())
            row = self.db.fetch_one(
                "SELECT * FROM daily_logs WHERE log_date=?",
                (log_date,),
            )
            if not row:
                for key in ("weight", "calories", "protein", "water", "sleep", "steps"):
                    self.daily_vars[key].set("")
                self.daily_vars["mood"].set("Good")
                self.daily_notes.delete("1.0", "end")
                if not silent:
                    messagebox.showinfo(APP_NAME, "No saved entry exists for this date.")
                return

            values = {
                "weight": row["weight_kg"],
                "calories": row["calories"],
                "protein": row["protein_g"],
                "water": row["water_l"],
                "sleep": row["sleep_hours"],
                "steps": row["steps"],
            }
            for key, value in values.items():
                self.daily_vars[key].set("" if value is None else f"{value:g}")
            self.daily_vars["mood"].set(row["mood"])
            self.daily_notes.delete("1.0", "end")
            self.daily_notes.insert("1.0", row["notes"] or "")
            self.calculate_live_bmi()
        except ValueError as exc:
            if not silent:
                messagebox.showerror("Invalid date", str(exc))

    def calculate_live_bmi(self):
        try:
            weight = float(self.daily_vars["weight"].get())
            height_m = self.db.get_profile()["height_cm"] / 100
            bmi = weight / (height_m ** 2)
            if bmi < 18.5:
                status = "Underweight"
            elif bmi < 25:
                status = "Healthy range"
            elif bmi < 30:
                status = "Overweight range"
            else:
                status = "High BMI range"
            self.bmi_value.configure(text=f"BMI: {bmi:.1f}")
            self.bmi_status.configure(
                text=f"{status}. BMI is a screening metric; use waist, performance and body-composition trends too."
            )
        except (ValueError, ZeroDivisionError):
            self.bmi_value.configure(text="BMI: --")
            self.bmi_status.configure(text="Enter a valid weight to calculate BMI.")

    # ------------------------------- Workouts -------------------------------

    def show_workouts(self):
        page = self.set_active_page(
            "Workouts",
            "Log exercises and monitor training volume",
        )
        page.grid_columnconfigure(0, weight=2)
        page.grid_columnconfigure(1, weight=3)

        form_card = self.section_card(page, "Add Workout", 0, 0)
        form = ctk.CTkFrame(form_card, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=20, pady=(4, 20))

        self.workout_vars = {
            "date": tk.StringVar(value=date.today().isoformat()),
            "exercise": tk.StringVar(),
            "muscle": tk.StringVar(value="Chest"),
            "sets": tk.StringVar(value="3"),
            "reps": tk.StringVar(value="10"),
            "weight": tk.StringVar(value="0"),
            "duration": tk.StringVar(value="45"),
            "calories": tk.StringVar(value="0"),
        }

        self.make_labeled_entry(form, "Date (YYYY-MM-DD)", self.workout_vars["date"])
        self.make_labeled_entry(form, "Exercise name", self.workout_vars["exercise"])

        ctk.CTkLabel(
            form,
            text="Muscle group",
            anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(fill="x", pady=(8, 5))
        ctk.CTkOptionMenu(
            form,
            values=[
                "Chest", "Back", "Shoulders", "Biceps", "Triceps",
                "Legs", "Core", "Cardio", "Full Body", "Other"
            ],
            variable=self.workout_vars["muscle"],
            height=42,
        ).pack(fill="x")

        two_col = ctk.CTkFrame(form, fg_color="transparent")
        two_col.pack(fill="x", pady=5)
        two_col.grid_columnconfigure((0, 1), weight=1)
        self.make_grid_entry(two_col, "Sets", self.workout_vars["sets"], 0)
        self.make_grid_entry(two_col, "Reps", self.workout_vars["reps"], 1)

        two_col2 = ctk.CTkFrame(form, fg_color="transparent")
        two_col2.pack(fill="x", pady=5)
        two_col2.grid_columnconfigure((0, 1), weight=1)
        self.make_grid_entry(two_col2, "Weight (kg)", self.workout_vars["weight"], 0)
        self.make_grid_entry(two_col2, "Duration (min)", self.workout_vars["duration"], 1)

        self.make_labeled_entry(form, "Calories burned", self.workout_vars["calories"])

        ctk.CTkLabel(
            form,
            text="Notes",
            anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(fill="x", pady=(8, 5))
        self.workout_notes = ctk.CTkTextbox(form, height=80)
        self.workout_notes.pack(fill="x")

        ctk.CTkButton(
            form,
            text="Save Workout",
            height=46,
            corner_radius=12,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.save_workout,
        ).pack(fill="x", pady=(16, 0))

        history_card = self.section_card(page, "Workout History", 0, 1)
        controls = ctk.CTkFrame(history_card, fg_color="transparent")
        controls.pack(fill="x", padx=18, pady=(0, 8))

        self.workout_search_var = tk.StringVar()
        ctk.CTkEntry(
            controls,
            textvariable=self.workout_search_var,
            placeholder_text="Search exercise or muscle group",
            height=38,
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(
            controls,
            text="Search",
            width=90,
            height=38,
            command=self.refresh_workout_table,
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            controls,
            text="Delete",
            width=90,
            height=38,
            fg_color="#B23A48",
            hover_color="#8F2F3A",
            command=self.delete_selected_workout,
        ).pack(side="left", padx=(4, 0))

        columns = ("id", "date", "exercise", "muscle", "sets", "reps", "weight", "duration")
        self.workout_tree = ttk.Treeview(
            history_card,
            columns=columns,
            show="headings",
            height=16,
        )
        headings = {
            "id": "ID", "date": "Date", "exercise": "Exercise",
            "muscle": "Muscle", "sets": "Sets", "reps": "Reps",
            "weight": "Weight", "duration": "Minutes"
        }
        widths = {
            "id": 45, "date": 95, "exercise": 170, "muscle": 105,
            "sets": 55, "reps": 55, "weight": 75, "duration": 75
        }
        for column in columns:
            self.workout_tree.heading(column, text=headings[column])
            self.workout_tree.column(column, width=widths[column], anchor="center")
        self.workout_tree.column("exercise", anchor="w")

        scrollbar = ttk.Scrollbar(
            history_card,
            orient="vertical",
            command=self.workout_tree.yview,
        )
        self.workout_tree.configure(yscrollcommand=scrollbar.set)
        self.workout_tree.pack(side="left", fill="both", expand=True, padx=(18, 0), pady=(0, 18))
        scrollbar.pack(side="right", fill="y", padx=(0, 18), pady=(0, 18))

        self.refresh_workout_table()

    def save_workout(self):
        try:
            workout_date = self.validate_date(self.workout_vars["date"].get())
            exercise = self.workout_vars["exercise"].get().strip()
            if not exercise:
                raise ValueError("Exercise name is required.")

            sets = self.required_int(self.workout_vars["sets"].get(), "Sets")
            reps = self.required_int(self.workout_vars["reps"].get(), "Reps")
            weight = self.optional_float(self.workout_vars["weight"].get(), "Weight") or 0
            duration = self.optional_int(self.workout_vars["duration"].get(), "Duration") or 0
            calories = self.optional_int(self.workout_vars["calories"].get(), "Calories") or 0

            if sets <= 0 or reps <= 0:
                raise ValueError("Sets and reps must be greater than zero.")

            self.db.execute(
                """
                INSERT INTO workouts
                    (workout_date, exercise, muscle_group, sets, reps,
                     weight_kg, duration_min, calories_burned, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    workout_date,
                    exercise,
                    self.workout_vars["muscle"].get(),
                    sets,
                    reps,
                    weight,
                    duration,
                    calories,
                    self.workout_notes.get("1.0", "end").strip(),
                ),
            )
            self.workout_vars["exercise"].set("")
            self.workout_notes.delete("1.0", "end")
            self.refresh_workout_table()
            messagebox.showinfo(APP_NAME, "Workout saved successfully.")
        except ValueError as exc:
            messagebox.showerror("Invalid input", str(exc))

    def refresh_workout_table(self):
        if not hasattr(self, "workout_tree"):
            return
        for item in self.workout_tree.get_children():
            self.workout_tree.delete(item)

        search = self.workout_search_var.get().strip() if hasattr(self, "workout_search_var") else ""
        if search:
            rows = self.db.fetch_all(
                """
                SELECT * FROM workouts
                WHERE exercise LIKE ? OR muscle_group LIKE ?
                ORDER BY workout_date DESC, id DESC
                """,
                (f"%{search}%", f"%{search}%"),
            )
        else:
            rows = self.db.fetch_all(
                "SELECT * FROM workouts ORDER BY workout_date DESC, id DESC"
            )

        for row in rows:
            self.workout_tree.insert(
                "",
                "end",
                values=(
                    row["id"],
                    row["workout_date"],
                    row["exercise"],
                    row["muscle_group"],
                    row["sets"],
                    row["reps"],
                    f"{row['weight_kg']:g}",
                    row["duration_min"],
                ),
            )

    def delete_selected_workout(self):
        selected = self.workout_tree.selection()
        if not selected:
            messagebox.showwarning(APP_NAME, "Select a workout first.")
            return
        workout_id = self.workout_tree.item(selected[0], "values")[0]
        if messagebox.askyesno(APP_NAME, "Delete the selected workout?"):
            self.db.execute("DELETE FROM workouts WHERE id=?", (workout_id,))
            self.refresh_workout_table()

    # ------------------------------- Analytics -------------------------------

    def show_analytics(self):
        page = self.set_active_page(
            "Analytics",
            "Understand your progress through weekly trends",
        )
        page.grid_columnconfigure((0, 1), weight=1)

        summary = self.get_weekly_summary()

        cards = [
            ("7-Day Avg Calories", f"{summary['avg_calories']:.0f}", "kcal"),
            ("7-Day Avg Protein", f"{summary['avg_protein']:.0f}", "g"),
            ("Workout Minutes", f"{summary['workout_minutes']}", "last 7 days"),
            ("Training Volume", f"{summary['volume']:,.0f}", "kg-reps"),
        ]
        for col, values in enumerate(cards):
            MetricCard(
                page,
                values[0],
                values[1],
                values[2],
                "◉",
            ).grid(row=0, column=col, padx=8, pady=8, sticky="nsew")

        weight_card = self.section_card(page, "Weight Progress", 1, 0)
        weight_frame = ctk.CTkFrame(weight_card, fg_color="transparent")
        weight_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.draw_weight_chart(weight_frame, compact=False)

        nutrition_card = self.section_card(page, "Calories and Protein", 1, 1)
        nutrition_frame = ctk.CTkFrame(nutrition_card, fg_color="transparent")
        nutrition_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.draw_nutrition_chart(nutrition_frame)

        workout_card = self.section_card(page, "Workout Volume by Muscle Group", 2, 0)
        workout_frame = ctk.CTkFrame(workout_card, fg_color="transparent")
        workout_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.draw_muscle_chart(workout_frame)

        recovery_card = self.section_card(page, "Recovery Trend", 2, 1)
        recovery_frame = ctk.CTkFrame(recovery_card, fg_color="transparent")
        recovery_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.draw_recovery_chart(recovery_frame)

    def get_weekly_summary(self):
        start = (date.today() - timedelta(days=6)).isoformat()
        nutrition = self.db.fetch_one(
            """
            SELECT AVG(calories) AS avg_calories, AVG(protein_g) AS avg_protein
            FROM daily_logs WHERE log_date >= ?
            """,
            (start,),
        )
        workouts = self.db.fetch_one(
            """
            SELECT COALESCE(SUM(duration_min), 0) AS minutes,
                   COALESCE(SUM(sets * reps * weight_kg), 0) AS volume
            FROM workouts WHERE workout_date >= ?
            """,
            (start,),
        )
        return {
            "avg_calories": nutrition["avg_calories"] or 0,
            "avg_protein": nutrition["avg_protein"] or 0,
            "workout_minutes": workouts["minutes"] or 0,
            "volume": workouts["volume"] or 0,
        }

    def make_figure(self, size=(6, 3.2)):
        fig = Figure(figsize=size, dpi=100)
        fig.patch.set_facecolor("#171A21")
        ax = fig.add_subplot(111)
        ax.set_facecolor("#171A21")
        ax.tick_params(colors="#BFC5D0", labelsize=8)
        for spine in ax.spines.values():
            spine.set_color("#303641")
        ax.grid(alpha=0.15)
        return fig, ax

    def embed_figure(self, parent, fig):
        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)

    def draw_weight_chart(self, parent, compact=False):
        rows = self.db.fetch_all(
            """
            SELECT log_date, weight_kg FROM daily_logs
            WHERE weight_kg IS NOT NULL
            ORDER BY log_date DESC LIMIT 14
            """
        )
        rows = list(reversed(rows))
        fig, ax = self.make_figure((7, 2.5 if compact else 3.2))

        if rows:
            labels = [datetime.fromisoformat(r["log_date"]).strftime("%d %b") for r in rows]
            values = [r["weight_kg"] for r in rows]
            ax.plot(labels, values, marker="o", linewidth=2.3)
            ax.fill_between(labels, values, min(values) - 1, alpha=0.12)
            ax.set_ylabel("Weight (kg)", color="#BFC5D0")
            ax.tick_params(axis="x", rotation=35)
        else:
            ax.text(
                0.5, 0.5, "Add weight entries to see your trend",
                ha="center", va="center", color="#BFC5D0", transform=ax.transAxes
            )
            ax.set_xticks([])
            ax.set_yticks([])
        fig.tight_layout()
        self.embed_figure(parent, fig)

    def draw_nutrition_chart(self, parent):
        rows = self.db.fetch_all(
            """
            SELECT log_date, calories, protein_g FROM daily_logs
            ORDER BY log_date DESC LIMIT 14
            """
        )
        rows = list(reversed(rows))
        fig, ax = self.make_figure()
        if rows:
            labels = [datetime.fromisoformat(r["log_date"]).strftime("%d %b") for r in rows]
            calories = [r["calories"] for r in rows]
            protein = [r["protein_g"] for r in rows]
            ax.plot(labels, calories, marker="o", label="Calories")
            ax.set_ylabel("Calories", color="#BFC5D0")
            ax2 = ax.twinx()
            ax2.plot(labels, protein, marker="s", linestyle="--", label="Protein")
            ax2.set_ylabel("Protein (g)", color="#BFC5D0")
            ax2.tick_params(colors="#BFC5D0", labelsize=8)
            ax.tick_params(axis="x", rotation=35)
        else:
            ax.text(
                0.5, 0.5, "No nutrition data yet",
                ha="center", va="center", color="#BFC5D0", transform=ax.transAxes
            )
            ax.set_xticks([])
            ax.set_yticks([])
        fig.tight_layout()
        self.embed_figure(parent, fig)

    def draw_muscle_chart(self, parent):
        rows = self.db.fetch_all(
            """
            SELECT muscle_group, SUM(sets * reps * weight_kg) AS volume
            FROM workouts
            GROUP BY muscle_group
            ORDER BY volume DESC
            LIMIT 8
            """
        )
        fig, ax = self.make_figure()
        if rows:
            groups = [r["muscle_group"] for r in rows]
            volumes = [r["volume"] or 0 for r in rows]
            ax.bar(groups, volumes)
            ax.set_ylabel("Volume (kg-reps)", color="#BFC5D0")
            ax.tick_params(axis="x", rotation=35)
        else:
            ax.text(
                0.5, 0.5, "Log workouts to see muscle-group volume",
                ha="center", va="center", color="#BFC5D0", transform=ax.transAxes
            )
            ax.set_xticks([])
            ax.set_yticks([])
        fig.tight_layout()
        self.embed_figure(parent, fig)

    def draw_recovery_chart(self, parent):
        rows = self.db.fetch_all(
            """
            SELECT log_date, sleep_hours, water_l FROM daily_logs
            ORDER BY log_date DESC LIMIT 14
            """
        )
        rows = list(reversed(rows))
        fig, ax = self.make_figure()
        if rows:
            labels = [datetime.fromisoformat(r["log_date"]).strftime("%d %b") for r in rows]
            sleep = [r["sleep_hours"] for r in rows]
            water = [r["water_l"] for r in rows]
            ax.plot(labels, sleep, marker="o", label="Sleep")
            ax.plot(labels, water, marker="s", label="Water")
            ax.set_ylabel("Hours / Litres", color="#BFC5D0")
            ax.legend(frameon=False, labelcolor="#BFC5D0")
            ax.tick_params(axis="x", rotation=35)
        else:
            ax.text(
                0.5, 0.5, "No recovery data yet",
                ha="center", va="center", color="#BFC5D0", transform=ax.transAxes
            )
            ax.set_xticks([])
            ax.set_yticks([])
        fig.tight_layout()
        self.embed_figure(parent, fig)

    # ------------------------------- Goals -------------------------------

    def show_goals(self):
        page = self.set_active_page(
            "Goals",
            "Set clear targets and track completion",
        )
        page.grid_columnconfigure(0, weight=2)
        page.grid_columnconfigure(1, weight=3)

        form_card = self.section_card(page, "Create Goal", 0, 0)
        form = ctk.CTkFrame(form_card, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=20, pady=(4, 20))

        self.goal_vars = {
            "title": tk.StringVar(),
            "target": tk.StringVar(),
            "current": tk.StringVar(value="0"),
            "unit": tk.StringVar(value="kg"),
            "date": tk.StringVar(
                value=(date.today() + timedelta(days=90)).isoformat()
            ),
        }
        self.make_labeled_entry(form, "Goal title", self.goal_vars["title"])
        self.make_labeled_entry(form, "Target value", self.goal_vars["target"])
        self.make_labeled_entry(form, "Current value", self.goal_vars["current"])

        ctk.CTkLabel(
            form,
            text="Unit",
            anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(fill="x", pady=(8, 5))
        ctk.CTkOptionMenu(
            form,
            values=["kg", "%", "cm", "kcal", "g", "L", "steps", "reps", "minutes"],
            variable=self.goal_vars["unit"],
            height=42,
        ).pack(fill="x")
        self.make_labeled_entry(form, "Target date", self.goal_vars["date"])

        ctk.CTkButton(
            form,
            text="Add Goal",
            height=46,
            command=self.save_goal,
        ).pack(fill="x", pady=(16, 0))

        list_card = self.section_card(page, "Active Goals", 0, 1)
        self.goals_list = ctk.CTkScrollableFrame(
            list_card,
            fg_color="transparent",
            height=520,
        )
        self.goals_list.pack(fill="both", expand=True, padx=12, pady=(0, 14))
        self.refresh_goals()

    def save_goal(self):
        try:
            title = self.goal_vars["title"].get().strip()
            if not title:
                raise ValueError("Goal title is required.")
            target = self.required_float(self.goal_vars["target"].get(), "Target value")
            current = self.optional_float(self.goal_vars["current"].get(), "Current value") or 0
            target_date = self.validate_date(self.goal_vars["date"].get())

            self.db.execute(
                """
                INSERT INTO goals (title, target_value, current_value, unit, target_date)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    title,
                    target,
                    current,
                    self.goal_vars["unit"].get(),
                    target_date,
                ),
            )
            self.goal_vars["title"].set("")
            self.goal_vars["target"].set("")
            self.goal_vars["current"].set("0")
            self.refresh_goals()
        except ValueError as exc:
            messagebox.showerror("Invalid input", str(exc))

    def refresh_goals(self):
        for child in self.goals_list.winfo_children():
            child.destroy()

        goals = self.db.fetch_all(
            "SELECT * FROM goals WHERE status='Active' ORDER BY target_date, id"
        )
        if not goals:
            ctk.CTkLabel(
                self.goals_list,
                text="No active goals yet.",
                text_color=("gray40", "gray65"),
            ).pack(anchor="w", padx=8, pady=10)
            return

        for goal in goals:
            card = ctk.CTkFrame(self.goals_list, corner_radius=14)
            card.pack(fill="x", padx=4, pady=7)
            header = ctk.CTkFrame(card, fg_color="transparent")
            header.pack(fill="x", padx=14, pady=(12, 4))

            ctk.CTkLabel(
                header,
                text=goal["title"],
                font=ctk.CTkFont(size=14, weight="bold"),
            ).pack(side="left")
            ctk.CTkLabel(
                header,
                text=f"Target: {goal['target_value']:g} {goal['unit']}",
                text_color=("gray40", "gray65"),
            ).pack(side="right")

            progress = min(
                goal["current_value"] / goal["target_value"]
                if goal["target_value"] else 0,
                1,
            )
            bar = ctk.CTkProgressBar(card, height=12)
            bar.set(progress)
            bar.pack(fill="x", padx=14, pady=6)

            footer = ctk.CTkFrame(card, fg_color="transparent")
            footer.pack(fill="x", padx=14, pady=(2, 12))
            ctk.CTkLabel(
                footer,
                text=(
                    f"{goal['current_value']:g} {goal['unit']}  •  "
                    f"{progress * 100:.0f}%  •  Due {self.format_date(goal['target_date'])}"
                ),
                text_color=("gray40", "gray65"),
                font=ctk.CTkFont(size=11),
            ).pack(side="left")

            ctk.CTkButton(
                footer,
                text="Update",
                width=72,
                height=30,
                command=lambda g=goal: self.update_goal_dialog(g),
            ).pack(side="right", padx=3)
            ctk.CTkButton(
                footer,
                text="Done",
                width=60,
                height=30,
                fg_color="#2E8B57",
                hover_color="#236C44",
                command=lambda goal_id=goal["id"]: self.complete_goal(goal_id),
            ).pack(side="right", padx=3)

    def update_goal_dialog(self, goal):
        dialog = ctk.CTkInputDialog(
            text=f"Current value for {goal['title']} ({goal['unit']}):",
            title="Update Goal",
        )
        value = dialog.get_input()
        if value is None:
            return
        try:
            current = float(value)
            self.db.execute(
                "UPDATE goals SET current_value=? WHERE id=?",
                (current, goal["id"]),
            )
            self.refresh_goals()
        except ValueError:
            messagebox.showerror(APP_NAME, "Enter a valid number.")

    def complete_goal(self, goal_id):
        self.db.execute("UPDATE goals SET status='Completed' WHERE id=?", (goal_id,))
        self.refresh_goals()

    # ------------------------------- History -------------------------------

    def show_history(self):
        page = self.set_active_page(
            "History",
            "Review and export all saved health records",
        )
        page.grid_columnconfigure(0, weight=1)

        actions = ctk.CTkFrame(page, corner_radius=16, border_width=1)
        actions.grid(row=0, column=0, sticky="ew", padx=8, pady=8)
        ctk.CTkButton(
            actions,
            text="Refresh",
            width=100,
            command=self.refresh_history_table,
        ).pack(side="left", padx=(16, 6), pady=14)
        ctk.CTkButton(
            actions,
            text="Export CSV",
            width=120,
            command=self.export_daily_logs,
        ).pack(side="left", padx=6, pady=14)
        ctk.CTkButton(
            actions,
            text="Delete Selected",
            width=130,
            fg_color="#B23A48",
            hover_color="#8F2F3A",
            command=self.delete_selected_daily_log,
        ).pack(side="left", padx=6, pady=14)

        ctk.CTkLabel(
            actions,
            text="Tip: double-click a row date and load it from Daily Log to edit.",
            text_color=("gray40", "gray65"),
        ).pack(side="right", padx=16)

        card = self.section_card(page, "Daily Log History", 1, 0)
        columns = (
            "id", "date", "weight", "calories", "protein",
            "water", "sleep", "steps", "mood"
        )
        self.history_tree = ttk.Treeview(card, columns=columns, show="headings", height=19)
        labels = {
            "id": "ID", "date": "Date", "weight": "Weight",
            "calories": "Calories", "protein": "Protein", "water": "Water",
            "sleep": "Sleep", "steps": "Steps", "mood": "Mood"
        }
        widths = {
            "id": 45, "date": 110, "weight": 85, "calories": 90,
            "protein": 90, "water": 80, "sleep": 80, "steps": 90, "mood": 100
        }
        for col in columns:
            self.history_tree.heading(col, text=labels[col])
            self.history_tree.column(col, width=widths[col], anchor="center")

        yscroll = ttk.Scrollbar(card, orient="vertical", command=self.history_tree.yview)
        self.history_tree.configure(yscrollcommand=yscroll.set)
        self.history_tree.pack(side="left", fill="both", expand=True, padx=(18, 0), pady=(0, 18))
        yscroll.pack(side="right", fill="y", padx=(0, 18), pady=(0, 18))
        self.refresh_history_table()

    def refresh_history_table(self):
        if not hasattr(self, "history_tree"):
            return
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        rows = self.db.fetch_all(
            "SELECT * FROM daily_logs ORDER BY log_date DESC"
        )
        for row in rows:
            self.history_tree.insert(
                "",
                "end",
                values=(
                    row["id"],
                    row["log_date"],
                    "--" if row["weight_kg"] is None else f"{row['weight_kg']:g} kg",
                    row["calories"],
                    f"{row['protein_g']:g} g",
                    f"{row['water_l']:g} L",
                    f"{row['sleep_hours']:g} h",
                    row["steps"],
                    row["mood"],
                ),
            )

    def delete_selected_daily_log(self):
        selected = self.history_tree.selection()
        if not selected:
            messagebox.showwarning(APP_NAME, "Select a daily log first.")
            return
        log_id = self.history_tree.item(selected[0], "values")[0]
        if messagebox.askyesno(APP_NAME, "Delete the selected daily log?"):
            self.db.execute("DELETE FROM daily_logs WHERE id=?", (log_id,))
            self.refresh_history_table()

    # ------------------------------- Profile -------------------------------

    def show_profile(self):
        page = self.set_active_page(
            "Profile",
            "Personal details and daily targets",
        )
        page.grid_columnconfigure(0, weight=1)

        card = self.section_card(page, "Profile and Goal Settings", 0, 0)
        form = ctk.CTkFrame(card, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=24, pady=(4, 24))
        form.grid_columnconfigure((0, 1, 2), weight=1)

        profile = self.db.get_profile()
        self.profile_vars = {
            "name": tk.StringVar(value=profile["name"]),
            "age": tk.StringVar(value=str(profile["age"])),
            "height": tk.StringVar(value=f"{profile['height_cm']:g}"),
            "gender": tk.StringVar(value=profile["gender"]),
            "activity": tk.StringVar(value=profile["activity_level"]),
            "calories": tk.StringVar(value=str(profile["calorie_goal"])),
            "protein": tk.StringVar(value=str(profile["protein_goal"])),
            "water": tk.StringVar(value=f"{profile['water_goal']:g}"),
            "steps": tk.StringVar(value=str(profile["steps_goal"])),
        }

        field_specs = [
            ("Name", "name", "entry"),
            ("Age", "age", "entry"),
            ("Height (cm)", "height", "entry"),
            ("Gender", "gender", "gender"),
            ("Activity level", "activity", "activity"),
            ("Daily calorie goal", "calories", "entry"),
            ("Daily protein goal (g)", "protein", "entry"),
            ("Daily water goal (L)", "water", "entry"),
            ("Daily steps goal", "steps", "entry"),
        ]

        for index, (label, key, kind) in enumerate(field_specs):
            row, col = divmod(index, 3)
            holder = ctk.CTkFrame(form, fg_color="transparent")
            holder.grid(row=row, column=col, sticky="ew", padx=8, pady=10)
            ctk.CTkLabel(
                holder,
                text=label,
                anchor="w",
                font=ctk.CTkFont(size=12, weight="bold"),
            ).pack(fill="x", pady=(0, 5))

            if kind == "gender":
                widget = ctk.CTkOptionMenu(
                    holder,
                    values=["Male", "Female", "Other"],
                    variable=self.profile_vars[key],
                    height=42,
                )
            elif kind == "activity":
                widget = ctk.CTkOptionMenu(
                    holder,
                    values=[
                        "Sedentary", "Lightly Active", "Moderately Active",
                        "Very Active", "Athlete"
                    ],
                    variable=self.profile_vars[key],
                    height=42,
                )
            else:
                widget = ctk.CTkEntry(
                    holder,
                    textvariable=self.profile_vars[key],
                    height=42,
                )
            widget.pack(fill="x")

        button_row = ctk.CTkFrame(form, fg_color="transparent")
        button_row.grid(row=3, column=0, columnspan=3, sticky="ew", padx=8, pady=(18, 0))
        ctk.CTkButton(
            button_row,
            text="Save Profile",
            height=48,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.save_profile,
        ).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(
            button_row,
            text="Calculate Suggested Calories",
            height=48,
            fg_color=("gray70", "#2B303B"),
            hover_color=("gray60", "#3B4350"),
            command=self.suggest_calories,
        ).pack(side="left", fill="x", expand=True, padx=(6, 0))

    def save_profile(self):
        try:
            name = self.profile_vars["name"].get().strip()
            if not name:
                raise ValueError("Name is required.")
            age = self.required_int(self.profile_vars["age"].get(), "Age")
            height = self.required_float(self.profile_vars["height"].get(), "Height")
            calories = self.required_int(self.profile_vars["calories"].get(), "Calories")
            protein = self.required_int(self.profile_vars["protein"].get(), "Protein")
            water = self.required_float(self.profile_vars["water"].get(), "Water")
            steps = self.required_int(self.profile_vars["steps"].get(), "Steps")

            if not 10 <= age <= 100:
                raise ValueError("Age must be between 10 and 100.")
            if not 100 <= height <= 250:
                raise ValueError("Height must be between 100 and 250 cm.")

            self.db.update_profile(
                (
                    name,
                    age,
                    height,
                    self.profile_vars["gender"].get(),
                    self.profile_vars["activity"].get(),
                    calories,
                    protein,
                    water,
                    steps,
                )
            )
            messagebox.showinfo(APP_NAME, "Profile saved successfully.")
        except ValueError as exc:
            messagebox.showerror("Invalid input", str(exc))

    def suggest_calories(self):
        latest = self.db.fetch_one(
            """
            SELECT weight_kg FROM daily_logs
            WHERE weight_kg IS NOT NULL ORDER BY log_date DESC LIMIT 1
            """
        )
        if not latest:
            messagebox.showinfo(
                APP_NAME,
                "Add at least one weight entry before calculating suggested calories.",
            )
            return

        try:
            weight = latest["weight_kg"]
            height = self.required_float(self.profile_vars["height"].get(), "Height")
            age = self.required_int(self.profile_vars["age"].get(), "Age")
            gender = self.profile_vars["gender"].get()
            activity = self.profile_vars["activity"].get()

            if gender == "Female":
                bmr = 10 * weight + 6.25 * height - 5 * age - 161
            else:
                bmr = 10 * weight + 6.25 * height - 5 * age + 5

            factors = {
                "Sedentary": 1.2,
                "Lightly Active": 1.375,
                "Moderately Active": 1.55,
                "Very Active": 1.725,
                "Athlete": 1.9,
            }
            maintenance = round(bmr * factors.get(activity, 1.55))
            self.profile_vars["calories"].set(str(maintenance))
            messagebox.showinfo(
                APP_NAME,
                f"Estimated maintenance: about {maintenance} kcal/day.\n"
                "Adjust using 2–3 weeks of real weight-trend data.",
            )
        except ValueError as exc:
            messagebox.showerror("Invalid input", str(exc))

    # ------------------------------- Export -------------------------------

    def export_daily_logs(self):
        rows = self.db.fetch_all("SELECT * FROM daily_logs ORDER BY log_date")
        if not rows:
            messagebox.showinfo(APP_NAME, "No daily logs to export.")
            return

        filename = filedialog.asksaveasfilename(
            title="Export daily logs",
            defaultextension=".csv",
            initialfile="fittrack_daily_logs.csv",
            filetypes=[("CSV files", "*.csv")],
        )
        if not filename:
            return

        with open(filename, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(rows[0].keys())
            writer.writerows([tuple(row) for row in rows])
        messagebox.showinfo(APP_NAME, "Daily logs exported successfully.")

    def export_all_data(self):
        folder = filedialog.askdirectory(title="Choose export folder")
        if not folder:
            return
        folder = Path(folder)
        tables = ["daily_logs", "workouts", "goals"]
        exported = 0

        for table in tables:
            rows = self.db.fetch_all(f"SELECT * FROM {table}")
            if not rows:
                continue
            with open(folder / f"{table}.csv", "w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(rows[0].keys())
                writer.writerows([tuple(row) for row in rows])
            exported += 1

        messagebox.showinfo(
            APP_NAME,
            f"Exported {exported} CSV file(s) to:\n{folder}",
        )

    # ------------------------------- Helpers -------------------------------

    def make_labeled_entry(self, master, label, variable):
        ctk.CTkLabel(
            master,
            text=label,
            anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(fill="x", pady=(8, 5))
        ctk.CTkEntry(
            master,
            textvariable=variable,
            height=42,
            corner_radius=11,
        ).pack(fill="x")

    def make_grid_entry(self, master, label, variable, column):
        holder = ctk.CTkFrame(master, fg_color="transparent")
        holder.grid(row=0, column=column, sticky="ew", padx=(0, 5) if column == 0 else (5, 0))
        ctk.CTkLabel(
            holder,
            text=label,
            anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(fill="x", pady=(8, 5))
        ctk.CTkEntry(holder, textvariable=variable, height=42).pack(fill="x")

    @staticmethod
    def validate_date(value):
        value = value.strip()
        try:
            return datetime.strptime(value, "%Y-%m-%d").date().isoformat()
        except ValueError as exc:
            raise ValueError("Date must use YYYY-MM-DD format.") from exc

    @staticmethod
    def optional_float(value, field):
        value = value.strip()
        if not value:
            return None
        try:
            number = float(value)
        except ValueError as exc:
            raise ValueError(f"{field} must be a number.") from exc
        if number < 0:
            raise ValueError(f"{field} cannot be negative.")
        return number

    @staticmethod
    def optional_int(value, field):
        value = value.strip()
        if not value:
            return None
        try:
            number = int(value)
        except ValueError as exc:
            raise ValueError(f"{field} must be a whole number.") from exc
        if number < 0:
            raise ValueError(f"{field} cannot be negative.")
        return number

    @staticmethod
    def required_float(value, field):
        value = value.strip()
        if not value:
            raise ValueError(f"{field} is required.")
        try:
            return float(value)
        except ValueError as exc:
            raise ValueError(f"{field} must be a number.") from exc

    @staticmethod
    def required_int(value, field):
        value = value.strip()
        if not value:
            raise ValueError(f"{field} is required.")
        try:
            return int(value)
        except ValueError as exc:
            raise ValueError(f"{field} must be a whole number.") from exc

    @staticmethod
    def format_date(value):
        if not value:
            return "No date"
        try:
            return datetime.fromisoformat(value).strftime("%d %b %Y")
        except ValueError:
            return value

    def toggle_theme(self):
        ctk.set_appearance_mode("dark" if self.theme_switch.get() else "light")

    def on_close(self):
        self.db.close()
        self.destroy()


if __name__ == "__main__":
    app = FitnessTrackerApp()
    app.mainloop()
