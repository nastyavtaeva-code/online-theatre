from pathlib import Path
import html
import cairosvg

D = Path(__file__).resolve().parents[1] / "docs/diagrams"
D.mkdir(exist_ok=True)
INK = "#26364a"
BLUE = "#1d3d71"
RED = "#e3232b"
LIGHT = "#f1f3f6"
GRAY = "#64748b"


class SVG:
    def __init__(self, name, h=560):
        self.name = name
        self.h = h
        self.s = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{h}" viewBox="0 0 1200 {h}"><defs><marker id="sync" markerWidth="9" markerHeight="9" refX="8" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="{INK}"/></marker><marker id="a" markerWidth="9" markerHeight="9" refX="8" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8" fill="none" stroke="{INK}" stroke-width="1.4"/></marker></defs><rect width="1200" height="100%" fill="white"/>'
        ]

    def text(self, x, y, t, size=23, color=INK, anchor="middle", bold=False):
        lines = t.split("\n")
        start = y - (len(lines) - 1) * size * 0.62
        self.s.append(
            f'<text x="{x}" y="{start}" font-family="DejaVu Sans" font-size="{size}" text-anchor="{anchor}" fill="{color}"'
            + (' font-weight="bold"' if bold else "")
            + ">"
        )
        for i, line in enumerate(lines):
            self.s.append(
                f'<tspan x="{x}" dy="{0 if i == 0 else size * 1.25}">{html.escape(line)}</tspan>'
            )
        self.s.append("</text>")

    def rect(self, x, y, w, h, t="", fill=LIGHT, stroke=INK, r=8, size=23):
        self.s.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
        )
        if t:
            self.text(x + w / 2, y + h / 2 + 7, t, size)

    def line(self, pts, label="", lx=None, ly=None, dash=False, arrow=True, closed=False):
        st = " ".join(f"{x},{y}" for x, y in pts)
        self.s.append(
            f'<polyline points="{st}" fill="none" stroke="{INK}" stroke-width="2"'
            + (' stroke-dasharray="7 5"' if dash else "")
            + (' marker-end="url(#a)"' if arrow else "")
            + "/>"
        )
        if closed:
            self.s[-1] = self.s[-1].replace("url(#a)", "url(#sync)")
        if label:
            self.text(lx, ly, label, 19, GRAY)

    def diamond(self, x, y, w, h, t, size=21):
        self.s.append(
            f'<polygon points="{x + w / 2},{y} {x + w},{y + h / 2} {x + w / 2},{y + h} {x},{y + h / 2}" fill="white" stroke="{INK}" stroke-width="2"/>'
        )
        self.text(x + w / 2, y + h / 2 + 6, t, size)

    def circle(self, x, y, r, fill=INK):
        self.s.append(
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{INK}" stroke-width="2"/>'
        )

    def actor(self, x, y, t):
        self.circle(x, y, 16, "white")
        self.line([(x, y + 16), (x, y + 65)], arrow=False)
        self.line([(x - 30, y + 35), (x + 30, y + 35)], arrow=False)
        self.line([(x - 25, y + 95), (x, y + 65), (x + 25, y + 95)], arrow=False)
        self.text(x, y + 127, t, 21)

    def entity(self, x, y, w, title, lines):
        h = 50 + len(lines) * 29
        self.rect(x, y, w, h, fill="white", r=0)
        self.rect(x, y, w, 43, fill=LIGHT, r=0)
        self.text(x + w / 2, y + 29, title, 23, bold=True)
        for i, line in enumerate(lines):
            self.text(x + 13, y + 70 + i * 29, line, 19, anchor="start")
        return h

    def crow(self, x1, y1, x2, y2):
        self.line([(x1, y1), (x2, y2)], arrow=False)
        if y1 == y2:
            d = 1 if x2 > x1 else -1
            self.line([(x1 + 8 * d, y1 - 10), (x1 + 8 * d, y1 + 10)], arrow=False)
            self.line([(x1 + 16 * d, y1 - 10), (x1 + 16 * d, y1 + 10)], arrow=False)
            self.line([(x2 - 17 * d, y2), (x2, y2 - 12)], arrow=False)
            self.line([(x2 - 17 * d, y2), (x2, y2 + 12)], arrow=False)
            self.circle(x2 - 25 * d, y2, 5, "white")
        else:
            self.line([(x1 - 10, y1 + 8), (x1 + 10, y1 + 8)], arrow=False)
            self.line([(x1 - 10, y1 + 16), (x1 + 10, y1 + 16)], arrow=False)
            self.line([(x2, y2 - 17), (x2 - 12, y2)], arrow=False)
            self.line([(x2, y2 - 17), (x2 + 12, y2)], arrow=False)
            self.circle(x2, y2 - 25, 5, "white")

    def save(self):
        s = "".join(self.s) + "</svg>"
        p = D / (self.name + ".svg")
        p.write_text(s)
        cairosvg.svg2png(bytestring=s.encode(), write_to=str(D / (self.name + ".png")), scale=1.5)


