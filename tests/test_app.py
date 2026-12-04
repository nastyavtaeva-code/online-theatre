"""Функциональные, граничные и интеграционные проверки учебного прототипа."""

from concurrent.futures import ThreadPoolExecutor
import sqlite3
import pytest
from app import create_app
from db import init_db, get_db
from services import create_order


@pytest.fixture()
def app(tmp_path):
    app = create_app(
        {"TESTING": True, "SECRET_KEY": "test-only", "DATABASE": str(tmp_path / "test.sqlite3")}
    )
    with app.app_context():
        init_db()
    return app


@pytest.fixture()
def client(app):
    return app.test_client()


def token(client):
    return client.get("/api/session").json["csrf"]


def post(client, path, data=None):
    return client.post(
        path, json={} if data is None else data, headers={"X-CSRF-Token": token(client)}
    )


def login(client, name="viewer"):
    return post(client, "/api/login", {"login": name, "password": "Demo2026!"})


def order(client, seats=None, pid=1):
    return post(
        client, "/api/orders", {"performance_id": pid, "seats": [1] if seats is None else seats}
    )


def test_home(client):
    r = client.get("/")
    assert r.status_code == 200 and "онлайн-театр" in r.text


def test_catalog(client):
    r = client.get("/api/performances")
    assert len(r.json) == 3 and r.json[0]["price_minor"] > 0


def test_seats(client):
    r = client.get("/api/performances/1/seats")
    assert len(r.json) == 32 and not any(s["occupied"] for s in r.json)


def test_missing_performance(client):
    assert client.get("/api/performances/999/seats").status_code == 404


def test_csrf_missing(client):
    assert client.post("/api/login", json={}).status_code == 403


def test_csrf_bad(client):
    token(client)
    assert client.post("/api/login", json={}, headers={"X-CSRF-Token": "bad"}).status_code == 403


@pytest.mark.parametrize(
    "raw", [b"", b"{", b'{"performance_id":1,', b"null", b"[]", b'"text"', b"0"]
)
def test_empty_truncated_or_nondict_json(client, raw):
    login(client)
    r = client.post(
        "/api/orders",
        data=raw,
        content_type="application/json",
        headers={"X-CSRF-Token": token(client)},
    )
    assert r.status_code == 400


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"login": "", "password": ""},
        {"login": None, "password": 123},
        {"login": "x" * 65, "password": "x"},
        {"login": "viewer", "password": "x" * 129},
    ],
)
def test_invalid_login(client, data):
    assert post(client, "/api/login", data).status_code == 400


def test_bad_password(client):
    assert post(client, "/api/login", {"login": "viewer", "password": "wrong"}).status_code == 401


def test_login_logout(client):
    assert login(client).status_code == 200
    assert client.get("/api/session").json["user"]["role"] == "viewer"
    assert post(client, "/api/logout").status_code == 200
    assert client.get("/api/session").json["user"] is None


def test_guest_order(client):
    assert order(client).status_code == 401


@pytest.mark.parametrize(
    "seats",
    [[], list(range(1, 10)), [1, 1], [0], [-1], ["1"], [True], [1.5], [None], {}, "1", None],
)
def test_invalid_seats(client, seats):
    login(client)
    r = post(client, "/api/orders", {"performance_id": 1, "seats": seats})
    assert r.status_code == 400


@pytest.mark.parametrize("pid", [0, -1, "1", True, None])
def test_invalid_pid(client, pid):
    login(client)
    assert order(client, pid=pid).status_code == 400


def test_nonexistent_seat(client):
    login(client)
    assert order(client, [999]).status_code == 400


def test_nonexistent_pid(client):
    login(client)
    assert order(client, pid=999).status_code == 404


def test_max_eight(client):
    login(client)
    assert order(client, list(range(1, 9))).status_code == 201
    assert client.get("/api/orders").json[0]["quantity"] == 8


