PRAGMA foreign_keys = ON;
CREATE TABLE roles (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE users (id INTEGER PRIMARY KEY, role_id INTEGER NOT NULL REFERENCES roles(id),
 login TEXT NOT NULL UNIQUE, full_name TEXT NOT NULL, password_hash TEXT NOT NULL);
CREATE TABLE productions (id INTEGER PRIMARY KEY, title TEXT NOT NULL, genre TEXT NOT NULL,
 description TEXT NOT NULL, duration_min INTEGER NOT NULL CHECK(duration_min>0));
CREATE TABLE halls (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE seats (id INTEGER PRIMARY KEY, hall_id INTEGER NOT NULL REFERENCES halls(id),
 row_no INTEGER NOT NULL CHECK(row_no>0), seat_no INTEGER NOT NULL CHECK(seat_no>0),
 UNIQUE(hall_id,row_no,seat_no));
CREATE TABLE performances (id INTEGER PRIMARY KEY, production_id INTEGER NOT NULL REFERENCES productions(id),
 hall_id INTEGER NOT NULL REFERENCES halls(id), starts_at TEXT NOT NULL
 CHECK(length(starts_at)=25 AND starts_at GLOB '????-??-??T??:??:??+03:00'
 AND julianday(starts_at) IS NOT NULL
 AND CAST(substr(starts_at,1,4) AS INTEGER) BETWEEN 1 AND 9999
 AND strftime('%Y-%m-%dT%H:%M:%S',julianday(starts_at),'+3 hours') || '+03:00' = starts_at),
 price_minor INTEGER NOT NULL CHECK(typeof(price_minor)='integer' AND price_minor>0), UNIQUE(hall_id,starts_at));
CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
 performance_id INTEGER NOT NULL REFERENCES performances(id),
 unit_price_minor INTEGER NOT NULL CHECK(typeof(unit_price_minor)='integer' AND unit_price_minor>0),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','paid','cancelled')));
CREATE TABLE tickets (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id),
 seat_id INTEGER NOT NULL REFERENCES seats(id),
 status TEXT NOT NULL DEFAULT 'reserved' CHECK(status IN ('reserved','paid','cancelled')));
CREATE INDEX orders_performance ON orders(performance_id);
CREATE TABLE payments (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL UNIQUE REFERENCES orders(id),
 amount_minor INTEGER NOT NULL CHECK(typeof(amount_minor)='integer' AND amount_minor>0), provider TEXT NOT NULL CHECK(provider='demo'),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE event_log (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id),
 event TEXT NOT NULL, order_id INTEGER NOT NULL REFERENCES orders(id), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX orders_user ON orders(user_id);
CREATE INDEX tickets_order ON tickets(order_id);
CREATE INDEX tickets_seat ON tickets(seat_id);
CREATE INDEX performances_production ON performances(production_id);
CREATE INDEX performances_date ON performances(starts_at);
CREATE INDEX seats_hall ON seats(hall_id);
CREATE INDEX users_role ON users(role_id);
CREATE INDEX events_order ON event_log(order_id);
CREATE INDEX events_user ON event_log(user_id);
-- Проверки одинаковы для INSERT и UPDATE. BEGIN IMMEDIATE сериализует запись.
CREATE TRIGGER ticket_rules_insert BEFORE INSERT ON tickets
BEGIN
 SELECT CASE WHEN
 (SELECT hall_id FROM seats WHERE id=NEW.seat_id) !=
 (SELECT p.hall_id FROM orders o JOIN performances p ON p.id=o.performance_id WHERE o.id=NEW.order_id)
 THEN RAISE(ABORT, 'seat from another hall') END;
 SELECT CASE WHEN NEW.status!='cancelled' AND EXISTS (
 SELECT 1 FROM tickets t JOIN orders o ON o.id=t.order_id
 WHERE t.seat_id=NEW.seat_id AND t.status!='cancelled' AND t.id!=NEW.id
 AND o.performance_id=(SELECT performance_id FROM orders WHERE id=NEW.order_id))
 THEN RAISE(ABORT, 'seat already occupied') END;
 SELECT CASE WHEN (SELECT COUNT(*) FROM tickets WHERE order_id=NEW.order_id AND id!=NEW.id)>=8
 THEN RAISE(ABORT, 'no more than eight tickets') END;
END;
CREATE TRIGGER ticket_rules_update BEFORE UPDATE ON tickets
BEGIN
 SELECT CASE WHEN
 (SELECT hall_id FROM seats WHERE id=NEW.seat_id) !=
 (SELECT p.hall_id FROM orders o JOIN performances p ON p.id=o.performance_id WHERE o.id=NEW.order_id)
 THEN RAISE(ABORT, 'seat from another hall') END;
 SELECT CASE WHEN NEW.status!='cancelled' AND EXISTS (
 SELECT 1 FROM tickets t JOIN orders o ON o.id=t.order_id
 WHERE t.seat_id=NEW.seat_id AND t.status!='cancelled' AND t.id!=NEW.id
 AND o.performance_id=(SELECT performance_id FROM orders WHERE id=NEW.order_id))
 THEN RAISE(ABORT, 'seat already occupied') END;
 SELECT CASE WHEN (SELECT COUNT(*) FROM tickets WHERE order_id=NEW.order_id AND id!=NEW.id)>=8
 THEN RAISE(ABORT, 'no more than eight tickets') END;
END;
-- Заказ нельзя перенести на другой сеанс; создаётся новая бронь.
CREATE TRIGGER order_performance_immutable BEFORE UPDATE OF performance_id ON orders
WHEN NEW.performance_id!=OLD.performance_id
BEGIN SELECT RAISE(ABORT, 'performance is immutable'); END;
CREATE TRIGGER seat_hall_immutable BEFORE UPDATE OF hall_id ON seats
WHEN NEW.hall_id!=OLD.hall_id AND EXISTS(SELECT 1 FROM tickets WHERE seat_id=OLD.id)
BEGIN SELECT RAISE(ABORT, 'used seat hall is immutable'); END;
CREATE TRIGGER performance_hall_immutable BEFORE UPDATE OF hall_id ON performances
WHEN NEW.hall_id!=OLD.hall_id AND EXISTS(SELECT 1 FROM orders WHERE performance_id=OLD.id)
BEGIN SELECT RAISE(ABORT, 'used performance hall is immutable'); END;