# ГОСТ: терминаторы, процессы, решение и ввод/вывод.
s = SVG("business", 650)
for y, label in [(20, "Зритель"), (190, "Система"), (390, "Администратор")]:
    s.rect(10, y, 1180, 170, fill="white", stroke=GRAY, r=0)
    s.text(30, y + 30, label, 22, bold=True, anchor="start")
s.rect(25, 85, 160, 60, "Начало", r=30, size=20)
s.rect(230, 75, 230, 80, "Выбрать сеанс\nи места", size=21)
s.rect(505, 75, 230, 80, "Оплатить\nДЕМО", size=21)
s.rect(780, 75, 230, 80, "Скачать\nTXT-билет", size=21)
s.rect(1040, 85, 140, 60, "Конец\nпокупки", r=30, size=18)
s.line([(185, 115), (230, 115)])
s.rect(230, 245, 230, 80, "Создать бронь\nв транзакции", size=21)
s.line([(345, 155), (345, 245)])
s.line([(460, 285), (485, 285), (485, 115), (505, 115)])
s.rect(505, 245, 230, 80, "Сохранить платёж\nи статус", size=21)
s.line([(620, 155), (620, 245)])
s.line([(735, 285), (760, 285), (760, 115), (780, 115)])
s.line([(1010, 115), (1040, 115)])
# Аналитика не является блокирующим шагом каждой покупки.
s.rect(230, 445, 180, 60, "Начало\nанализа", r=30, size=18)
s.rect(510, 435, 300, 80, "Просмотреть\nстатистику", size=21)
s.rect(930, 445, 200, 60, "Конец анализа", r=30, size=18)
s.line([(410, 475), (510, 475)])
s.line([(810, 475), (930, 475)])
s.text(
    600,
    605,
    "Администратор отдельно запрашивает показатели по накопленным заказам и платежам.",
    20,
    GRAY,
)
s.text(600, 635, "Просмотр статистики не входит в обязательные шаги покупки зрителя.", 20, GRAY)
s.save()

s = SVG("context", 580)
s.rect(20, 60, 270, 120, "Гость [Person]\nСмотрит афишу", size=22)
s.rect(20, 340, 270, 120, "Зритель [Person]\nОформляет заказ", size=22)
s.rect(910, 210, 275, 140, "Администратор\n[Person]\nСмотрит статистику", size=21)
s.rect(
    410,
    175,
    380,
    220,
    "«Сцена»\n[Software System]\nАфиша · бронь\nУчебный билет",
    fill="#e8eef7",
    size=23,
)
s.line([(290, 120), (350, 120), (350, 220), (410, 220)], "Просматривает", 395, 90)
s.line([(290, 400), (350, 400), (350, 350), (410, 350)], "Бронирует и оплачивает ДЕМО", 400, 485)
s.line([(910, 280), (790, 280)], "Читает показатели", 900, 155)
s.text(
    600,
    540,
    "C4 Context. Person — человек; Software System — система. Реальных внешних интеграций нет.",
    20,
    GRAY,
)
s.save()

