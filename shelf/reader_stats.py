"""Shared private reader statistics; opening a profile never starts a quiz."""
from django.db.models import Q
from .models import Shelf, QuizAttempt, Book


def progress(user):
    rows = Shelf.objects.filter(user=user, book__kind="book")
    books = rows.filter(Q(completed_once=True) | Q(shelf="finished")).count()
    wins = QuizAttempt.objects.filter(user=user, perfect=True).count()
    return {"level": 1 + books + wins, "books": books, "perfect_quizzes": wins}


def profile_stats(user):
    rows = Shelf.objects.filter(user=user, hidden=False)
    return {**progress(user), "favorites": rows.filter(favorite=True).count(),
            "reading": rows.filter(book__kind="book").exclude(progress={}).exclude(
                Q(completed_once=True) | Q(shelf="finished")).count(),
            "quiz_attempts": QuizAttempt.objects.filter(user=user).count(),
            "publications": Book.objects.filter(author=user, status="published").count()}
