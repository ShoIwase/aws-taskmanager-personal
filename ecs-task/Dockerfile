FROM python:3.12-slim

WORKDIR /app

# Install dependencies first (layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY reminder.py .

# Run as non-root user
RUN adduser --disabled-password --gecos '' worker
USER worker

CMD ["python", "reminder.py"]
