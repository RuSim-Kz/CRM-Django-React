const WebSocket = require('ws');
const { v4: uuidv4 } = require('uuid');
const config = require('../config');
const { handleSendMessage, handleGetMessages } = require('./messageHandler');
const { clients } = require('./state');
const { handleGenerateQR, restartClient, deleteAccount } = require('./clientActions');

let wss = null;

function initWebSocketServer() {
    wss = new WebSocket.Server({ port: config.WS_PORT });
    console.log(`WebSocket сервер запущен на порту ${config.WS_PORT}`);

    wss.on('connection', (ws) => {
        console.log('Новое WebSocket подключение');
        ws.id = uuidv4();
        ws.on('message', (message) => handleClientMessage(message, ws));
    });
}

function handleClientMessage(message, ws) {
    try {
        const data = JSON.parse(message);
        switch (data.action) {
            case 'generate_qr':
                handleGenerateQR(data.phone_number, ws);
                break;
            case 'restart_client':
                restartClient(data.clientId, ws);
                break;
            case 'delete_account':
                deleteAccount(data.phone_number);
                break;
            case 'send_message':
                handleSendMessage(data.clientId, data.chatId, data.text, data.media, ws);
                break;
            case 'get_messages':
                handleGetMessages(data.clientId, data.chatId, data.limit, data.offset, ws);
                break;
            default:
                console.warn('Неизвестное действие:', data.action);
        }
    } catch (error) {
        console.error('Ошибка при обработке сообщения клиента:', error);
        if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ error: 'Ошибка обработки запроса' }));
        }
    }
}

module.exports = {
    initWebSocketServer
};
