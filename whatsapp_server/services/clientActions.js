const { clients } = require('./state');
const { createClient } = require('./clientManager');
const config = require('../config');
const fs = require('fs');
const path = require('path');

function handleGenerateQR(clientId, ws = null) {
    if (clients.has(clientId)) {
        const clientData = clients.get(clientId);
        if (clientData.isConnected) {
            if (ws?.readyState === 1) {
                ws.send(JSON.stringify({ error: `Клиент ${clientId} уже подключен` }));
            }
            return;
        }
        clientData.client.destroy();
        clients.delete(clientId);
    }
    createClient(clientId, ws);
}

function restartClient(clientId, ws = null) {
    if (clients.has(clientId)) {
        clients.get(clientId).client.destroy();
        clients.delete(clientId);
    }
    createClient(clientId, ws);
}

function deleteAccount(clientId) {
    if (clients.has(clientId)) {
        const clientData = clients.get(clientId);
        clientData.client.destroy()
            .then(() => {
                clients.delete(clientId);
                const sessionPath = path.join(config.SESSIONS_DIR, `session-${clientId}`);
                if (fs.existsSync(sessionPath)) {
                    fs.rmSync(sessionPath, { recursive: true, force: true });
                }
                console.log(`Аккаунт ${clientId} удалён`);
            })
            .catch(err => console.error(`Ошибка удаления клиента ${clientId}:`, err));
    }
}

module.exports = {
    handleGenerateQR,
    restartClient,
    deleteAccount
};
