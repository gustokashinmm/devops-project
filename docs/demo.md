# Демонстрация проекта на защите

## Подготовка

Понадобятся Git, Docker Desktop в режиме Linux-контейнеров и свободные порты 8000, 9090 и 3000. До звонка откройте [Actions](https://github.com/gustokashinmm/devops-project/actions) и [отчёт](../REPORT.md). Предварительно загрузите образы и один раз запустите стенд.

```powershell
git clone https://github.com/gustokashinmm/devops-project.git
cd devops-project
git switch --detach v1.0.1
$env:APP_IMAGE = 'ghcr.io/gustokashinmm/devops-project:v1.0.1'
$env:SEED_STOCK = '100000'
docker compose pull app prometheus grafana k6
docker compose up -d --wait --wait-timeout 180 --no-build --pull never
docker compose ps
```

Если нужен запуск из исходников, используйте `Remove-Item Env:APP_IMAGE`, задайте `$env:APP_VERSION = 'v1.0.1'` и выполните `docker compose up -d --build --wait --wait-timeout 180`.

## Что показать за 5–7 минут

1. **Репозиторий.** [Swagger](http://127.0.0.1:8000/docs) описывает API. В `app/` находятся маршруты, модели, склад и метрики. `Dockerfile` собирает образ API, `docker-compose.yml` связывает его с Prometheus и Grafana. Сценарий нагрузки лежит в `loadtest/k6/`.
2. **Версия и каталог.** В терминале выполните команды ниже. Сервис вернёт статус `ok`, версию `v1.0.1` и товары с остатками.
3. **Заказ.** Создайте и оплатите заказ приведёнными командами. В Swagger покажите те же запросы и их схемы.
4. **Наблюдаемость.** В [Prometheus Targets](http://127.0.0.1:9090/targets) цель `shop` имеет статус `UP`. Откройте [Grafana](http://127.0.0.1:3000/d/shop-api/shop), запустите k6 и покажите рост запросов и задержку. Для нового графика нужно минимум два сбора метрик. Если время ограничено, откройте сохранённый [скриншот](screenshots/grafana-k6-v1.0.1.png) и [таблицу результатов](../loadtest/results/v1.0.1/summary.md).
5. **Путь изменения до релиза.** Покажите задания Ruff, pytest, Gitleaks и Compose в [Actions](https://github.com/gustokashinmm/devops-project/actions) и тег `v1.0.1` в [GitHub Packages](https://github.com/gustokashinmm/devops-project/pkgs/container/devops-project). CI сохраняет образ после smoke, затем публикует этот же образ в GHCR.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod 'http://127.0.0.1:8000/products?limit=2'
$order = Invoke-RestMethod http://127.0.0.1:8000/orders -Method Post `
  -ContentType 'application/json' -Body '{"items":[{"product_id":1,"quantity":1}]}'
Invoke-RestMethod "http://127.0.0.1:8000/orders/$($order.id)/pay" -Method Post
docker compose run --rm -e K6_EXPECTED_VERSION=v1.0.1 -e K6_PACE_MS=1500 k6
```

Для демонстрации отката задайте `$env:APP_IMAGE = 'ghcr.io/gustokashinmm/devops-project:v1.0.0'` и выполните `docker compose up -d --wait --no-build --pull always`. Повторный `/health` покажет старую версию. После защиты остановите стенд командой `docker compose down`.

Для показа графиков на слабой машине используется пауза 1500 мс. Стандартный релизный CI проверяет паузу 200 мс с теми же порогами.

## Что объяснить

- Один процесс Uvicorn обслуживает все запросы. Склад находится в памяти. Блокировка защищает списание остатков при параллельных заказах. При перезапуске данные заказов теряются.
- Prometheus забирает метрики с `/metrics` каждые пять секунд. Grafana читает их из Prometheus. Доступность `up=1` означает, что Prometheus успешно опрашивает API.
- k6 считает p95 по клиентским запросам за весь прогон. Grafana строит p95 из гистограммы по коротким окнам, поэтому числа могут отличаться.
- Версия в `/health` указывает, какой образ запущен. OCI-метка `org.opencontainers.image.revision` связывает его с точным коммитом.
