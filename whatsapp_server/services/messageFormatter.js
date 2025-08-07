async function prepareMessageData(message, clientId) {
    const data = {
        action: 'message',
        clientId,
        chat_id: message.id.remote,
        message_id: message.id?.id || null,
        sender_name: message.notifyName || message.from,
        sender_number: message.from || null,
        recipient_number: message.to || null,
        message_type: message.type || 'text',
        text_content: message.body || '',
        filename: message._data?.filename || null,
        timestamp: message.timestamp || null,
        status: message.ack ?? null,
        is_forwarded: message.isForwarded || false,
        location_latitude: message.location?.latitude || null,
        location_longitude: message.location?.longitude || null,
        contact_name: message.contact?.name || null,
        contact_phone_number: message.contact?.number || null,
        is_read: message.isRead || false,
        is_starred: message.isStarred || false,
        from_me: message.fromMe,
        is_changed: false,
        is_deleted: false,
        replied_message_id: message._data?.quotedStanzaID || null
    };
    
    if (['vcard', 'multi_vcard'].includes(message.type) && Array.isArray(message.vCards)) {
        try {
            const parsed = message.vCards.map(vcard => {
                const lines = vcard.split(/\r?\n/);
                const nameLine = lines.find(line => line.startsWith('FN:')) || '';
                const phoneLine = lines.find(line => line.includes('TEL:')) || '';
                const name = nameLine.replace('FN:', '').trim();
                const phone = phoneLine.split(':')[1]?.trim() || '';
                return `${name}\n${phone}`;
            });
            data.text_content = parsed.join('\n');
            data.message_type = "text"
        } catch (err) {
            console.error("Ошибка разбора vCards:", err);
        }
    }

    if (message.hasMedia) {
        try {
            const media = await message.downloadMedia();
            if (media) {
                data.media_url = `data:${media.mimetype};base64,${media.data}`;
                data.media_file_size = Buffer.from(media.data, 'base64').length;
                data.media_thumbnail_url = media.filename || null;
                data.filename = media.filename || null;
            }
        } catch (err) {
            console.error('Ошибка загрузки медиа:', err);
        }
    }

    return data;
}

module.exports = {
    prepareMessageData
};
