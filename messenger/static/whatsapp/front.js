const chatList = document.getElementById('chat-list');
const messageList = document.getElementById('message-list');

let lastMessageId = 0;
let activeChatId = null;
let activeAccountId = null; 
let isUserScrolledUp = false;
let isUpdating = false;
let isMediaPlaying = false;
let groupedMessages = []; 
let attachedFiles = [];
const chatStates = new Map();

function createChatElement(chat) {
    const element = document.createElement('div');
    element.className = 'chat-item';
    element.dataset.chatId = chat.chat_id;
    element.dataset.accountId = chat.account_phone_number;
    element.innerHTML = `
        <div class="chat-header">
            <span class="chat-title">${chat.chat_name}</span>
            <span class="account-name">(${chat.account_name})</span>
        </div>
        <div class="chat-preview">
            <span class="last-message">${chat.last_message || 'Нет сообщений'}</span>
            <span class="message-time">${formatTimeChats(chat.last_message_time)}</span>
        </div>
    `;
    return element;
}

function formatDate(isoString) {
    const date = new Date(isoString);
    const today = new Date();
    const yesterday = new Date(today);
    yesterday.setDate(yesterday.getDate() - 1);

    const options = { day: '2-digit', month: '2-digit', year: 'numeric' };
    const dateString = date.toLocaleDateString('ru-RU', options);
    
    if (date.toDateString() === today.toDateString()) return "Сегодня";
    if (date.toDateString() === yesterday.toDateString()) return "Вчера";
    
    return dateString;
}

function createMessageElement(msg) {
    const element = document.createElement('div');
    element.className = `message ${msg.is_sent ? 'sent' : 'received'}`;
    element.dataset.messageId = msg.id;
    element.dataset.isDeleted = msg.is_deleted;
    element.dataset.isChanged = msg.is_changed;
    let mediaHTML = '';
    let mediaType = null; // Объявляем переменную здесь

    if (msg.media) {
        const mimeType = msg.media.split(':')[1].split(';')[0];
        mediaType = mimeType.split('/')[0]; // Присваиваем значение
        const subType = mimeType.split('/')[1];
        
        let mediaElement;
        switch(mediaType) {
            case 'audio':
                mediaElement = `<audio src="${msg.media}" controls = "True" ></audio>`;
                break;
            case 'image':
                mediaElement = `<img src="${msg.media}" class="media-content">`;
                break;
            case 'video':
                mediaElement = `<video controls playsinline src="${msg.media}" class="media-content"></video>`;
                break;
            default:
                mediaElement = `
                <a href="${msg.media}" download="${msg.filename}" class="file-card">
                    <div class="file-header">
                        <div class="file-meta">
                            <span class="file-name">${msg.filename}</span>
                            <span class="file-size">${formatFileSize(msg.media_file_size)}</span>
                        </div>
                    </div>
                </a>`;
        }

        mediaHTML = `<div class="media-container">${mediaElement}</div>`;
    }
    element.innerHTML = `
        <div class="message-content">
            ${mediaHTML}
            ${(msg.text_content && (!msg.media || msg.text_content !== msg.filename)) ? 
                `<div class="message-text">${msg.text_content}</div>` : ''}
            <div class="message-info">
                <span class="timestamp">${formatTimeMessages(msg.timestamp)}</span>
                ${msg.is_deleted 
                    ? '<span class="message-status deleted">Удалено</span>' 
                    : (msg.is_changed ? '<span class="message-status edited">Изменено</span>' : '')
                }
            </div>
        </div>
    `;
    return element;
}

function formatDuration(seconds) {
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = Math.floor(seconds % 60);
    return `${minutes}:${remainingSeconds.toString().padStart(2, '0')}`;
}

function formatFileSize(bytes) {
    if (!bytes) return '';
    const units = ['B', 'KB', 'MB', 'GB'];
    let size = bytes;
    let unitIndex = 0;
    while (size >= 1024 && unitIndex < units.length - 1) {
        size /= 1024;
        unitIndex++;
    }
    return `${size.toFixed(1)} ${units[unitIndex]}`;
}

// Функция для создания разделителя даты
function createDateSeparator(isoString) {
    const separator = document.createElement('div');
    separator.className = 'date-separator';
    separator.innerHTML = `
        <div class="separator-line"></div>
        <span class="separator-text">${formatDate(isoString)}</span>
        <div class="separator-line"></div>
    `;
    return separator;
}

