# 📋 Состояние проекта: DevOps-проект «Интернет-магазин»

**Репозиторий:** https://github.com/gustokashinmm/devops-project  
**Последнее обновление:** 2026-12-01  
**Авторы:** gusto (бизнес-логика + CI) + коллега (D5–D13)  
**Стек:** Python 3.12, FastAPI, pytest, Ruff, GitHub Actions, Docker, Prometheus/Grafana, k6  
**Ограничение:** WSL 2, 4 ГБ RAM, 3 CPU (лимит `.wslconfig`)

---

## ✅ Что уже сделано

### Фаза A. Окружение
- [x] Аудит: WSL 4 ГБ / 3 CPU, Python 3.12.3, Docker 29.9.3 + Compose 5.7.1, k6 v2.3.0
- [x] Установлены: `pydantic-settings`, `pytest-cov`, `pip-tools`, `httpx2` (вместо `httpx`)
- [x] Версии запинены в `pyproject.toml`, Ruff/pytest/coverage настроены
- [x] `.gitignore` усилен (`.env`, `.venv`, кэши, `loadtest/results/raw-*.json`)

### Фаза B. Бизнес-логика (10 модулей)
- [x] `app/models.py` — frozen-модели, копейки вместо float, `tuple` для состава заказа, вычислимое `subtotal_cents`
- [x] `app/store.py` — потокобезопасное хранилище, фикс бага перепродажи (агрегация дубликатов), типизированные исключения → 404/409/422, copy-on-write под `Lock`
- [x] `app/config.py` — `pydantic-settings`, валидация, дефолты для запуска без `.env`, версия из метаданных пакета
- [x] `app/seed.py` + `app/deps.py` — детерминированный каталог 10 товаров, DI через `app.state`
- [x] `app/routers/products.py` — пагинация, фильтр, 404/422
- [x] `app/routers/orders.py` — создание/оплата/отмена/список, маппинг исключений в HTTP
- [x] `app/main.py` — фабрика `create_app()`, `lifespan` с сидом, `/health` с версией и uptime
- [x] `app/metrics.py` — Prometheus-инструментация (счётчики, гистограмма, gauge), middleware с низкой кардинальностью меток

### Фаза B9. Тесты
- [x] **50 тестов** (4 health + 23 orders + 19 products + 1 metrics + 3 concurrency)
- [x] Покрытие ~95% (13 непокрытых строк — защитные ветки и заготовки под метрики)
- [x] 3 теста реальной гонки через HTTP (`ThreadPoolExecutor`)

### Фаза C. Фиксация в Git
- [x] Ветка → 5 коммитов → PR #1 → merge в `main`
- [x] Conventional Commits, merge commit сохранил ветку в истории

### Фаза D. DevOps-инфраструктура (Блок 1)
- [x] **D1. `Makefile`** — команды `lint`, `test`, `cov`, `run`, `dev`, `check`, `clean`, `lock`
- [x] **D2. Лок-файлы** — `requirements.lock` (runtime) + `requirements-dev.lock` (dev) через `pip-compile`
- [x] **D3. `.github/workflows/ci.yml`** — Ruff с аннотациями в PR, pytest с coverage/junit, gitleaks по всей истории
- [x] **D4. Демо красного CI** — PR #2 с намеренно сломанным тестом → красный ран → фикс → зелёный → merge

---

## 🏗 Архитектура

```
┌─────────────────────────────────────────────────────────────┐
│                         pyproject.toml                       │
│         (единый источник: версии, конфиг Ruff/pytest)        │
└─────────────────────────────────────────────────────────────┘
                              │
         ┌────────────────────┴────────────────────┐
         ▼                                         ▼
┌─────────────────┐                      ┌─────────────────┐
│  app/config.py  │◄──── env / .env ────│ pydantic-settings│
│  (Settings)     │                      └─────────────────┘
└────────┬────────┘
         │ создаётся на старте
         ▼
┌─────────────────┐       ┌─────────────────┐
│ app/main.py     │──────►│ app/seed.py     │
│ create_app()    │       │ (10 товаров,    │
│ lifespan        │       │ детерминир.)    │
└────────┬────────┘       └─────────────────┘
         │ хранит
         ▼
┌─────────────────┐       ┌─────────────────┐
│ app.state.store │──────►│  app/store.py   │
│ InMemoryStore   │       │ Lock + copy-    │
│                 │◄──────│ on-write        │
└────────┬────────┘       └────────┬────────┘
         │                         │
         │ через Depends           │ использует
         ▼                         ▼
┌─────────────────┐       ┌─────────────────┐
│  app/deps.py    │       │  app/models.py  │
│ StoreDep        │       │ Product, Order, │
│ SettingsDep     │       │ OrderStatus,    │
└────────┬────────┘       │ OrderItem,      │
         │                │ *Request,       │
         │                │ *Response       │
         ▼                └─────────────────┘
┌─────────────────┐
│ app/routers/    │
│  products.py    │──── /products, /products/{id}
│  orders.py      │──── /orders, /orders/{id},
│  (system в main)│     /orders/{id}/pay, /cancel
└─────────────────┘
         │
         ▼ HTTP-запрос
┌─────────────────┐
│  uvicorn        │
│  (1 worker)     │
└─────────────────┘
         │
         ▼ /metrics (Prometheus)
┌─────────────────┐
│ app/metrics.py  │
│ Counter,        │
│ Histogram,      │
│ Gauge           │
└─────────────────┘
```

