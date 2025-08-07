document.addEventListener('DOMContentLoaded', function () {
    const qrCodeAlert = document.getElementById('qr-code-alert');

    if (qrCodeAlert) {
        // Получаем номер телефона из data-атрибута
        const phoneNumber = qrCodeAlert.dataset.phoneNumber;

        if (!phoneNumber) {
            console.error("Номер телефона отсутствует в data-атрибуте");
            return;
        }

        // Устанавливаем WebSocket-соединение
        const socket = new WebSocket(`wss://crm.skautoclub.ru/ws/whatsapp/`);

        socket.onopen = function () {
            console.log("WebSocket соединение установлено.");

            // Отправляем номер телефона для генерации QR-кода
            socket.send(JSON.stringify({ action: "generate_qr", phone_number: phoneNumber }));
        };

        socket.onmessage = function (event) {
            const data = JSON.parse(event.data);
        
            if (data.action === "qr_code_generated" && data.phone_number === phoneNumber) {
                const qrData = data.qr_code;
        
                // Проверяем, существует ли модальное окно
                let qrCodeContainer = document.getElementById('qrcode');
        
                if (!qrCodeContainer) {
                    // Создаём новое модальное окно, если его нет
                    const qrCodeModal = document.createElement('div');
                    qrCodeModal.id = 'qr-code-modal'; // Добавляем ID для идентификации
                    qrCodeModal.innerHTML = `
                        <div style="position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0, 0, 0, 0.5); display: flex; justify-content: center; align-items: center; z-index: 1000;">
                            <div style="background: white; padding: 20px; border-radius: 5px; text-align: center; box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);">
                                <h3>QR-код для входа в Whatsapp</h3>
                                <div id="qrcode"></div>
                                <button style="margin-top: 15px; padding: 10px 20px; background: #007bff; color: white; border: none; border-radius: 5px; cursor: pointer;" 
                                    onclick="document.getElementById('qr-code-modal').remove()">Закрыть</button>
                            </div>
                        </div>
                    `;
                    document.body.appendChild(qrCodeModal);
                    qrCodeContainer = document.getElementById('qrcode');
                }
        
                // Очищаем старый QR-код перед генерацией нового
                qrCodeContainer.innerHTML = '';
                new QRCode(qrCodeContainer, {
                    text: qrData,
                    width: 300,
                    height: 300,
                });
        
                console.log("Новый QR-код успешно обновлен.");
            }
        };
        
        

        socket.onerror = function (error) {
            console.error("Ошибка WebSocket:", error);
        };

        socket.onclose = function () {
            console.log("WebSocket соединение закрыто.");
        };
    }
});
