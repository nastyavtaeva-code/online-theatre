"""Отдельная end-to-end проверка. Нужен запущенный python app.py и чистая демо-БД."""

import json
import os
import hashlib
import platform
from datetime import datetime, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "evidence"
BASE_URL = os.environ.get("THEATRE_TEST_URL", "http://127.0.0.1:5000").rstrip("/")


def source_digest():
    root = Path(__file__).resolve().parents[1]
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
        and p.suffix in (".py", ".sql", ".js", ".html", ".css")
        and not any(x.startswith(".") or x == "__pycache__" for x in p.relative_to(root).parts)
    }


def main():
    checks = []
    errors = []

    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})
        assert condition, name

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1440, "height": 1100}, device_scale_factor=1)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE_URL + "/")
        page.locator("article").first.wait_for()
        check("Афиша: 3 карточки", page.locator("article").count() == 3)
        min_desktop_font = page.evaluate(
            """Math.min(...Array.from(document.querySelectorAll('body *')).filter(e=>e.getClientRects().length && [...e.childNodes].some(n=>n.nodeType===3 && n.textContent.trim())).map(e=>parseFloat(getComputedStyle(e).fontSize)))"""
        )
        check("Размер видимого текста на desktop не меньше 14 px", min_desktop_font >= 14)
        page.screenshot(path=str(OUT / "ui-catalog.png"), full_page=True)
        page.locator("#search").fill("НЕСУЩЕСТВУЮЩИЙ СПЕКТАКЛЬ")
        check(
            "Пустой поиск: пояснение",
            page.get_by_text("Спектакли не найдены. Измените поисковый запрос.").is_visible(),
        )
        page.locator("#search").fill("")
        page.locator("#account").click()
        page.locator("input[name=password]").fill("wrong")
        page.locator("#login-form button[type=submit]").click()
        page.locator("#login-error").get_by_text("Неверный логин или пароль.").wait_for()
        check("Ошибка входа показана в диалоге", page.locator("#login-dialog").is_visible())
        page.locator("input[name=password]").fill("Demo2026!")
        page.locator("#login-form button[type=submit]").click()
        page.locator("#login-dialog").wait_for(state="hidden")
        check("Вход зрителя", "Учебный зритель" in page.locator("#account").inner_text())
        page.locator("article button").first.click()
        page.locator(".seat").first.wait_for()
        check("Пустой выбор: кнопка недоступна", page.locator("#book").is_disabled())
        for index in range(9):
            page.locator(".seat:not([disabled])").nth(index).click()
        check(
            "Девятое место: лимит 8 и понятное сообщение",
            page.locator(".seat.selected").count() == 8
            and "Не более 8" in page.locator("#message").inner_text(),
        )
        check("Девятое место не создаёт исключение JavaScript", not errors)
        page.locator(".seat.selected").first.click()
        check("Снятие выбора меняет счётчик", page.locator(".seat.selected").count() == 7)
        while page.locator(".seat.selected").count():
            page.locator(".seat.selected").first.click()
        check(
            "Пустой повторный выбор: итог нулевой и кнопка недоступна",
            page.locator("#book").is_disabled() and "0" in page.locator("#total").inner_text(),
        )
        page.locator(".seat:not([disabled])").nth(0).click()
        page.locator(".seat:not([disabled])").nth(1).click()
        check(
            "Выбранные места отмечены для скринридера",
            page.locator(".seat[aria-pressed=true]").count() == 2,
        )
        check("Выбор 2 мест", page.locator(".seat.selected").count() == 2)
        check("Номера рядов видны на схеме", page.locator(".row-label").count() == 4)
        check(
            "Резюме показывает выбранные места",
            "Ряд 1, место 1" in page.locator("#selection").inner_text()
            and "Ряд 1, место 2" in page.locator("#selection").inner_text(),
        )
        page.locator("#seats-view").screenshot(path=str(OUT / "ui-seats.png"))
        page.locator("#book").click()
        page.locator(".order").first.wait_for()
        check("Создан заказ", page.locator(".order").count() == 1)
        summary = page.locator(".order").inner_text()
        check(
            "До оплаты видны спектакль, зал, время и места",
            all(
                t in summary
                for t in ["Чайка", "Камерный зал", "МСК", "Ряд 1, место 1", "Ряд 1, место 2"]
            ),
        )
        page.locator(".brand").click()
        check("Логотип возвращает к афише", page.locator("#catalog-view").is_visible())
        page.locator("[data-view=orders]").click()
        page.locator(".order").first.wait_for()
        page.get_by_role("button", name="Оплатить · ДЕМО").click()
        page.get_by_role("link", name="Скачать учебный билет").wait_for()
        check(
            "Оплата и ссылка на билет",
            page.get_by_role("link", name="Скачать учебный билет").is_visible(),
        )
        with page.expect_download() as info:
            page.get_by_role("link", name="Скачать учебный билет").click()
        download = info.value
        download.save_as(str(OUT / "downloaded-ticket.txt"))
        check(
            "Скачан учебный TXT-билет",
            "НЕДЕЙСТВИТЕЛЕН" in (OUT / "downloaded-ticket.txt").read_text(),
        )
        page.locator("#orders-view").screenshot(path=str(OUT / "ui-orders.png"))
        page.locator("#account").click()
        page.locator("#account").click()
        page.locator("input[name=login]").fill("admin")
        page.locator("#login-form button[type=submit]").click()
        page.locator("#login-dialog").wait_for(state="hidden")
        page.locator("#admin-nav").click()
        page.locator(".stat").first.wait_for()
        check("Панель администратора", page.locator(".stat").count() == 3)
        page.locator("#admin-view").screenshot(path=str(OUT / "ui-admin.png"))
        mobile = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1)
        mobile.goto(BASE_URL + "/")
        mobile.locator("article").first.wait_for()
        check(
            "Мобильная ширина 390: нет горизонтальной прокрутки",
            mobile.evaluate("document.documentElement.scrollWidth<=innerWidth"),
        )
        min_mobile_font = mobile.evaluate(
            """Math.min(...Array.from(document.querySelectorAll('body *')).filter(e=>e.getClientRects().length && [...e.childNodes].some(n=>n.nodeType===3 && n.textContent.trim())).map(e=>parseFloat(getComputedStyle(e).fontSize)))"""
        )
        check("Размер видимого текста на mobile не меньше 14 px", min_mobile_font >= 14)
        mobile.locator(".hero").screenshot(path=str(OUT / "ui-mobile.png"))
        page.set_viewport_size({"width": 768, "height": 1024})
        page.goto(BASE_URL + "/")
        page.locator("article").first.wait_for()
        check(
            "Планшет 768: нет горизонтальной прокрутки",
            page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
        )
        page.set_viewport_size({"width": 1440, "height": 1100})
        page.locator("article button").first.click()
        page.locator(".seat").first.wait_for()
        check("Оплаченные места недоступны на схеме", page.locator(".seat[disabled]").count() == 2)
        for index in range(2):
            page.locator(".seat:not([disabled])").nth(index).click()
        await_count = page.locator(".seat.selected").count()
        page.route(
            "**/api/orders",
            lambda route: route.abort() if route.request.method == "POST" else route.continue_(),
        )
        page.locator("#book").click()
        page.locator("#message.error").wait_for()
        check(
            "Сбой сети при брони: сообщение вместо необработанной ошибки",
            bool(page.locator("#message").inner_text()),
        )
        check(
            "После сбоя сети выбор сохранён и повтор доступен",
            page.locator(".seat.selected").count() == await_count
            and page.locator("#book").is_enabled(),
        )
        page.unroute("**/api/orders")
        other = browser.new_context()
        api = other.request
        t = api.get(BASE_URL + "/api/session").json()["csrf"]
        response = api.post(
            BASE_URL + "/api/login",
            data={"login": "other", "password": "Demo2026!"},
            headers={"X-CSRF-Token": t},
        )
        t = response.json()["csrf"]
        conflict = api.post(
            BASE_URL + "/api/orders",
            data={"performance_id": 1, "seats": [3]},
            headers={"X-CSRF-Token": t},
        )
        assert conflict.status == 201
        foreign_oid = conflict.json()["id"]
        page.locator("#book").click()
        page.get_by_role("button", name="Ряд 1, место 3, занято", exact=True).wait_for()
        check(
            "Реальный конфликт: схема обновлена, занятое место заблокировано",
            page.locator(".seat[disabled]").count() == 3,
        )
        check(
            "Конфликт: выбор сброшен, кнопка брони недоступна",
            page.locator(".seat.selected").count() == 0 and page.locator("#book").is_disabled(),
        )
        api.post(
            BASE_URL + f"/api/orders/{foreign_oid}/cancel", data={}, headers={"X-CSRF-Token": t}
        )
        other.close()
        # Собственная отмена через UI, затем повторная бронь того же места.
        page.locator("[data-view=catalog]").first.click()
        page.locator("article button").first.click()
        page.get_by_role("button", name="Ряд 1, место 3", exact=True).wait_for()
        page.get_by_role("button", name="Ряд 1, место 3", exact=True).click()
        page.locator("#book").click()
        page.get_by_role("button", name="Отменить", exact=True).wait_for()
        page.get_by_role("button", name="Отменить", exact=True).click()
        page.get_by_text("Бронь отменена. Места снова доступны.").wait_for()
        check(
            "Отмена неоплаченной брони через UI", "Отменён" in page.locator("#orders").inner_text()
        )
        page.locator("[data-view=catalog]").first.click()
        page.locator("article button").first.click()
        free = page.get_by_role("button", name="Ряд 1, место 3", exact=True)
        free.wait_for()
        check("После отмены место снова доступно", free.is_enabled())
        page.set_viewport_size({"width": 390, "height": 844})
        check(
            "Мобильная схема: без горизонтальной прокрутки",
            page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
        )
        page.locator("[data-view=orders]").first.click()
        page.locator(".order").first.wait_for()
        check(
            "Мобильные заказы: без горизонтальной прокрутки",
            page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
        )
        keyboard = browser.new_page(viewport={"width": 1280, "height": 900})
        keyboard.goto(BASE_URL + "/")
        keyboard.locator("article").first.wait_for()
        keyboard.keyboard.press("Tab")
        check(
            "Навигация с клавиатуры: интерактивный элемент получает фокус",
            keyboard.evaluate("document.activeElement.tagName") in ["A", "BUTTON", "INPUT"],
        )
        check(
            "Фокус клавиатуры имеет видимый контур",
            keyboard.evaluate("getComputedStyle(document.activeElement).outlineStyle") != "none",
        )
        page.context.clear_cookies()
        page.locator("#account").click()
        page.get_by_role("button", name="Войти", exact=True).wait_for()
        check(
            "Потеря серверной сессии синхронизирует шапку",
            page.locator("#account").inner_text() == "Войти"
            and not page.locator("#admin-nav").is_visible(),
        )
        page.goto(BASE_URL + "/")
        page.locator("article").first.wait_for()
        page.route("**/api/performances/*/seats", lambda route: route.abort())
        page.locator("article button").first.click()
        page.locator("#message.error").wait_for()
        check("Ошибка загрузки схемы обработана", bool(page.locator("#message").inner_text()))
        page.unroute("**/api/performances/*/seats")
        page.goto(BASE_URL + "/")
        page.locator("article").first.wait_for()
        held = []
        page.route("**/api/performances/1/seats", lambda route: held.append(route))
        page.locator("article button").nth(0).click()
        page.locator("article button").nth(1).click()
        page.locator("#seat-title").get_by_text("Двенадцатая ночь", exact=True).wait_for()
        held.pop().continue_()
        page.wait_for_timeout(150)
        check(
            "Устаревший ответ не меняет выбранный спектакль",
            page.locator("#seat-title").inner_text() == "Двенадцатая ночь",
        )
        page.locator(".seat:not([disabled])").first.click()
        check(
            "Цена и итог относятся к актуальному сеансу",
            "1 600" in page.locator("#total").inner_text().replace("\u00a0", " "),
        )
        page.locator("#account").click()
        page.locator("#login-form button[type=submit]").click()
        page.locator("#login-dialog").wait_for(state="hidden")
        with page.expect_request("**/api/orders") as request_info:
            page.locator("#book").click()
        check(
            "Бронирование отправляет актуальный performance_id",
            request_info.value.post_data_json["performance_id"] == 2,
        )
        page.locator(".order").first.wait_for()
        check(
            "Создан заказ выбранного спектакля",
            "Двенадцатая ночь" in page.locator(".order").first.inner_text(),
        )
        page.locator("[data-view=catalog]").first.click()
        page.locator("article button").nth(0).click()
        page.locator("[data-view=catalog]").first.click()
        held.pop().continue_()
        page.wait_for_timeout(150)
        check(
            "Поздний ответ не возвращает пользователя на покинутый экран",
            page.locator("#catalog-view").is_visible(),
        )
        page.unroute("**/api/performances/1/seats")
        check("Нет ошибок JavaScript", not errors)
        browser_version = browser.version
        browser.close()
    (OUT / "browser-results.json").write_text(
        json.dumps(
            {
                "run_utc": datetime.now(timezone.utc).isoformat(),
                "browser_version": browser_version,
                "platform": platform.platform(),
                "source_sha256": source_digest(),
                "command": "python tests/browser_check.py",
                "checks": checks,
                "js_errors": errors,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    print(f"{len(checks)} browser checks passed")


if __name__ == "__main__":
    main()
