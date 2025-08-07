const WebSocket = require('ws');
const config = require('../config');
const { flushMessageQueue, djangoWSConnection, setDjangoWSConnection } = require('./state');
const { handleSendMessage, handleEditMessage } = require('./messageHandler');

function initDjangoWS() {
    if (djangoWSConnection()) return;

    const connect = () => {
        const conn = new WebSocket(config.DJANGO_WS_URL);
        setDjangoWSConnection(conn);

        conn.on('open', () => {
            console.log('Подключение к Django WebSocket успешно');
            flushMessageQueue();
        });

        conn.on('close', () => {
            console.log('Django WS закрыт, переподключение через', config.RECONNECT_INTERVAL);
            setTimeout(connect, config.RECONNECT_INTERVAL);
        });

        conn.on('error', (err) => {
            console.error('Ошибка Django WS:', err);
        });

        conn.on('message', (raw) => {
            try {
                const msg = JSON.parse(raw);
                switch (msg.action) {
                    case 'generate_qr':
                        require('./clientManager').createClient(msg.phone_number, null);
                        break;
                    case 'send_message':
                        handleSendMessage(msg.clientId, msg.chatId, msg.text, msg.media || [], null, msg.sender_id || null, msg.reply_to|| null);
                        break;
                    case 'edit_message':
                        handleEditMessage(msg.clientId, msg.chatId, msg.messageId, msg.text);
                        break
                    default:
                        console.warn('Неизвестное действие от Django:', msg.action);
                }
            } catch (err) {
                console.error('Ошибка разбора WS-сообщения от Django:', err);
            }
        });
    };

    connect();
}

module.exports = {
    initDjangoWS
};
