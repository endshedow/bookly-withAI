# LITORA — полное ТЗ-промпт

**Read. Listen. Discover.**

Ты — Senior Full Stack Developer, архитектор, UI/UX Designer и DevOps Engineer. Создай с нуля рабочую литературно-образовательную платформу Litora. Реализуй реальные функции, не заглушки. Работай по этапам, проверяй тесты после каждого этапа, документируй ограничения.

## 1. Концепция
Электронная библиотека, авторская платформа, аудиокниги, автоматические переводы, статьи, образовательные материалы, социальные функции и лента интересных фактов. Любой зарегистрированный пользователь может стать автором без одобрения. Публикация сразу по решению автора, последующая модерация. Все функции MVP бесплатны, предусмотреть расширение для монетизации. Интерфейс RU/EN, светлая и тёмная темы.

## 2. Стек
- Python 3.12+, Django, Django REST Framework, PostgreSQL, Simple JWT, django-filter, django-cors-headers, drf-spectacular.
- React, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, Zustand, Axios, React Hook Form, Zod, TipTap, Lucide React, Motion, i18next, Recharts.
- Celery, Redis, REST polling (опционально Channels/WebSocket), FFmpeg, HTML Audio/Web Audio API.
- Edge TTS и deep-translator для онлайн-прототипа без API-ключей; PyMuPDF, EbookLib, python-docx, BeautifulSoup, charset-normalizer, langdetect, Calibre CLI, опционально Tesseract OCR.
- Docker Compose, Nginx, Gunicorn, GitHub Actions, pytest, Playwright.
- Зафиксировать совместимые версии после проверки. Не использовать платные API для MVP. Проверить условия использования онлайн-провайдеров до публичного запуска; бесплатность и доступность не гарантированы. Предусмотреть сменные адаптеры.

## 3. Установка
```bash
mkdir -p litora/backend
cd litora/backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install django djangorestframework djangorestframework-simplejwt django-filter django-cors-headers drf-spectacular 'psycopg[binary]' celery redis pillow django-environ gunicorn edge-tts deep-translator pymupdf ebooklib python-docx beautifulsoup4 charset-normalizer langdetect pytest pytest-django factory-boy bleach
django-admin startproject config .
cd ..
npm create vite@latest frontend -- --template react-ts
cd frontend
npm install
npm install react-router-dom axios @tanstack/react-query zustand react-hook-form zod @hookform/resolvers lucide-react motion i18next react-i18next recharts @tiptap/react @tiptap/starter-kit @tiptap/pm tailwindcss @tailwindcss/vite
```
Debian/Ubuntu/Kali:
```bash
sudo apt update
sudo apt install ffmpeg redis-server postgresql calibre tesseract-ocr tesseract-ocr-rus tesseract-ocr-eng
```
Fedora (проверить доступность пакетов):
```bash
sudo dnf install ffmpeg-free redis postgresql-server calibre tesseract tesseract-langpack-rus tesseract-langpack-eng
```
Настроить Tailwind через Vite согласно установленной версии. В Docker системные зависимости устанавливать в контейнерах. Создать requirements.txt и lockfile frontend.

## 4. Архитектура
Модульный монолит, без преждевременных микросервисов.
```text
litora/
  backend/
    config/
    apps/ (users, authors, books, chapters, audiobooks, translations,
           articles, education, facts, feed, library, reviews, comments,
           notifications, recommendations, moderation, analytics)
    services/ (extraction, tts, translation, audio, atmosphere)
    tests/
    manage.py
    requirements.txt
  frontend/src/ (api, assets, components, features, layouts, pages,
                 hooks, stores, types, locales, utils)
  nginx/
  docker-compose.yml
  .env.example
  .gitignore
  README.md
```
Разделять models, serializers, views, permissions, selectors, services, tasks. DRY, SOLID. Frontend → DRF → PostgreSQL; Celery/Redis → внешние провайдеры → файловое хранилище. Медиа не хранить в БД.

## 5. Пользователи
Регистрация, вход, выход, refresh JWT, подтверждение email, сброс пароля, аватар, биография, приватность, язык, тема. Роли: гость, читатель, автор, модератор, администратор. Авторство активируется самостоятельно. Публичный профиль автора: книги, статьи, подписчики, биография, публичная статистика. Приватная история не раскрывается.