**Коротко словами:** запрос приходит в `uvicorn` → роутер объявляет `store: StoreDep` → FastAPI резолвит зависимость, берёт `app.state.store` → роутер вызывает метод хранилища → хранилище внутри `Lock` проверяет, делает `model_copy(update=...)` и сохраняет → замороженная модель возвращается наружу и сериализуется через `response_model`. Никаких глобальных переменных, никакой мутабельной общей памяти, каждый экземпляр приложения владеет своим складом.

---

## 🎯 Принятые технические решения

| Решение | Обоснование |
|---|---|
| **Копейки вместо float** (`price_cents`, `total_cents`) | Избегаем ошибок округления (`round(2.675, 2) == 2.67`) |
| **Frozen-модели** (`frozen=True`) | Наружу не утекают объекты, которые можно менять в обход лока |
| **`tuple` для состава заказа** | `frozen` не защищает содержимое списка, tuple — защищает |
| **1 воркер uvicorn** | `prometheus-client` без multiprocess-режима при нескольких воркерах отдаёт некорректные счётчики |
| **Синхронные эндпоинты** (`def`, не `async def`) | FastAPI выполняет их в пуле потоков → реальная конкуренция за `Lock`, тесты гонки осмысленны |
| **Типизированные исключения** (`ProductNotFound`, `InsufficientStock`, ...) | Роутер мапит их в 404/409/422, слой хранения заменяем на БД — роутеры не меняются |
| **`dependency_overrides[get_settings]` в `create_app()`** | Тесты с кастомными настройками реально применяют их, а не берут из глобального кэша |
| **Детерминированный сид** (10 фиксированных товаров) | Тесты, curl-примеры в README и сценарий k6 опираются на известные id |
| **`extra="forbid"` только на request-моделях** | На ответах он бы ломал round-trip: вычислимое поле `subtotal_cents` попадает в JSON, но не является входным полем |
| **`httpx2` вместо `httpx`** | Starlette 1.10 перевёл `TestClient` на `httpx2`, обычный `httpx` объявлен устаревшим |
| **Два лок-файла** (`requirements.lock` + `requirements-dev.lock`) | В образ не попадают тестовые инструменты — меньше слоёв, меньше поверхность атаки |
| **`--strip-extras` в `pip-compile`** | Убирает `[standard]` из строки `uvicorn`, но все зависимости экстра остаются отдельными пинами |

---

## 📁 Текущая структура репозитория

```
devops-project/
├── app/
│   ├── __init__.py
│   ├── config.py          # Settings из env
│   ├── deps.py            # StoreDep, SettingsDep
│   ├── main.py            # create_app(), /health, /metrics
│   ├── metrics.py         # Prometheus instrumentation
│   ├── models.py          # Product, Order, OrderItem, OrderStatus, *Request, *Response
│   ├── seed.py            # Детерминированный каталог
│   ├── store.py           # InMemoryStore + Lock + typed errors
│   └── routers/
│       ├── __init__.py
│       ├── products.py    # GET /products, GET /products/{id}
│       └── orders.py      # POST /orders, GET /orders, GET /orders/{id}, POST /orders/{id}/pay, POST /orders/{id}/cancel
├── tests/
│   ├── __init__.py
│   ├── conftest.py        # Фикстуры: settings, app, client, store
│   ├── test_concurrency.py # 3 теста гонки через HTTP
│   ├── test_health.py     # 4 теста: health, version, uptime, изоляция
│   ├── test_orders.py     # 23 теста: создание, оплата, отмена, переходы, дубликаты
│   └── test_products.py   # 19 тестов: пагинация, фильтр, 404/422
├── .github/workflows/ci.yml
├── .dockerignore
├── .gitattributes
├── .gitignore
├── Makefile
├── README.md              # ⚠️ ЗАГЛУШКА — нужно заполнить
├── pyproject.toml
├── requirements.lock
├── requirements-dev.lock
└── docs/
    └── project-state.md   # ← этот файл
```

