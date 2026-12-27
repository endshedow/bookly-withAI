# Docker и student8.softclub.tj — 010

## Что подготовлено и что ещё не сделано

Все сервисы запускаются Docker Compose. На хосте нужны Docker Engine, Compose plugin и Bash; Python/Node/ffmpeg устанавливаются внутри образов. Dockerfile собирает React, проверяет TypeScript и UI-тесты, затем создаёт Python-образ с системными средствами импорта и озвучки. Backend запускает Gunicorn (2 процесса, 4 потока), Nginx отдаёт static и проксирует Django, PostgreSQL хранит записи, Redis — очередь/кэш, Celery worker и beat — генерацию и восстановление задач.

Конфигурация подготовлена, но Docker daemon в среде разработки недоступен: образ НЕ собран и контейнеры здесь НЕ запускались. Домен, DNS, сертификат и доступность настоящего сервера не проверены; публикация не выполнена. Перед развёртыванием нужны SSH-пользователь/адрес/порт либо панель и проверка существующих сайтов.

## Локально на ноутбуке

```bash
bash litora.sh init local
bash litora.sh up
bash litora.sh status
```

Открыть http://localhost:8765. Первый init создаёт приватный .env со случайными секретами; повторный init откажется перезаписывать его. Локально включены демоматериалы, HTTPS выключен. Файл .env не выполняется как shell-скрипт. Запуск требует доступа к реестрам контейнеров, npm и PyPI. Не запускай одновременно старый run.py для этой Docker-базы.

## Выделенный сервер со свободными 80/443

После загрузки полного проекта на сервер:

```bash
bash litora.sh init server
bash litora.sh up
bash litora.sh status
bash litora.sh logs caddy
```

Этот режим добавляет Caddy перед Nginx, который получает/обновляет TLS и перенаправляет HTTP на HTTPS. A-запись student8.softclub.tj должна указывать на IPv4 сервера; AAAA допустима только при рабочем IPv6 на этом же сервере. Открыть входящие TCP 80/443. Не освобождать эти порты остановкой чужих сайтов. Для озвучки/перевода/фактов нужен исходящий HTTPS и правильное системное время.

Домен задан в deploy/Caddyfile, ALLOWED_HOSTS/CSRF_TRUSTED_ORIGINS в .env. После успешного выпуска сертификата адрес: https://student8.softclub.tj. Автовыпуск требует реального DNS и доступности портов, сама запись домена в конфиге недостаточна.

## Сервер с существующим Nginx или панелью

```bash
bash litora.sh init proxy
bash litora.sh up
```

Режим proxy публикует приложение только на 127.0.0.1:8765 и ожидает HTTPS на внешнем прокси. В существующем виртуальном хосте student8.softclub.tj настроить reverse proxy на http://127.0.0.1:8765 с Host student8.softclub.tj. Пример deploy/nginx-host.conf.example рассчитан на уже выпущенный сертификат; не подключать его до появления указанных PEM-файлов. Использовать механизм TLS текущей панели/сервера. Сначала проверить конфигурацию штатной командой nginx -t, затем reload. Не заменять общий nginx.conf и конфиги других доменов.

Если внешний прокси тоже в Docker, его 127.0.0.1 — другой контейнер: понадобится общая Docker-сеть и upstream nginx:80 с уникальным алиасом. Это настраивается после осмотра реального сервера. Не открывать postgres/redis/backend наружу.

## Управление

```bash
bash litora.sh status
bash litora.sh logs backend
bash litora.sh logs celery-worker
bash litora.sh check
bash litora.sh manage createsuperuser
bash litora.sh manage check --deploy
bash litora.sh test
bash litora.sh stop
bash litora.sh up
```

Остановка не удаляет тома. Не применять `docker compose down -v`: это удалит базу и медиа. При смене режима не перезаписывать секреты; вручную изменить DEPLOY_MODE, HTTPS, PUBLIC_SCHEME и CSRF_TRUSTED_ORIGINS в .env и согласовать работающий внешний прокси. Изменение HTTP_PORT требует соответствующего изменения внешнего upstream/локального CSRF origin.

Миграции/collectstatic/справочники выполняются отдельным init до Gunicorn/Celery. В server/proxy демоданные выключены, пользователя-администратора по умолчанию нет. По желанию демобиблиотека: `bash litora.sh manage seed_demo`. Наличие пользовательских книг не заменяет инициализацию справочников; init делает её всегда.

## Данные и переход с run.py

Тома Compose (project name litora): database — PostgreSQL, media — приватные файлы и проверенные фрагменты аудио, queue — Redis, assets — собранная статика. В server дополнительно certificates/caddy_config. Сохранять также .env: SECRET_KEY нужен для продолжения авторизации/подписанных данных. Не хранить резервные копии и .env в публичном репозитории.

Старая папка data содержит SQLite, её копирование в volume НЕ переносит строки в PostgreSQL. Старый проект/данные оставить до проверки нового. Для переноса остановить прежний web/worker, скопировать data в отдельный legacy-data, экспортировать модели Django с natural keys, исключив contenttypes и auth.permission, импортировать в новую пустую PostgreSQL и перенести private/ с прежними UUID, затем обновить права для UID 10001. Сохранить исходный SECRET_KEY, если нужно сохранить токены. Это отдельный этап после получения серверного доступа: автоматический импорт неизвестной базы не выполняется. Запуск новой базы без переноса показывает пустую библиотеку.

## Резервная копия Docker перед обновлением

Из корня проекта, на сервере (данные остаются приватными):

```bash
umask 077
mkdir -p backups
backup_dir="backups/$(date +%Y%m%d-%H%M%S)"
mkdir "$backup_dir"
docker compose stop backend celery-worker celery-beat
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$backup_dir/database.dump"
docker compose run --rm --no-deps -T --user root --entrypoint tar backend -C /app/data -czf - . > "$backup_dir/media.tar.gz"
cp .env "$backup_dir/env.private"
docker compose start backend celery-worker celery-beat
```

Проверить коды завершения dump/tar и размер файлов; не считать пустой архив резервной копией. В случае сбоя вернуть сервисы через `docker compose start backend celery-worker celery-beat`. Для HTTPS сохранить также certificates (или сертификаты внешней панели). Восстановление БД выполняется pg_restore только в выбранную чистую базу после остановки приложений; не применять к действующей базе без отдельной копии.

## Проверка размещения

Проверить `status`, init/backend/worker logs; HTTPS/главную; регистрацию/вход; загрузку обложки; чтение и сохранение позиции; пробу голоса и маленькую генерацию; завершение викторины. `/healthz/` проверяет Django+БД, не доказывает работу Microsoft или Celery. HTTP должен перенаправляться на HTTPS, неизвестный Host отклоняться. Тест backend использует отдельную тестовую БД.

Выполнено в среде разработки: 50 серверных тестов (SQLite), 8 jsdom-тестов, typecheck, Vite build, Django check, deploy-check, отсутствие новых миграций, синтаксис Bash/sh и разбор YAML. Deploy-check выдаёт W005/W021: HSTS для всех поддоменов и preload сознательно выключены до проверки владения ими. Контейнерный smoke-test, PostgreSQL-интеграция и визуальный браузерный тест остаются непроверенными.

Официальные основания конфигурации:
- https://docs.docker.com/compose/how-tos/startup-order/
- https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/
- https://caddyserver.com/docs/automatic-https
