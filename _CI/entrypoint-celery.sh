#!/bin/sh

# Запуск воркеров без очередей
#celery -A ideal_store multi start worker.ideal_store --loglevel=info --logfile=logs/%n.log --pidfile=pids/%n.pid
#celery -A ideal_store worker -n worker.ideal_store@%h --logfile="./logs/%n.log" -l INFO

# Воркеры с очередями
#celery -A ideal_store multi start w.no_queue w.low w.high w.flow --loglevel=info --logfile=logs/%n.log --pidfile=pids/%n.pid -Q:w.high high -Q:w.low low -Q:w.flow flow

exec "$@"