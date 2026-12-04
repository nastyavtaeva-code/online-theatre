# Протоколы испытаний и проверок

Каталог содержит фактические результаты запуска автотестов, браузерного сценария и статических проверок проекта.

## Состав файлов

- `environment.json` — версии Python, Flask, SQLite, pytest и локальные замеры времени отклика маршрутов чтения (`tests/benchmark.py`).
- `pytest.txt`, `pytest.xml` — вывод и JUnit XML-отчёт прогона `pytest` (145 тестов).
- `coverage.txt`, `coverage.json` — отчёт о покрытии операторов и ветвлений модулей `app.py`, `db.py`, `services.py`, `time_utils.py` (99 %).
- `browser.txt`, `browser-results.json` — результаты сквозного сценария Playwright / Chromium (42 проверки).
- `downloaded-ticket.txt` — пример сгенерированного учебного TXT-билета.
- `syntax.txt`, `style.txt`, `pip-check.txt`, `clean-pip-freeze.txt`, `diagrams.txt` — сводки проверки синтаксиса, форматирования, зависимостей и сборки диаграмм.
- `source-manifest.json` — контрольные суммы SHA-256 исходных модулей, схемы БД, тестов и диаграмм.
- `ui-*.png` — скриншоты основных экранов приложения (десктоп и мобильная ширина).

## Команды воспроизведения

```bash
python -m pip install -r requirements-dev.txt
python -m compileall -q app.py db.py services.py time_utils.py tests tools
node --check static/app.js
python -m coverage run --branch --source=app,db,services,time_utils -m pytest -q --junitxml=evidence/pytest.xml
python -m coverage report -m
```

Для браузерного сценария на чистой демонстрационной базе:

```bash
python -m flask --app app init-db
python app.py
# во втором терминале:
THEATRE_TEST_URL=http://127.0.0.1:5000 python tests/browser_check.py
```