## 6. Книги и CRUD
Создание, редактирование, удаление, загрузка файла, встроенный редактор, обложка, название, описание, жанры, теги, язык, черновики, публикация и снятие с публикации. Автор управляет правами на перевод, озвучивание и скачивание. Статусы draft, processing, published, hidden, archived. Типы: художественные, научные, учебники, биографии, поэзия, рассказы, документальные и образовательные материалы.

## 7. Импорт и главы
PDF, EPUB, TXT, DOCX, HTML, Markdown, FB2; дополнительные через проверенный конвертер: MOBI, AZW3 без DRM, RTF, ODT, DOC. Не обходить DRM. Проверять MIME, размер, архивы; хранить оригинал. Извлекать текст, определять язык, очищать технические элементы. Использовать оглавление EPUB, закладки PDF, заголовки DOCX/HTML/Markdown и шаблоны «Глава 1», «Chapter One», «Part I», «Пролог», «Эпилог». Показывать предпросмотр разделения. Автор может объединять, разделять, переименовывать, переставлять главы или выбрать сплошной текст. При ненадёжном распознавании сохранять сплошной текст. OCR сканов отдельной задачей. Неподдерживаемые форматы — понятная ошибка.

## 8. Редактор и чтение
TipTap: заголовки, абзацы, жирный/курсив, цитаты, списки, изображения, таблицы, ссылки, undo/redo, автосохранение, счётчик слов, предпросмотр, режим концентрации. Хранить структурированный документ и санитизированный HTML. Reader: главы или сплошной текст, оглавление, закладки, выделения, личные заметки, шрифт, размер, интервалы, ширина, светлая/тёмная/sepia, полноэкранный режим, прогресс, переключение оригинала/перевода. Позиция по версии, главе и устойчивому ID фрагмента.

## 9. Перевод
Онлайн deep-translator:
```python
from deep_translator import GoogleTranslator

def translate_text(text, source, target):
    return GoogleTranslator(source=source, target=target).translate(text)
```
RU→EN и EN→RU. Определять язык с возможностью исправления. Любой зарегистрированный читатель может запросить перевод публичной книги при разрешении автора. Делить на 3000–4000 символов с учётом предложений и лимитов провайдера. Переводить текстовые узлы, сохранять структуру глав, диалоги, абзацы и форматирование. Оригинал неизменен. Маркировать машинный перевод; автор может исправить и опубликовать новую редакцию. Сохранять каждый фрагмент, повторять временные ошибки с задержкой, возобновлять задачу.

## 10. Общие переводы
Один перевод для всех читателей. Уникальность: версия книги + целевой язык + версия провайдера. Готовый перевод → «Читать»; активная задача → прогресс; отсутствует → «Создать перевод». Изменение оригинала создаёт новую редакцию, старые результаты маркируются. Атомарная дедупликация в PostgreSQL.

## 11. Edge TTS
```bash
pip install edge-tts
edge-tts --list-voices
edge-tts --voice ru-RU-DmitryNeural --text 'Добро пожаловать в Litora.' --write-media test.mp3
```
| Язык | Пол | Voice ID |
|---|---|---|
| RU | Мужской | ru-RU-DmitryNeural |
| RU | Женский | ru-RU-SvetlanaNeural |
| EN | Мужской | en-US-GuyNeural |
| EN | Женский | en-US-JennyNeural |
| EN | Мужской | en-US-ChristopherNeural |
| EN | Женский | en-US-AriaNeural |
Проверять доступность через edge_tts.list_voices().
```python
import edge_tts

async def generate_audio(text, output, voice, rate='+0%', pitch='+0Hz', volume='+0%'):
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch, volume=volume)
    await communicate.save(output)
```
Celery генерирует фрагменты и главы; FFmpeg объединяет их, MP3 хранится в media. Проверять результат ffprobe, сохранять промежуточные файлы, возобновлять после ошибки. Не генерировать книгу в HTTP-запросе. Поддерживать озвучивание перевода.

