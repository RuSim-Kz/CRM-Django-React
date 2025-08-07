const { clients } = require('./state');
const { getChatMessages } = require('./messageStore');
const { MessageMedia } = require('whatsapp-web.js');
const senderMap = new Map();

async function handleSendMessage(clientId, chatId, text, media = [], ws, senderId = null, replyToMessageId = null) {
  try {
    console.log(replyToMessageId);
    const clientData = clients.get(clientId);
    if (!clientData?.isConnected) throw new Error('Клиент не подключен');

    const results = [];
    const options = {};

    // Если указан ID сообщения для ответа, добавляем опцию reply
    if (replyToMessageId) {
      options.quotedMessageId = replyToMessageId;
    }

    for (const file of media) {
      const mediaObj = new MessageMedia(file.mimeType, file.data, file.filename);
      const message = await clientData.client.sendMessage(chatId, mediaObj, { caption: text, ...options  });
      results.push(message.id.id);
      if (senderId) senderMap.set(message.id.id, senderId);
    }

    if (media.length === 0 && text) {
      const message = await clientData.client.sendMessage(chatId, text, options);
      results.push(message.id.id);
      if (senderId) senderMap.set(message.id.id, senderId);
      console.log(senderMap)
    }

    if (ws?.readyState === 1) {
      ws.send(JSON.stringify({ status: 'success', messageIds: results, timestamp: Date.now() }));
    }

  } catch (error) {
    console.error('Ошибка отправки сообщения:', error);
    if (ws?.readyState === 1) {
      ws.send(JSON.stringify({ status: 'error', message: error.message, code: 'SEND_FAILED' }));
    }
  }
}

async function handleGetMessages(clientId, chatId, limit, offset, ws) {
    try {
        const messages = await getChatMessages(clientId, chatId, limit, offset);
        if (ws?.readyState === 1) {
            ws.send(JSON.stringify({ action: 'messages_loaded', chatId, messages, hasMore: messages.length === limit }));
        }
    } catch (error) {
        console.error('Ошибка получения сообщений:', error);
        if (ws?.readyState === 1) {
            ws.send(JSON.stringify({ action: 'error', error: 'Ошибка при получении сообщений', chatId }));
        }
    }
}

async function handleEditMessage(clientId, chatId, messageId, newText) {
  const client = clients.get(clientId)?.client; 
  if (!client) return;

  try {
    const chat = await client.getChatById(chatId);
    const message = await chat.fetchMessages({ limit: 10 });
    const targetMsg = message.find(msg => msg.id.id === messageId);

    if (targetMsg && targetMsg.edit) {
      await targetMsg.edit(newText);
      console.log(`✅ Сообщение ${messageId} изменено`);
    } else {
      console.warn("Сообщение не найдено или нельзя изменить.");
    }
  } catch (err) {
    console.error("Ошибка при редактировании сообщения:", err);
  }
}

module.exports = {
    handleSendMessage,
    handleGetMessages,
    handleEditMessage,
    senderMap
};