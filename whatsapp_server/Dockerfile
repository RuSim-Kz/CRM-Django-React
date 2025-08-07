FROM node:22-slim

# Установка зависимостей для Chromium + fonts
RUN apt-get update && apt-get install -y \
    chromium \
    chromium-sandbox \
    fonts-ipafont-gothic \
    fonts-wqy-zenhei \
    fonts-thai-tlwg \
    fonts-kacst \
    fonts-freefont-ttf \
    ca-certificates \
    curl \
    wget \
    --no-install-recommends && \
    rm -rf /var/lib/apt/lists/*

# Puppeteer config
ENV PUPPETEER_SKIP_CHROMIUM_DOWNLOAD=true
ENV PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium

WORKDIR /app/whatsapp_server

# Установка зависимостей из package.json
COPY package.json package-lock.json* ./
RUN npm install --legacy-peer-deps

# Копируем исходники после установки зависимостей
COPY . .

CMD ["node", "index.js"]
