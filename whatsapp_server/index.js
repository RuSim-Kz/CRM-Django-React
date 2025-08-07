const initHTTP = require('./services/httpServer');
const { initWebSocketServer } = require('./services/wsServer');
const { initDjangoWS } = require('./services/djangoWS');
const { restoreSessions } = require('./services/clientManager');
const { setupShutdownHandlers } = require('./services/shutdown');

initHTTP();
initWebSocketServer();
initDjangoWS();
restoreSessions();
setupShutdownHandlers();
