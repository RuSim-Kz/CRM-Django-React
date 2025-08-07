const path = require('path');

module.exports = {
  WS_PORT: process.env.WS_PORT || 8080,
  HTTP_PORT: process.env.HTTP_PORT || 8081,
  DJANGO_WS_URL: 'wss://crm.skautoclub.ru/ws/whatsapp/',
  SESSIONS_DIR: process.env.SESSIONS_DIR || path.join(__dirname, '.wwebjs_auth'),
  RECONNECT_INTERVAL: parseInt(process.env.RECONNECT_INTERVAL || '5000', 10),
  MAX_RETRIES: parseInt(process.env.MAX_RETRIES || '3', 10),
  MESSAGES_PER_PAGE: parseInt(process.env.MESSAGES_PER_PAGE || '15', 10),
};
