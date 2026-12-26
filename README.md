# Последняя коробка

Вариант 1 лабораторной работы «Три бизнеса, один релиз».
Сервис резервирует товары, отменяет резервы и показывает доступные остатки.

## Установка и запуск

Нужен Python 3.12. Из корня репозитория:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn app:app
```

Начальные данные берутся из `examples/config.json`. Для своего файла можно
использовать `APP_CONFIG=path/to/config.json python -m uvicorn app:app`.
Документация и интерактивные запросы: http://127.0.0.1:8000/docs.

## Демонстрация

На свежем сервере выполнить команды в другом терминале последовательно.

1. Проверить начальное состояние:

   ```bash
   curl -i http://127.0.0.1:8000/state
   ```

   200, `{"available":{"A":5},"active_ids":[]}`

2. Зарезервировать все пять единиц:

   ```bash
   curl -i -X POST http://127.0.0.1:8000/reservations -H 'Content-Type: application/json' -d '{"id":"r1","sku":"A","quantity":5}'
   ```

   201, `{"id":"r1"}`

3. Попробовать создать второй резерв:

   ```bash
   curl -i -X POST http://127.0.0.1:8000/reservations -H 'Content-Type: application/json' -d '{"id":"r2","sku":"A","quantity":1}'
   ```

   409, `{"detail":"insufficient_stock"}`

4. Проверить состояние после отказа:

   ```bash
   curl -i http://127.0.0.1:8000/state
   ```

   200, `{"available":{"A":0},"active_ids":["r1"]}`

5. Отменить первый резерв:

   ```bash
   curl -i -X DELETE http://127.0.0.1:8000/reservations/r1
   ```

   204, пустое тело.

6. Повторить второй запрос:

   ```bash
   curl -i -X POST http://127.0.0.1:8000/reservations -H 'Content-Type: application/json' -d '{"id":"r2","sku":"A","quantity":1}'
   ```

   201, `{"id":"r2"}`

7. Проверить итоговое состояние:

   ```bash
   curl -i http://127.0.0.1:8000/state
   ```

   200, `{"available":{"A":4},"active_ids":["r2"]}`

## Проверки

```bash
python -m pytest -q
ruff check .
```

## GitHub Actions

- [Неуспешный запуск](https://github.com/mariashteyn/python-reservation-service/actions/runs/51949145507)
- [Успешный запуск после исправления](https://github.com/mariashteyn/python-reservation-service/actions/runs/51950075086)