---

## 🗺 План для коллеги (D5–D13)

### Блок 2. Контейнеризация и публикация → пороги 7, 8

**D5. Метрики `/metrics`** (не СДЕЛАНО — проверь, что `app/metrics.py` существует и `/metrics` работает)
- Если нет — создай `app/metrics.py` с `Counter`, `Histogram`, `Gauge`, middleware с низкой кардинальностью меток
- Добавь эндпоинт `/metrics` в `app/main.py` с `include_in_schema=False`
- Тест: `test_metrics_endpoint_returns_200` в `tests/test_health.py`

**D6. `Dockerfile`**
- Multi-stage сборка: builder (установка зависимостей) → runtime (только код + зависимости)
- Базовый образ: `python:3.12-slim-bookworm`
- Non-root пользователь: `USER appuser`
- HEALTHCHECK: `curl -f http://localhost:8000/health || exit 1`
- `APP_VERSION` как build-arg, OCI-метки (`revision`, `version`, `source`)
- Копирование только `requirements.lock` + кода, без `.git`, `.venv`, тестов

**D7. `.env.example`**
- Все переменные из `app/config.py` с дефолтами и комментариями:
  ```
  APP_VERSION=0.1.0
  APP_HOST=0.0.0.0
  APP_PORT=8000
  LOG_LEVEL=info
  SEED_PRODUCTS=10
  SEED_STOCK=100
  DEFAULT_PAGE_LIMIT=20
  MAX_PAGE_LIMIT=100
  ```

**D8. `docker-compose.yml`**
- Сервисы: `app` (порт 8000), `prometheus` (порт 9090), `grafana` (порт 3000)
- Образ `app` — из GHCR: `ghcr.io/gustokashinmm/devops-project:${IMAGE_TAG:-v1.0.0}`
- Все переменные через `${VAR:-default}` → `docker compose up` работает без `.env`
- Тома: `prometheus_data`, `grafana_data` (named)
- Конфиги — bind-mount `:ro`
- Лимиты памяти: app 256M, prometheus 512M, grafana 512M

**D9. `monitoring/`**
- `prometheus/prometheus.yml`: scrape_interval 5s, retention 2h, target `app:8000`
- `grafana/provisioning/datasources/prometheus.yml`: URL `http://prometheus:9090`
- `grafana/provisioning/dashboards/shop.json`: 6 панелей — RPS, p50/p95 latency, error rate (4xx/5xx), availability (`up`), orders created/paid/cancelled, version + RAM
- `GF_SECURITY_ADMIN_USER=admin`, `GF_SECURITY_ADMIN_PASSWORD=admin` (учебные дефолты), `GF_AUTH_ANONYMOUS_ENABLED=true` (Viewer)

**D10. Публикация в GHCR**
- Добавь job `build` в `ci.yml` (только push main/tag, `needs: [quality, security]`)
- Buildx → metadata-теги → push GHCR
- Теги: `vX.Y.Z` + `sha-<7>` + `latest`
- **Пакет публичный** (Settings → Packages → Change visibility)
- Проверка: `docker pull ghcr.io/gustokashinmm/devops-project:v1.0.0` из чистого окружения (без токена)

### Блок 3. Наблюдаемость и нагрузка → пороги 9, 10

**D11. Smoke-скрипт**
- `scripts/smoke.sh`: curl по всем эндпоинтам (`/health`, `/products`, `/products/1`, `/orders` POST, `/orders/{id}/pay`, `/metrics`) с проверкой кодов
- Запуск после `docker compose up -d`

**D12. Нагрузочное тестирование**
- `loadtest/k6/scenario.js`: 60 секунд, 10s разгон до 10 VU → 40s держим 20 VU → 10s спад
- Микс: 70% `GET /products`, 15% `GET /products/{id}`, 15% `POST /orders` (+pay/cancel, чтобы остаток возвращался)
- Перед прогоном: `SEED_STOCK=100000` (через env в compose)
- Thresholds: `http_req_failed < 1%`, `p95 < 300ms`, `checks > 99%`
- Результаты: `handleSummary()` → `summary.json` + `summary.md` (таблица) + лог с timestamps начала/конца
- **Отчёт файлом в `loadtest/results/`** (порог №10!)
- Сопоставление с Grafana: снимок дашборда за то же окно (по timestamps)

**D13. Документация и демонстрация → порог 3 + этап 8**

