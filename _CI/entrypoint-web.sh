#!/bin/sh

# Для БД на хосте
#netstat -nr | grep '^0\.0\.0\.0' | awk '{print $2" host.docker.internal"}' >> /etc/hosts

# На случай если БД бдует долго запускаться
#while ! curl postgres:5432/ 2>&1 | grep '52'; do sleep 1; done

# Миграции и статика
python manage.py migrate --noinput
python manage.py collectstatic --no-input --clear

# Запуск воркеров по очередям
celery -A project multi start --beat w.no_queue --loglevel=info --logfile=/app/logs/%n.log

# Запуск самого проекта
gunicorn project.wsgi:application --chdir /app --bind 0.0.0.0:8000 --workers 2 --timeout 900 --error-logfile /app/logs/gunicorn_web_error.log

exec "$@"