# Логическая модель
Точные типы, CHECK, FK и триггеры: ../schema.sql.

- roles(id PK, name UK)
- users(id PK, role_id FK, login UK, full_name, password_hash)
- productions(id PK, title, genre, description, duration_min)
- halls(id PK, name UK)
- seats(id PK, hall_id FK, row_no, seat_no), UK(hall_id,row_no,seat_no)
- performances(id PK, production_id FK, hall_id FK, starts_at, price_minor), UK(hall_id,starts_at)
- orders(id PK, user_id FK, performance_id FK, unit_price_minor, created_at, status)
- tickets(id PK, order_id FK, seat_id FK, status)
- payments(id PK, order_id FK UK, amount_minor, provider, created_at)
- event_log(id PK, user_id FK nullable, order_id FK, event, created_at)

1НФ: атомарные поля; одно место — одна строка tickets.
2НФ: нет зависимости от части составного кандидатного ключа.
3НФ: справочники вынесены; order_id → performance_id хранится в orders,
а не транзитивно в tickets. Историческая единичная цена хранится в orders.unit_price_minor, не повторяясь в tickets.
Сумма заказа вычисляется. Инициатор event_log не тождествен владельцу заказа.

Заказ имеет 1–8 билетов по сервисному правилу. Верхняя граница, зал и занятость
защищены триггерами INSERT/UPDATE. Проверка занятости связывает tickets и orders;
уникальный частичный индекс прежней схемы больше не используется.
BEGIN IMMEDIATE сериализует запись и исключает гонку между проверкой и вставкой.
Внешние ключи включаются в каждом соединении. Смена сеанса существующего заказа
и смена зала уже использованного места/сеанса запрещены триггерами.

Составной FK для зала — возможная альтернатива, но он потребовал бы дублирования hall_id.
Для небольшой нормализованной схемы выбраны триггеры, охватывающие INSERT и UPDATE.
Ручной пустой заказ прямым SQL возможен: минимум один билет гарантирует транзакция сервиса.
Глобальная согласованность статусов и платежей обеспечивается API, а не любым произвольным SQL.

Сеансы: Europe/Moscow, ISO с +03:00; события: UTC. Проверка времени — datetime. CHECK проверяет обратное преобразование даты через julianday, исключая 31 февраля и 24:00.
Одна цена сеанса, без зон и возрастного рейтинга — явное учебное сокращение.

Единая цена на момент создания заказа: orders.unit_price_minor. В tickets цены нет.
CHECK для цен и суммы платежа проверяет typeof(...)=integer и положительность.
