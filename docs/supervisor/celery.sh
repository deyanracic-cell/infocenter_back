#!/bin/bash

exec /var/srv/venv/bin/celery -A project worker -l info -c 4 --max-tasks-per-child 500 --max-memory-per-child 524288
