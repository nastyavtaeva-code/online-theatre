"""Локальный учебный прототип. Реальные платежи и почта не подключены."""

import os
import secrets
import sqlite3
from functools import wraps
from pathlib import Path
from flask import Flask, jsonify, request, session, render_template, g
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash
from db import get_db, close_db, init_db
from services import RuleError, create_order, change_order, owned_order, positive_int


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        SQLITE_TIMEOUT=10,
        DATABASE=os.environ.get("THEATRE_DB", str(Path(__file__).with_name("theatre.sqlite3"))),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=16384,
    )
    if config:
        app.config.update(config)
    app.teardown_appcontext(close_db)

    @app.cli.command("init-db")
    def init_command():
        init_db()
        print("Учебная БД создана. Пароль всех демо-учётных записей: Demo2026!")

    @app.errorhandler(RuleError)
    def rule_error(error):
        return jsonify(error=error.message, code=getattr(error, "code", None)), error.status

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code

    def require_login(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            uid = session.get("uid")
            g.user = None
            if positive_int(uid):
                g.user = (
                    get_db()
                    .execute(
                        "SELECT u.id,r.name role FROM users u JOIN roles r ON r.id=u.role_id WHERE u.id=?",
                        (uid,),
                    )
                    .fetchone()
                )
            if g.user is None:
                session.clear()
                raise RuleError("Сначала войдите в учебную учётную запись.", 401)
            return fn(*args, **kwargs)

        return wrapper

    def payload():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise RuleError("Ожидается JSON-объект.")
        return data

    @app.errorhandler(sqlite3.OperationalError)
    def database_error(error):
        if "locked" in str(error).lower() or "busy" in str(error).lower():
            return jsonify(error="База данных занята. Повторите запрос."), 503, {"Retry-After": "1"}
        app.logger.exception("Ошибка базы данных")
        return jsonify(error="Ошибка хранилища. Проверьте инициализацию базы."), 500

    @app.before_request
    def csrf_check():
        # URL-параметры также передаются в SQLite INTEGER (знаковый 64-битный).
        if any(not positive_int(v) for v in (request.view_args or {}).values() if type(v) is int):
            raise RuleError("Объект не найден.", 404)
        if (
            request.content_length is not None
            and request.content_length > app.config["MAX_CONTENT_LENGTH"]
        ):
            raise RuleError("Тело запроса слишком велико.", 413)
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            supplied = request.headers.get("X-CSRF-Token", "")
            if (
                not supplied.isascii()
                or not session.get("csrf")
                or not secrets.compare_digest(supplied, session["csrf"])
            ):
                error = RuleError("Сессия изменилась. Повторите вход и действие.", 403)
                error.code = "csrf_expired"
                raise error

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; base-uri 'self'; form-action 'self'"
        )
        return response

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/session")
    def get_session():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(24)
        user = None
        if positive_int(session.get("uid")):
            row = (
                get_db()
                .execute(
                    "SELECT u.id,u.full_name,r.name role FROM users u JOIN roles r ON r.id=u.role_id WHERE u.id=?",
                    (session["uid"],),
                )
                .fetchone()
            )
            user = dict(row) if row else None
            if row is None:
                session.pop("uid", None)
        else:
            session.pop("uid", None)
        return jsonify(csrf=session["csrf"], user=user)

    @app.post("/api/login")
    def login():
        data = payload()
        login, password = data.get("login"), data.get("password")
        if (
            not isinstance(login, str)
            or not isinstance(password, str)
            or not login.strip()
            or len(login) > 64
            or not 1 <= len(password) <= 128
        ):
            raise RuleError("Введите логин и пароль.")
        try:
            login.encode("utf-8")
            password.encode("utf-8")
        except UnicodeEncodeError:
            raise RuleError("Логин и пароль содержат недопустимые символы.")
        user = get_db().execute("SELECT * FROM users WHERE login=?", (login.strip(),)).fetchone()
        if not user or not check_password_hash(user["password_hash"], password):
            raise RuleError("Неверный логин или пароль.", 401)
        session.clear()
        session.update(uid=user["id"], csrf=secrets.token_hex(24))
        return jsonify(ok=True, csrf=session["csrf"])

    @app.post("/api/logout")
    def logout():
        session.clear()
        return jsonify(ok=True)

    @app.get("/api/performances")
    def performances():
        rows = (
            get_db()
            .execute(
                "SELECT p.*,r.title,r.genre,r.description,r.duration_min,h.name hall FROM performances p JOIN productions r ON r.id=p.production_id JOIN halls h ON h.id=p.hall_id ORDER BY starts_at"
            )
            .fetchall()
        )
        return jsonify([dict(r) for r in rows])

    @app.get("/api/performances/<int:pid>/seats")
    def seats(pid):
        db = get_db()
        perf = db.execute("SELECT * FROM performances WHERE id=?", (pid,)).fetchone()
        if not perf:
            raise RuleError("Сеанс не найден.", 404)
        rows = db.execute(
            "SELECT s.*, EXISTS(SELECT 1 FROM tickets t JOIN orders o ON o.id=t.order_id WHERE t.seat_id=s.id AND o.performance_id=? AND t.status!='cancelled') occupied FROM seats s WHERE s.hall_id=? ORDER BY row_no,seat_no",
            (pid, perf["hall_id"]),
        ).fetchall()
        return jsonify([dict(r) for r in rows])

    @app.post("/api/orders")
    @require_login
    def new_order():
        oid = create_order(session["uid"], payload())
        return jsonify(id=oid), 201

    @app.get("/api/orders")
    @require_login
    def orders():
        db = get_db()
        rows = db.execute(
            "SELECT o.*,p.starts_at,r.title,h.name hall,o.unit_price_minor*COUNT(t.id) total_minor,COUNT(t.id) quantity FROM orders o JOIN performances p ON p.id=o.performance_id JOIN productions r ON r.id=p.production_id JOIN halls h ON h.id=p.hall_id JOIN tickets t ON t.order_id=o.id WHERE o.user_id=? GROUP BY o.id ORDER BY o.id DESC",
            (session["uid"],),
        ).fetchall()
        # Два запроса независимо от числа заказов: сводка и все места пользователя.
        result = {row["id"]: {**dict(row), "seats": []} for row in rows}
        seats = db.execute(
            "SELECT t.order_id,s.row_no,s.seat_no FROM tickets t JOIN orders o ON o.id=t.order_id JOIN seats s ON s.id=t.seat_id WHERE o.user_id=? ORDER BY o.id DESC,s.row_no,s.seat_no",
            (session["uid"],),
        ).fetchall()
        for seat in seats:
            result[seat["order_id"]]["seats"].append(
                {"row_no": seat["row_no"], "seat_no": seat["seat_no"]}
            )
        return jsonify(list(result.values()))

    @app.post("/api/orders/<int:oid>/<action>")
    @require_login
    def order_action(oid, action):
        if action not in ("pay", "cancel"):
            raise RuleError("Действие не найдено.", 404)
        change_order(session["uid"], oid, action)
        return jsonify(ok=True)

    @app.get("/api/orders/<int:oid>/ticket")
    @require_login
    def ticket(oid):
        order = owned_order(session["uid"], oid)
        if order["status"] != "paid":
            raise RuleError("Учебный билет доступен после демонстрационной оплаты.", 409)
        rows = (
            get_db()
            .execute(
                "SELECT t.id,s.row_no,s.seat_no,p.starts_at,r.title FROM tickets t JOIN seats s ON s.id=t.seat_id JOIN orders o ON o.id=t.order_id JOIN performances p ON p.id=o.performance_id JOIN productions r ON r.id=p.production_id WHERE t.order_id=? ORDER BY s.row_no,s.seat_no",
                (oid,),
            )
            .fetchall()
        )
        lines = ["УЧЕБНЫЙ БИЛЕТ. НЕДЕЙСТВИТЕЛЕН ДЛЯ ПОСЕЩЕНИЯ.", f"Заказ № {oid}"]
        lines += [
            f"{r['title']} | {r['starts_at']} | ряд {r['row_no']}, место {r['seat_no']} | билет {r['id']}"
            for r in rows
        ]
        return app.response_class(
            "\n".join(lines),
            mimetype="text/plain",
            headers={"Content-Disposition": f"attachment; filename=ticket-{oid}.txt"},
        )

    @app.get("/api/admin/stats")
    @require_login
    def stats():
        db = get_db()
        if g.user["role"] != "admin":
            raise RuleError("Недостаточно прав.", 403)
        return jsonify(
            orders=db.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            paid_minor=db.execute("SELECT COALESCE(SUM(amount_minor),0) FROM payments").fetchone()[
                0
            ],
            events=db.execute("SELECT COUNT(*) FROM event_log").fetchone()[0],
        )

    return app


app = create_app()
if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=False,
    )
