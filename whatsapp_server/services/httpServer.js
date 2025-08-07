const http = require('http');
const config = require('../config');
const { handleGenerateQR } = require('./clientActions');
const { clients } = require('./state'); 

function initHTTP() {
    const server = http.createServer(async (req, res) => {
        if (req.method === 'POST' && req.url === '/generate-qr') {
            let body = '';
            req.on('data', chunk => (body += chunk.toString()));
            req.on('end', () => {
                try {
                    const data = JSON.parse(body);
                    if (!data.phone_number) return sendError(res, 'Не указан номер телефона');
                    console.log(`HTTP запрос на генерацию QR-кода для ${data.phone_number}`);
                    handleGenerateQR(data.phone_number);
                    sendSuccess(res, 'Запрос на генерацию QR-кода обрабатывается');
                } catch (err) {
                    sendError(res, 'Неверный формат запроса');
                }
            });
            return;
        }

        if (req.method === 'POST' && req.url === '/check-registered') {
            let body = '';
            req.on('data', chunk => (body += chunk.toString()));
            req.on('end', async () => {
                try {
                    const data = JSON.parse(body);
                    console.log(data)
                    const { client_id, phone_number } = data;

                    if (!client_id || !phone_number) return sendError(res, 'client_id и phone_number обязательны');

                    const clientData = clients.get(client_id);
                    if (!clientData?.client) return sendError(res, 'Клиент не подключен');

                    const jid = phone_number.replace(/\D/g, '') + '@c.us';
                    const isRegistered = await clientData.client.isRegisteredUser(jid);

                    sendSuccess(res, `Пользователь ${isRegistered ? 'зарегистрирован' : 'не зарегистрирован'} в WhatsApp`, { isRegistered });
                } catch (err) {
                    console.error('Ошибка проверки номера:', err);
                    sendError(res, 'Ошибка при проверке номера');
                }
            });
            return; 
        }
        res.writeHead(404);
        res.end();
    });

    server.listen(config.HTTP_PORT, () => {
        console.log(`HTTP сервер запущен на порту ${config.HTTP_PORT}`);
    });
}

function sendError(res, message) {
    res.writeHead(400, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ success: false, error: message }));
}

function sendSuccess(res, message, data = {}) {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ success: true, message, ...data }));
}

module.exports = initHTTP;