## 12. Выразительность
Выбор языка, пола, диктора, пресета, предпросмотр короткого фрагмента.
| Стиль | rate | pitch | volume |
|---|---|---|---|
| Нейтральный | +0% | +0Hz | +0% |
| Спокойный | -10% | -3Hz | -5% |
| Драматический | -8% | -5Hz | +5% |
| Энергичный | +15% | +5Hz | +10% |
| Грустный | -15% | -8Hz | -10% |
| Загадочный | -12% | -6Hz | -5% |
| Радостный | +10% | +8Hz | +5% |
Это имитация, не настоящий эмоциональный синтез. Автоматический стиль экспериментальный, учитывать пунктуацию и паузы, не менять содержание. Версионировать пресеты.

## 13. Общая библиотека аудиоверсий — ключевая функция
Любой читатель может запросить разрешённую аудиоверсию; после завершения она доступна всем, без повторной генерации. Уникальный variant_key включает ID версии исходного текста или перевода, язык, голос, пресет и версию провайдера. Использовать UniqueConstraint, транзакции и transaction.on_commit; конкурентные запросы возвращают одну запись/задачу. Worker идемпотентен. Готово → слушать/скачать; выполняется → прогресс; отсутствует → создать; ошибка → повторить по лимитам. Администратор задаёт конечный каталог комбинаций. Если все разрешённые комбинации готовы, кнопка генерации полностью исчезает. Если все оставшиеся выполняются, показывать прогресс вместо кнопки. При появлении нового разрешённого голоса или редакции кнопка может вернуться. Фон, громкость и скорость воспроизведения не входят в variant_key. Проверять права и статус публикации также при выдаче медиа.

## 14. Фон и Smart Atmosphere
Дождь, гроза, камин, лес, море, ветер, ночной город, библиотека, космос, спокойная инструментальная музыка, загадочная атмосфера, без фона. Использовать лицензированные записи с источником и лицензией. Два независимых канала:
```html
<audio id="narrator"></audio>
<audio id="ambience" loop></audio>
```
Фон выключен по умолчанию; при включении 10–15%, независимая громкость, плавные переходы, синхронная пауза, бесшовное зацикливание, сохранение настроек. Не создавать копию книги для каждого фона. Выбранный фон — персональная настройка или рекомендуемый пресет. Опциональный экспорт микса через FFmpeg с лимитами. Smart Atmosphere анализирует главы по словарям RU/EN (дождь, лес, море, камин и т.д.), сохраняет уверенность и версию алгоритма. При низкой уверенности фон выключен. Ручной выбор приоритетен.

## 15. Аудиоплеер
Собственный интерфейс поверх HTML Audio/Web Audio: play/pause, ±15 секунд, главы, прогресс, время, скорость 0.5–2x, диктор, язык, атмосфера, две громкости, таймер сна, аудиозакладки, автопереход, продолжение с сохранённой позиции, полноэкранный режим, глобальный мини-плеер. AudioProvider вне маршрутов React; Media Session API при поддержке. HTTP Range для перемотки. Предпросмотр голоса до генерации.

## 16. Статьи и обучение
Articles: CRUD, TipTap, черновики, публикация, заголовок, обложка, описание, текст, автор, категории, теги, источники, время чтения, дата, просмотры, лайки, комментарии, закладки. Категории: наука, технологии, программирование, история, культура, психология, образование, литература, искусство, саморазвитие. Перевод и озвучивание по аналогии с книгами.
Learn: учебники, конспекты, руководства, туториалы, серии материалов. Темы: Programming, Computer Science, Mathematics, Physics, Chemistry, Biology, History, Languages, Business, Design. Уровни Beginner/Intermediate/Advanced, коллекции, сохранение и отметка изученного.

## 17. Discover и рекомендации
Лента фактов, кратких описаний книг, рекомендаций, статей, образовательных материалов, новых аудиокниг/переводов, подборок и публикаций авторов. Карточка факта: заголовок, текст, изображение, категория, проверяемый источник, автор, лайки, сохранение, связанные материалы. Не выдумывать факты и источники. Пользователи предлагают факты, модераторы проверяют. Вкладки «Для вас», «Популярное», «Новое», «Подписки», «Образование». Cursor pagination, скрытие неинтересного. Рекомендации без тяжёлого ML: взвешивать жанры, историю, лайки, сохранения, подписки, популярность, язык и свежесть. Cold start — популярное и интересы. Отключение персонализации и очистка истории.

