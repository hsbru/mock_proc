FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

EXPOSE 5000

# Default: run the web server
# Override with `command: python worker.py` for the worker service
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "run:app"]
