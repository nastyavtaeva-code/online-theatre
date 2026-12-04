# Происхождение протоколов версии 6

Дата проверки: 03.12.2026. Это испытания поздней редакции, а не периода практики 2025 года.

## Проверенный набор
`source-manifest.json` — SHA-256 исходников, конфигурации, документации и схем до загрузки на GitHub. Файлы evidence исключены из самого списка для предотвращения циклических хешей. В browser-results.json отдельно записаны SHA-256 Python/SQL/JS/CSS/HTML, версия Chromium, ОС и команда. Будущий SHA коммита не придумывается; после публикации он доступен в GitHub.

## Чистое окружение и автоматические тесты
Создана новая среда `python -m venv work/revision-v6/clean-venv`, затем установлены requirements-dev.txt. Исходный вывод установки — clean-install.txt; pip check — pip-check.txt; версии всех установленных пакетов — clean-pip-freeze.txt.

Фактическая команда из корня проекта (путь к новому Python в среде проверки):
```
../work/revision-v6/clean-venv/bin/python -m coverage run --branch --source=app,db,services,time_utils -m pytest -q --junitxml=evidence/pytest.xml
../work/revision-v6/clean-venv/bin/python -m coverage report -m
../work/revision-v6/clean-venv/bin/python -m coverage json -o evidence/coverage.json
```
pytest.txt и pytest.xml — результаты этого запуска. clean-environment.txt и clean-environment.xml — их точные копии под прежними именами для обновления существующих файлов GitHub. **Это один запуск, не два независимых набора тестов.** XML не редактировался: hostname и время сохранены такими, как их записал pytest.

## Браузер
Для новой БД выполнен init-db. Сервер запущен с явными HOST=0.0.0.0 PORT=5002 и THEATRE_DB=/home/user/work/revision-v6/browser.sqlite3. Сетевой bind здесь нужен для предпросмотра в среде проверки; на личном компьютере default — loopback.
```
THEATRE_TEST_URL=http://127.0.0.1:5002 ../work/revision-v6/clean-venv/bin/python tests/browser_check.py
```
Результат — browser.txt, browser-results.json и PNG интерфейса. Скрипт меняет данные: для воспроизведения требуется новая учебная БД. Успешный результат не означает полного аудита всех браузеров, доступности или промышленной готовности.

## Микрозамер и прочие проверки
```
THEATRE_DB=/home/user/work/revision-v6/browser.sqlite3 ../audit-current/venv/bin/python tests/benchmark.py
```
benchmark.csv — 200 измерений; environment.json — среда, методика, медианы, p95 и максимумы. Это последовательный Flask test_client без сети и без нагрузки.

syntax.txt и compile.txt — одинаковые сводки успешных compileall и node --check; style.txt — Ruff и Prettier. diagrams.txt подтверждает повторную генерацию 13 SVG и 13 PNG с неизменными SHA-256.
Покрытие относится только к app.py, db.py, services.py, time_utils.py, не ко всему JS/SQL. Строка запуска development-сервера не покрывается pytest; сам сервер запускался отдельно для браузерного сценария.
