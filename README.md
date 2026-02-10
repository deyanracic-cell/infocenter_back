# База знаний "Milu"

# Краткое описание
Директории проекта:
```
- project - настройки проекта
- templates - html шаблоны
- staticfiles - Статика
- docs - файлы с документацией и настройками
- utils - инструменты
- approvals - модуль согласований
- articles - модуль статей
- bug_reports - модуль отчетов об ошибках
- dictionaries - модуль словарей
- history - модуль истории
- info_messages - модуль информационных писем
- integrations - модуль интеграций
- sap_hr - модуль SAP
- users - модуль пользователей
- temp_storage - модуль. временно использовался как файловое хранилище
- hr_temp - был временный модуль для потоков
```

# Ссылки
[Web](https://front.bazaznaniychiz-dev-1.salt.x5.ru/) \
[Админка](https://front.bazaznaniychiz-dev-1.salt.x5.ru/api/admin/) \
[API документация](https://backend.bazaznaniychiz-dev-1.salt.x5.ru/api/docs/)

# Переменные для заполнения
    ```
    DEBUG=on
    SQL_DEBUG=on
    DATABASE_URL=psql://milu:milu@postgres:5432/milu
    DJANGO_ALLOWED_HOSTS=127.0.0.1,
    CELERY_BROKER_URL=redis://localhost:6379/0
    CELERY_BACKEND=redis://localhost:6379/0
    STATIC_ROOT=static
    AWS_SECRET_ACCESS_KEY=XXXXXX
    AWS_BUCKET_NAME=XXXXXXX
    AWS_ACCESS_KEY_ID=XXXXXXX
    MDM_NODES_SERVER=https://XXXXXXX.ru
    MDM_NODES_USER=XXXXXXX
    MDM_NODES_PASSWORD=XXXXXXX

    EMAIL_FROM=XXXXXXX
    EMAIL_HOST=XXXXXXX
    EMAIL_HOST_USER=XXXXXXX
    EMAIL_HOST_PASSWORD=XXXXXXX
    EMAIL_PORT=587
    EMAIL_USE_TLS=on
    ADFS_CLIENT_ID=XXXXXXX
    ```

# Деплой
[Деплой через докер](./docs/docker_deploy.md) \
[Деплой для разработки](./docs/develop_deploy.md) \
[Деплой на x5](./docs/x5_deploy.md)


# Полезные ссылки
[Раздел ADFS конфигурации](https://sts2.x5.ru/adfs/.well-known/openid-configuration)\
[Словарь с ключами для валидации JWT Токена](https://sts2.x5.ru/adfs/discovery/keys)