def test_booking_and_payment(client, app):
    login(client)
    oid = order(client, [1, 2]).json["id"]
    assert client.get("/api/orders").json[0]["total_minor"] == 280000
    assert post(client, f"/api/orders/{oid}/pay").status_code == 200
    assert post(client, f"/api/orders/{oid}/pay").status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM payments").fetchone()[0] == 1
        assert (
            get_db().execute("SELECT COUNT(*) FROM tickets WHERE status='paid'").fetchone()[0] == 2
        )
    assert "НЕДЕЙСТВИТЕЛЕН" in client.get(f"/api/orders/{oid}/ticket").text


def test_cancel_and_rebook(client):
    login(client)
    oid = order(client).json["id"]
    assert post(client, f"/api/orders/{oid}/cancel").status_code == 200
    assert post(client, f"/api/orders/{oid}/cancel").status_code == 200
    assert order(client).status_code == 201


def test_paid_cannot_cancel(client):
    login(client)
    oid = order(client).json["id"]
    post(client, f"/api/orders/{oid}/pay")
    assert post(client, f"/api/orders/{oid}/cancel").status_code == 409


def test_cancelled_cannot_pay(client):
    login(client)
    oid = order(client).json["id"]
    post(client, f"/api/orders/{oid}/cancel")
    assert post(client, f"/api/orders/{oid}/pay").status_code == 409


def test_unpaid_ticket(client):
    login(client)
    oid = order(client).json["id"]
    assert client.get(f"/api/orders/{oid}/ticket").status_code == 409


def test_duplicate_rollback(client, app):
    login(client)
    order(client, [1])
    assert order(client, [2, 1]).status_code == 409
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 1
        assert get_db().execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 1
    assert order(client, [2]).status_code == 201


def test_isolation(client, app):
    login(client)
    oid = order(client).json["id"]
    second = app.test_client()
    login(second, "other")
    assert second.get("/api/orders").json == []
    assert post(second, f"/api/orders/{oid}/pay").status_code == 404
    assert post(second, f"/api/orders/{oid}/cancel").status_code == 404
    assert second.get(f"/api/orders/{oid}/ticket").status_code == 404


def test_admin_rights(client):
    assert client.get("/api/admin/stats").status_code == 401
    login(client)
    assert client.get("/api/admin/stats").status_code == 403
    login(client, "admin")
    assert client.get("/api/admin/stats").json == {"orders": 0, "paid_minor": 0, "events": 0}


def test_event_log(client, app):
    login(client)
    oid = order(client).json["id"]
    post(client, f"/api/orders/{oid}/pay")
    with app.app_context():
        assert [r[0] for r in get_db().execute("SELECT event FROM event_log ORDER BY id")] == [
            "order_created",
            "order_paid",
        ]


def test_past_performance(client, app):
    with app.app_context():
        get_db().execute("UPDATE performances SET starts_at='2020-01-01T19:00:00+03:00' WHERE id=1")
        get_db().commit()
    login(client)
    assert order(client).status_code == 409


def test_another_hall(client, app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO halls VALUES (2,'Другой зал')")
        db.execute("INSERT INTO seats VALUES (99,2,1,1)")
        db.commit()
    login(client)
    assert order(client, [99]).status_code == 400


def test_foreign_key_and_check(app):
    with app.app_context():
        db = get_db()
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO seats(hall_id,row_no,seat_no) VALUES (999,1,1)")
        db.rollback()
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE performances SET price_minor=-1 WHERE id=1")
        db.rollback()


def test_sql_injection(client):
    assert (
        post(client, "/api/login", {"login": "viewer' OR 1=1 --", "password": "x"}).status_code
        == 401
    )


def test_parallel_booking(app):
    def attempt(uid):
        from services import RuleError

        with app.app_context():
            try:
                create_order(uid, {"performance_id": 1, "seats": [1]})
                return 201
            except RuleError as e:
                return e.status

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(attempt, [1, 3]))
    assert sorted(codes) == [201, 409]
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 1


def test_unknown_action(client):
    login(client)
    assert post(client, "/api/orders/1/refund").status_code == 404


def test_nonexistent_order(client):
    login(client)
    assert post(client, "/api/orders/999/pay").status_code == 404