// Обновим функцию formatTime (убираем дату)
function formatTimeMessages(isoString) {
    const date = new Date(isoString);
    const hours = String(date.getHours()).padStart(2, '0');
    const minutes = String(date.getMinutes()).padStart(2, '0');
    return `${hours}:${minutes}`;
}

// Обновленная функция formatTime
function formatTimeChats(isoString) {
    const date = new Date(isoString);
    const today = new Date();
    
    const formatTwoDigits = (num) => num.toString().padStart(2, '0');
    
    const isToday = date.toDateString() === today.toDateString();
    const timeString = `${formatTwoDigits(date.getHours())}:${formatTwoDigits(date.getMinutes())}`;
    
    if (isToday) {
        return `сегодня ${timeString}`;
    } else {
        return `${formatTwoDigits(date.getDate())}.${formatTwoDigits(date.getMonth() + 1)} ${timeString}`;
    }
}

function saveMediaState() {
    const states = new Map();
    document.querySelectorAll('video, audio').forEach(media => {
        states.set(media.closest('.message').dataset.messageId, {
            currentTime: media.currentTime,
            paused: media.paused,
            volume: media.volume,
            type: media.tagName.toLowerCase()
        });
    });
    return states;
}

function restoreMediaState(states) {
    states.forEach((state, messageId) => {
        const media = document.querySelector(`[data-message-id="${messageId}"] ${state.type}`);
        if (media) {
            media.currentTime = state.currentTime;
            media.volume = state.volume;
            
            // Разделяем обработку play/pause
            if (state.paused) {
                media.pause(); // pause() не возвращает Promise
            } else {
                // play() возвращает Promise, добавляем обработку ошибок
                media.play().catch((e) => {
                    console.error('Playback failed:', e);
                    media.pause();
                });
            }
        }
    });
}

async function updateChats() {
    try {
        const response = await fetch('/whatsapp/api/chats/');
        const chats = await response.json();
        
        // Фильтруем чаты без сообщений
        const filteredChats = chats.filter(chat => chat.last_message);
        
        // Полностью перерисовываем список
        chatList.innerHTML = '';
        
        filteredChats.forEach(chat => {
            const chatElement = createChatElement(chat);
            chatList.appendChild(chatElement);
        });
        
    } catch (error) {
        console.error('Error updating chats:', error);
    }
}

async function updateMessages() {
    if (!activeChatId) return;

    try {
        const prevScrollHeight = messageList.scrollHeight;
        const response = await fetch(
            `/whatsapp/api/chats/${activeAccountId}/${activeChatId}/messages/?last_id=${lastMessageId}`
        );
        const data = await response.json();
        
        const mediaStates = saveMediaState();
        let hasNewMessages = false;
        let currentDate = null;
        let maxMessageId = lastMessageId;
        let groupedMessages = []; // Добавляем объявление переменной

        // Получаем существующие даты
        const existingDates = new Set();
        const existingSeparators = messageList.querySelectorAll('.date-separator');
        existingSeparators.forEach(separator => {
            existingDates.add(separator.querySelector('.separator-text').textContent);
        });

        // Обрабатываем все полученные сообщения
        data.messages.forEach(msg => {
            // Обновляем максимальный ID
            if (msg.id > maxMessageId) maxMessageId = msg.id;

            const existingElement = messageList.querySelector(`[data-message-id="${msg.id}"]`);
            
            if (existingElement) {
                // Конвертируем dataset значения в boolean
                const currentIsDeleted = existingElement.dataset.isDeleted === 'true';
                const currentIsChanged = existingElement.dataset.isChanged === 'true';
                
                // Проверяем изменения
                if (currentIsDeleted !== msg.is_deleted || currentIsChanged !== msg.is_changed) {
                    const newElement = createMessageElement(msg);
                    existingElement.replaceWith(newElement);
                }
            } 
            else if (msg.id > lastMessageId) {
                // Добавляем новое сообщение
                const messageDate = formatDate(msg.timestamp);
                
                if (messageDate !== currentDate && !existingDates.has(messageDate)) {
                    groupedMessages.push(createDateSeparator(msg.timestamp));
                    currentDate = messageDate;
                    existingDates.add(messageDate);
                }
                
                groupedMessages.push(createMessageElement(msg));
                hasNewMessages = true;
            }
        });

        // Обновляем lastMessageId
        lastMessageId = maxMessageId;

        if (groupedMessages.length > 0) {
            messageList.append(...groupedMessages);
        }

        restoreMediaState(mediaStates);

        if (hasNewMessages) {
            if (!isUserScrolledUp) {
                messageList.scrollTo({
                    top: messageList.scrollHeight,
                    behavior: 'smooth'
                });
            } else {
                const newScrollHeight = messageList.scrollHeight;
                messageList.scrollTop += newScrollHeight - prevScrollHeight;
            }
        }
    } catch (error) {
        console.error('Error updating messages:', error);
    }
}

