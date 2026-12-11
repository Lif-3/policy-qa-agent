FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY qa ./qa
COPY docs ./docs
COPY evals ./evals
EXPOSE 8000
CMD ["sh", "-c", "uvicorn qa.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