def test_security_headers(client):
    r = client.get("/")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'self'" in r.headers["Content-Security-Policy"]


def test_too_large(client):
    t = token(client)
    assert (
        client.post(
            "/api/login",
            data="x" * 20000,
            content_type="application/json",
            headers={"X-CSRF-Token": t},
        ).status_code
        == 413
    )


def test_pay_after_start(client, app):
    login(client)
    oid = order(client).json["id"]
    with app.app_context():
        get_db().execute("UPDATE performances SET starts_at='2020-01-01T19:00:00+03:00' WHERE id=1")
        get_db().commit()
    assert post(client, f"/api/orders/{oid}/pay").status_code == 409
    assert client.get("/api/orders").json[0]["status"] == "pending"
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM payments").fetchone()[0] == 0


# Дополнительные граничные и регрессионные проверки.
@pytest.mark.parametrize("value", [2**63, 2**100, 10**300])
def test_regression_huge_performance_id(client, value):
    login(client)
    assert order(client, pid=value).status_code == 400


@pytest.mark.parametrize("value", [2**63, 2**100, 10**300])
def test_regression_huge_seat_id(client, value):
    login(client)
    assert order(client, [value]).status_code == 400


@pytest.mark.parametrize(
    "path",
    [
        "/api/performances/{}/seats",
        "/api/orders/{}/ticket",
        "/api/orders/{}/pay",
        "/api/orders/{}/cancel",
    ],
)
def test_regression_huge_url_id(client, path):
    login(client)
    url = path.format(2**100)
    r = post(client, url) if path.endswith(("pay", "cancel")) else client.get(url)
    assert r.status_code == 404


@pytest.mark.parametrize("supplied", ["é", "токен", "x" * 10000, ""])
def test_regression_bad_csrf_header(client, supplied):
    token(client)
    r = client.post("/api/logout", json={}, headers={"X-CSRF-Token": supplied})
    assert r.status_code == 403


@pytest.mark.parametrize(
    "path,method",
    [
        ("/api/admin/stats", "GET"),
        ("/api/orders", "GET"),
        ("/api/orders", "POST"),
        ("/api/orders/1/pay", "POST"),
        ("/api/orders/1/ticket", "GET"),
    ],
)
def test_regression_deleted_user_session(app, client, path, method):
    login(client)
    with app.app_context():
        get_db().execute("DELETE FROM users WHERE id=1")
        get_db().commit()
    r = post(client, path) if method == "POST" else client.get(path)
    assert r.status_code == 401


@pytest.mark.parametrize("uid", [None, "1", True, -1, 2**100])
def test_regression_invalid_session_uid(client, uid):
    with client.session_transaction() as sess:
        sess["uid"] = uid
    assert client.get("/api/session").json["user"] is None
    assert client.get("/api/admin/stats").status_code == 401


@pytest.mark.parametrize("path", ["/api/login", "/api/logout", "/api/orders", "/api/orders/1/pay"])
def test_regression_large_body_all_post_routes(client, path):
    login(client)
    r = client.post(
        path,
        data="x" * 20000,
        content_type="application/json",
        headers={"X-CSRF-Token": token(client)},
    )
    assert r.status_code == 413


@pytest.mark.parametrize("value", [2**63 - 1])
def test_regression_sqlite_max_id_is_not_overflow(client, value):
    login(client)
    assert order(client, pid=value).status_code == 404
    assert order(client, [value]).status_code == 400
    assert post(client, f"/api/orders/{value}/pay").status_code == 404


def test_regression_csrf_rotated_at_login(client):
    old = token(client)
    r = client.post(
        "/api/login",
        json={"login": "viewer", "password": "Demo2026!"},
        headers={"X-CSRF-Token": old},
    )
    assert r.status_code == 200 and r.json["csrf"] != old
    assert client.post("/api/logout", json={}, headers={"X-CSRF-Token": old}).status_code == 403