document.getElementById('message-input').addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        document.getElementById('send-message').click();
    }
});

// Новая функция чтения файлов
function readFileAsBase64(file) {
    return new Promise((resolve, reject) => {
        if (!(file instanceof Blob)) {
            reject(new Error('Некорректный тип файла'));
            return;
        }

        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.split(',')[1]);
        reader.onerror = (error) => reject(error);
        reader.readAsDataURL(file);
    });
}

function updateAttachmentsUI() {
    const bar = document.getElementById('attachments-bar');
    const previews = document.getElementById('attachments-previews');

    previews.innerHTML = '';
    
    if (attachedFiles.length > 0) {
        bar.style.display = 'flex';
        
        attachedFiles.forEach((file, index) => {
            const preview = document.createElement('div');
            preview.className = 'attachment-preview';
            
            if (file.type.startsWith('image/')) {
                preview.innerHTML = `
                    <img src="${URL.createObjectURL(file)}" class="preview-image">
                    <button class="remove-attachment" data-index="${index}"></button>
                `;
            } else {
                const fileType = file.type.split('/')[0];
                preview.innerHTML = `
                    <div class="file-preview" data-file-type="${fileType}">
                        <div class="file-type-icon"></div>
                        <div class="file-meta">
                            <span class="file-name">${file.name}</span>
                            <span class="file-size">${formatFileSize(file.size)}</span>
                        </div>
                        <button class="remove-attachment" data-index="${index}"></button>
                    </div>
                `;
            }
            
            previews.appendChild(preview);
        });
    } else {
        bar.style.display = 'none';
    }
}

async function sendMediaFile(file) {
    if (!(file instanceof Blob)) return;

    const reader = new FileReader();
    reader.onloadend = async () => {
        const base64Data = reader.result.split(',')[1];
        
        const ws = new WebSocket('wss://' + window.location.host + '/ws/whatsapp/');
        ws.onopen = () => {
            ws.send(JSON.stringify({
                action: "send_message",
                clientId: activeAccountId,
                chatId: activeChatId,
                media: {
                    data: base64Data,
                    mimeType: file.type,
                    filename: file.name
                }
            }));
        };
    };
    reader.readAsDataURL(file);
}

// Функция для мгновенного отображения сообщения
function addLocalMessage(msg) {
    const messageElement = createMessageElement({
        id: 'temp-' + Date.now(),
        text_content: '',
        media: msg.media,
        from_me: true,
        timestamp: new Date(msg.timestamp * 1000).toISOString(),
        status: 3
    });
    
    // Проверка на необходимость добавления разделителя даты
    const lastChild = messageList.lastElementChild;
    const lastDate = lastChild?.classList?.contains('date-separator') 
        ? lastChild.querySelector('.separator-text').textContent
        : null;
    
    const currentDate = formatDate(new Date().toISOString());
    if (lastDate !== currentDate) {
        messageList.appendChild(createDateSeparator(new Date().toISOString()));
    }
    messageList.appendChild(messageElement);
    messageList.scrollTo({ top: messageList.scrollHeight, behavior: 'smooth' });
}

// Обновленный обработчик отправки
document.getElementById('send-message').addEventListener('click', async () => {
    const input = document.getElementById('message-input');
    const text = input.value.trim();
    
    if (!activeChatId || !activeAccountId) {
        alert('Выберите чат перед отправкой');
        return;
    }

    if (!text && attachedFiles.length === 0) {
        alert('Введите сообщение или прикрепите файл');
        return;
    }

    try {
        const ws = new WebSocket('wss://' + window.location.host + '/ws/whatsapp/');
        
        // Конвертируем File объекты в base64
        const media = await Promise.all(attachedFiles.map(async (file) => {
            return {
                mimeType: file.type,
                data: await readFileAsBase64(file),
                filename: file.name
            };
        }));

        ws.onopen = () => {
            ws.send(JSON.stringify({
                action: "send_message",
                clientId: activeAccountId,
                chatId: activeChatId,
                text: text,
                media: media
            }));
        };

        ws.onmessage = (event) => {
            const response = JSON.parse(event.data);
            if (response.status === 'success') {
                input.value = '';
                attachedFiles = [];
                updateAttachmentsUI();
                updateMessages();
            }
            ws.close();
        };

    } catch (error) {
        console.error('Ошибка:', error);
        alert('Ошибка при отправке сообщения');
    }
    try {
        // Проверяем все прикрепленные файлы
        for (const file of attachedFiles) {
            if (!(file instanceof Blob)) {
                throw new Error('Некорректный формат файлов');
            }
        }

        const ws = new WebSocket('wss://' + window.location.host + '/ws/whatsapp/');
        
        // Конвертируем File объекты в base64
        const media = await Promise.all(attachedFiles.map(async (file) => {
            return {
                mimeType: file.type,
                data: await readFileAsBase64(file),
                filename: file.name
            };
        }));
    } catch (error) {
        console.error('Ошибка:', error);
        alert(error.message);
    }
});

