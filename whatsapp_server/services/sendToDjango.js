const { djangoWSConnection, sendToDjangoQueue } = require('./state');
const config = require('../config');

function sendToDjango(data, retries = 0) {
  const conn = djangoWSConnection();
  if (!conn || conn.readyState !== 1) {
    sendToDjangoQueue(data);
    return;
  }
  try {
    conn.send(JSON.stringify(data));
  } catch (err) {
    if (retries < config.MAX_RETRIES) {
      setTimeout(() => sendToDjango(data, retries + 1), 1000 * retries);
    } else {
      console.error('Не удалось отправить сообщение в Django:', data);
    }
  }
}

module.exports = { sendToDjango };