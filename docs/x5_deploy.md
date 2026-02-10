## Установка

Если установка выполнялась, то сразу к последнему пункту

1. Установка зависимостей
    ```
    sudo apt update
    sudo apt upgrade
    sudo apt install build-essential zlib1g-dev libncurses5-dev libgdbm-dev libnss3-dev libssl-dev libreadline-dev libffi-dev libsqlite3-dev wget libbz2-dev
    sudo apt install nginx git
    ```
   
2. Установка python3.9.7 (если нету)
   ```
   cd /usr/local/src
   sudo wget https://www.python.org/ftp/python/3.9.7/Python-3.9.7.tgz
   sudo tar vzxf Python-3.9.7.tgz
   cd Python-3.9.7   
   sudo ./configure --prefix=/opt/python-3.9.7/ --enable-optimizations --with-ensurepip=install
   sudo make -j 12
   sudo make altinstall
   
   # Возможно не будет пакета lzma. Нужно его скопировать от куда нибудь (я со своего ПК скинул)
   sudo cp /usr/lib/python3.9/lib-dynload/_lzma.cpython-39-x86_64-linux-gnu.so /opt/python-3.9.7/lib/python3.9/
   ```

3. Создаем папку и пользователя и переключаемся на него
    ``` 
    sudo mkdir -p /var/srv/
    sudo mkdir /var/log/celery
    sudo mkdir /var/run/celery
    sudo chmod 777 /var/srv
    sudo chmod 777 /var/log/celery
    sudo chmod 777 /var/run/celery
    sudo adduser ideal_store
    sudo passwd ideal_store #если не запросило пароль при создании
    ```
   
4. Клонирование проекта
    ```
    su ideal_store
    ssh-keygen  # Генерация ssh ключа и перенос его в git репозитория
    cd /var/srv/
    git clone {url_repo}  # клонируем проект
    cd ideal_store
    mkdir logs
    ```
    
5. Настройка проекта `/var/srv/ideal_store/ideal_store/.env` с содержимым
    ```
    DEBUG=off
    SQL_DEBUG=off
    DATABASE_URL=XXXXX
    DJANGO_ALLOWED_HOSTS=*
    CELERY_BROKER_URL=XXXXX
    CELERY_BACKEND=XXXXX
    STATIC_ROOT=/static
    AWS_BUCKET_NAME=XXXXX  # и дрегие переменные AWS
    ```

6. Конфигурация pip
    ```
    mkdir -p ~/.config/pip/
    nano ~/.config/pip/pip.conf - заходим в конфиг пип (и вставляем следующие 3 строки)
    [global]
    timeout = 60
    index-url = https://art.x5.ru/artifactory/api/pypi/pypi/simple
    ```
   
7. Установка пакетов
   ```
   cd /var/srv
   /opt/python3.9.7/bin/python -m venv venv
   cd ideal_store
   /var/srv/venv/bin/pip install -r requirements.txt
   ```
   
8. Создаем службы
   [Служба для Бэкенда](./services/x5/gunicorn_ideal_store.service)
   [Служба для Celery](./services/x5/celery_ideal_store.service)
   [Служба для Планировщика](./services/x5/scheduler_ideal_store.service)
   [Служба для Flower](./services/x5/flower_ideal_store.service)

9. Настройка nginx
   ```
   proxy_connect_timeout 3600;
   proxy_send_timeout 3600;
   proxy_read_timeout 3600;
   
   server {
       listen 80;
       server_name msk-dpro-aps460;
       access_log /var/log/ideal_store/nginx.log;
       client_max_body_size 100m;
   
       location /api/static/ {
           autoindex on;
           alias /var/srv/ideal_store/static/;
       }
   
       location /api/media/ {
           autoindex on;
           alias /var/srv/ideal_store/media/;
       }
   
       location / {
           proxy_pass http://127.0.0.1:4000;
           proxy_set_header Host $server_name;
           proxy_set_header X-Real-IP $remote_addr;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       }
   }
   ```
10. Создаем линки на службы
    ```
    sudo systemctl link /var/srv/ideal_store/docs/services/x5/gunicorn_ideal_store.service
    sudo systemctl link /var/srv/ideal_store/docs/services/x5/celery_ideal_store.service
    sudo systemctl link /var/srv/ideal_store/docs/services/x5/scheduler_ideal_store.service
    sudo systemctl link /var/srv/ideal_store/docs/services/x5/flower_ideal_store.service
    sudo systemctl daemon-reload
    sudo systemctl enable gunicorn_ideal_store.service
    sudo systemctl enable celery_ideal_store.service
    sudo systemctl enable scheduler_ideal_store.service
    sudo systemctl enable flower_ideal_store.service
    # отдельно запускаем flower
    sudo systemctl start flower_ideal_store.service
    ```
   
11. Скрипт деплоя. Создаем deploy.sh в /var/srv/ С содержимым:
    ```
    cd /var/srv/ideal_store
    git pull
    sudo systemctl stop scheduler_ideal_store.service
    sudo systemctl stop celery_ideal_store.service
    sudo systemctl stop gunicorn_ideal_store.service
    /var/srv/venv/bin/pip install --upgrade pip
    /var/srv/venv/bin/pip install -r requirements.txt
    /var/srv/venv/bin/python manage.py migrate --noinput
    /var/srv/venv/bin/python manage.py collectstatic --no-input --clear
    sudo systemctl start gunicorn_ideal_store.service
    sudo systemctl start celery_ideal_store.service
    sudo systemctl start scheduler_ideal_store.service
    ```

12. Создаем алиас для запуска деплоя:
```
nano ~/.bashrc
# переходим в конец файла и вставляем строку
alias xupdate='bash /var/srv/deploy.sh'
# сохранить файл и выполнить
source ~/.bashrc
```
13. Запуск деплоя. Выполнить команду:
```
xupdate 
```