**Шаг 1. README.md** (минимальный)
- Заголовок, описание стека
- Инструкция запуска: `make install` → `make run` (локально) или `docker compose up -d`
- curl-примеры с ожидаемыми ответами:
  ```bash
  curl localhost:8000/health
  curl localhost:8000/products?limit=2
  curl -X POST localhost:8000/orders -d '{"items":[{"product_id":1,"quantity":2}]}'
  ```
- Порты: 8000 (app), 9090 (Prometheus), 3000 (Grafana)
- Troubleshooting: `docker compose logs`, `make clean`

**Шаг 2. REPORT.md** (10 пунктов с прямыми ссылками)
- Формат: `1. Исходный код в Git: [ссылка на репозиторий](...)`
- Все 10 порогов из `final devops.docx` (раздел 7)
- Скриншоты в `docs/screenshots/`: CI зелёный, аннотации Ruff в PR, gitleaks, Grafana дашборд, k6 отчёт
- TODO: ссылки на Docker/GHCR/мониторинг/k6 — добавишь после D6–D12

**Шаг 3. Демо цикла** (для защиты)
- Правка кода → коммит → CI зелёный → новый тег `v1.0.1` → `docker pull` → `curl /health` показывает новую версию → метрики в Grafana
- Откат: `IMAGE_TAG=v1.0.0 docker compose up -d` — идемпотентно

---

## ⚠️ Известные долги

| Долг | Статус | Как закрыть |
|---|---|---|
| **README.md — заглушка** | ❌ Критично (порог №3) | Шаг 1 в D13 |
| **REPORT.md — отсутствует** | ❌ Критично (требование оформления) | Шаг 2 в D13 |
| **Покрытие 95%** (13 строк) | 🟡 Защитные ветки + заготовки под метрики | Добавить 2-3 теста на уровень стора (`test_store.py`): идемпотентность сида, `InvalidQuantity`, счётчики. Для защитных веток (`if product is not None` в `cancel_order`, `except PackageNotFoundError`) — `# pragma: no cover` с комментарием |
| **`docs/screenshots/` — пусто** | 🟡 Нужно для отчёта | Создать папку, добавить скрины CI, Grafana, gitleaks |
| **Версия `httpx2` в `pyproject.toml`** | ✅ Запинена `==2.17.0` | — |
| **Warning про `httpx2`** | ✅ Закрыт | — |

---

## 🧪 Команды проверки

```bash
# Локальная разработка
make install          # Создать .venv + установить зависимости
make test             # Запустить тесты
make cov              # Тесты + покрытие
make lint             # Ruff check
make fmt              # Ruff format
make check            # lint + fmt-check + test
make run              # Запустить uvicorn на 127.0.0.1:8000
make dev              # Запустить с autoreload
make lock             # Перегенерировать лок-файлы
make clean            # Удалить кэши

# Docker (после D6–D8)
docker compose up -d
docker compose logs -f app
docker compose down

# Нагрузка (после D12)
make load             # k6 60 секунд
```

---

## 📞 Контакты и контекст

- **gusto** (ты): сделал фазы A–D4 (бизнес-логика + CI)
- **Коллега**: продолжит с D5 (метрики уже есть, проверь) → D13 (документация)
- **Преподаватель**: сдача = только ссылка на репозиторий, все доказательства внутри
- **Ограничение**: 8 ГБ ОЗУ, WSL 2 с лимитами 4 ГБ RAM / 3 CPU — не запускай Kubernetes, ELK, тяжёлые БД

**Если что-то непонятно** — читай комментарии в коде (docstrings), смотри тесты (они показывают, как использовать API), или спрашивай gusto.

---

## 🎯 Чек-лист для коллеги

- [ ] D5. Проверить, что `/metrics` работает (если нет — создать `app/metrics.py`)
- [ ] D6. Создать `Dockerfile` (multi-stage, non-root, HEALTHCHECK)
- [ ] D7. Создать `.env.example`
- [ ] D8. Создать `docker-compose.yml` (app + prometheus + grafana)
- [ ] D9. Создать `monitoring/` (prometheus.yml, grafana provisioning, dashboards/shop.json)
- [ ] D10. Добавить job `build` в `ci.yml`, опубликовать образ в GHCR (публичный пакет)
- [ ] D11. Создать `scripts/smoke.sh`
- [ ] D12. Создать `loadtest/k6/scenario.js`, прогнать, сохранить отчёт в `loadtest/results/`
- [ ] D13. Шаг 1: заполнить `README.md`
- [ ] D13. Шаг 2: создать `REPORT.md` с 10 пунктами и ссылками
- [ ] D13. Шаг 3: подготовить демо цикла (правка → CI → новый тег → pull → curl /health → метрики)
- [ ] Закрыть долги: покрытие ≥97%, скрины в `docs/screenshots/`

**Удачи! 🚀**
```
