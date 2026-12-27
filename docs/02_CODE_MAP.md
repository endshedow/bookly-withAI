# Карта кода: куда вносить изменения

Все пути указаны относительно корня `LITORA/`.

| Что изменить | Основной файл | Связанные файлы |
|---|---|---|
| Палитра, анимации, компактная викторина | `frontend/src/polish.css` | `main.tsx`, `games.tsx`, `docs/11_DESIGN_QUIZ.md` |
| Общая пауза и повторы TTS между процессами | `shelf/tts_control.py` | `audio_engine.py`, `test_tts_control.py` |
| Docker, домен, Nginx и TLS | `litora.sh`, `docker-compose.yml` | `Dockerfile`, `compose.server.yml`, `deploy/`, `nginx/`, `docs/12_DOCKER_DEPLOY.md` |
| HTTPS, доверенный прокси, healthcheck | `server/settings.py`, `server/urls.py` | `shelf/test_deployment.py` |
| Общая навигация, маршруты страниц, тема, язык | `frontend/src/main.tsx` | `core.tsx`, `style.css` |
| API-клиент, авторизация запросов, загрузка данных | `frontend/src/core.tsx` | `shelf/api.py` |
| Страница книги, перевод/аудио, читалка, MP3-плеер | `frontend/src/reading.tsx` | `media_api.py`, `derivatives.py` |
| Позиция чтения, переходы глав, режим сплошного текста | `frontend/src/readerPosition.ts` | `reading.tsx`, `shelf/library_api.py` |
| Перевод одной главы на устройстве | `frontend/src/deviceTranslation.ts` | `reading.tsx` |
| Авторский редактор и импорт главы | `frontend/src/editor.tsx` | `shelf/extra.py`, `documents.py`, `imports.py` |
| Личный профиль и его настройки | `frontend/src/profile.tsx` | `social.tsx`, `shelf/api.py`, `shelf/reader_stats.py` |
| Автоматические интересы и подбор жанров | `shelf/recommendations.py` | `api.py`, `docs/10_RECOMMENDATIONS.md` |
| Счётчики читателя и правила уровня | `shelf/reader_stats.py` | `api.py`, `games.py`, `docs/09_PROFILE.md` |
| Аудиокаталог после генерации | `shelf/api.py` → `feed()` | `jobs.py`, `frontend/src/reading.tsx` |
| Аккаунт, студия, полка и социальные страницы | `frontend/src/social.tsx` | `shelf/api.py`, `community.py`, `library_api.py` |
| Карточки фактов, дозагрузка, состояние ошибки | `frontend/src/facts.tsx` | `shelf/fact_feed.py`, `discovery.py` |
| Экран викторины и разбор ответов | `frontend/src/games.tsx` | `shelf/games.py`, `discovery.py` |
| Внешний источник, кэш, история тем | `shelf/discovery.py` | `models.py`, `discovery_seeds.json` |
| Офлайн-набор фактов RU/EN | `shelf/discovery_seeds.json` | 30 тем на каждом языке |
| Короткие онлайн-запросы, лимиты и кэш подчастей | `shelf/audio_engine.py` → `online_speech()` | `jobs.py`, `test_audio_timeouts.py` |
| Запуск и проверка озвучки | `shelf/audio_engine.py` | `voices.py`, `jobs.py` |
| Очередь, обработка глав, возобновление | `shelf/jobs.py` | `tasks.py`, `management/commands/work.py` |
| Создание аудио/перевода, повтор/отмена, MP3 Range | `shelf/media_api.py` | `jobs.py`, `voices.py` |
| Проба голоса, скачивание, редактура перевода | `shelf/derivatives.py` | `media_api.py`, `audio_engine.py` |
| Провайдеры и кэш перевода | `shelf/translation.py` | `jobs.py` |
| Проверка аудио из терминала | `shelf/management/commands/check_audio.py` | `audio_engine.py` |
| Таблицы БД и ограничения | `shelf/models.py` | `shelf/migrations/` |
| API-маршруты | `server/urls.py` | обработчики `shelf/*.py` |
| Настройки БД, секреты, middleware, лимиты | `server/settings.py` | `.env.example`, Docker |
| Полный локальный запуск | `run.py` | запускает миграции, демо, worker и runserver |
| Демо-книги и готовые записи | `shelf/management/commands/seed_demo.py` | `demo/audio/`, `static/art/` |
| Статические фоны | `static/amb/` | `shelf/atmosphere.py`, `extra.py` |
| Сборка интерфейса | `frontend/vite.config.ts` | результат в `static/app/` |

## Потоки данных

- Страница → `api()`/Axios → `/api/v1/…` → обработчик → модели → JSON → React.
- Создание аудио → `media_api.variants()` → Variant pending → local worker или Celery → `jobs.process()` → `render_audio()` → MP3 → Variant completed → Player.
- Discover → `fact_feed.facts()` → `discovery.select_items()` → Wikipedia/БД/резерв → история тем → карточки.
- Викторина GET → выбор тем → QuizChallenge с ответами в БД → клиент получает только вопросы и token. POST → сервер проверяет ответы → QuizAttempt → уровень и разбор.

## Правило точечных изменений

Начинай с строки таблицы, соответствующей задаче. Открывай её основной файл и перечисленные зависимости. Если меняется контракт JSON, проверь одновременно сервер, клиент и тесты. После React-правок обязательно пересобери `static/app/`.
