FROM node:24-alpine AS frontend-build
WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run typecheck && npm run test:ui && npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates ffmpeg poppler-utils espeak-ng calibre tesseract-ocr tesseract-ocr-rus tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=frontend-build /build/static/app /app/static/app
RUN useradd --uid 10001 --create-home litora && mkdir -p data collected && chown -R litora:litora data collected && chmod +x deploy/init.sh
USER litora
CMD ["gunicorn","server.wsgi:application","--bind","0.0.0.0:8000","--workers","2","--threads","4","--timeout","240","--access-logfile","-","--error-logfile","-"]