document.getElementById('attach-file').addEventListener('click', () => {
    document.getElementById('file-input').click();
});

document.getElementById('attachments-bar').addEventListener('click', (e) => {
    if (e.target.classList.contains('remove-attachment')) {
        const index = parseInt(e.target.dataset.index);
        attachedFiles.splice(index, 1);
        updateAttachmentsUI();
    }
});

// Заменим весь обработчик file-input
document.getElementById('file-input').addEventListener('change', async (e) => {
    const files = Array.from(e.target.files);
    attachedFiles.push(...files); // Сохраняем оригинальные File объекты
    updateAttachmentsUI();
    e.target.value = '';
});

document.addEventListener('paste', async (e) => {
    const items = e.clipboardData.items;
    for (const item of items) {
        if (item.kind === 'file' && item.type.startsWith('image/')) {
            e.preventDefault();
            const blob = item.getAsFile();
            if (!blob) return;
            
            attachedFiles.push(blob);
            updateAttachmentsUI();
            return;
        }
    }
});

document.addEventListener('DOMContentLoaded', () => {
    updateChats();
    
    messageList.addEventListener('scroll', () => {
        const threshold = 100;
        isUserScrolledUp = messageList.scrollTop + messageList.clientHeight < messageList.scrollHeight - threshold;
    });

    chatList.addEventListener('click', async (e) => {
        const chatItem = e.target.closest('.chat-item');
        if (chatItem) {
            // Сохраняем текущее состояние
            if (activeChatId) {
                chatStates.set(activeChatId, {
                    draftText: document.getElementById('message-input').value,
                    attachedFiles: [...attachedFiles]
                });
            }
    
            // Восстанавливаем новое состояние
            const newChatId = chatItem.dataset.chatId;
            const savedState = chatStates.get(newChatId);
            
            document.getElementById('message-input').value = savedState?.draftText || '';
            attachedFiles = savedState?.attachedFiles ? [...savedState.attachedFiles] : [];
            updateAttachmentsUI();

            // Получаем данные из dataset
            activeChatId = chatItem.dataset.chatId;
            activeAccountId = chatItem.dataset.accountId;
            
            // Обновляем заголовок чата
            const chatNameElement = document.getElementById('chat-name');
            const chatTitle = chatItem.querySelector('.chat-title').textContent;
            chatNameElement.textContent = chatTitle;
            
            // Показываем поле ввода
            document.querySelector('.message-input').classList.add('active');
            document.getElementById('attachments-bar').style.display = 'flex'; // Показываем при первом выборе

            messageList.innerHTML = '';
            lastMessageId = 0;
            isUserScrolledUp = false; // Сбрасываем флаг скролла
            
            await updateMessages();
            
            // Принудительный скролл вниз после загрузки сообщений
            messageList.scrollTo({
                top: messageList.scrollHeight,
                behavior: 'auto'
            });
            
            document.querySelectorAll('.chat-item').forEach(item => {
                item.classList.remove('active');
            });
            chatItem.classList.add('active');
        }
    });
});

document.addEventListener('play', () => { isMediaPlaying = true }, true);
document.addEventListener('pause', () => { isMediaPlaying = false }, true);

setInterval(async () => {
    if (isUpdating || isMediaPlaying) {
        console.log('Update skipped: isUpdating =', isUpdating, 'isMediaPlaying =', isMediaPlaying);
        return;
    }
    isUpdating = true;
    
    try {
        console.log('Starting update...');
        await Promise.all([updateChats(), updateMessages()]);
    } catch (error) {
        console.error('Update error:', error);
    } finally {
        isUpdating = false;
        console.log('Update finished');
    }
}, 1000); // 2 сек