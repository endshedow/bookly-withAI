import shutil
from pathlib import Path
from django.core.management.base import BaseCommand
from django.conf import settings
from django.db import transaction
from shelf.models import Book, Edition, User, Variant
from shelf.documents import chapter
from shelf.models import Voice, NarrationPreset, SiteFlag
from shelf.voices import VOICES, PRESETS

# Original short works written for the Litora demonstration.
WORKS = [
    (
        "Линия прилива",
        "Алина Север",
        "Рассказы",
        "ru",
        "У смотрительницы маяка есть одна ночь, чтобы разобрать письма, которые море вернуло на берег.",
        [
            (
                "Нулевой меридиан",
                "Когда вода ушла, под лестницей маяка показалась почтовая сумка. Кожа стала белой от соли. Алина спустилась босиком и раскрыла пряжку. Первое письмо было адресовано человеку, который построит здесь мост.\nМоста в бухте не было. Зато между сваями на отливе проступала дорожка из плоских камней. В детстве Алина ходила по ней до самого острова. Теперь до рассвета оставалось три часа.",
            ),
            (
                "Обратный адрес",
                "Она зажгла фонарь и положила письмо под стекло. На обороте обнаружился чертёж. Кто-то аккуратно пронумеровал все камни, даже тот, что качался под ногой.\nУтром на другой стороне бухты ответил огонёк. Алина взяла сумку. Теперь она знала, с какого берега начать.",
            ),
        ],
    ),
    (
        "Орбита тишины",
        "Марк Ветров",
        "Фантастика",
        "ru",
        "На далёкой станции радист впервые слышит паузу в бесконечном сигнале.",
        [
            (
                "Пауза",
                "Радист слышал этот шум одиннадцать зим. Сегодня он оборвался ровно на три удара сердца. За стеклом медленно катилась синяя тень планеты.\nМарк выключил передатчик. В тишине из соседнего модуля донёсся стук ложки о чашку. Кто-то тоже проснулся и слушал.",
            ),
            (
                "Ответ",
                "Он постучал трижды. За стеной ответили два раза, потом рассмеялись. В журнале связи появилась первая за год запись, которую не следовало отправлять на Землю.",
            ),
        ],
    ),
    (
        "Ботаника памяти",
        "Вера Лист",
        "Эссе",
        "ru",
        "Личный гербарий из мест, запахов и коротких летних встреч.",
        [
            (
                "Лист под стеклом",
                "Моя бабушка подписывала в гербарии только даты. Я долго думала, что она забыла названия. Потом раскрыла страницу за день моего рождения и нашла лист груши из двора роддома.\nЯ научилась читать её календарь. Папоротник означал отпуск, клевер — чью-то свадьбу. Один конверт она оставила пустым. Теперь там лежит лист с дерева у моего первого дома.",
            )
        ],
    ),
    (
        "The Last Platform",
        "Robin Vale",
        "Travel fiction",
        "en",
        "A station keeper receives a ticket for a train that has already left.",
        [
            (
                "The ticket",
                "Every evening June swept the last platform after the little train had gone. One Friday she found a ticket under the bench. It was blue, like the tickets her father had printed before the railway changed hands. On its back someone had drawn a tiny bird.\nShe turned the ticket over. There was no date. Only the name of a village where the tracks ended in a field of long grass.",
            ),
            (
                "The field",
                "On Sunday June walked along the public path beside the old railway. In the field a wooden table stood under an apple tree. Her sister was setting out two cups. June took the blue ticket from her pocket. Her sister smiled. You always did keep your tickets, she said.",
            ),
        ],
    ),
    (
        "Атлас ветров",
        "Алина Север",
        "Путешествия",
        "ru",
        "Записки картографа, который решил нарисовать ветер.",
        [
            (
                "Север",
                "Я вешал полоски бумаги на ветки и рисовал, куда они смотрят. К вечеру тетрадь заполнили стрелки. Старик с причала заглянул через плечо.\nТы нарисовал день, сказал он. Завтра придётся начать сначала. Я перевернул страницу и впервые обрадовался пустому листу.",
            )
        ],
    ),
    (
        "Дом из звука",
        "Марк Ветров",
        "Поэзия",
        "ru",
        "Стихотворение о городе, который просыпается раньше солнца.",
        [
            (
                "Утро",
                "Из звука чайника и скрипа половиц\nмой город строит первые дома.\nНа подоконник опускается синица,\nи на минуту умолкает вся зима.",
            )
        ],
    ),
]


