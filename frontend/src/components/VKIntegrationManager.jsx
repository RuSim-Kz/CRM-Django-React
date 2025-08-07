import React, { useState, useEffect } from 'react';
import { Box, Button, TextField, Typography, Card, CardContent, Alert, CircularProgress, Dialog, DialogTitle, DialogContent, DialogActions } from '@mui/material';
import { Add as AddIcon, PlayArrow as PlayIcon, CheckCircle as CheckIcon, Error as ErrorIcon } from '@mui/icons-material';

const VKIntegrationManager = () => {
    const [integrations, setIntegrations] = useState([]);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState(null);
    const [success, setSuccess] = useState(null);
    const [openDialog, setOpenDialog] = useState(false);
    const [newIntegration, setNewIntegration] = useState({
        group_id: '',
        access_token: ''
    });
    const [testing, setTesting] = useState({});

    const token = localStorage.getItem('token');
    const config = {
        API_URL: process.env.REACT_APP_API_URL || 'http://localhost:8000/messaging/api'
    };

    useEffect(() => {
        fetchIntegrations();
    }, []);

    const fetchIntegrations = async () => {
        setLoading(true);
        try {
            const response = await fetch(`${config.API_URL}/vk/integrations/`, {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            if (response.ok) {
                const data = await response.json();
                setIntegrations(data);
            } else {
                setError('Ошибка загрузки интеграций');
            }
        } catch (err) {
            setError('Ошибка сети');
        } finally {
            setLoading(false);
        }
    };

    const createIntegration = async () => {
        try {
            const response = await fetch(`${config.API_URL}/vk/integrations/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}`
                },
                body: JSON.stringify(newIntegration)
            });
            
            if (response.ok) {
                const data = await response.json();
                setSuccess('VK интеграция успешно создана');
                setOpenDialog(false);
                setNewIntegration({ group_id: '', access_token: '' });
                fetchIntegrations();
            } else {
                const errorData = await response.json();
                setError(errorData.error || 'Ошибка создания интеграции');
            }
        } catch (err) {
            setError('Ошибка сети');
        }
    };

    const testIntegration = async (integrationId) => {
        setTesting(prev => ({ ...prev, [integrationId]: true }));
        try {
            const response = await fetch(`${config.API_URL}/vk/integrations/${integrationId}/test/`, {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                if (data.success) {
                    setSuccess(`Токен валиден! Группа: ${data.group_name}`);
                } else {
                    setError(`Ошибка токена: ${data.error}`);
                }
            } else {
                setError('Ошибка проверки токена');
            }
        } catch (err) {
            setError('Ошибка сети');
        } finally {
            setTesting(prev => ({ ...prev, [integrationId]: false }));
        }
    };

    const startBot = async (integrationId) => {
        try {
            const response = await fetch(`${config.API_URL}/vk/integrations/${integrationId}/start_bot/`, {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                setSuccess(`Бот запущен! PID: ${data.pid}`);
            } else {
                const errorData = await response.json();
                setError(errorData.error || 'Ошибка запуска бота');
            }
        } catch (err) {
            setError('Ошибка сети');
        }
    };

    const deleteIntegration = async (integrationId) => {
        if (!window.confirm('Вы уверены, что хотите удалить эту интеграцию?')) {
            return;
        }
        
        try {
            const response = await fetch(`${config.API_URL}/vk/integrations/${integrationId}/`, {
                method: 'DELETE',
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });
            
            if (response.ok) {
                setSuccess('Интеграция удалена');
                fetchIntegrations();
            } else {
                setError('Ошибка удаления интеграции');
            }
        } catch (err) {
            setError('Ошибка сети');
        }
    };

    return (
        <Box sx={{ p: 3 }}>
            <Typography variant="h4" gutterBottom>
                Управление VK интеграциями
            </Typography>

            {error && (
                <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError(null)}>
                    {error}
                </Alert>
            )}

            {success && (
                <Alert severity="success" sx={{ mb: 2 }} onClose={() => setSuccess(null)}>
                    {success}
                </Alert>
            )}

            <Button
                variant="contained"
                startIcon={<AddIcon />}
                onClick={() => setOpenDialog(true)}
                sx={{ mb: 3 }}
            >
                Добавить VK интеграцию
            </Button>

            {loading ? (
                <Box display="flex" justifyContent="center">
                    <CircularProgress />
                </Box>
            ) : (
                <Box>
                    {integrations.length === 0 ? (
                        <Typography variant="body1" color="text.secondary">
                            Нет добавленных VK интеграций
                        </Typography>
                    ) : (
                        integrations.map((integration) => (
                            <Card key={integration.id} sx={{ mb: 2 }}>
                                <CardContent>
                                    <Box display="flex" justifyContent="space-between" alignItems="center">
                                        <Box>
                                            <Typography variant="h6">
                                                Группа ID: {integration.group_id}
                                            </Typography>
                                            <Typography variant="body2" color="text.secondary">
                                                Токен: {integration.access_token}
                                            </Typography>
                                            <Typography variant="body2" color="text.secondary">
                                                Код подтверждения: {integration.confirmation_code}
                                            </Typography>
                                            <Typography variant="body2" color="text.secondary">
                                                Создано: {new Date(integration.created_at).toLocaleString()}
                                            </Typography>
                                        </Box>
                                        <Box>
                                            <Button
                                                variant="outlined"
                                                startIcon={testing[integration.id] ? <CircularProgress size={16} /> : <CheckIcon />}
                                                onClick={() => testIntegration(integration.id)}
                                                disabled={testing[integration.id]}
                                                sx={{ mr: 1 }}
                                            >
                                                Проверить
                                            </Button>
                                            <Button
                                                variant="outlined"
                                                startIcon={<PlayIcon />}
                                                onClick={() => startBot(integration.id)}
                                                sx={{ mr: 1 }}
                                            >
                                                Запустить бота
                                            </Button>
                                            <Button
                                                variant="outlined"
                                                color="error"
                                                onClick={() => deleteIntegration(integration.id)}
                                            >
                                                Удалить
                                            </Button>
                                        </Box>
                                    </Box>
                                </CardContent>
                            </Card>
                        ))
                    )}
                </Box>
            )}

            <Dialog open={openDialog} onClose={() => setOpenDialog(false)} maxWidth="sm" fullWidth>
                <DialogTitle>Добавить VK интеграцию</DialogTitle>
                <DialogContent>
                    <TextField
                        fullWidth
                        label="ID группы VK"
                        value={newIntegration.group_id}
                        onChange={(e) => setNewIntegration(prev => ({ ...prev, group_id: e.target.value }))}
                        margin="normal"
                        helperText="ID группы в VK (например: 123456789)"
                    />
                    <TextField
                        fullWidth
                        label="Access Token"
                        value={newIntegration.access_token}
                        onChange={(e) => setNewIntegration(prev => ({ ...prev, access_token: e.target.value }))}
                        margin="normal"
                        multiline
                        rows={3}
                        helperText="Access Token группы VK (vk1.a.xxx...)"
                    />
                </DialogContent>
                <DialogActions>
                    <Button onClick={() => setOpenDialog(false)}>Отмена</Button>
                    <Button 
                        onClick={createIntegration}
                        variant="contained"
                        disabled={!newIntegration.group_id || !newIntegration.access_token}
                    >
                        Создать
                    </Button>
                </DialogActions>
            </Dialog>
        </Box>
    );
};

export default VKIntegrationManager; 