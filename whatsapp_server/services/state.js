const clients = new Map();
const messageQueue = new Map();
let djangoConnection = null;

function djangoWSConnection() {
    return djangoConnection;
}

function setDjangoWSConnection(conn) {
    djangoConnection = conn;
}

function sendToDjangoQueue(data) {
    if (!messageQueue.has(data.clientId)) {
        messageQueue.set(data.clientId, []);
    }
    messageQueue.get(data.clientId).push(data);
}

function flushMessageQueue() {
    for (const [clientId, messages] of messageQueue.entries()) {
        while (messages.length > 0) {
            const conn = djangoWSConnection();
            if (conn && conn.readyState === 1) {
                conn.send(JSON.stringify(messages.shift()));
            } else {
                break;
            }
        }
    }
}

module.exports = {
    clients,
    djangoWSConnection,
    setDjangoWSConnection,
    sendToDjangoQueue,
    flushMessageQueue
};
