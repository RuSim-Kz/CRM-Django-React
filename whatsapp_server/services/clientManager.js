const { Client, LocalAuth } = require('whatsapp-web.js');
const fs = require('fs');
const config = require('../config');
const { clients } = require('./state');
const { sendToDjango } = require('./sendToDjango');
const { prepareMessageData } = require('./messageFormatter');
const {senderMap} = require('./messageHandler')
const path = require('path');

function createClient(clientId, ws, isRestored = false) {
    const clientData = {
        client: new Client({
            authStrategy: new LocalAuth({ clientId }),
            puppeteer: {
                headless: true,
                args: ['--no-sandbox', '--disable-setuid-sandbox']
            }
        }),
        ws,
        isConnected: false,
        qrCode: null,
        clientId
    };

    clients.set(clientId, clientData);

    clientData.client.on('qr', (qr) => handleQR(clientId, qr));
    clientData.client.on('ready', () => handleReady(clientId));
    clientData.client.on('disconnected', (reason) => handleDisconnect(clientId, reason));
    clientData.client.on('message_create', (msg) => handleMessage(msg, clientId, is_edit = false, is_deleted = false));
    clientData.client.on('auth_failure', (msg) => handleAuthFailure(clientId, msg));
    clientData.client.on('message_edit', (msg, newBody, prevBody) => handleMessage(msg, clientId, is_edit = true, is_deleted = false));
    clientData.client.on('message_revoke_everyone', (msg, old_msg) => handleMessage(msg, clientId, is_edit = true, is_deleted = true));

    if (isRestored) {
    cleanupSingletonLock(clientId);
    safeInitialize(clientData, clientId);
    } else {
    clientData.client.initialize();
    }
}

function cleanupSingletonLock(clientId) {
  const lockFile = path.join(__dirname, '..', '.wwebjs_auth', `session-${clientId}`, 'SingletonLock');
  if (fs.existsSync(lockFile)) {
    try {
      fs.unlinkSync(lockFile);
      console.log(`Удалён SingletonLock для клиента ${clientId}`);
    } catch (err) {
      console.error(`Не удалось удалить SingletonLock:`, err);
    }
  }
}

function restoreSessions() {
    if (!fs.existsSync(config.SESSIONS_DIR)) return;
    const sessions = fs.readdirSync(config.SESSIONS_DIR).filter(dir => dir.startsWith('session-'));
    sessions.forEach(dir => {
        const clientId = dir.replace('session-', '');
        if (!clients.has(clientId)) {
            console.log(`Восстановление сессии для ${clientId}`);
            createClient(clientId, null, true);
        }
    });
}

function handleQR(clientId, qr) {
    const clientData = clients.get(clientId);
    if (!clientData) return;
    console.log(`QR-код для ${clientId} сгенерирован`);
    clientData.qrCode = qr;
    sendToDjango({ action: 'qr_code_generated', phone_number: clientId, qr_code: qr, clientId });
    if (clientData.ws?.readyState === 1) {
        clientData.ws.send(JSON.stringify({ action: 'qr_code_generated', phone_number: clientId, qr_code: qr }));
    }
}

