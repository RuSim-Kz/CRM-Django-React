FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1
ENV PYTHONPATH="/app:${PYTHONPATH}"

# Set work directory
WORKDIR /app/messenger

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    wget \
    ffmpeg \
    default-libmysqlclient-dev \
    pkg-config \
    redis-tools \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js (LTS)
RUN curl -fsSL https://deb.nodesource.com/setup_18.x | bash - && \
    apt-get install -y nodejs

# Install MinIO Client
RUN wget https://dl.min.io/client/mc/release/linux-amd64/mc \
    && chmod +x mc \
    && mv mc /usr/bin/mc

# Install Python dependencies
COPY requirements.txt .
RUN pip install --timeout 600 --no-cache-dir -r requirements.txt

# Copy project files
COPY . .
# Copy VK LongPoll bot to /app
COPY vk_longpoll_standalone.js /app/vk_longpoll_standalone.js

# Install npm dependencies for VK LongPoll bot
RUN cd /app && npm install vk-io axios

RUN chmod +x /app/messenger/entrypoint.sh
# Создать директорию logs для логов VK LongPoll ботов
RUN mkdir -p /app/logs

CMD ["/app/messenger/entrypoint.sh"]
