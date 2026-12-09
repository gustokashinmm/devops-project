import http from 'k6/http';
import { check, sleep } from 'k6';

const port = Number(__ENV.APP_PORT || 8000);
if (!Number.isInteger(port) || port < 1 || port > 65535) {
  throw new Error('APP_PORT must be an integer from 1 to 65535');
}
const base = 'http://127.0.0.1:' + port;
const output = __ENV.RESULT_DIR || 'loadtest/results/local';
const expectedVersion = __ENV.K6_EXPECTED_VERSION;
const orderBody = JSON.stringify({ items: [{ product_id: 1, quantity: 1 }] });
const paceMs = Number(__ENV.K6_PACE_MS || 200);
if (!Number.isInteger(paceMs) || paceMs < 200 || paceMs > 5000) {
  throw new Error('K6_PACE_MS must be an integer from 200 to 5000');
}

export const options = {
  scenarios: {
    shop: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '10s', target: 10 },
        { duration: '1s', target: 20 },
        { duration: '39s', target: 20 },
        { duration: '10s', target: 0 },
      ],
      gracefulRampDown: '2s',
    },
  },
  maxRedirects: 0,
  summaryTrendStats: ['avg', 'med', 'p(95)', 'max'],
  thresholds: {
    'http_reqs{scenario:shop}': ['count>0'],
    'http_req_failed{scenario:shop}': ['rate<0.01'],
    'http_req_duration{scenario:shop}': ['p(95)<300'],
    'checks{scenario:shop}': ['rate>0.99'],
  },
};

export function setup() {
  const health = http.get(base + '/health', { timeout: '3s' });
  const product = http.get(base + '/products/1', { timeout: '3s' });
  if (health.status !== 200 || product.status !== 200 || product.json('stock') < 20) {
    throw new Error('Start the local API with at least 20 units of product #1');
  }
  const version = health.json('version');
  if (expectedVersion && version !== expectedVersion) {
    throw new Error('Expected API ' + expectedVersion + ', received ' + version);
  }
  console.log('Start UTC ' + new Date().toISOString() + ' | API ' + version);
}

export default function () {
  const choice = Math.random();
  if (choice < 0.70) {
    const response = http.get(base + '/products?limit=10', {
      tags: { name: 'GET /products' }, timeout: '3s',
    });
    check(response, { 'catalog status is 200': (r) => r.status === 200 });
  } else if (choice < 0.85) {
    const response = http.get(base + '/products/1', {
      tags: { name: 'GET /products/:id' }, timeout: '3s',
    });
    check(response, { 'product status is 200': (r) => r.status === 200 });
  } else {
    const response = http.post(base + '/orders', orderBody, {
      headers: { 'Content-Type': 'application/json' },
      tags: { name: 'POST /orders' }, timeout: '3s',
    });
    if (check(response, {
      'order created': (r) => r.status === 201 && r.json('status') === 'created',
    })) {
      const cancelled = http.post(base + '/orders/' + response.json('id') + '/cancel', null, {
        tags: { name: 'POST /orders/:id/cancel' }, timeout: '3s',
      });
      check(cancelled, {
        'order cancelled': (r) => r.status === 200 && r.json('status') === 'cancelled',
      });
    }
  }
  sleep(paceMs / 1000);
}

export function handleSummary(data) {
  const finished = new Date();
  const elapsed = data.state.testRunDurationMs;
  const started = new Date(finished.getTime() - elapsed);
  const durations = data.metrics['http_req_duration{scenario:shop}']?.values || {};
  const failed = data.metrics['http_req_failed{scenario:shop}']?.values;
  const checks = data.metrics['checks{scenario:shop}']?.values;
  const scenarioRequests = data.metrics['http_reqs{scenario:shop}']?.values.count ?? 0;
  const passed = Object.keys(options.thresholds).every((metric) => {
      const results = data.metrics[metric]?.thresholds;
      return results && Object.values(results).every((result) => result.ok);
    });
  const fixed = (value, digits = 2) => value === undefined ? '—' : value.toFixed(digits);
  const percent = (value) => value === undefined ? '—' : fixed(value * 100) + '%';
  const summary = [
    '# Прогон k6',
    '',
    '- Начало (UTC, по длительности k6) `' + started.toISOString() + '`',
    '- Конец (UTC) `' + finished.toISOString() + '`',
    '- Цель `' + base + '`',
    '- Стадии: 10 с до 10 VU, 1 с до 20 VU, 39 с при 20 VU, 10 с до 0 VU.',
    '- Пауза между итерациями: ' + paceMs + ' мс.',
    '- Микс: 70% каталог, 15% карточка, 15% создание заказа с отменой.',
    '',
    '| Метрика | Значение | Порог |',
    '| --- | ---: | ---: |',
    '| Длительность | ' + fixed(elapsed / 1000) + ' с | 60 с + завершение итераций |',
    '| HTTP-запросы сценария | ' + scenarioRequests + ' | > 0 |',
    '| Средняя интенсивность | ' + fixed(scenarioRequests / (elapsed / 1000)) + ' запросов/с | — |',
    '| Среднее время ответа | ' + fixed(durations.avg) + ' мс | — |',
    '| p50 | ' + fixed(durations.med) + ' мс | — |',
    '| p95 | ' + fixed(durations['p(95)']) + ' мс | < 300 мс |',
    '| Максимум | ' + fixed(durations.max) + ' мс | — |',
    '| Ошибки HTTP | ' + percent(failed?.rate) + ' | < 1% |',
    '| Успешные проверки | ' + percent(checks?.rate) + ' | > 99% |',
    '',
    passed ? 'Все пороги выполнены.' : 'Есть невыполненные пороги.',
    '',
  ].join('\n');
  const report = { startedUtc: started.toISOString(), finishedUtc: finished.toISOString(), target: base, expectedVersion, paceMs, data };
  console.log('End UTC ' + finished.toISOString());
  return {
    stdout: summary,
    [output + '/summary.md']: summary,
    [output + '/summary.json']: JSON.stringify(report, null, 2) + '\n',
  };
}
