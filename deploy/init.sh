#!/bin/sh
set -eu
python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py shell -c 'from shelf.models import Voice, NarrationPreset; from shelf.voices import VOICES, PRESETS; [model.objects.get_or_create(name=item) for model, items in [(Voice, VOICES), (NarrationPreset, PRESETS)] for item in items]'
if [ "${SEED_DEMO:-0}" = 1 ]; then
    python manage.py seed_demo
fi
