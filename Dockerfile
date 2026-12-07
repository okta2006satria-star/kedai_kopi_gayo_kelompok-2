FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source
COPY core/ ./core/
COPY web/ ./web/
COPY data/ ./data/

# Create data dir
RUN mkdir -p data

# Environment defaults
ENV OWNER_PASSWORD=kedaigayoadmin2026
ENV PORT=8000

EXPOSE 8000

CMD uvicorn web.main:app --host 0.0.0.0 --port $PORT
