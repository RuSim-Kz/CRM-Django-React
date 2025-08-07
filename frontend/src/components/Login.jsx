// Login.jsx
import { Form, Input, Button, Card, message, Select, Spin } from 'antd';
import { LockOutlined } from '@ant-design/icons';
import styled from '@emotion/styled';
import { useEffect, useState } from 'react';
import config from "../config";

const { Option } = Select;

const LoginContainer = styled.div`
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100vh;
  background-color: #f0f2f5;
`;

const StyledCard = styled(Card)`
  width: 400px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
`;

const Login = ({ onLogin }) => {
  const [users, setUsers] = useState([]);
  const [loadingUsers, setLoadingUsers] = useState(true);

  useEffect(() => {
    let triedNoSlash = false;
    const fetchUsers = (url) => {
      console.log('[Login] fetchUsers url:', url);
      fetch(url, {
        method: 'GET',
        headers: {
          'Accept': 'application/json',
        }
      })
        .then(res => {
          console.log('[Login] fetchUsers response:', res);
          if (res.status === 301 || res.status === 308) {
            if (!triedNoSlash && url.endsWith('/')) {
              triedNoSlash = true;
              console.warn('[Login] 301/308 redirect, trying without slash:', url.slice(0, -1));
              return fetchUsers(url.slice(0, -1));
            }
            throw new Error('Redirect loop');
          }
          if (!res.ok) {
            console.error('[Login] fetchUsers not ok:', res.status, res.statusText);
            res.text().then(text => {
              console.error('[Login] fetchUsers error body:', text);
            });
            throw new Error(`HTTP error! status: ${res.status}`);
          }
          // Логируем все заголовки
          for (let [key, value] of res.headers.entries()) {
            console.log(`[Login] fetchUsers header: ${key}: ${value}`);
          }
          return res.json().then(data => {
            console.log('[Login] fetchUsers json data:', data);
            return data;
          }).catch(jsonErr => {
            console.error('[Login] fetchUsers json parse error:', jsonErr);
            throw jsonErr;
          });
        })
        .then(data => {
          setUsers(data);
          setLoadingUsers(false);
        })
        .catch(err => {
          console.error('[Login] fetchUsers catch:', err);
          if (!triedNoSlash && url.endsWith('/')) {
            triedNoSlash = true;
            console.warn('[Login] catch, trying without slash:', url.slice(0, -1));
            fetchUsers(url.slice(0, -1));
          } else {
            message.error("Ошибка загрузки пользователей: " + err.message);
            setLoadingUsers(false);
          }
        });
    };
    fetchUsers(`${config.API_URL}/auth/users/`);
  }, []);

  const onFinish = async (values) => {
    try {
      console.log('Attempting login to:', `${config.API_URL}/auth/login/`);
      const response = await fetch(`${config.API_URL}/auth/login/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(values),
      });

      console.log('Login response status:', response.status);
      
      if (response.ok) {
        const data = await response.json();
        localStorage.setItem('token', data.token);
        localStorage.setItem('user', JSON.stringify(data.user));
        message.success('Успешный вход!');
        onLogin({ ...data.user, token: data.token });
      } else {
        const errorText = await response.text();
        console.error('Login failed:', response.status, errorText);
        message.error(`Ошибка входа: ${response.status} - ${errorText}`);
      }
    } catch (error) {
      console.error('Login error:', error);
      message.error('Ошибка при входе: ' + error.message);
    }
  };

  return (
    <LoginContainer>
      <StyledCard title="Вход в систему">
        <Form name="login" onFinish={onFinish} layout="vertical" autoComplete="off">
          <Form.Item
            name="username"
            rules={[{ required: true, message: 'Выберите пользователя!' }]}
          >
            {loadingUsers ? (
              <Spin />
            ) : (
              <Select
                placeholder="Выберите пользователя"
                size="large"
                showSearch={false}
                optionFilterProp="children"
                filterOption={(input, option) =>
                  option.children.toLowerCase().includes(input.toLowerCase())
                }
              >
                {users.map(user => (
                  <Option key={user.username} value={user.username}>
                    {[user.lastname, user.firstname, user.middlename]
                      .filter(Boolean)
                      .join(' ')}
                  </Option>
                ))}
              </Select>
            )}
          </Form.Item>

          <Form.Item
            name="password"
            rules={[{ required: true, message: 'Пожалуйста, введите пароль!' }]}
          >
            <Input.Password
              prefix={<LockOutlined />}
              placeholder="Пароль"
              size="large"
            />
          </Form.Item>

          <Form.Item>
            <Button type="primary" htmlType="submit" block size="large">
              Войти
            </Button>
          </Form.Item>
        </Form>
      </StyledCard>
    </LoginContainer>
  );
};

export default Login;
