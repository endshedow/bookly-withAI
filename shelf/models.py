import uuid
from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bio = models.TextField(blank=True)
    is_author = models.BooleanField(default=False)
    preferences = models.JSONField(default=dict)
    verified = models.BooleanField(default=False)

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(
                models.functions.Lower("email"),
                condition=~models.Q(email=""),
                name="unique_member_email",
            )
        ]


class Record(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class Book(Record):
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    kind = models.CharField(max_length=15, default="book")
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    genre = models.CharField(max_length=80, blank=True)
    tags = models.CharField(max_length=200, blank=True)
    language = models.CharField(max_length=2, default="ru")
    status = models.CharField(max_length=12, default="draft", db_index=True)
    chapters = models.JSONField(default=list)
    version = models.PositiveIntegerField(default=1)
    allow_audio = models.BooleanField(default=True)
    allow_translation = models.BooleanField(default=True)
    allow_download = models.BooleanField(default=True)
    cover = models.CharField(max_length=180, blank=True)
    original = models.FileField(upload_to="originals/", blank=True)
    source = models.URLField(blank=True)
    level = models.CharField(max_length=20, blank=True)
    updated = models.DateTimeField(auto_now=True)
    views = models.PositiveIntegerField(default=0)


class Edition(Record):
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    number = models.PositiveIntegerField()
    chapters = models.JSONField()
    language = models.CharField(max_length=2)

    class Meta:
        unique_together = [("book", "number")]


class Variant(Record):
    edition = models.ForeignKey(Edition, on_delete=models.CASCADE)
    key = models.CharField(max_length=200)
    kind = models.CharField(max_length=12)
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    status = models.CharField(max_length=12, default="pending", db_index=True)
    progress = models.IntegerField(default=0)
    attempts = models.IntegerField(default=0)
    options = models.JSONField(default=dict)
    result = models.JSONField(default=list)
    error = models.TextField(blank=True)
    touched = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("edition", "key")]


class Shelf(Record):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    favorite = models.BooleanField(default=False)
    liked = models.BooleanField(default=False)
    rating = models.PositiveSmallIntegerField(default=0)
    progress = models.JSONField(default=dict)
    listening = models.JSONField(default=dict)
    marks = models.JSONField(default=list)
    shelf = models.CharField(max_length=60, blank=True)
    completed_once = models.BooleanField(default=False)
    hidden = models.BooleanField(default=False)
    visited = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("user", "book")]


class Comment(Record):
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    body = models.TextField()
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE)


class Follow(Record):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="following")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="followers")

    class Meta:
        unique_together = [("user", "author")]


class Notice(Record):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.CharField(max_length=240)
    book = models.ForeignKey(Book, null=True, on_delete=models.SET_NULL)
    read = models.BooleanField(default=False)


class Report(Record):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    reason = models.TextField()
    resolved = models.BooleanField(default=False)


class Collection(Record):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    public = models.BooleanField(default=False)
    books = models.ManyToManyField(Book, blank=True)


class Voice(models.Model):
    name = models.CharField(max_length=80, primary_key=True)
    enabled = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class NarrationPreset(models.Model):
    name = models.CharField(max_length=40, primary_key=True)
    enabled = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class SiteFlag(models.Model):
    name = models.CharField(max_length=80, primary_key=True)


class Event(Record):
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    kind = models.CharField(max_length=20, db_index=True)


class QuizAttempt(Record):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    challenge_id = models.UUIDField(unique=True)
    perfect = models.BooleanField(default=False)
    correct = models.PositiveSmallIntegerField(default=0)
    total = models.PositiveSmallIntegerField(default=0)


class ChapterSource(Record):
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    chapter_id = models.UUIDField()
    file = models.FileField(upload_to="chapter_sources/")
    filename = models.CharField(max_length=240)


class DiscoveryItem(models.Model):
    key = models.CharField(max_length=100, primary_key=True)
    language = models.CharField(max_length=2, db_index=True)
    data = models.JSONField(default=dict)
    fetched = models.DateTimeField(auto_now=True)


class DiscoveryHistory(models.Model):
    key = models.CharField(max_length=160, primary_key=True)
    seen = models.JSONField(default=list)
    updated = models.DateTimeField(auto_now=True)


class QuizChallenge(Record):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    questions = models.JSONField(default=list)