def test_regression_busy_database_returns_503(app, client):
    login(client)
    app.config["SQLITE_TIMEOUT"] = 0.01
    blocker = sqlite3.connect(app.config["DATABASE"])
    try:
        blocker.execute("BEGIN IMMEDIATE")
        r = order(client)
        assert r.status_code == 503 and r.headers["Retry-After"] == "1"
    finally:
        blocker.rollback()
        blocker.close()
    assert order(client).status_code == 201


def test_regression_parallel_repeated_payments(app, client):
    from services import change_order

    login(client)
    oid = order(client).json["id"]

    def pay(_):
        with app.app_context():
            change_order(1, oid, "pay")

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(pay, range(12)))
    with app.app_context():
        db = get_db()
        assert db.execute("SELECT COUNT(*) FROM payments").fetchone()[0] == 1
        assert (
            db.execute("SELECT COUNT(*) FROM event_log WHERE event='order_paid'").fetchone()[0] == 1
        )


def test_regression_simultaneous_pay_cancel(app, client):
    from services import change_order, RuleError

    login(client)
    oid = order(client).json["id"]

    def act(action):
        with app.app_context():
            try:
                change_order(1, oid, action)
                return 200
            except RuleError as error:
                return error.status

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(act, ["pay", "cancel"])) == [200, 409]
    with app.app_context():
        db = get_db()
        status = db.execute("SELECT status FROM orders WHERE id=?", (oid,)).fetchone()[0]
        ticket_status = db.execute(
            "SELECT status FROM tickets WHERE order_id=?", (oid,)
        ).fetchone()[0]
        assert status == ticket_status
        assert db.execute("SELECT COUNT(*) FROM payments").fetchone()[0] == (
            1 if status == "paid" else 0
        )


