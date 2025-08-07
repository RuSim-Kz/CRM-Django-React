#!/bin/sh
# Ждём, пока Redis не станет доступен
until redis-cli -h redis ping | grep PONG; do
  echo "Ожидание Redis..."
  sleep 1
done

# Если запускается не celery worker/beat, ждём worker
if ! echo "$@" | grep -Eq 'celery[ ]+-A[ ]+messenger[ ]+(worker|beat)'; then
  # Ждём, пока Celery worker не станет доступен (до 60 секунд)
  for i in $(seq 1 60); do
    celery -A messenger inspect ping > /dev/null 2>&1 && break
    echo "Ожидание Celery worker..."
    sleep 1
  done
fi

# Запуск основного приложения (замените на вашу команду запуска)
exec "$@" 