FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_HOST=0.0.0.0 \
    APP_PORT=1738 \
    CPABE_BACKEND=compat \
    CHAIN_DIFFICULTY=2

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 1738

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "1738"]