s = SVG("er_catalog", 650)
s.entity(15, 25, 305, "PRODUCTIONS", ["PK id", "title, genre", "description, duration_min"])
s.entity(
    440,
    25,
    320,
    "PERFORMANCES",
    ["PK id; FK production_id", "FK hall_id; starts_at", "price_minor", "UK (hall_id, starts_at)"],
)
s.entity(875, 25, 310, "HALLS", ["PK id", "UK name"])
s.crow(320, 95, 440, 95)
s.crow(875, 95, 760, 95)  # reflected bars corrected below legend explains
s.entity(
    875,
    340,
    310,
    "SEATS",
    ["PK id; FK hall_id", "row_no; seat_no", "UK (hall_id,", "row_no, seat_no)"],
)
s.crow(1030, 133, 1030, 340)
s.entity(15, 360, 305, "ROLES", ["PK id", "UK name"])
s.entity(440, 330, 320, "USERS", ["PK id; FK role_id", "UK login; full_name", "password_hash"])
s.crow(320, 410, 440, 410)
s.text(
    590,
    613,
    "Crow’s Foot: || — ровно один; ○< — от нуля до многих. PK / FK / UK — ключи.",
    20,
    GRAY,
)
s.save()

s = SVG("er_orders", 720)
s.entity(15, 35, 280, "USERS (ссылка)", ["PK id"])
s.entity(
    425,
    35,
    340,
    "ORDERS",
    ["PK id; FK user_id", "FK performance_id", "unit_price_minor", "created_at; status"],
)
s.entity(900, 35, 285, "TICKETS", ["PK id; FK order_id", "FK seat_id", "status"])
s.crow(295, 100, 425, 100)
s.crow(765, 100, 900, 100)
# At least one ticket: replace optional circle with mandatory bar.
s.s.pop()
s.line([(875, 90), (875, 110)], arrow=False)
s.entity(
    425, 365, 340, "PAYMENTS", ["PK id; UK/FK order_id", "amount_minor; provider", "created_at"]
)
s.line([(595, 201), (595, 365)], arrow=False)
for yy in [215, 223]:
    s.line([(585, yy), (605, yy)], arrow=False)
s.circle(595, 340, 6, "white")
s.line([(585, 353), (605, 353)], arrow=False)
s.entity(15, 365, 280, "EVENT_LOG", ["PK id; FK user_id", "FK order_id; event", "created_at"])
s.line([(155, 114), (155, 365)], arrow=False)
s.line([(145, 128), (165, 128)], arrow=False)
s.circle(155, 143, 5, "white")
s.line([(155, 348), (143, 365)], arrow=False)
s.line([(155, 348), (167, 365)], arrow=False)
s.circle(155, 340, 5, "white")
s.line([(425, 145), (350, 145), (350, 430), (295, 430)], arrow=False)
for xx in [411, 403]:
    s.line([(xx, 135), (xx, 155)], arrow=False)
s.line([(312, 430), (295, 418)], arrow=False)
s.line([(312, 430), (295, 442)], arrow=False)
s.circle(320, 430, 5, "white")
s.entity(15, 575, 340, "PERFORMANCES (ссылка)", ["PK id"])
s.line([(185, 575), (185, 550), (390, 550), (390, 135), (425, 135)], arrow=False)
for yy in [562, 569]:
    s.line([(175, yy), (195, yy)], arrow=False)
s.line([(408, 135), (425, 123)], arrow=False)
s.line([(408, 135), (425, 147)], arrow=False)
s.circle(400, 135, 5, "white")
s.entity(900, 365, 285, "SEATS (ссылка)", ["PK id"])
s.line([(1040, 365), (1040, 201)], arrow=False)
for yy in [350, 358]:
    s.line([(1030, yy), (1050, yy)], arrow=False)
s.line([(1040, 218), (1028, 201)], arrow=False)
s.line([(1040, 218), (1052, 201)], arrow=False)
s.circle(1040, 227, 5, "white")
s.text(785, 575, "|| — 1; ○< — 0..N; |< — 1..N.", 20, GRAY)
s.text(785, 615, "ORDERS → TICKETS: 1..8 (правило сервиса).", 20, GRAY)
s.text(
    600,
    690,
    "Сеанс хранится только в ORDERS. Отдельные триггеры проверяют занятость и зал при INSERT / UPDATE.",
    19,
    GRAY,
)
s.save()

