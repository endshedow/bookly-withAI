# student8.softclub.tj · порт 8765

Из корня распакованной LITORA на сервере:

```bash
bash litora.sh init proxy
bash litora.sh up
bash litora.sh status
```

Первый init создаёт .env со случайными секретами. Если .env уже существует, не удалять его: выставить DEPLOY_MODE=proxy, HTTP_PORT=8765, HTTPS=1, PUBLIC_SCHEME=https, ALLOWED_HOSTS=student8.softclub.tj,localhost,127.0.0.1 и CSRF_TRUSTED_ORIGINS=https://student8.softclub.tj, сохранив SECRET_KEY и DB_PASSWORD.

Внешний Nginx на сервере: домен student8.softclub.tj, upstream http://127.0.0.1:8765, HTTPS на внешнем Nginx. Пример — deploy/nginx-host.conf.example; пути сертификата нужно проверить на сервере. Порт 8765 привязан только к localhost: доступ посетителей через домен и HTTPS на 443. Внутри контейнера Nginx слушает 80, Gunicorn — 8000.

```bash
bash litora.sh manage createsuperuser
bash litora.sh logs backend
bash litora.sh logs celery-worker
```

Для проверки на ноутбуке вместо proxy выбрать `bash litora.sh init local`, затем up и http://localhost:8765. Это отдельная установка со своей .env.

Размещение на сервере не выполнялось. Контейнерный запуск пока не проверен. Старую папку data сохранить: перенос SQLite в PostgreSQL описан в docs/12_DOCKER_DEPLOY.md.