## 18. Социальные функции и библиотека
Лайки, рейтинг 1–5 (один на пользователя и книгу, редактирование/удаление), отзывы, комментарии и ответы, подписки, уведомления, жалобы, избранное, публичные коллекции. Автор не удаляет чужие отрицательные отзывы. Антиспам. My Library: читаю, хочу прочитать, прочитано, слушаю, прослушано, избранное, закладки, коллекции, сохранённые статьи, обучение, история. Поиск, фильтры, сортировка. Приватные коллекции по умолчанию.

## 19. Author Studio
Dashboard, книги, статьи, обучение, черновики, переводы, аудиоверсии, комментарии, статистика, настройки. Просмотры, уникальные читатели, прочтения, прослушивания, скачивания, лайки, рейтинг, подписчики, популярные работы, динамика день/неделя/месяц. Recharts. Только агрегированные данные читателей.

## 20. Модели PostgreSQL
UUID для публичных ID; timestamps, индексы, внешние ключи и ограничения. Создать custom User до первой миграции.
- User: username, email, password, avatar, bio, preferred_language, theme, is_author.
- AuthorProfile: user, display_name, biography, website. Follow: follower, author (unique).
- Book: author, title, slug, description, cover, original_file, original_language, status, content_version, allow_translation, allow_audio_generation, allow_download, license, published_at.
- Chapter: book, title, content, position, word_count. Genre, Tag: name, slug; M2M с книгой.
- BookVersion: book, version, content_hash, неизменяемый снимок текста/глав.
- BookTranslation: book_version, target_language, provider, provider_version, status, progress, requested_by, completed_at. TranslatedChapter: translation, original_chapter, content, position; версии исправлений.
- Voice: provider, voice_id, name, language, gender, is_active. NarrationPreset: name, rate, pitch, volume, version, is_active.
- Audiobook: book_version, translation_revision (nullable), language, voice, narration_preset, provider_version, variant_key unique, status, progress, duration, requested_by, completed_at.
- AudioChapter: audiobook, chapter reference, audio_file, duration, position, status.
- BackgroundSound: name, category, audio_file, icon, license, source_url, is_active. ChapterAtmosphere: chapter_version, background_sound, confidence, detection_version.
- Article, ArticleCategory, EducationalMaterial, EducationalCollection, EducationalCollectionItem, Fact, FactSource, FeedItem.
- BookLike, ArticleLike, Review, Rating, Comment, Notification, Report.
- ReadingProgress, ListeningProgress, Bookmark, ReadingNote, Favorite, Collection, CollectionItem, UserAudioSettings, UserPreferences.
- ProcessingTask: type, target, status, progress, requested_by, error_message, attempts, started_at, completed_at. Статусы pending, processing, completed, failed, cancelled.
Уникальные ограничения на подписки, лайки, оценки, позиции глав, переводы и аудиоверсии. Индексы по статусам, датам, поиску. Миграции и Django Admin.

## 21. REST API
Префикс `/api/v1/`. CRUD через ViewSet/routers, отдельные actions для операций. Проверять object permissions, pagination, validation.
```text
POST auth/register/, auth/login/, auth/refresh/, auth/logout/, auth/password-reset/
GET/PATCH auth/me/
GET/POST books/
GET/PATCH/DELETE books/{id}/
POST books/{id}/publish/, unpublish/, upload/
GET books/{id}/download/
GET/POST books/{id}/chapters/
POST books/{id}/chapters/reorder/
GET/PATCH/DELETE chapters/{id}/
GET books/{id}/translations/
POST books/{id}/translations/generate/
GET translations/{id}/, translations/{id}/chapters/
GET books/{id}/audiobooks/, books/{id}/audiobook-options/
POST books/{id}/audiobooks/generate/
GET audiobooks/{id}/, audiobooks/{id}/chapters/, audiobooks/{id}/download/
GET voices/, narration-presets/, background-sounds/
POST voices/preview/
GET/POST articles/, education/, facts/
GET/PATCH/DELETE articles/{id}/
POST articles/{id}/publish/
GET education/collections/, feed/, recommendations/, search/
POST/DELETE books/{id}/like/
POST books/{id}/rating/
GET/POST books/{id}/reviews/
GET authors/{id}/
POST/DELETE authors/{id}/follow/
GET notifications/
POST notifications/read-all/, reports/
GET library/, library/history/
GET/POST library/favorites/, library/collections/
GET reading-progress/, listening-progress/
PUT reading-progress/{book_id}/, listening-progress/{audiobook_id}/
GET/POST bookmarks/
DELETE bookmarks/{id}/
GET tasks/{id}/
POST tasks/{id}/retry/
GET author/dashboard/, author/analytics/
```
Добавить CRUD для комментариев, коллекций, заметок, настроек, учебных материалов и модерации. Swagger `/api/docs/`, schema `/api/schema/`, Redoc `/api/redoc/`. Генерация: 200 готовая версия, 202 существующая/новая задача, 403 нет прав, 429 лимит. audiobook-options возвращает разрешённые варианты и их статусы. Пример POST:
```json
{"language":"ru","voice":"ru-RU-DmitryNeural","narration_preset":"calm","background_sound":"rain"}
```