s = SVG("usecase", 620)
s.rect(270, 25, 680, 530, fill="white", stroke=GRAY, r=0)
s.text(610, 58, "Граница системы «Сцена»", 21, GRAY)
s.actor(100, 40, "Гость")
s.actor(100, 315, "Зритель")
s.actor(1100, 230, "Администратор")
for cy, t in [
    (110, "Просмотр афиши"),
    (190, "Вход в систему"),
    (270, "Бронирование / отмена"),
    (350, "Учебная оплата"),
    (430, "Получение TXT-билета"),
    (510, "Статистика"),
]:
    s.s.append(
        f'<ellipse cx="600" cy="{cy}" rx="235" ry="27" fill="{LIGHT}" stroke="{INK}" stroke-width="2"/>'
    )
    s.text(600, cy + 6, t, 22)
s.line([(140, 85), (365, 110)], arrow=False)
s.line([(140, 110), (365, 190)], arrow=False)
for y in [110, 270, 350, 430]:
    s.line([(140, 360), (365, y)], arrow=False)
for y in [110, 190, 270, 350, 430, 510]:
    s.line([(1060, 275), (835, y)], arrow=False)
s.text(
    600,
    585,
    "Зритель работает со своими заказами. Администратор дополнительно просматривает статистику.",
    18,
    GRAY,
)
s.save()

s = SVG("sequence", 680)
xs = [110, 505, 1035]
titles = ["Зритель", "Web UI", "Flask / сервис"]
for x, t in zip(xs, titles):
    s.rect(x - 105, 15, 210, 55, t, size=23)
    s.line([(x, 70), (x, 640)], dash=True, arrow=False)
msgs = [
    (110, 505, "Нажать «Забронировать»"),
    (505, 1035, "POST /api/orders"),
    (1035, 505, "201 {id}"),
    (505, 1035, "GET /api/orders"),
    (1035, 505, "200: состав заказа"),
    (110, 505, "Нажать «Оплатить ДЕМО»"),
    (505, 1035, "POST /api/orders/{id}/pay"),
    (1035, 505, "200 OK"),
    (505, 1035, "GET /api/orders"),
    (1035, 505, "200: оплаченный заказ"),
    (110, 505, "Нажать «Скачать билет»"),
    (505, 1035, "GET /api/orders/{id}/ticket"),
    (1035, 505, "200: TXT-билет"),
    (505, 110, "Сохранить файл"),
]
for i, (x1, x2, t) in enumerate(msgs):
    y = 110 + i * 39
    s.line([(x1, y), (x2, y)], t, (x1 + x2) / 2, y - 11, dash=x1 > x2, closed=x1 < x2)
s.text(
    600, 667, "Успешный сценарий после входа. SQL-транзакции выполняются внутри сервера.", 19, GRAY
)
s.save()

s = SVG("activity", 620)
s.circle(165, 25, 12)
s.line([(165, 37), (165, 65)])
s.rect(35, 65, 260, 60, "Выбрать сеанс", r=20)
s.line([(165, 125), (165, 155)])
s.diamond(145, 155, 40, 40, "")
s.line([(165, 195), (165, 225)])
s.rect(35, 225, 260, 60, "Выбрать 1–8 мест", r=20)
s.line([(165, 285), (165, 315)])
s.rect(35, 315, 260, 60, "Отправить бронь", r=20)
s.line([(165, 375), (165, 410)])
s.diamond(65, 410, 200, 100, "Места\nсвободны?", 21)
s.line([(265, 460), (490, 460), (490, 200)], "[свободны]", 360, 440)
s.rect(370, 130, 240, 70, "Создать заказ", r=20)
s.line([(490, 130), (490, 95), (830, 95), (830, 135)])
s.rect(700, 135, 260, 70, "Учебная оплата", r=20)
s.line([(830, 205), (830, 265)])
s.rect(700, 265, 260, 70, "Получить TXT-билет", r=20)
s.line([(830, 335), (830, 400)])
s.circle(830, 420, 17, "white")
s.circle(830, 420, 10)
s.line([(65, 460), (15, 460), (15, 175), (145, 175)], "[заняты]", 80, 540)
s.text(
    600,
    600,
    "UML Activity: ромб перед выбором объединяет начальный и повторный пути; условия указаны в [скобках].",
    18,
    GRAY,
)
s.save()