def test_regression_same_hall_trigger_direct_sql(app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO halls VALUES (2,'Другой')")
        db.execute("INSERT INTO seats VALUES (99,2,1,1)")
        oid = db.execute(
            "INSERT INTO orders(user_id,performance_id,unit_price_minor) VALUES (1,1,140000)"
        ).lastrowid
        with pytest.raises(sqlite3.IntegrityError, match="seat from another hall"):
            db.execute("INSERT INTO tickets(order_id,seat_id) VALUES (?,99)", (oid,))
        db.rollback()


def test_regression_price_is_historical(client, app):
    login(client)
    oid = order(client).json["id"]
    with app.app_context():
        get_db().execute("UPDATE performances SET price_minor=123456 WHERE id=1")
        get_db().commit()
    post(client, f"/api/orders/{oid}/pay")
    assert client.get("/api/orders").json[0]["total_minor"] == 140000
    with app.app_context():
        assert get_db().execute("SELECT amount_minor FROM payments").fetchone()[0] == 140000


def test_regression_repeated_cancel_has_one_event(app, client):
    login(client)
    oid = order(client).json["id"]
    for _ in range(3):
        assert post(client, f"/api/orders/{oid}/cancel").status_code == 200
    with app.app_context():
        assert (
            get_db()
            .execute("SELECT COUNT(*) FROM event_log WHERE event='order_cancelled'")
            .fetchone()[0]
            == 1
        )


def test_regression_invalid_service_action_does_not_cancel(app, client):
    from services import change_order, RuleError

    login(client)
    oid = order(client).json["id"]
    with app.app_context():
        with pytest.raises(RuleError):
            change_order(1, oid, "typo")
        assert (
            get_db().execute("SELECT status FROM orders WHERE id=?", (oid,)).fetchone()[0]
            == "pending"
        )


def test_regression_admin_can_use_viewer_actions(client):
    login(client, "admin")
    oid = order(client).json["id"]
    assert post(client, f"/api/orders/{oid}/pay").status_code == 200
    stats = client.get("/api/admin/stats").json
    assert stats["orders"] == 1 and stats["paid_minor"] == 140000 and stats["events"] == 2


def test_regression_consistent_database_after_workflow(client, app):
    login(client)
    first = order(client, [1, 2]).json["id"]
    post(client, f"/api/orders/{first}/cancel")
    second = order(client, [1, 2]).json["id"]
    post(client, f"/api/orders/{second}/pay")
    with app.app_context():
        db = get_db()
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT COUNT(*) FROM tickets WHERE status='paid'").fetchone()[0] == 2


def test_regression_cli_initialization(tmp_path):
    fresh = create_app({"TESTING": True, "DATABASE": str(tmp_path / "cli.sqlite3")})
    result = fresh.test_cli_runner().invoke(args=["init-db"])
    assert result.exit_code == 0 and "БД создана" in result.output
    with fresh.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM seats").fetchone()[0] == 32


def test_regression_wrong_http_method_has_json_error(client):
    r = client.put("/api/session", json={}, headers={"X-CSRF-Token": token(client)})
    assert r.status_code == 405 and isinstance(r.json["error"], str)


def test_regression_uninitialized_database_has_safe_error(tmp_path):
    fresh = create_app({"TESTING": True, "DATABASE": str(tmp_path / "empty.sqlite3")})
    r = fresh.test_client().get("/api/performances")
    assert r.status_code == 500
    assert "инициализацию" in r.json["error"]
    assert "SELECT" not in r.text and "no such table" not in r.text


@pytest.mark.parametrize(
    "data", [{"login": "\ud800", "password": "x"}, {"login": "viewer", "password": "\udfff"}]
)
def test_regression_invalid_unicode_login(client, data):
    assert post(client, "/api/login", data).status_code == 400


# Регрессии: содержание заказа, нормализация и время сеанса.
def test_order_summary_before_payment(client):
    login(client)
    assert order(client, [10, 2]).status_code == 201
    o = client.get("/api/orders").json[0]
    assert o["title"] == "Чайка" and o["hall"] == "Камерный зал"
    assert o["starts_at"].endswith("+03:00")
    assert o["seats"] == [{"row_no": 1, "seat_no": 2}, {"row_no": 2, "seat_no": 2}]
    assert o["status"] == "pending" and o["performance_id"] == 1


def test_ticket_seats_sorted(client):
    login(client)
    oid = order(client, [10, 2]).json["id"]
    post(client, f"/api/orders/{oid}/pay")
    text = client.get(f"/api/orders/{oid}/ticket").text
    assert text.index("ряд 1, место 2") < text.index("ряд 2, место 2")


@pytest.mark.parametrize(
    "value", ["2026-12-10 19:00", "2026-12-10T19:00", "not-a-date", "2026-99-99T19:00:00+03:00"]
)
def test_canonical_start_check(app, value):
    with app.app_context(), pytest.raises(sqlite3.IntegrityError):
        get_db().execute("UPDATE performances SET starts_at=? WHERE id=1", (value,))


@pytest.mark.parametrize(
    "value",
    [
        "2026-12-10 19:00",
        "2026-12-10T19:00",
        "2026-12-10T19:00:00+03:00",
        "2026-12-10T16:00:00+00:00",
    ],
)
def test_date_parser_compatibility(value):
    from time_utils import parse_start

    assert parse_start(value).isoformat() == "2026-12-10T19:00:00+03:00"


def test_date_compared_as_instant(monkeypatch):
    import time_utils as tm
    from datetime import datetime

    monkeypatch.setattr(
        tm, "theatre_now", lambda: datetime.fromisoformat("2026-12-10T09:00:00+03:00")
    )
    assert not tm.has_started("2026-12-10 19:00")
    assert tm.has_started("2026-12-10T06:00:00+00:00")


def test_ticket_update_cannot_take_occupied_seat(client, app):
    login(client)
    order(client, [1])
    order(client, [2])
    with app.app_context(), pytest.raises(sqlite3.IntegrityError):
        get_db().execute("UPDATE tickets SET seat_id=1 WHERE seat_id=2")


def test_ticket_update_cannot_change_hall(client, app):
    login(client)
    order(client, [1])
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO halls VALUES (2,'Другой зал')")
        db.execute("INSERT INTO seats VALUES (99,2,1,1)")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE tickets SET seat_id=99 WHERE id=1")


def test_order_session_is_single_and_immutable(client, app):
    login(client)
    order(client, [1])
    with app.app_context():
        db = get_db()
        assert "performance_id" not in [r[1] for r in db.execute("PRAGMA table_info(tickets)")]
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE orders SET performance_id=2 WHERE id=1")


def test_ninth_ticket_insert_guard(client, app):
    login(client)
    oid = order(client, list(range(1, 9))).json["id"]
    with app.app_context(), pytest.raises(sqlite3.IntegrityError):
        get_db().execute("INSERT INTO tickets(order_id,seat_id) VALUES (?,9)", (oid,))


def test_public_home_no_student_personal_data(client):
    text = client.get("/").text
    assert "Учебный проект · демоверсия" in text and "ОКИП" not in text
    assert 'data-view="catalog" class="brand"' in text


def test_csrf_has_machine_readable_code(client):
    assert client.post("/api/orders", json={}).json["code"] == "csrf_expired"


@pytest.mark.parametrize(
    "value",
    [
        "2026-02-31T19:00:00+03:00",
        "2025-02-29T19:00:00+03:00",
        "2026-04-31T19:00:00+03:00",
        "0000-01-01T19:00:00+03:00",
        "2026-12-10T24:00:00+03:00",
        "2026-12-10T19:00:60+03:00",
        "2026-00-10T19:00:00+03:00",
    ],
)
def test_invalid_calendar_date_rejected_by_sql(app, value):
    with app.app_context(), pytest.raises(sqlite3.IntegrityError):
        get_db().execute("UPDATE performances SET starts_at=? WHERE id=1", (value,))


@pytest.mark.parametrize(
    "value", ["2024-02-29T19:00:00+03:00", "2026-12-31T23:59:59+03:00", "2026-01-01T00:00:00+03:00"]
)
def test_valid_calendar_date_accepted_by_sql(app, value):
    with app.app_context():
        get_db().execute("UPDATE performances SET starts_at=? WHERE id=1", (value,))


def test_orders_query_count_independent_of_order_count(client, app):
    statements = []

    @app.before_request
    def trace_queries():
        get_db().set_trace_callback(statements.append)

    login(client)
    for seat in range(1, 13):
        assert order(client, [seat]).status_code == 201
    statements.clear()
    result = client.get("/api/orders")
    assert result.status_code == 200 and len(result.json) == 12
    assert all(len(o["seats"]) == 1 for o in result.json)
    # Проверка прав плюс два запроса списка, а не 1 запрос на каждый заказ.
    assert len([q for q in statements if q.lstrip().upper().startswith("SELECT")]) == 3


@pytest.mark.parametrize(
    "table,column",
    [("performances", "price_minor"), ("orders", "unit_price_minor"), ("payments", "amount_minor")],
)
@pytest.mark.parametrize("value", ["abc", 1.5, 0, -1])
def test_money_storage_rejects_invalid_types(app, table, column, value):
    with app.app_context():
        db = get_db()
        oid = db.execute(
            "INSERT INTO orders(user_id,performance_id,unit_price_minor) VALUES (1,1,140000)"
        ).lastrowid
        if table == "payments":
            db.execute(
                "INSERT INTO payments(order_id,amount_minor,provider) VALUES (?,140000,'demo')",
                (oid,),
            )
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(f"UPDATE {table} SET {column}=?", (value,))
        db.rollback()


def test_historical_unit_price_stored_on_order(app, client):
    login(client)
    oid = order(client, [1, 2]).json["id"]
    with app.app_context():
        db = get_db()
        assert "price_minor" not in [r[1] for r in db.execute("PRAGMA table_info(tickets)")]
        assert (
            db.execute("SELECT unit_price_minor FROM orders WHERE id=?", (oid,)).fetchone()[0]
            == 140000
        )
        db.execute("UPDATE performances SET price_minor=160000 WHERE id=1")
        db.commit()
    assert client.get("/api/orders").json[0]["total_minor"] == 280000
    assert post(client, f"/api/orders/{oid}/pay").status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT amount_minor FROM payments").fetchone()[0] == 280000
