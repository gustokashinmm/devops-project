# DevOps-проект «Интернет-магазин»

Учебный REST API на FastAPI. Сервис отдаёт каталог и поддерживает создание, оплату и отмену заказа. Данные хранятся в памяти одного процесса. После перезапуска каталог создаётся заново, история заказов сбрасывается.

[Отчёт и доказательства выполнения ТЗ](REPORT.md) · [Состояние проекта](docs/project-state.md) · [Сценарий защиты](docs/demo.md)

## Как посмотреть исходники

На [вкладке Code](https://github.com/gustokashinmm/devops-project/tree/main) видна актуальная ветка `main`. Для просмотра файлов конкретного выпуска выберите тег `v1.0.1` в переключателе веток.

```bash
git clone https://github.com/gustokashinmm/devops-project.git
cd devops-project
git ls-files
```

Начните с `app/main.py` и `app/routers/` для API. В `app/store.py` хранится логика склада и заказов, в `docker-compose.yml` описан запуск, в `.github/workflows/ci.yml` — проверки и публикация, в `monitoring/` — настройки сбора и отображения метрик.

## Запуск через Docker Compose

Нужны Docker Engine или Docker Desktop в режиме Linux-контейнеров и Docker Compose v2.

```bash
docker compose up -d --wait
```

Для отдельного бинарника Compose v2 эквивалентная команда — `docker-compose up -d --wait`.

Compose соберёт локальный образ `devops-project:local` и запустит API, Prometheus и Grafana. Все порты доступны через `127.0.0.1`. После правок исходного кода пересоберите образ командой `docker compose up -d --build --wait`.

| Сервис | Адрес |
| --- | --- |
| Swagger UI | [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) |
| Цели Prometheus | [127.0.0.1:9090/targets](http://127.0.0.1:9090/targets) |
| Дашборд Grafana | [127.0.0.1:3000/d/shop-api/shop](http://127.0.0.1:3000/d/shop-api/shop) |

Настройки по умолчанию работают без `.env`. Для смены портов, размера каталога и запаса скопируйте [`.env.example`](.env.example) в `.env` и измените значения. `APP_PORT` меняет порт на хосте. В сети Compose API остаётся на `app:8000`. У Grafana включён локальный анонимный просмотр с ролью Viewer.

```bash
docker compose ps
docker compose logs app prometheus grafana
docker compose down
```

Данные Prometheus и Grafana хранятся в именованных томах. Prometheus собирает метрики каждые 5 секунд и хранит их 2 часа. Команда `docker compose down` сохраняет тома.

## Проверка REST API

```bash
curl -fsS http://127.0.0.1:8000/health
curl -fsS 'http://127.0.0.1:8000/products?limit=2'
curl -fsS http://127.0.0.1:8000/products/1
curl -fsS -X POST http://127.0.0.1:8000/orders \
  -H 'Content-Type: application/json' \
  -d '{"items":[{"product_id":1,"quantity":2}]}'
curl -fsS http://127.0.0.1:8000/metrics
```

`GET /health` возвращает HTTP 200 и поля `status: "ok"`, `version` и `uptime_seconds`. Каталог с настройками по умолчанию содержит 10 товаров, первый — `Wireless Mouse`. Создание заказа возвращает HTTP 201, идентификатор заказа, статус `created` и сумму в копейках. Успешная оплата даёт статус `paid`, отмена неоплаченного заказа восстанавливает остаток и даёт статус `cancelled`.

```bash
bash scripts/smoke.sh --monitoring
```

Скрипту нужен Python 3.12 и учебный каталог с остатком от двух единиц у товара № 1. Smoke оплачивает один заказ и отменяет другой, затем проверяет `up=1` в Prometheus, наличие дашборда и метрики создания заказа через Grafana. Из PowerShell можно выполнить `py -3.12 scripts/smoke.py --monitoring`. Если поменяли порты, передайте `--base-url`, `--prometheus-url` и `--grafana-url`.

## Разработка без Docker

В Linux или WSL с Python 3.12 и Make:

```bash
make install
make check
make cov
make run
```

В PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements-dev.lock -e '.[dev]'
.\.venv\Scripts\python.exe -m pytest
$env:APP_HOST = '127.0.0.1'
.\.venv\Scripts\python.exe -m app
```

API, опрос Prometheus и метрики заказа используют один экземпляр приложения. Uvicorn запускается с одним воркером, чтобы все запросы видели один склад и одну версию счётчиков. В Linux шестая панель показывает версию и резидентную память процесса, при запуске API напрямую на Windows — версию.

## CI и версии образа

[GitHub Actions](https://github.com/gustokashinmm/devops-project/actions) запускается при push в `main`, при PR в `main` и при отправке тегов `vMAJOR.MINOR.PATCH`. Ruff проверяет код и формат. Pytest сохраняет JUnit и отчёт покрытия, Gitleaks сканирует историю. Затем CI запускает весь Compose-стек, выполняет smoke и сохраняет именно проверенный образ в артефакт `docker-image-<версия>`. Отдельное задание с правом записи публикует его в GHCR при push.

- Push в `main` публикует `sha-<7 символов коммита>` и `latest`.
- Push Git-тега `v1.0.1` публикует одноимённый Docker-тег. Номер тега должен совпасть с версией пакета в `pyproject.toml`.
- `/health` сообщает версию образа, OCI-метка `org.opencontainers.image.revision` содержит полный SHA.

Для выпуска следующей версии обновите версию пакета и отправьте изменения через PR. После успешного CI и слияния в `main` отправьте новый тег. Команды для релиза `v1.0.1`:

```bash
git switch main
git pull --ff-only
git tag v1.0.1
git push origin v1.0.1
```

Для запуска опубликованной версии загрузите образ из публичного GHCR. Для отката замените тег на `v1.0.0`.

```bash
APP_IMAGE=ghcr.io/gustokashinmm/devops-project:v1.0.1 \
  docker compose up -d --wait --no-build --pull always
curl -fsS http://127.0.0.1:8000/health
```

После запуска откройте Grafana и создайте трафик командами из раздела проверки. Откат меняет образ. Перезапуск API очищает заказы и пересоздаёт склад.

### Образ из артефакта или локальной сборки

Артефакт доступен на странице конкретного прогона Actions в разделе **Artifacts**. Распакуйте внешний ZIP и загрузите файл:

```bash
docker load --input image.tar.gz
docker compose pull prometheus grafana
APP_IMAGE=devops-project:v1.0.1 docker compose up -d --wait --no-build --pull never
```

Укажите тег, который показал `docker load`. Чтобы создать такой же архив из локальных исходников:

```bash
REVISION=$(git rev-parse HEAD)
VERSION="sha-$(git rev-parse --short=7 HEAD)"
APP_IMAGE="devops-project:$VERSION" APP_VERSION="$VERSION" SOURCE_REVISION="$REVISION" \
  docker compose build app
docker save "devops-project:$VERSION" | gzip > image.tar.gz
```

## Мониторинг и k6

Prometheus опрашивает `/metrics`, Grafana автоматически добавляет источник и шесть панелей. Дашборд показывает интенсивность, p50 и p95, доли HTTP-ошибок, доступность, состояния заказов и версию с памятью. Метрики HTTP группируются по шаблонам маршрутов, поэтому идентификаторы товаров и заказов не создают новые метки.

Compose запускает k6 отдельным контейнером по запросу. Он использует сетевое пространство API и обращается к его порту `8000` через loopback. Устанавливать k6 или публиковать дополнительный порт не требуется. Старт с изменённым остатком пересоздаёт **учебный** API и очищает заказы из памяти.

```bash
SEED_STOCK=100000 docker compose up -d --wait --wait-timeout 180
make load
```

В PowerShell с Docker Desktop:

```powershell
$env:SEED_STOCK = '100000'
docker compose up -d --wait --wait-timeout 180
docker compose run --rm k6
```

Сценарий работает 60 секунд с максимумом 20 виртуальных пользователей и паузой 200 мс между итерациями. k6 пытается отменить каждый созданный им заказ. Оплата проверяется в smoke. Отчёт и JSON локального повтора сохраняются в `loadtest/results/local/`. Пороги — p95 < 300 мс, ошибки < 1%, успешные проверки > 99%. На медленном стенде увеличьте паузу с помощью `docker compose run --rm -e K6_PACE_MS=1500 k6` и укажите её при сравнении результатов. Стандартный прогон CI для релизного тега сохраняется как артефакт `load-test-<версия>`. [Результаты CI](loadtest/results/v1.0.1/ci-200ms.md) · [Повтор на Linux VM](loadtest/results/v1.0.1/summary.md) · [Дашборд повтора](docs/screenshots/grafana-k6-v1.0.1.png)

## Если запуск не удался

- **Порт занят.** Измените внешний порт в `.env` и используйте новый адрес в браузере или smoke. k6 внутри Compose продолжит обращаться к порту API `8000`.
- **Prometheus показывает DOWN.** Проверьте `docker compose ps`, логи API и маршрут `/metrics`. При смене внешнего порта адрес `app:8000` внутри Compose остаётся тем же.
- **Контейнер наследует HTTP-прокси.** Добавьте `127.0.0.1,localhost` в список обхода прокси Docker, чтобы проверка `/health` оставалась локальной.
- **В Grafana пустые графики.** Создайте трафик и подождите два цикла опроса. Для задержки нужны точки в выбранном интервале. Запросы к `/health` исключены из графика интенсивности и ошибок.
- **GHCR возвращает denied.** Проверьте видимость пакета и наличие нужного тега. Локальная сборка запускается первой командой из README.