class Command(BaseCommand):
    help = "Seed original demonstration material, preserving existing edits"

    @transaction.atomic
    def handle(self, *args, **kwargs):
        if SiteFlag.objects.filter(pk="demo-v1").exists():
            return
        for model, items in [(Voice, VOICES), (NarrationPreset, PRESETS)]:
            for item in items:
                model.objects.get_or_create(name=item)
        for i, (title, name, genre, lang, desc, parts) in enumerate(WORKS):
            user, _ = User.objects.get_or_create(
                username=name,
                defaults={"is_author": True, "bio": "Автор литературной серии Litora."},
            )
            b, new = Book.objects.get_or_create(
                author=user,
                title=title,
                defaults=dict(
                    genre=genre,
                    language=lang,
                    status="published",
                    description=desc,
                    cover=f"/static/art/{i}.webp",
                    chapters=[chapter(t, s) for t, s in parts],
                ),
            )
            ed, _ = Edition.objects.get_or_create(
                book=b,
                number=b.version,
                defaults=dict(chapters=b.chapters, language=b.language),
            )
            if i == 3:
                ru = [
                    (
                        "Билет",
                        "Каждый вечер Джун подметала последнюю платформу, когда маленький поезд уходил. В пятницу под скамейкой нашёлся билет. Он был синим, как билеты, которые печатал её отец до смены хозяина дороги. На обороте кто-то нарисовал маленькую птицу.\nДжун перевернула билет. Даты не было. Только название деревушки, где пути обрывались в высокой траве.",
                    ),
                    (
                        "Поле",
                        "В воскресенье Джун прошла по тропе вдоль старой железной дороги. В поле под яблоней стоял деревянный стол. Сестра расставляла две чашки. Джун достала из кармана синий билет. Сестра улыбнулась. Ты всегда сохраняла билеты, сказала она.",
                    ),
                ]
                translated = [
                    {**chapter(title, body), "id": c["id"]}
                    for (title, body), c in zip(ru, b.chapters)
                ]
                Variant.objects.get_or_create(
                    edition=ed,
                    key="editorial-v1/ru",
                    defaults=dict(
                        kind="translation",
                        owner=user,
                        status="completed",
                        progress=100,
                        options={"language": "ru", "editorial": True},
                        result=translated,
                    ),
                )
            if i == 3 and (settings.BASE_DIR / "demo/audio/0.mp3").is_file():
                v, _ = Variant.objects.get_or_create(
                    edition=ed,
                    key="local-v1/en/local-en-slt/neutral/",
                    defaults=dict(
                        kind="audio",
                        owner=user,
                        status="completed",
                        progress=100,
                        options={
                            "language": "en",
                            "voice": "local-en-slt",
                            "preset": "neutral",
                        },
                    ),
                )
                folder = settings.MEDIA_ROOT / "variants" / str(v.pk)
                folder.mkdir(parents=True, exist_ok=True)
                durations = (
                    (settings.BASE_DIR / "demo/audio/durations.txt")
                    .read_text()
                    .splitlines()
                )
                v.result = []
                for n, c in enumerate(b.chapters[: len(durations)]):
                    dest = folder / f"{n}.mp3"
                    if not dest.exists():
                        shutil.copyfile(settings.BASE_DIR / f"demo/audio/{n}.mp3", dest)
                    v.result.append(
                        dict(
                            id=c["id"],
                            title=c["title"],
                            file=dest.name,
                            duration=float(durations[n]),
                        )
                    )
                v.save()
        for kind, title, genre, body, source in [
            (
                "article",
                "Как читать рассказ дважды",
                "Литература",
                "В первый раз проследите за тем, чего хочет герой. Во второй выберите одну деталь: время на часах, слово, которое повторяется, или предмет на столе. Запишите, как меняется её значение от начала к финалу. Сравните две записи. Какое предложение заставило вас пересмотреть первое впечатление?",
                "",
            ),
            (
                "education",
                "Первый запрос к API",
                "Programming",
                "Откройте /api/v1/books/ на этом сайте. Поле results содержит найденные книги. Найдите id первой книги и подставьте его в /api/v1/books/ID/. Теперь ответ описывает одно произведение.\nПрактика: добавьте к адресу списка ?language=en. Проверьте, какие результаты остались. Чем выдача списка отличается от запроса одной книги?",
                "",
            ),
            (
                "fact",
                "Откуда берутся фазы Луны?",
                "Астрономия",
                "Солнце освещает половину Луны. С Земли в разные дни видна разная доля её освещённой стороны. Поэтому в течение месяца меняется видимая форма Луны.",
                "https://science.nasa.gov/moon/moon-phases/",
            ),
        ]:
            b, _ = Book.objects.get_or_create(
                author=user,
                title=title,
                defaults=dict(
                    kind=kind,
                    genre=genre,
                    status="published",
                    description=body.split(". ")[0] + ".",
                    chapters=[chapter(title, body)],
                    source=source,
                    level="Beginner" if kind == "education" else "",
                    cover="/static/art/2.webp",
                ),
            )
            Edition.objects.get_or_create(
                book=b,
                number=b.version,
                defaults=dict(chapters=b.chapters, language=b.language),
            )
        SiteFlag.objects.create(name="demo-v1")
        self.stdout.write("Litora demo ready.")
