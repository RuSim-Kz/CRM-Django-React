import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Box, List, ListItem, ListItemText, TextField, Select, MenuItem, CircularProgress } from '@mui/material';
import config from '../config';

const ChatList = ({ ws, onSelectChat, currentChat, onAccountsExtract, onMarkAsRead, onMessagesUpdate, onMessagesCountUpdate, unreadChatIds, onChatsLoaded, userRole }) => {
  const [chats, setChats] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [filterAccount, setFilterAccount] = useState('Все аккаунты');
  const [search, setSearch] = useState('');
  const [accounts, setAccounts] = useState([]);
  const [hasMore, setHasMore] = useState(true);
  const [lastLoadedIndex, setLastLoadedIndex] = useState(0);
  const listRef = useRef(null);
  const loadingRef = useRef(false);
  const wsRef = useRef(ws);
  wsRef.current = ws;

  useEffect(() => {
    if (userRole !== 'admin') return;
    const fetchAllAccounts = async () => {
      try {
        const token = localStorage.getItem('token');
        const [wa, avito, vk] = await Promise.all([
          fetch(`${config.API_URL}/api/whatsapp/accounts/`, { headers: { "Authorization": `Bearer ${token}` } }).then(r => r.json()),
          fetch(`${config.API_URL}/api/avito_accounts/`, { headers: { "Authorization": `Bearer ${token}` } }).then(r => r.json()),
          fetch(`${config.API_URL}/api/vk_integrations/`, { headers: { "Authorization": `Bearer ${token}` } }).then(r => r.json()),
        ]);
        const waOptions = wa.map(acc => `WhatsApp: ${acc.name || acc.phone_number || acc.id || 'Без имени'} [${acc.phone_number || acc.id}]`);
        const avitoOptions = avito.map(acc => `Авито: ${acc.name || 'Без имени'} [${acc.user_id || acc.id}]`);
        const vkOptions = vk.map(acc => `ВКонтакте: ${acc.name || acc.group_id || acc.id || 'Без имени'} [${acc.group_id || acc.id}]`);
        setAccounts(['Все аккаунты', ...waOptions, ...avitoOptions, ...vkOptions]);
        if (onAccountsExtract) onAccountsExtract([...waOptions, ...avitoOptions, ...vkOptions]);
      } catch (e) {
        setAccounts(['Все аккаунты']);
      }
    };
    fetchAllAccounts();
  }, [userRole, onAccountsExtract]);

  useEffect(() => {
    if (!ws) return;
    const handleMessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.event === 'chats_batch_by_index' && Array.isArray(data.chats)) {
          console.log('[WS] Получен батч чатов:', data.chats.length, 'start:', data.start_index, 'end:', data.end_index);
          setChats(prev => {
            const ids = new Set(prev.map(c => c.chat_id || c.id));
            const filtered = data.chats.filter(c => !ids.has(c.chat_id || c.id));
            const result = [...prev, ...filtered];
            console.log('[WS] Текущий размер массива чатов:', result.length);
            return result;
          });
          setIsLoading(false);
          setHasMore(data.chats.length === 50);
          setLastLoadedIndex(data.end_index);
          if (onChatsLoaded) onChatsLoaded(data.chats);
        }
        if (data.event === 'chat_messages' && onMessagesUpdate) {
          onMessagesUpdate(data.chat_id, data.messages);
        }
        if (data.event === 'chat_messages_count' && onMessagesCountUpdate) {
          onMessagesCountUpdate(data.chat_id, data.count);
        }
      } catch (e) {
        console.error('[WS] Ошибка парсинга ws.onmessage:', e);
      }
    };
    ws.addEventListener('message', handleMessage);
    return () => ws.removeEventListener('message', handleMessage);
  }, [ws, onChatsLoaded, onMessagesUpdate, onMessagesCountUpdate]);

  useEffect(() => {
    if (!ws) return;
    setIsLoading(true);
    setChats([]);
    setHasMore(true);
    setLastLoadedIndex(0);
    loadingRef.current = false;
    console.log('[WS] Инициализация, запрашиваю первые 50 чатов');
    ws.send(JSON.stringify({ type: 'get_chats_batch_by_index', start_index: 1, end_index: 50 }));
  }, [ws, userRole]);

  const loadMoreChats = useCallback(() => {
    if (!wsRef.current || isLoading || !hasMore || loadingRef.current) return;
    loadingRef.current = true;
    const newStart = lastLoadedIndex + 1;
    const newEnd = newStart + 49;
    console.log('[WS] Подгружаю чаты: start_index:', newStart, 'end_index:', newEnd, 'chats.length:', chats.length, 'hasMore:', hasMore, 'isLoading:', isLoading);
    wsRef.current.send(JSON.stringify({ type: 'get_chats_batch_by_index', start_index: newStart, end_index: newEnd }));
    setTimeout(() => { loadingRef.current = false; }, 500);
  }, [chats.length, isLoading, hasMore, lastLoadedIndex]);

  useEffect(() => {
    const listElem = listRef.current;
    if (!listElem) return;
    const handleScroll = () => {
      // Подгружаем, если скролл ниже середины (50%)
      if (listElem.scrollTop + listElem.clientHeight >= listElem.scrollHeight * 0.5) {
        loadMoreChats();
      }
    };
    listElem.addEventListener('scroll', handleScroll);
    return () => listElem.removeEventListener('scroll', handleScroll);
  }, [chats.length, isLoading, hasMore, loadMoreChats]);

  const filteredChats = chats.filter(chat => {
    if (filterAccount === 'Все аккаунты') return true;
    if (userRole === 'admin') {
      if (filterAccount.startsWith('WhatsApp')) return chat.platform === 'whatsapp' && filterAccount.includes(chat.account_name || chat.user_id || '');
      if (filterAccount.startsWith('Авито')) return chat.platform === 'avito' && filterAccount.includes(chat.account_name || chat.user_id || '');
      if (filterAccount.startsWith('ВКонтакте')) return chat.platform === 'vk';
      return false;
    }
    return chat.account_name === filterAccount;
  }).filter(chat => {
    return !search || (chat.name && chat.name.toLowerCase().includes(search.toLowerCase()));
  });

  const isUnread = chat => unreadChatIds && unreadChatIds.has && unreadChatIds.has(chat.chat_id || chat.id);

  return (
    <Box sx={{ p: 2 }}>
      <Box sx={{ mb: 2, display: 'flex', gap: 2 }}>
        <Select value={filterAccount} onChange={e => setFilterAccount(e.target.value)} size="small">
          {accounts.map(acc => (
            <MenuItem key={acc} value={acc}>{acc}</MenuItem>
          ))}
        </Select>
        <TextField
          value={search}
          onChange={e => setSearch(e.target.value)}
          size="small"
          placeholder="Поиск по имени"
        />
      </Box>
      {isLoading ? (
        <CircularProgress />
      ) : (
        <Box ref={listRef} sx={{ maxHeight: '70vh', overflowY: 'auto' }}>
          <List>
            {filteredChats.map(chat => {
              const selected = currentChat && (currentChat.chat_id === (chat.chat_id || chat.id));
              return (
                <ListItem
                  key={chat.id || chat.chat_id}
                  button
                  selected={selected}
                  onClick={() => onSelectChat && onSelectChat(chat)}
                  sx={{
                    background: selected
                      ? '#232a34'
                      : isUnread(chat)
                      ? '#234e3c'
                      : 'inherit',
                    color: selected ? '#e3eafc' : isUnread(chat) ? '#111b21' : 'inherit',
                    fontWeight: isUnread(chat) ? 700 : 400,
                    mb: 0.5,
                    borderRadius: 1,
                    transition: 'background 0.2s, color 0.2s',
                  }}
                >
                  <ListItemText
                    primary={chat.name || chat.account_name || 'Без имени'}
                    secondary={
                      chat.last_message
                        ? chat.last_message.length > 40
                          ? chat.last_message.slice(0, 40) + '...'
                          : chat.last_message
                        : 'Нет сообщений'
                    }
                  />
                </ListItem>
              );
            })}
          </List>
          {hasMore && (
            <Box sx={{ display: 'flex', justifyContent: 'center', p: 1 }}>
              <CircularProgress size={20} />
            </Box>
          )}
        </Box>
      )}
    </Box>
  );
};

export default ChatList;