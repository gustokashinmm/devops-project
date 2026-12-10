# Отчёт по DevOps-проекту

Учебный проект «Интернет-магазин». Отчёт по версии **v1.0.1**. Команды запуска собраны в [README](README.md), порядок показа — в [сценарии защиты](docs/demo.md).

## Обязательные требования

| № | Требование | Где проверить |
| --- | --- | --- |
| 1 | Публичный Git-репозиторий | [Репозиторий](https://github.com/gustokashinmm/devops-project) и [исходники v1.0.1](https://github.com/gustokashinmm/devops-project/tree/v1.0.1). |
| 2 | Секреты | [Правила исключения](.gitignore), сканирование истории Gitleaks в [CI](.github/workflows/ci.yml) и [скриншот настроек без значений секретов](docs/screenshots/github-secrets.png). |
| 3 | Инструкция запуска | [Запуск через Docker Compose](README.md#запуск-через-docker-compose), [запуск без Docker](README.md#разработка-без-docker). |
| 4 | HTTP API и health | [Примеры запросов и ответов](README.md#проверка-rest-api), [HTTP smoke](scripts/smoke.py). |
| 5 | CI на push и PR | [Workflow](.github/workflows/ci.yml), [успешный PR релиза](https://github.com/gustokashinmm/devops-project/actions/runs/48367542707), [успешный запуск по тегу](https://github.com/gustokashinmm/devops-project/actions/runs/48367879196) и [шаг с отказом pytest](https://github.com/gustokashinmm/devops-project/actions/runs/48365876663/job/148524572854). |
| 6 | Статический анализ | [Настройки Ruff](pyproject.toml#L37), [PR № 2](https://github.com/gustokashinmm/devops-project/pull/2), [падение Ruff на лишнем импорте](https://github.com/gustokashinmm/devops-project/actions/runs/46502111367) и [скриншот аннотации](docs/screenshots/ci-baseline-ruff-failure.png). После исправления [CI прошёл](https://github.com/gustokashinmm/devops-project/actions/runs/46503044937). |
| 7 | Запуск одной командой | [Dockerfile](Dockerfile), [Compose](docker-compose.yml), [команда запуска](README.md#запуск-через-docker-compose) и [проверка запуска v1.0.1](docs/verification/v1.0.1-release.txt). |
| 8 | Версия и получение Docker-образа | [Релиз v1.0.1](https://github.com/gustokashinmm/devops-project/releases/tag/v1.0.1), [публичный пакет GHCR](https://github.com/gustokashinmm/devops-project/pkgs/container/devops-project), [анонимная загрузка v1.0.1](docs/verification/v1.0.1-release.txt) и [журнал отката предыдущего релиза](docs/verification/release.txt). |
| 9 | Prometheus и Grafana | [Конфигурация Prometheus](monitoring/prometheus/prometheus.yml), [дашборд](monitoring/grafana/dashboards/shop.json), [скриншот теста v1.0.1](docs/screenshots/grafana-k6-v1.0.1.png). |
| 10 | Нагрузочное тестирование | [Сценарий k6](loadtest/k6/scenario.js), [стандартный прогон CI](loadtest/results/v1.0.1/ci-200ms.md), [его JSON](loadtest/results/v1.0.1/ci-200ms.json) и [результаты Linux VM](loadtest/results/v1.0.1/summary.md). |

[PR № 5](https://github.com/gustokashinmm/devops-project/pull/5) демонстрирует намеренно неверное ожидание в pytest. Ruff прошёл, pytest завершился ошибкой, CI сохранил диагностику и пропустил сборку образа. PR закрыт без слияния. Ошибка Ruff в историческом PR № 2 показывает, как статический анализ останавливает CI и создаёт аннотацию.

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

Локальная проверка Docker включает сборку, запуск трёх сервисов, проверку HTTP API и живых метрик. В предыдущей версии отдельно проверили `docker save`, `docker load`, UID 10001 и связку OCI-метки с коммитом. [Журнал Docker](docs/verification/docker.txt)

Опубликованный образ v1.0.1 загрузили из GHCR анонимно и запустили в Compose без пересборки. Все сервисы стали `healthy`. REST smoke прошёл, Grafana вернула метрики заказов, `/health` ответил версией `v1.0.1`. OCI-метка ревизии совпала с коммитом тега. [Журнал проверки GHCR](docs/verification/v1.0.1-release.txt)

## Нагрузочный прогон

Для v1.0.1 и API, и k6 запускались в Docker Compose на Linux. k6 обращался к `127.0.0.1:8000` внутри сетевого пространства контейнера API, а Prometheus собирал метрики по `app:8000`. [Команды запуска](README.md#мониторинг-и-k6)

### Стандартный прогон релизного образа

GitHub Actions запустил образ из коммита `ce958ed` с паузой 200 мс, до 20 VU. Все пороги выполнены. Затем CI опубликовал проверенный образ в GHCR. [Журнал CI и артефакты](https://github.com/gustokashinmm/devops-project/actions/runs/48367879196)

| Показатель | Результат | Порог |
| --- | ---: | ---: |
| Длительность | 60,04 с | 60 с плюс завершение итераций |
| HTTP-запросы | 5 373 | > 0 |
| Средняя интенсивность | 89,49 запроса/с | — |
| p95 | 4,69 мс | < 300 мс |
| HTTP-ошибки | 0% | < 1% |
| Успешные проверки | 100% | > 99% |

### Демонстрация на Linux VM

[Результаты контейнерного прогона и пороги](loadtest/results/v1.0.1/summary.md) сопоставлены с [графиками Grafana за то же окно](docs/screenshots/grafana-k6-v1.0.1.png). Grafana оценивает p95 по бакетам за скользящие 30 секунд, k6 считает перцентиль клиентских длительностей по всему прогону.

В Linux VM с программной эмуляцией первый прогон с паузой 200 мс дал 1 885 запросов и p95 725,60 мс при нулевой доле HTTP-ошибок. Порог 300 мс не пройден. Для показа на слабом стенде повторили те же 60 секунд и до 20 VU с паузой 1500 мс, сохранив пороги. Стандартный CI-прогон релиза использует 200 мс. [Таблица первого прогона](loadtest/results/v1.0.1/emulation-200ms.md) · [JSON](loadtest/results/v1.0.1/emulation-200ms.json)

| Метрика | Значение | Порог |
| --- | ---: | ---: |
| Длительность | 61.15 с | 60 с + завершение итераций |
| HTTP-запросы сценария | 708 | > 0 |
| Средняя интенсивность | 11.58 запросов/с | — |
| Среднее время ответа | 58.99 мс | — |
| p50 | 42.04 мс | — |
| p95 | 146.16 мс | < 300 мс |
| Максимум | 376.35 мс | — |
| Ошибки HTTP | 0.00% | < 1% |
| Успешные проверки | 100.00% | > 99% |

Prometheus за окно прогона показал пик около 14.9 запросов/с (скользящее окно 30 секунд), доступность `up=1`, 0 новых ответов 5xx и 102 отменённых заказов за окно. Пиковая интенсивность выше средней за весь прогон, поскольку k6 учитывает разгон и спад нагрузки.

## Демонстрация

Доработка API → PR и проверки → сборка и smoke в Compose → архив `docker-image-<версия>` → merge и тег `v1.0.1` → GHCR → запуск версии → `GET /health` и трафик на дашборде. [Сценарий защиты](docs/demo.md)

## Вклад участников

| Участник | Часть работы |
| --- | --- |
| [gustokashinmm](https://github.com/gustokashinmm) | Окружение и зависимости, доменные модели и хранилище, конфигурация, роутеры, фабрика приложения, тесты, Makefile, лок-файлы, базовый CI и демонстрация отказа, релиз `v1.0.0` |
| [burelamz](https://github.com/burelamz) | Инструментализация метрик и её тесты, Dockerfile, Compose, мониторинг и дашборд, интеграционный smoke, сценарий и прогон k6, расширение CI до публикации в GHCR, README и отчёт, проверка сервиса |
