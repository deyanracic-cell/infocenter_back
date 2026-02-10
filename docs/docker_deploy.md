

## Деплой


##### Создать файл {корень проекта}/_CI/.env
```
DEBUG=on
DATABASE_URL=psql://ideal_store:ideal_store@postgres:5432/ideal_store
DJANGO_ALLOWED_HOSTS=*
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_BACKEND=redis://redis:6379/0
STATIC_ROOT=/static

# s3 хранилище, если есть
AWS_SECRET_ACCESS_KEY=xxx
AWS_BUCKET_NAME=xxx
AWS_ACCESS_KEY_ID=xxx
```

##### Создать файл в корне проекта .dockerignore
```
.git/
.idea/
logs/
media/
static/
nginx/
pg_data/

.gitignore
.directory

Dockerfile
docker-compose.yml
*.md
```

#### Выполнить команду из корня проекта
```
git pull && cp _CI/docker-compose.yml ./ && docker-compose up -d --build
```

Итого будет развернуто 5 контейнеров (~1050 МБ):
```
ideal_store_postgres_1 - postgres БД
ideal_store_redis_1 - redis БД/очереди/кэш
ideal_store_nginx_1 - nginx забирает нагрузку статики
ideal_store_web_1 - тут 2 сервиса django + celery (4 воркера). На проде celery вынесется в отдельный контейнер
ideal_store_dashboard_1 - flower для мониторинга задач celery
```

Нужно будет ещё вынести такие параметры как порты и подключения...








