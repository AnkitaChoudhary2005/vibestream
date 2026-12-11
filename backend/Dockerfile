FROM python:3.11-slim

WORKDIR /app

# Update Debian security packages
RUN apt-get update && \
    apt-get upgrade -y && \
    rm -rf /var/lib/apt/lists/*

# Copy Python dependencies
COPY backend/requirements.txt .

# Upgrade Python packaging tools and install application dependencies
RUN python -m pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir -r requirements.txt

# Create non-root application user
RUN useradd --create-home appuser

COPY --chown=appuser:appuser backend/app ./app
COPY --chown=appuser:appuser frontend ./frontend

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
