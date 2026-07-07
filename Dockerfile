FROM python:3.11-slim

# --- Install Chromium + chromedriver dari repo Debian (lebih ringan & stabil
#     daripada download Chrome penuh lewat webdriver-manager) ---
RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium \
    chromium-driver \
    fonts-liberation \
    libnss3 \
    libxss1 \
    libasound2 \
    libgbm1 \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ENV CHROME_BIN=/usr/bin/chromium
ENV CHROMEDRIVER_PATH=/usr/bin/chromedriver
# Batasi thread BLAS/numpy dsb biar hemat memori (pandas/openpyxl ikut kepakai)
ENV OMP_NUM_THREADS=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY . .

ENV PORT=10000
EXPOSE 10000

# -w 1 WAJIB: job scraping disimpan di memori proses (dict `jobs` di app.py).
# Kalau worker > 1, polling status bisa "Job tidak ditemukan" karena beda proses.
# --timeout panjang karena scraping berjalan lama di background thread.
CMD gunicorn -w 1 -k gthread --threads 4 --timeout 600 -b 0.0.0.0:${PORT} app:app
