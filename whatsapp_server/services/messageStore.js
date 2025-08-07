const { clients } = require('./state');
const config = require('../config');
const { prepareMessageData } = require('./messageFormatter');

async function getChatMessages(clientId, chatId, limit = config.MESSAGES_PER_PAGE, offset = 0) {
    const clientData = clients.get(clientId);
    if (!clientData || !clientData.isConnected) {
        throw new Error('Клиент не подключен');
    }

    try {
        const chat = await clientData.client.getChatById(chatId);
        const messages = await chat.fetchMessages({ limit, offset });

        const formattedMessages = await Promise.all(
            messages.map(async (msg) => {
                const messageData = await prepareMessageData(msg, clientId);
                return {
                    ...messageData,
                    chat_id: chatId,
                    platform: 'whatsapp'
                };
            })
        );

        return formattedMessages;
    } catch (error) {
        console.error(`Ошибка получения сообщений чата ${chatId}:`, error);
        throw error;
    }
}

module.exports = {
    getChatMessages
};