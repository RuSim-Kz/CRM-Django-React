#!/bin/bash
set -e

echo "🟡 Ждём MinIO..."
until curl -s http://minio:9000/minio/health/ready; do
  sleep 2
done

echo "✅ MinIO готов, создаём бакет и применяем политику..."
mc alias set local http://minio:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD"

mc mb local/"$MINIO_BUCKET_NAME" || true
mc admin policy create local public-policy /app/messenger/policy-public.json || true
mc anonymous set-json /app/messenger/policy-public.json local/"$MINIO_BUCKET_NAME"

echo "🟢 Собираем статику..."
python manage.py collectstatic --noinput

echo "🚀 Запускаем Daphne..."
daphne -b ${DJANGO_HOST:-0.0.0.0} -p ${DJANGO_PORT:-8000} messenger.asgi:application
