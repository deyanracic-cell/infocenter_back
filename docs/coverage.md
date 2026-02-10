

Устанавливаем coverage
```
pip install coverage
```


Создаем файл в корне проекта `.coveragerc`
```
[run]
omit =
    # omit migrations
    */migrations/*
    # omit this single file
    ideal_store/asgi.py
    ideal_store/wsgi.py
    __init__.py
    manage.py
    admin.py

[report]
# Regexes for lines to exclude from consideration
exclude_lines =
    raise AssertionError
    raise NotImplementedError
    # Don't complain about abstract methods, they aren't run:
    @(abc\.)?abstractmethod

ignore_errors = True
```

Запускаем
```
coverage run --source='.' manage.py test
```

Смотрим отчет
```
coverage html  
# и затем открываем файл htmlcov/index.html в браузере
```