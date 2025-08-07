// Тестовый скрипт для проверки API
const API_URL = 'https://crm.skautoclub.ru';

async function testAPI() {
    console.log('Testing API endpoints...');
    
    // Тест 1: Проверка доступности сервера
    try {
        const response = await fetch(`${API_URL}/auth/users/`);
        console.log('Users endpoint status:', response.status);
        if (response.ok) {
            const users = await response.json();
            console.log('Users loaded:', users.length);
        } else {
            console.error('Users endpoint failed:', response.statusText);
        }
    } catch (error) {
        console.error('Users endpoint error:', error);
    }
    
    // Тест 2: Проверка verify endpoint без токена
    try {
        const response = await fetch(`${API_URL}/auth/verify/`);
        console.log('Verify endpoint status (no token):', response.status);
    } catch (error) {
        console.error('Verify endpoint error:', error);
    }
    
    // Тест 3: Проверка verify endpoint с неверным токеном
    try {
        const response = await fetch(`${API_URL}/auth/verify/`, {
            headers: { 'Authorization': 'Bearer invalid_token' }
        });
        console.log('Verify endpoint status (invalid token):', response.status);
    } catch (error) {
        console.error('Verify endpoint error:', error);
    }
}

testAPI(); 