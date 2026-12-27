from datetime import timedelta
from django.core import signing
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError, NotAuthenticated
from rest_framework.response import Response
from .discovery import select_items, make_question
from .models import QuizAttempt, QuizChallenge, Shelf, User


from .reader_stats import progress


@api_view(["GET", "POST"])
def quiz(request):
    if not request.user.is_authenticated:
        raise NotAuthenticated()
    if request.method == "GET":
        language = "en" if request.query_params.get("lang") == "en" else "ru"
        selected, pool, meta = select_items(request, language, "quiz", 5)
        questions = [make_question(item, pool, language) for item in selected]
        # Only the challenge ID leaves the server; signed text is readable, not encrypted.
        QuizChallenge.objects.filter(created__lt=timezone.now() - timedelta(hours=1)).delete()
        challenge = QuizChallenge.objects.create(user=request.user, questions=questions) if questions else None
        token = signing.dumps(str(challenge.pk), salt="litora-quiz-v2") if challenge else ""
        response = Response({"token": token, "questions": [
            {k: v for k, v in q.items() if k in ("id", "title", "question", "choices", "online")}
            for q in questions], **meta, **progress(request.user)})
        response["Cache-Control"] = "private, no-store"
        return response
    try:
        challenge_id = signing.loads(request.data.get("token", ""), salt="litora-quiz-v2", max_age=1800)
        challenge = QuizChallenge.objects.get(pk=challenge_id, user=request.user,
                    created__gte=timezone.now() - timedelta(minutes=30))
    except (signing.BadSignature, QuizChallenge.DoesNotExist, ValueError, TypeError):
        raise ValidationError("Challenge expired or invalid. Start a new quiz.")
    questions = challenge.questions
    answers = request.data.get("answers")
    if not isinstance(answers, list) or len(answers) != len(questions) or not questions:
        raise ValidationError("Invalid answers")
    if any(type(answer) is not int or not 0 <= answer < len(q["choices"]) for answer, q in zip(answers, questions)):
        raise ValidationError("Invalid answer")
    keys = [q["answer"] for q in questions]
    correct = sum(a == key for a, key in zip(answers, keys))
    with transaction.atomic():
        User.objects.select_for_update().get(pk=request.user.pk)
        if QuizAttempt.objects.filter(challenge_id=challenge_id).exists():
            raise ValidationError("Challenge already submitted")
        QuizAttempt.objects.create(user=request.user, challenge_id=challenge_id,
                                   perfect=correct == len(keys), correct=correct, total=len(keys))
        result = progress(request.user)
    return Response({"correct": correct, "total": len(keys), "perfect": correct == len(keys),
                     "answers": keys, "review": questions, **result})
