// Standalone VK Long Poll Bot for CRM
// Требует: npm install axios vk-io

const { VK } = require('vk-io');
const axios = require('axios');
const fs = require('fs');
const path = require('path');

// Получаем параметры из переменных окружения (или параметров запуска)
const GROUP_ID = process.env.GROUP_ID;
const ACCESS_TOKEN = process.env.ACCESS_TOKEN;
const CRM_URL = process.env.CRM_URL || 'http://localhost:8000/api/vk/standalone/';

// Получаем путь к logs в том же уровне, что и этот файл
const LOG_DIR = path.resolve(__dirname, 'logs');
if (!fs.existsSync(LOG_DIR)) {
    fs.mkdirSync(LOG_DIR, { recursive: true });
}
const LOG_FILE = path.join(LOG_DIR, `vk_longpoll_${GROUP_ID}.log`);

function logToFile(...args) {
    const msg = args.map(a => (typeof a === 'string' ? a : JSON.stringify(a))).join(' ');
    try {
        fs.appendFileSync(LOG_FILE, `[${new Date().toISOString()}] ${msg}\n`);
    } catch (e) {
        console.error('Ошибка записи в лог-файл:', e);
    }
}

function log(...args) {
    console.log(...args);
    logToFile(...args);
}

function logError(...args) {
    console.error(...args);
    logToFile('ERROR:', ...args);
}

if (!GROUP_ID || !ACCESS_TOKEN) {
    logError('GROUP_ID или ACCESS_TOKEN не указаны!');
    process.exit(1);
}

log('VK LongPoll Bot Configuration:');
log(`GROUP_ID: ${GROUP_ID}`);
log(`ACCESS_TOKEN: ${ACCESS_TOKEN ? ACCESS_TOKEN.substring(0, 20) + '...' + ACCESS_TOKEN.substring(ACCESS_TOKEN.length - 10) : 'NOT SET'}`);
log(`CRM_URL: ${CRM_URL}`);

if (!ACCESS_TOKEN || ACCESS_TOKEN === 'NOT_SET') {
    logError('ACCESS_TOKEN не установлен!');
    process.exit(1);
}

const vk = new VK({
    token: ACCESS_TOKEN,
    pollingGroupId: GROUP_ID,
});

vk.updates.on('message_new', async (context) => {
    try {
        const msg = context.message;
        const payload = {
            user_id: msg.from_id,
            group_id: GROUP_ID,
            text: msg.text || '',
            vk_message_id: msg.id,
            sender_id: msg.from_id,
            date: msg.date,
            attachments: msg.attachments || [],
        };
        // Выводим полученное сообщение в лог и консоль
        log('Получено новое сообщение из VK:', payload);
        await axios.post(CRM_URL, payload);
        log('Отправлено в CRM:', payload);
    } catch (err) {
        logError('Ошибка отправки в CRM:', err.message);
    }
});

// Обработка ошибок
vk.updates.on('error', (error) => {
    logError('VK Updates Error:', error);
});

// Обработка переподключения
vk.updates.on('reconnect', () => {
    log('VK LongPoll переподключение...');
});

vk.updates.start().then(() => {
    log('VK Long Poll бот запущен!');
    log(`Группа: ${GROUP_ID}`);
    log(`CRM URL: ${CRM_URL}`);
    log('LongPoll started');
    log('LOG_FILE:', LOG_FILE);
}).catch((error) => {
    logError('Ошибка запуска VK LongPoll бота:', error);
    process.exit(1);
});

// Graceful shutdown
process.on('SIGINT', () => {
    log('Получен сигнал SIGINT, завершение работы...');
    vk.updates.stop().then(() => {
        log('VK LongPoll бот остановлен');
        process.exit(0);
    });
});

process.on('SIGTERM', () => {
    log('Получен сигнал SIGTERM, завершение работы...');
    vk.updates.stop().then(() => {
        log('VK LongPoll бот остановлен');
        process.exit(0);
    });
}); 