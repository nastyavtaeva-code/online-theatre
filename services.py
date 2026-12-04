"""Бизнес-правила. Все изменения заказа выполняются одной транзакцией."""

import sqlite3
from time_utils import has_started
from db import get_db


class RuleError(Exception):
    def __init__(self, message, status=400):
        self.message, self.status = message, status


def positive_int(value):
    return type(value) is int and 0 < value <= 2**63 - 1


def create_order(user_id, data):
    pid, seats = data.get("performance_id"), data.get("seats")
    if not positive_int(pid) or not isinstance(seats, list) or not 1 <= len(seats) <= 8:
        raise RuleError("Выберите сеанс и от 1 до 8 мест.")
    if any(not positive_int(s) for s in seats) or len(set(seats)) != len(seats):
        raise RuleError("Номера мест должны быть целыми, положительными и не повторяться.")
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        perf = db.execute("SELECT * FROM performances WHERE id=?", (pid,)).fetchone()
        if not perf:
            raise RuleError("Сеанс не найден.", 404)
        if has_started(perf["starts_at"]):
            raise RuleError("Продажи на этот сеанс закрыты.", 409)
        for sid in seats:
            seat = db.execute("SELECT * FROM seats WHERE id=?", (sid,)).fetchone()
            if not seat or seat["hall_id"] != perf["hall_id"]:
                raise RuleError("Место не относится к выбранному залу.")
        oid = db.execute(
            "INSERT INTO orders(user_id,performance_id,unit_price_minor) VALUES (?,?,?)",
            (user_id, pid, perf["price_minor"]),
        ).lastrowid
        for sid in seats:
            db.execute("INSERT INTO tickets(order_id,seat_id) VALUES (?,?)", (oid, sid))
        db.execute(
            "INSERT INTO event_log(user_id,event,order_id) VALUES (?,'order_created',?)",
            (user_id, oid),
        )
        db.commit()
        return oid
    except sqlite3.IntegrityError:
        db.rollback()
        raise RuleError("Место уже занято. Обновите схему зала.", 409)
    except Exception:
        db.rollback()
        raise


def owned_order(user_id, oid):
    row = (
        get_db().execute("SELECT * FROM orders WHERE id=? AND user_id=?", (oid, user_id)).fetchone()
    )
    if not row:
        raise RuleError("Заказ не найден.", 404)
    return row


def change_order(user_id, oid, action):
    if action not in ("pay", "cancel"):
        raise RuleError("Действие не найдено.", 404)
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        order = owned_order(user_id, oid)
        target = "paid" if action == "pay" else "cancelled"
        if order["status"] == target:
            db.rollback()
            return
        if order["status"] != "pending":
            raise RuleError("Изменение завершённого заказа недоступно.", 409)
        if action == "pay":
            start = db.execute(
                "SELECT starts_at FROM performances WHERE id=?", (order["performance_id"],)
            ).fetchone()[0]
            if has_started(start):
                raise RuleError("Сеанс уже начался. Учебная оплата недоступна.", 409)
            total = db.execute(
                "SELECT COUNT(*) * (SELECT unit_price_minor FROM orders WHERE id=?) FROM tickets WHERE order_id=?",
                (oid, oid),
            ).fetchone()[0]
            db.execute(
                "INSERT INTO payments(order_id,amount_minor,provider) VALUES (?,?,'demo')",
                (oid, total),
            )
        db.execute("UPDATE orders SET status=? WHERE id=?", (target, oid))
        db.execute("UPDATE tickets SET status=? WHERE order_id=?", (target, oid))
        db.execute(
            "INSERT INTO event_log(user_id,event,order_id) VALUES (?,?,?)",
            (user_id, "order_" + target, oid),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
