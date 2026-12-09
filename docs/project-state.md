# Состояние DevOps-проекта

[Репозиторий](https://github.com/gustokashinmm/devops-project) · [Инструкция](../README.md) · [Доказательства выполнения](../REPORT.md)

## Архитектура

```mermaid
flowchart LR
    Client["Клиент и k6"] --> API["FastAPI / Uvicorn"]
    API --> Store["Склад и заказы в памяти"]
    Prometheus -->|"/metrics, каждые 5 с"| API
    Grafana -->|PromQL| Prometheus
    Git["Push, PR или тег"] --> CI["Ruff, pytest, Gitleaks"]
    CI --> Stack["Сборка образа и smoke в Compose"]
    Stack --> Artifact["Архив проверенного образа"]
    Artifact -->|"push main или vX.Y.Z"| GHCR
```

| Компонент | Ответственность |
| --- | --- |
| [FastAPI](../app/main.py) | Фабрика приложения, `/health`, `/metrics`, регистрация маршрутов. |
| [Хранилище](../app/store.py) | Один экземпляр на приложение. Блокировка защищает резервирование и возврат остатков. Неизменяемые модели передают клиентам снимки данных. |
| [Метрики](../app/metrics.py) | Отдельный реестр на экземпляр приложения. Счётчик HTTP-кодов, гистограмма задержки, текущие состояния заказов и версия. В Linux публикуется память процесса. |
| [Compose](../docker-compose.yml) | API с лимитом 256 МиБ, Prometheus и Grafana с лимитом 512 МиБ каждый. Публикация портов только на loopback, конфиги монтируются для чтения. |
| [GitHub Actions](../.github/workflows/ci.yml) | Проверки на push и PR, запуск контейнера и мониторинга, архив образа. Публикация в GHCR отдельным заданием только на push. |

## D5–D13

| Пункт | Реализация |
| --- | --- |
| D5 | [Инструментирование](../app/metrics.py), [тесты сбора метрик](../tests/test_metrics.py). |
| D6–D8 | [Multi-stage Dockerfile](../Dockerfile), [пример окружения](../.env.example), [три сервиса Compose](../docker-compose.yml). |
| D9 | [Цель Prometheus](../monitoring/prometheus/prometheus.yml), [автоподключение источника](../monitoring/grafana/provisioning/datasources/prometheus.yml), [дашборд](../monitoring/grafana/dashboards/shop.json). |
| D10 | [CI и публикация GHCR](../.github/workflows/ci.yml), [схема версий и откат](../README.md#ci-и-версии-образа). |
| D11 | [Smoke-скрипт](../scripts/smoke.py) проверяет каталог, создание, оплату и отмену заказа, сбои валидации и цепочку метрик. |
| D12 | [Сценарий k6](../loadtest/k6/scenario.js), [контейнерный прогон v1.0.1](../loadtest/results/v1.0.1/summary.md), [дашборд за то же окно](screenshots/grafana-k6-v1.0.1.png). |
| D13 | [README](../README.md), [REPORT](../REPORT.md) и [сценарий защиты](demo.md). |

## Эксплуатация

API хранит данные в памяти одного воркера. Оплата списывает резерв окончательно, отмена неоплаченного заказа возвращает его на склад. При объединении строк лимит 1000 единиц применяется к каждой строке запроса. Для суммы по товару действует ограничение по запасу на складе.

Каталог и состояние заказов сбрасываются при перезапуске приложения. Промежуточные сохранённые метрики Prometheus и данные Grafana переживают обычный `docker compose down`. Для учебной защиты используются Docker Compose и GitHub Actions. Публикация пакета и переключение его видимости относятся к правам владельца репозитория.
