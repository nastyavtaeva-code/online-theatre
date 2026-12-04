"""Соединение с БД и создание синтетического демонстрационного набора."""

import sqlite3
from datetime import timedelta
from time_utils import theatre_now
from pathlib import Path
from flask import current_app, g
from werkzeug.security import generate_password_hash


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(
            current_app.config["DATABASE"], timeout=current_app.config.get("SQLITE_TIMEOUT", 10)
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(Path(__file__).with_name("schema.sql").read_text())
    db.executemany("INSERT INTO roles VALUES (?,?)", [(1, "viewer"), (2, "admin")])
    for uid, role, login, name in [
        (1, 1, "viewer", "Учебный зритель"),
        (2, 2, "admin", "Учебный администратор"),
        (3, 1, "other", "Второй зритель"),
    ]:
        db.execute(
            "INSERT INTO users VALUES (?,?,?,?,?)",
            (uid, role, login, name, generate_password_hash("Demo2026!")),
        )
    db.execute("INSERT INTO halls VALUES (1,'Камерный зал')")
    for row in range(1, 5):
        for seat in range(1, 9):
            db.execute("INSERT INTO seats(hall_id,row_no,seat_no) VALUES (1,?,?)", (row, seat))
    plays = [
        ("Чайка", "Драма", "История о мечте, искусстве и выборе собственного пути.", 140),
        (
            "Двенадцатая ночь",
            "Комедия",
            "Комедия о случайных встречах и неожиданных признаниях.",
            120,
        ),
        ("Снежная королева", "Семейный", "История дружбы, которая оказывается сильнее холода.", 90),
    ]
    for i, play in enumerate(plays, 1):
        db.execute("INSERT INTO productions VALUES (?,?,?,?,?)", (i, *play))
        date = (
            (theatre_now() + timedelta(days=7 + i))
            .replace(hour=19, minute=0, second=0, microsecond=0)
            .isoformat(timespec="seconds")
        )
        db.execute("INSERT INTO performances VALUES (?,?,1,?,?)", (i, i, date, 120000 + i * 20000))
    db.commit()
