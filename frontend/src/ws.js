let ws = null;

export function getWS() {
  if (!ws) {
    const config = require('./config').default;
    const token = localStorage.getItem('token');
    ws = new WebSocket(`${config.WS_URL}/ws/chats/?token=${token}`);
  }
  return ws;
}

export function createWS() {
  const config = require('./config').default;
  const token = localStorage.getItem('token');
  return new WebSocket(`${config.WS_URL}/ws/chats/?token=${token}`);
} 