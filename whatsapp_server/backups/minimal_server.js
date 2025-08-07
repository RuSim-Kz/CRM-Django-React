const WebSocket = require('ws');

const wss = new WebSocket.Server({ port: 8080 });

console.log('Minimal WebSocket server started on port 8080');

wss.on('error', (error) => {
    console.error('Minimal Server Error (wss):', error);
});

wss.on('upgrade', (request, socket, head) => {
    console.log('Minimal Server: HTTP Upgrade attempt:', {
        method: request.method,
        url: request.url,
        headers: request.headers,
        remoteAddress: request.socket.remoteAddress,
    });
});

wss.on('connection', function connection(ws, req) {
    const clientIp = req.socket.remoteAddress || (req.headers['x-forwarded-for'] ? req.headers['x-forwarded-for'].split(',').shift() : null);
    console.log(`Minimal Server: Client connected from IP: ${clientIp}, URL: ${req.url}`);

    ws.on('message', function incoming(message) {
        console.log('Minimal Server: received: %s', message);
        ws.send(`Minimal Server echoes: ${message}`);
    });

    ws.on('error', (error) => {
        console.error(`Minimal Server: WebSocket error for client ${clientIp}:`, error);
    });

    ws.on('close', () => {
        console.log(`Minimal Server: Client ${clientIp} disconnected.`);
    });

    ws.send('Minimal Server: You are connected!');
});