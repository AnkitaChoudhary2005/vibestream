
FROM python:3.11-slim

WORKDIR /app

# Update Debian security packages
RUN apt-get update && \
    apt-get upgrade -y && \
    rm -rf /var/lib/apt/lists/*

# Copy Python dependencies
COPY backend/requirements.txt .

# Upgrade packaging tools and install application dependencies
RUN python -m pip install --no-cache-dir --upgrade pip setuptools wheel && \
    python -m pip install --no-cache-dir -r requirements.txt

# Verify installed packaging tool versions
RUN python -c "import setuptools, pip, wheel; print('Setuptools:', setuptools.__version__); print('Pip:', pip.__version__); print('Wheel:', wheel.__version__)"

# Create non-root application user
RUN useradd --create-home appuser

# Copy application files
COPY --chown=appuser:appuser backend/app ./app
COPY --chown=appuser:appuser frontend ./frontend

# Run application as non-root user
USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