s = SVG("algorithm", 720)
s.rect(380, 15, 380, 50, "Начало", r=25)
s.line([(570, 65), (570, 100)])
s.s.append(
    f'<polygon points="420,100 790,100 755,155 385,155" fill="white" stroke="{INK}" stroke-width="2"/>'
)
s.text(585, 136, "Ввод: сеанс и места", 23)
s.line([(570, 155), (570, 200)])
s.rect(350, 200, 440, 90, "create_order\nПроверки + транзакция", r=0, size=23)
s.line([(365, 200), (365, 290)], arrow=False)
s.line([(775, 200), (775, 290)], arrow=False)
s.line([(570, 290), (570, 335)])
s.diamond(410, 335, 320, 100, "Заказ\nсоздан?", 23)
s.line([(570, 435), (570, 480)], "да", 605, 458)
s.s.append(
    f'<polygon points="425,480 770,480 735,540 390,540" fill="white" stroke="{INK}" stroke-width="2"/>'
)
s.text(580, 518, "Ответ 201, id заказа", 22)
s.line([(570, 540), (570, 640), (785, 640)], arrow=False)
s.line([(730, 385), (1000, 385), (1000, 460)], "нет", 850, 365)
s.s.append(
    f'<polygon points="860,460 1170,460 1135,530 825,530" fill="white" stroke="{INK}" stroke-width="2"/>'
)
s.text(995, 493, "Ответ об ошибке\n400 / 404 / 409 / 503", 20)
s.line([(1000, 530), (1000, 640), (785, 640), (785, 665)])
s.rect(650, 665, 270, 50, "Конец", r=25, size=21)
s.text(145, 70, "ГОСТ 19.701–90", 20, GRAY)
s.text(155, 180, "Предусловие:\nвход и CSRF\nуже проверены.", 20, GRAY)
s.text(
    150,
    365,
    "Внутри сервиса:\nBEGIN IMMEDIATE;\nпроверки; INSERT;\nCOMMIT.\nПри ошибке —\nROLLBACK.",
    20,
    GRAY,
)
s.save()

s = SVG("containers", 620)
s.rect(10, 185, 230, 120, "Зритель / админ\n[Person]", size=22)
s.rect(
    360,
    100,
    280,
    250,
    "Web UI [Container]\nHTML · CSS · JS\nАфиша и формы",
    size=22,
    fill="#e8eef7",
)
s.rect(
    830,
    100,
    350,
    250,
    "Приложение [Container]\nPython / Flask\nHTTP, правила и доступ к БД",
    size=21,
    fill="#e8eef7",
)
s.line([(240, 245), (360, 245)], "Работает", 300, 215)
s.line([(640, 225), (830, 225)], "[HTTP / JSON]", 735, 195)
s.rect(
    830, 445, 350, 100, "База данных [Container]\nSQLite · theatre.sqlite3", size=21, fill="#e6ece8"
)
s.line([(1005, 350), (1005, 445)], "[SQL / sqlite3]", 1090, 401)
s.text(
    600, 595, "C4 Container. Синий — приложение; зелёный — хранилище; Person — человек.", 19, GRAY
)
s.save()

s = SVG("components", 680)
s.rect(20, 20, 1160, 420, fill="white", stroke=GRAY, r=0)
s.text(600, 55, "Контейнер Flask-приложения", 22, GRAY)
for x, t in [
    (55, "app.py [Component]\nPython / Flask\nМаршруты, CSRF, сессии"),
    (455, "services.py [Component]\nPython\nПравила заказа"),
    (855, "db.py [Component]\nPython / sqlite3\nСоединение, init-db"),
]:
    s.rect(x, 150, 290, 180, t, size=20)
