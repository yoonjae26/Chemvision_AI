FROM python:3.12-slim
# LibreOffice renders PPTX previews and worksheet PDFs; fonts-noto-cjk renders Korean.
RUN apt-get update && apt-get install -y --no-install-recommends libreoffice-impress libreoffice-writer \
    fonts-noto-cjk fonts-dejavu && rm -rf /var/lib/apt/lists/*
WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ .
COPY presentation_service/ /app/presentation_service/
COPY ai/ /app/ai/
COPY datasets/ /app/datasets/
ENV DATASETS_DIR=/app/datasets STORAGE_DIR=/app/storage
VOLUME /app/storage
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