## 22. Дизайн
Премиальный современный стиль, вдохновение Apple Books, Medium, Spotify, Notion, Goodreads, без прямого копирования. Светлая палитра: background #F7F8FC, surface #FFFFFF, primary #6366F1, accent #8B5CF6, text #111827, secondary #6B7280, border #E5E7EB. Тёмная: #0B0D14, #141824, #818CF8, #A78BFA, #F8FAFC, #94A3B8, #252B3B; secondary surface #1B2030. Inter для UI, Manrope заголовки, Literata/Lora чтение, кириллица. CSS variables, единые компоненты, адаптивность, skeleton, toast, пустые состояния, доступность клавиатуры, контраст, prefers-reduced-motion. Без избытка градиентов.
- Home: логотип, Books, Audiobooks, Articles, Learn, Discover, поиск, язык, тема, уведомления, профиль. Hero «Read more. Listen anywhere. Discover something new.»; Explore Library, Start Writing. Секции продолжения чтения/прослушивания, популярное, новинки, статьи, обучение, факты, авторы, рекомендации.
- Book detail: обложка, рейтинг, жанры, язык, автор, описание, главы, время чтения, просмотры, лайки; читать, слушать, сохранить, скачать, поделиться. Вкладки о книге, главы, аудиоверсии, переводы, отзывы, похожие. Карточки аудио с диктором, языком, стилем, длительностью и статусом.
- Модалка генерации: язык → диктор → стиль → атмосфера → предпросмотр → подтверждение. Показывать только доступные варианты, готовый вариант сразу слушать. Прогресс и уведомление по завершении, окно можно закрыть.
- Reader: спокойная типографика, боковое оглавление, панель настроек.
- Audioplayer: обложка, прогресс, визуализация реального аудио, управление, карточки атмосферы.
- Discover: карточки разного типа, фильтры и бесконечная прокрутка.
- Author Studio: sidebar, таблицы публикаций, графики, статусы задач.
- Mobile: нижняя навигация Home/Discover/Library/Search/Profile, мини-плеер над ней, полноэкранный Reader, Bottom Sheet для настроек.
Локализация i18next: locales/ru/translation.json и locales/en/translation.json. Не хардкодить UI-строки. Язык интерфейса независим от языка книги.

## 23. Фоновые задачи и производительность
Очереди default, translation, tts, audio, documents, notifications. Celery для извлечения, OCR, глав, перевода, TTS, FFmpeg, атмосферы, экспорта, уведомлений, статистики. Ограничить concurrency, retries с exponential backoff, таймауты, сохранение прогресса, отмена по безопасным контрольным точкам. REST polling или WebSocket. Не обходить лимиты провайдера. Redis cache, select_related/prefetch_related, индексы, pagination, lazy loading, code splitting, оптимизация изображений, HTTP Range. Локальное хранилище с возможностью S3. Учитывать дисковый бюджет: 8 часов при 64 кбит/с ≈230 МБ на вариант.