async function handleReady(clientId) {
    const clientData = clients.get(clientId);
    if (!clientData) return;
    
    clientData.isConnected = true;
    clientData.qrCode = null;

    sendToDjango({ 
        action: 'status_update', 
        phone_number: clientId, 
        is_connected: true, 
        clientId 
    });

    try {
        const chats = await clientData.client.getChats();

        // Фильтруем чаты — оставляем только те, у которых есть хотя бы одно сообщение
        const chatPromises = chats.map(async (chat) => {
            try {
                const messages = await chat.fetchMessages({ limit: 1 }); // достаточно одного
                return messages.length > 1 ? chat : null;
            } catch (err) {
                console.error(`Ошибка при проверке сообщений чата ${chat.id._serialized}:`, err);
                return null;
            }
        });

        const filteredChats = (await Promise.all(chatPromises)).filter(chat => chat !== null);

        // Отправляем только чаты с сообщениями
        if (filteredChats.length > 0) {
            sendToDjango({
                action: 'chats_list',
                clientId,
                chats: filteredChats.map(chat => ({
                    chat_id: chat.id._serialized,
                    name: chat.name || chat.id.user,
                    is_group: chat.isGroup
                }))
            });
        }

        // Загружаем последние сообщения только для "живых" чатов
        for (const chat of filteredChats) {
            try {
                const messages = await chat.fetchMessages({ limit: 10 });
                for (const message of messages) {
                    const data = await prepareMessageData(message, clientId);
                    sendToDjango(data);
                    await new Promise(resolve => setTimeout(resolve, 100));
                }
            } catch (err) {
                console.error(`Ошибка загрузки сообщений чата ${chat.id._serialized}: ${err}`);
            }
        }

    } catch (err) {
        console.error(`Ошибка получения чатов ${clientId}: ${err}`);
    }

    if (clientData.ws?.readyState === 1) {
        clientData.ws.send(JSON.stringify({ action: 'connected', phone_number: clientId }));
    }
}

function handleDisconnect(clientId, reason) {
    const clientData = clients.get(clientId);
    if (!clientData) return;
    console.log(`Клиент ${clientId} отключен. Причина: ${reason}`);
    clientData.isConnected = false;
    sendToDjango({ action: 'status_update', clientId, is_active: false });
    clientData.client.destroy()
        .then(() => clients.delete(clientId))
        .catch(err => console.error(`Ошибка уничтожения клиента ${clientId}:`, err));
}

function handleAuthFailure(clientId, msg) {
    console.error(`Ошибка аутентификации для ${clientId}:`, msg);
    clients.delete(clientId);
}

async function handleMessage(message, clientId, is_edit = false, is_deleted = false) {
    try {
        const quotedId = message._data?.quotedStanzaID;
        if (quotedId && typeof message.getQuotedMessage === 'function') {
        try {
            const quotedMessage = await message.getQuotedMessage();
            if (quotedMessage) {
                const quotedData = await prepareMessageData(quotedMessage, clientId);
                sendToDjango(quotedData);
            }
        } catch (err) {
            console.warn('Не удалось получить quotedMessage:', err);
        }
        }

        const messageData = await prepareMessageData(message, clientId);
        const chat = await message.getChat();
        messageData.sender_name = chat.name || null;
        if (!message.fromMe) {
            const contact = await message.getContact();
            const profilePicUrl = await contact.getProfilePicUrl().catch(() => null);
            messageData.sender_url = profilePicUrl || null;
        } else {
            for (let i = 0; i < 5; i++) {
                if (senderMap.has(message.id.id)) break;
                await delay(20);
            }
            const senderId = senderMap.get(message.id.id);
            if (senderId) {
                messageData.sender_id = senderId;
                senderMap.delete(message.id.id);
            }
        }
        if (is_deleted) {
            messageData.message_id = message._data.protocolMessageKey.id
        }
        messageData.is_deleted = is_deleted;
        messageData.is_changed = is_edit;
        console.log(messageData);
        sendToDjango(messageData);
    } catch (error) {
        console.error('Ошибка при обработке сообщения:', error);
    }
}

function delay(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

async function safeInitialize(clientData, clientId, retries = 3) {
  try {
    console.log(`Инициализация клиента ${clientId}...`);
    await clientData.client.initialize();
  } catch (err) {
    console.error(`Ошибка инициализации клиента ${clientId}: ${err.message}`);
    if (retries > 0) {
      console.log(`Повторная попытка (${4 - retries}) инициализации клиента ${clientId}...`);
      await new Promise(res => setTimeout(res, 2000));
      return safeInitialize(clientData, clientId, retries - 1);
    } else {
      console.error(`Не удалось инициализировать клиента ${clientId} после нескольких попыток`);
      clients.delete(clientId);
    }
  }
}

module.exports = {
    createClient,
    restoreSessions
};