s.line([(345, 240), (455, 240)], "Вызывает", 400, 215)
s.line([(745, 240), (855, 240)], "get_db()", 800, 215)
s.line(
    [(200, 150), (200, 95), (1000, 95), (1000, 150)],
    "get_db(): сессии, каталог, заказы, билеты, статистика",
    600,
    84,
)
s.rect(
    810, 510, 370, 100, "База данных [Container]\nSQLite · theatre.sqlite3", size=21, fill="#e6ece8"
)
s.line([(1000, 330), (1000, 510)], "[SQL / sqlite3]", 1090, 477)
s.text(400, 390, "schema.sql — DDL-файл инициализации, а не отдельное хранилище.", 18, GRAY)
s.text(
    600,
    657,
    "C4 Component: модули внутри приложения; SQLite — отдельный контейнер за его границей.",
    19,
    GRAY,
)
s.save()

s = SVG("sitemap")
s.rect(440, 20, 320, 70, "Главная / Афиша")
s.line([(600, 90), (600, 145)])
s.rect(440, 145, 320, 70, "Выбор мест")
s.line([(600, 215), (600, 275)])
s.rect(440, 275, 320, 70, "Мои билеты / заказы")
s.line([(600, 345), (600, 420)])
s.rect(440, 420, 320, 70, "Скачать TXT-билет")
s.rect(20, 145, 290, 70, "Вход / выход")
s.line([(310, 180), (440, 180)], dash=True)
s.rect(870, 275, 310, 70, "Статистика админа")
s.line([(760, 55), (1025, 55), (1025, 275)], dash=True)
s.text(
    600,
    550,
    "Состояния одного HTML-приложения: переходы без перезагрузки; роли проверяются также на сервере.",
    19,
    GRAY,
)
s.save()

s = SVG("userflow", 670)
for x, y, t in [
    (20, 45, "Открыть\nафишу"),
    (310, 45, "Выбрать\nместа"),
    (600, 45, "Войти, если\nнет входа"),
    (890, 45, "Создать\nбронь"),
]:
    s.rect(x, y, 250, 90, t, size=22)
for x in [270, 560, 850]:
    s.line([(x, 90), (x + 40, 90)])
s.line([(1015, 135), (1015, 190)])
s.diamond(885, 190, 260, 130, "Действие?", 22)
s.rect(880, 400, 270, 100, "Оплатить\nДЕМО", size=22)
s.rect(500, 400, 280, 100, "Скачать\nTXT-билет", size=22)
s.rect(45, 400, 300, 100, "Отменить\nбронь", size=22)
s.line([(1015, 320), (1015, 400)], "Оплата", 1080, 365)
s.line([(880, 450), (780, 450)])
s.line([(885, 255), (195, 255), (195, 400)], "Отмена неоплаченного заказа", 560, 235)
s.text(600, 600, "Конфликт мест → сообщение → обновление схемы → повторный выбор.", 21, GRAY)
s.save()

s = SVG("wireframe")
for x, title in [(15, "АФИША"), (415, "ВЫБОР МЕСТ"), (815, "МОИ БИЛЕТЫ")]:
    s.rect(x, 20, 370, 485, fill="white", r=0)
    s.rect(x, 20, 370, 55, title, fill=LIGHT, r=0, size=22)
s.rect(40, 105, 320, 50, "Поиск по названию", fill="white", size=20)
for y in [185, 300]:
    s.rect(40, y, 320, 90, "Спектакль · дата\nЦена        [Выбрать]", size=20)
s.rect(440, 110, 320, 45, "СЦЕНА", size=18)
for r in range(4):
    for c in range(8):
        s.rect(445 + c * 39, 185 + r * 42, 27, 27, fill=LIGHT, r=3)
s.rect(440, 385, 320, 75, "Итого: 2 800 ₽\n[Забронировать]", size=21)
s.rect(
    840,
    110,
    320,
    155,
    "Чайка · дата · зал\nРяд 1, места 1 и 2\nЗаказ № 1 · ожидает оплаты\n[Оплатить ДЕМО] [Отменить]",
    size=19,
)
s.rect(840, 300, 320, 140, "Заказ № 2 · оплачен\n[Скачать учебный билет]", size=20)
s.text(
    600,
    550,
    "Низкодетальный прототип. Фактические экраны и проверка адаптивности приведены далее.",
    21,
    GRAY,
)
s.save()
print("Saved", len(list(D.glob("*.png"))), "diagrams")