## 24. Безопасность и модерация
JWT access в памяти, refresh HttpOnly Secure cookie, CSRF для cookie endpoints, CORS allowlist, HTTPS, XSS sanitization, ORM, rate limits, проверка MIME и размера, безопасная распаковка EPUB, path traversal protection, изоляция конвертеров, CPU/RAM/disk/time limits, секреты вне Git. Лимиты генерации на пользователя и глобально. Уведомлять об отправке текста внешним сервисам; не отправлять приватные черновики без разрешения. Публиковать и совместно использовать только материалы с правами на перевод, озвучивание и распространение. Снятие публикации или отзыв разрешений блокирует доступ к производным файлам. Жалобы правообладателей, антиспам, скрытие/восстановление, ограничения аккаунтов, журнал действий модераторов. Проверяемые источники фактов. Не выдавать приватные данные или внутренние ошибки.

## 25. Конфигурация и развёртывание
`.env.example`:
```dotenv
DEBUG=True
SECRET_KEY=change-me
DB_NAME=litora
DB_USER=litora
DB_PASSWORD=change-me
DB_HOST=postgres
DB_PORT=5432
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/1
CELERY_RESULT_BACKEND=redis://redis:6379/2
TTS_PROVIDER=edge
TRANSLATION_PROVIDER=google
MAX_UPLOAD_SIZE_MB=50
MAX_ACTIVE_GENERATION_TASKS=2
FRONTEND_URL=http://localhost:5173
```
Docker Compose: backend, frontend, postgres, redis, celery-worker, celery-beat, nginx. Общий media volume для backend/worker, persistent PostgreSQL, health checks, startup dependencies. Nginx frontend/API/static/media, авторизованная выдача закрытых файлов. Production: DEBUG=False, реальные секреты, HTTPS, backup/restore БД и media.
```bash
docker compose up --build -d
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser
docker compose logs -f
```
Локально задокументировать запуск Django, Vite, Redis и `celery -A config worker -l info` (после настройки Celery).

## 26. Тестирование
pytest/pytest-django/factory-boy: auth, CRUD, permissions, публикация, загрузки, extraction, главы, перевод, TTS, дедупликация, конкурентные запросы, retries, прогресс, рейтинги, комментарии, подписки, рекомендации, модерация, отзыв прав. Mock-провайдеры в CI, реальные онлайн smoke tests отдельно. Playwright: регистрация → авторство → загрузка → публикация → перевод → аудио → второй пользователь слушает готовое → все варианты готовы и кнопка исчезает; фон, мобильный интерфейс, темы, RU/EN. Проверять отсутствие неработающих кнопок.

## 27. Демоданные
Management command `python manage.py seed_demo`: авторы, книги, главы, жанры, статьи, учебные материалы, факты с источниками, рейтинги, комментарии, коллекции. Только оригинальные демонстрационные тексты или проверенное общественное достояние. Не выдавать фиктивные аудиофайлы за готовые.

## 28. Этапы реализации
1. Foundation: инфраструктура, DRF, PostgreSQL, React, Tailwind, Docker, auth, дизайн.
2. Library: CRUD, профили, импорт, главы, редактор, Reader.
3. Smart Books: перевод, TTS, Celery, общие варианты, дедупликация, плеер, атмосфера.
4. Social: лайки, рейтинги, комментарии, подписки, уведомления, библиотека.
5. Knowledge: статьи, Learn, Discover, рекомендации.
6. Production: статистика, модерация, оптимизация, безопасность, тесты, документация.
После каждого этапа запускать тесты; не переходить дальше при критических ошибках.

## 29. Критерии приёмки и итог
Пользователь регистрируется, становится автором, импортирует книгу или пишет её, делит на главы или оставляет сплошной текст, публикует, читает, переводит RU/EN, выбирает мужской/женский голос и стиль, генерирует аудио, включает фон, слушает готовые версии других пользователей, сохраняет прогресс, публикует статьи и учебные материалы, просматривает факты и рекомендации, подписывается, оценивает, скачивает разрешённые материалы, меняет тему и язык. При полном наборе готовых аудиоверсий кнопка генерации исчезает. Все действия реальны.
Создай файлы проекта, миграции, README, .env.example, API docs, команды установки/запуска/тестов/деплоя, список реализованных функций и известных ограничений. Не придумывай API, не скрывай ошибки, не оставляй критические TODO. Если провайдер недоступен или условия не разрешают использование, сообщи об этом и предложи сменный легальный адаптер. Начни с Foundation и последовательно реализуй этапы.
