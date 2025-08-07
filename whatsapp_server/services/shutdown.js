const { clients } = require('./state');

function setupShutdownHandlers() {
    const shutdown = async (signal) => {
        console.log(`\nПолучен сигнал ${signal}. Завершение работы...`);
        const timeout = setTimeout(() => {
            console.error('Принудительное завершение через 10 секунд');
            process.exit(1);
        }, 10000);

        try {
            await Promise.all(
                Array.from(clients.values()).map(async (clientData) => {
                    try {
                        if (clientData.client.pupPage && !clientData.client.pupPage.isClosed()) {
                            await clientData.client.destroy();
                            console.log(`Клиент ${clientData.clientId} отключен`);
                        }
                    } catch (err) {
                        console.error(`Ошибка отключения ${clientData.clientId}:`, err);
                    }
                })
            );
            clearTimeout(timeout);
            console.log('Выход...');
            process.exit(0);
        } catch (err) {
            console.error('Ошибка при завершении работы:', err);
            process.exit(1);
        }
    };

    process.on('SIGINT', shutdown);
    process.on('SIGTERM', shutdown);
}

module.exports = {
    setupShutdownHandlers
};