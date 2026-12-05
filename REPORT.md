# Отчёт по DevOps-проекту

Учебный проект «Интернет-магазин» охватывает проверки исходного кода, контейнеризацию REST API, доставку версии, мониторинг и нагрузочный тест. Команды для повторения собраны в [README](README.md).

## Обязательные требования

| № | Требование | Где проверить |
| --- | --- | --- |
| 1 | Публичный Git-репозиторий | [Исходный репозиторий](https://github.com/gustokashinmm/devops-project). Доработки подготовлены в ветке `feat/devops-delivery`. |
| 2 | Секреты | [Правила исключения](.gitignore) и [сканирование истории в CI](.github/workflows/ci.yml). Локальный Gitleaks завершился без находок. [Настройки секретов](https://github.com/gustokashinmm/devops-project/settings/secrets/actions) доступны владельцу репозитория. |
| 3 | Инструкция запуска | [Запуск через Docker Compose](README.md#запуск-через-docker-compose), [запуск без Docker](README.md#разработка-без-docker). |
| 4 | HTTP API и health | [Примеры запросов и ответов](README.md#проверка-rest-api), [HTTP smoke](scripts/smoke.py). |
| 5 | CI на push и PR | [Workflow](.github/workflows/ci.yml), [история Actions](https://github.com/gustokashinmm/devops-project/actions), [успешный базовый запуск](https://github.com/gustokashinmm/devops-project/actions/runs/46506801812) и [его скриншот](docs/screenshots/ci-baseline-success.png). |
| 6 | Статический анализ | [Настройки Ruff](pyproject.toml#L37), [PR № 2](https://github.com/gustokashinmm/devops-project/pull/2), [падение Ruff на лишнем импорте](https://github.com/gustokashinmm/devops-project/actions/runs/46502111367) и [скриншот аннотации](docs/screenshots/ci-baseline-ruff-failure.png). После исправления [CI прошёл](https://github.com/gustokashinmm/devops-project/actions/runs/46503044937). |
| 7 | Запуск одной командой | [Dockerfile](Dockerfile), [Compose](docker-compose.yml), [команда запуска](README.md#запуск-через-docker-compose), [вывод Docker и smoke](docs/verification/docker.txt). |
| 8 | Версия и получение Docker-образа | [Локальная сборка и проверка версии](docs/verification/docker.txt), [теги, OCI-метки, загрузка архива и GHCR](README.md#ci-и-версии-образа). Новый workflow опубликует пакет после push в `main` или отправки тега. |
| 9 | Prometheus и Grafana | [Конфигурация Prometheus](monitoring/prometheus/prometheus.yml), [дашборд](monitoring/grafana/dashboards/shop.json), [скриншот живых метрик](docs/screenshots/grafana-k6.png). |
| 10 | Нагрузочное тестирование | [Сценарий k6](loadtest/k6/scenario.js), [результаты в таблице](loadtest/results/summary.md), [данные JSON](loadtest/results/summary.json), [журнал с отметками времени](loadtest/results/run.log). |

Указанные прогоны GitHub Actions относятся к исходной истории проекта. Замечание о Node.js 20 на скриншотах относится к прежним версиям Actions. В обновлённом workflow закреплены точные SHA версий Actions для Node.js 24. Для новой ветки нужны права записи в публичный репозиторий. Переключение видимости на **Public** выполняется в GHCR после первой публикации.

## Проверки приложения

При прямом запуске FastAPI проверены `/health`, каталог, создание, чтение, оплата и отмена заказа, выдача HTTP 409 и 422 и публикация метрик. Grafana вернула данные через источник Prometheus. В тесте на исходном коммите `55cb6ac` создание заказа с двумя строками по 750 единиц падало при достаточном остатке. После исправления тест получил HTTP 201 с одной строкой на 1500 единиц, а склад отразил правильный остаток.

```bash
ruff check .
ruff format --check .
pytest --cov=app --cov-report=term-missing
gitleaks git --redact --log-opts='--all' .
actionlint
promtool check config monitoring/prometheus/prometheus.yml
```

57 тестов прошли, покрытие с учётом ветвлений — 98%. Ruff не выявил нарушений. Actionlint и promtool приняли конфигурации, Gitleaks не нашёл секретов.

## Проверка Docker

В Linux VM с Docker Engine 28.3.3 и Compose 2.36.2 команда `docker compose up -d --wait --wait-timeout 180` собрала образ `devops-project:sha-b8a31e8` и подняла API, Prometheus и Grafana с новыми томами. Все три сервиса получили статус `healthy`. REST smoke прошёл, Grafana вернула метрики создания заказа, пользователь API имел UID 10001.

После `docker save` образ удалили и восстановили командой `docker load`. Все сервисы снова получили статус `healthy`, повторный REST smoke прошёл и Grafana вернула метрики заказов. Проверенный образ связан с коммитом `b8a31e8e28207e5d5f7fdd9a1421d74599c3b4b0` через OCI-метку. [Версия, журнал проверки и SHA-256 архива](docs/verification/docker.txt)

## Нагрузочный прогон

2 декабря 2026 года, 09:24–09:25 МСК. Python 3.12.16 и Uvicorn работали напрямую на Windows с одним воркером. Prometheus 3.5.4 и Grafana 12.3.3 собирали и отображали метрики на той же машине. k6 2.3.0 отправлял запросы только на `127.0.0.1:18000`.

| Показатель | Результат | Критерий |
| --- | ---: | --- |
| Длительность | 60,13 с | 60 с плюс завершение итераций |
| HTTP-запросы сценария | 5 300 | До 20 VU |
| Средняя интенсивность | 88,14 запроса/с | Пауза 200 мс между итерациями |
| p50 | 3,30 мс | — |
| p95 | 9,95 мс | < 300 мс |
| HTTP-ошибки | 0% | < 1% |
| Успешные проверки | 100% | > 99% |

В Grafana поток достиг примерно 113 запросов/с на 30-секундном окне. Это пик, а 88,14 запроса/с — среднее за весь тест вместе с разгоном и спадом. Prometheus показывал `up=1`, ноль ответов 5xx и 696 отменённых заказов, включая один из smoke-проверки. Разница между p95 на графике и итогом k6 ожидаема. График вычисляет приблизительный перцентиль из бакетов за скользящие 30 секунд, а k6 считает перцентиль клиентских длительностей за весь прогон. [Скриншот окна теста](docs/screenshots/grafana-k6.png)

## Демонстрация

Доработка API → PR и проверки → сборка и интеграционный smoke в Compose → архив `docker-image-<версия>` → merge и тег `v1.0.0` → GHCR → запуск версии → `GET /health` и трафик на дашборде. Для повтора с локальным образом достаточно Docker и команд из README. [Версия, загрузка образа и откат](README.md#ci-и-версии-образа)

## Вклад участников

| Участник | Часть работы |
| --- | --- |
| [gustokashinmm](https://github.com/gustokashinmm) | Окружение и зависимости, доменные модели и хранилище, конфигурация, роутеры, фабрика приложения, тесты, Makefile, лок-файлы, базовый CI и демонстрация отказа, релиз `v1.0.0` |
| [burelamz](https://github.com/burelamz) | Инструментализация метрик и её тесты, Dockerfile, Compose, мониторинг и дашборд, интеграционный smoke, сценарий и прогон k6, расширение CI до публикации в GHCR, README и отчёт, проверка сервиса |
