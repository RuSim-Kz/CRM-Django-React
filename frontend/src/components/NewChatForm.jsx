// NewChatForm.jsx
import { useState, useEffect } from 'react';
import {
  Button, Dialog, DialogTitle, DialogContent, DialogActions,
  TextField, MenuItem, Select, InputLabel, FormControl, Typography, Box, CircularProgress
} from '@mui/material';
import config from '../config';

const NewChatForm = ({ users, onSendMessage, open, setOpen }) => {
  const [selectedUserId, setSelectedUserId] = useState('');
  const [phoneNumber, setPhoneNumber] = useState('');
  const [isChecking, setIsChecking] = useState(false);
  const [isRegistered, setIsRegistered] = useState(null);
  const [message, setMessage] = useState('');
  const [templates, setTemplates] = useState([]);

  useEffect(() => {
    if (open) {
      setSelectedUserId('');
      setPhoneNumber('');
      setIsRegistered(null);
      setMessage('');
      fetchTemplates();
    }
  }, [open]);

  const fetchTemplates = async () => {
    const token = localStorage.getItem('token');
    const res = await fetch(`${config.API_URL}/management/templates/`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const data = await res.json();
    setTemplates(data);
  };

  const checkPhone = async () => {
    setIsChecking(true);
    const token = localStorage.getItem('token');
    const res = await fetch(`${config.API_URL}/check-registered`, {
      method: 'POST',
      body: JSON.stringify({ client_id: selectedUserId, phone_number: phoneNumber })
    });
    const data = await res.json();
    setIsChecking(false);
    setIsRegistered(data.isRegistered);
  };
  const handleSend = () => {
    if (!message.trim()) return;
    const jid = phoneNumber.replace(/\D/g, '') + '@c.us';
    onSendMessage({
      client_id: selectedUserId,
      phone_number: phoneNumber,
      text: message.trim(),
      chat_id: jid,
    });
    setOpen(false);
  };

  return (
    <Dialog open={open} onClose={() => setOpen(false)}>
      <DialogTitle>Новый чат</DialogTitle>
      <DialogContent>
        {/* WhatsApp */}
        <FormControl fullWidth sx={{ mt: 1 }}>
          <InputLabel>От имени (WhatsApp)</InputLabel>
          <Select
            value={selectedUserId}
            label="От имени (WhatsApp)"
            onChange={(e) => setSelectedUserId(e.target.value)}
          >
            {users.filter(u => u.platform === 'whatsapp').map(user => (
              <MenuItem key={user.id} value={user.id}>{user.account_name}</MenuItem>
            ))}
          </Select>
        </FormControl>
        {/* VK */}
        <FormControl fullWidth sx={{ mt: 2 }}>
          <InputLabel>От имени (ВКонтакте)</InputLabel>
          <Select
            value={selectedUserId}
            label="От имени (ВКонтакте)"
            onChange={(e) => setSelectedUserId(e.target.value)}
          >
            {users.filter(u => u.platform === 'vk').map(user => (
              <MenuItem key={user.id} value={user.id}>{user.account_name}</MenuItem>
            ))}
          </Select>
        </FormControl>

        <TextField
          fullWidth
          label="Номер телефона"
          value={phoneNumber}
          onChange={(e) => setPhoneNumber(e.target.value)}
          sx={{ mt: 2 }}
        />

        <Button variant="outlined" onClick={checkPhone} disabled={!selectedUserId || !phoneNumber} sx={{ mt: 2 }}>
          Проверить регистрацию
        </Button>

        {isChecking && <CircularProgress size={24} sx={{ mt: 2 }} />}

        {isRegistered === false && (
          <Typography color="error" sx={{ mt: 2 }}>Пользователь не зарегистрирован в WhatsApp</Typography>
        )}

        {isRegistered && (
          <>
            <TextField
              fullWidth
              label="Сообщение"
              multiline
              minRows={3}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              sx={{ mt: 2 }}
            />

            <Box sx={{ mt: 2 }}>
              <Typography variant="subtitle2">Шаблоны:</Typography>
              {templates.map(tpl => (
                <Button key={tpl.id} variant="text" size="small" onClick={() => setMessage(message + tpl.text)}>
                  {tpl.name}
                </Button>
              ))}
            </Box>
          </>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={() => setOpen(false)}>Отмена</Button>
        <Button onClick={handleSend} disabled={!isRegistered || !message.trim()} variant="contained">Отправить</Button>
      </DialogActions>
    </Dialog>
  );
};

export default NewChatForm;
