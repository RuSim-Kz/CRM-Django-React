import { useState, useEffect, useCallback, useRef, useMemo } from "react";
import ChatList from "./components/ChatList";
import ChatMessagesPanel from "./components/ChatMessagesPanel";
import Login from "./components/Login";
import DistributionPanel from "./components/DistributionPanel";
import MessageInput from "./components/MessageInput";
import NewChatForm from './components/NewChatForm';
import AllDistributionPanel from "./components/AllDistributionPanel";
import VKIntegrationManager from "./components/VKIntegrationManager";
import {
  Box, Typography, Button, Chip, Avatar, Tooltip,
  Dialog, DialogContent, Fab, ThemeProvider, CssBaseline, IconButton, Menu, MenuItem
} from "@mui/material";
import { Close, Add as AddIcon, Settings as SettingsIcon } from '@mui/icons-material';
import PersonIcon from '@mui/icons-material/Person';
import SwapVertIcon from '@mui/icons-material/SwapVert';
import { lightTheme, darkTheme, tealTheme, pinkTheme, violetTheme } from './theme';
import Brightness4Icon from '@mui/icons-material/Brightness4';
import Brightness7Icon from '@mui/icons-material/Brightness7';
import PaletteIcon from '@mui/icons-material/Palette';
import WaterIcon from '@mui/icons-material/WaterDrop';
import PinkIcon from '@mui/icons-material/Favorite';
import VioletIcon from '@mui/icons-material/AutoAwesome';

import { ConfigProvider } from 'antd';
import ruRU from 'antd/locale/ru_RU';
import config from "./config";
import { createWS } from './ws';
import WebSocketContext from './WebSocketContext';

const themeOptions = [
  { key: 'dark', label: 'Тёмная', icon: <Brightness4Icon />, theme: darkTheme },
  { key: 'light', label: 'Светлая', icon: <Brightness7Icon />, theme: lightTheme },
  { key: 'teal', label: 'Морская волна', icon: <WaterIcon />, theme: tealTheme },
  { key: 'pink', label: 'Розовая', icon: <PinkIcon />, theme: pinkTheme },
  { key: 'violet', label: 'Фиолетовая', icon: <VioletIcon />, theme: violetTheme },
];

const App = () => {
  const [mode, setMode] = useState("chat");
  const [selectedChat, setSelectedChat] = useState(null);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [user, setUser] = useState(null);
  const [file, setFile] = useState(null);
  const [fileName] = useState("");
  const [photoDialog, setPhotoDialog] = useState({ open: false, url: null });
  const [newChatOpen, setNewChatOpen] = useState(false);
  const [whatsappAccounts, setWhatsappAccounts] = useState([]);
  const [chatListKey, setChatListKey] = useState(0);
  const [replyToMessage, setReplyToMessage] = useState(null);
  const [isDark, setIsDark] = useState(false);
  const markChatAsReadLocalRef = useRef(null);
  const [themeKey, setThemeKey] = useState(() => localStorage.getItem('themeKey') || 'dark');
  const theme = themeKey === 'dark' ? darkTheme :
                themeKey === 'light' ? lightTheme :
                themeKey === 'teal' ? tealTheme :
                themeKey === 'pink' ? pinkTheme :
                themeKey === 'violet' ? violetTheme : darkTheme;
  const [themeMenuAnchor, setThemeMenuAnchor] = useState(null);
  const wsRef = useRef(null);
  const [wsReady, setWsReady] = useState(false);
  const [pendingImages, setPendingImages] = useState([]);
  const [pendingMessages, setPendingMessages] = useState([]);
  const [fullChatMessages, setFullChatMessages] = useState({});
  const [chatMessagesCount, setChatMessagesCount] = useState({});
  const [unreadChatIds, setUnreadChatIds] = useState(new Set());
  const [allChats, setAllChats] = useState([]);

  useEffect(() => {
    const token = localStorage.getItem('token');
    const savedUser = localStorage.getItem('user');

    if (token) {
      fetch(`${config.API_URL}/auth/verify/`, {
        headers: { 'Authorization': `Bearer ${token}` }
      }).then(res => {
        if (res.ok) {
          setIsAuthenticated(true);
          if (savedUser) setUser(JSON.parse(savedUser));
        } else {
          localStorage.clear();
        }
      }).catch(() => localStorage.clear());
    }
  }, []);

  useEffect(() => {
    if (!wsRef.current && isAuthenticated) {
      wsRef.current = createWS();
      setWsReady(false);
      wsRef.current.onopen = () => setWsReady(true);
    }
    return () => {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      setWsReady(false);
    };
  }, [isAuthenticated]);

  // Обработчик WebSocket событий для непрочитанных чатов
  useEffect(() => {
    if (!wsRef.current) return;
    
    const handleMessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.event === 'new_message' && data.chat_id) {
          // Добавляем чат в список непрочитанных для подсветки зеленым
          if (data.message && data.message.chat_id) {
            setUnreadChatIds(prev => new Set([...prev, data.message.chat_id]));
          } else if (data.chat_id) {
            setUnreadChatIds(prev => new Set([...prev, data.chat_id]));
          }
        }
      } catch (e) {
        // Игнорируем ошибки парсинга
      }
    };

    wsRef.current.addEventListener('message', handleMessage);
    return () => {
      if (wsRef.current) {
        wsRef.current.removeEventListener('message', handleMessage);
      }
    };
  }, [wsRef.current]);

  // useEffect для наполнения unreadChatIds при загрузке/обновлении чатов
  useEffect(() => {
    if (!allChats || allChats.length === 0) return;
    setUnreadChatIds(prev => {
      const newSet = new Set(prev);
      allChats.forEach(chat => {
        if (!chat.is_no_reply_needed) {
          newSet.add(chat.chat_id || chat.id);
        }
      });
      return newSet;
    });
  }, [allChats]);

  const handleLogin = useCallback((userData) => {
    setUser(userData);
    setIsAuthenticated(true);
  }, []);

  const handleLogout = useCallback(() => {
    localStorage.clear();
    setIsAuthenticated(false);
    setUser(null);
    setSelectedChat(null);    
    setReplyToMessage(null); 
  }, []);

  const handleMarkAsRead = useCallback(async () => {
    if (!selectedChat || !selectedChat.platform) return;
    try {
      const token = localStorage.getItem("token");
      let url;
      if (selectedChat.platform === 'vk') {
        const groupId = selectedChat.group_id;
        if (!groupId) {
          console.error('Не удалось определить group_id для VK-чата', selectedChat);
          return;
        }
        url = `${config.API_URL}/messaging/api/chats/${selectedChat.chat_id}/${groupId}/vk/mark_read/`;
      } else {
        url = `${config.API_URL}/messaging/api/chats/${selectedChat.chat_id}/${selectedChat.user_id}/${selectedChat.platform}/mark_read/`;
      }
      await fetch(url, {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}` },
      });
      setSelectedChat(prev => ({ ...prev, is_last_message_read: true }));
      // Локально обновляем список чатов только для выбранного VK чата
      if (typeof markChatAsReadLocalRef.current === 'function') {
        markChatAsReadLocalRef.current(selectedChat);
      }
    } catch (err) {
      console.error("Ошибка при отметке как прочитанное:", err);
    }
  }, [selectedChat]);

  // Функция для снятия подсветки зеленым цветом
  const handleRemoveUnreadHighlight = useCallback((chatId) => {
    setUnreadChatIds(prev => {
      const newSet = new Set(prev);
      newSet.delete(chatId);
      return newSet;
    });
  }, []);

  const sendMessage = useCallback(async (text, fileObj, replyTo = null, tempId = null) => {
    if (!selectedChat || (!text.trim() && !fileObj)) return;
    const token = localStorage.getItem('token');
    let localTempId = tempId;
    try {
      let endpoint;
      let body;
      let headers;
      if (selectedChat.platform === 'vk') {
        let attachments = [];
        if (fileObj) {
          if (!localTempId) {
            localTempId = `${Date.now()}_${Math.random().toString(36).slice(2)}`;
          }
          const isAudio = fileObj.type && fileObj.type.startsWith('audio/');
          setPendingImages(prev => [...prev, {
            tempId: localTempId,
            file: fileObj,
            chatId: selectedChat.chat_id,
            userId: user?.id || user?.user_id || 'system',
            platform: selectedChat.platform
          }]);
          // Добавляем pending message сразу в чат
          setPendingMessages(prev => [
            ...prev,
            {
              tempId: localTempId,
              from_me: true,
              chat_id: selectedChat.chat_id,
              group_id: selectedChat.group_id,
              platform: selectedChat.platform,
              created_at: new Date().toISOString(),
              text_content: text,
              attachments: [{ type: isAudio ? 'audio' : 'photo', media_url: '', tempId: localTempId }],
              is_read: true,
              is_edit: false,
              is_deleted: false,
              sender: { name: user?.firstname || '', screen_name: user?.username || '' },
              pending: true,
            },
          ]);
          const formData = new FormData();
          formData.append('file', fileObj);
          formData.append('chat_id', selectedChat.chat_id);
          formData.append('group_id', selectedChat.group_id);
          formData.append('user_id', user?.id || user?.user_id || 'system');
          let uploadResp, uploadData;
          if (isAudio) {
            uploadResp = await fetch(`${config.API_URL}/messaging/api/vk/upload_audio/`, {
              method: 'POST',
              headers: { 'Authorization': `Bearer ${token}` },
              body: formData,
            });
          } else {
            uploadResp = await fetch(`${config.API_URL}/messaging/api/vk/upload_photo/`, {
              method: 'POST',
              headers: { 'Authorization': `Bearer ${token}` },
              body: formData,
            });
          }
          uploadData = await uploadResp.json();
          if (uploadResp.ok && uploadData.attachment_id) {
            attachments.push(uploadData.attachment_id);
            // Если есть media_url — обновляем pendingImages, чтобы мгновенно показать файл из Minio
            if (uploadData.media_url) {
              setPendingImages(prev => prev.map(img =>
                img.tempId === localTempId
                  ? { ...img, minioUrl: uploadData.media_url }
                  : img
              ));
            }
          } else {
            alert('Ошибка загрузки файла в VK: ' + (uploadData.error || uploadResp.statusText));
            setPendingImages(prev => prev.filter(img => img.tempId !== localTempId));
            setPendingMessages(prev => prev.filter(msg => msg.tempId !== localTempId));
            return;
          }
        }
        endpoint = `${config.API_URL}/messaging/api/vk/send_message/`;
        body = JSON.stringify({
          chat_id: Number(selectedChat.chat_id),
          group_id: selectedChat.group_id,
          user_id: user?.id || user?.user_id || 'system',
          text,
          attachments,
          tempId: localTempId
        });
        headers = {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${token}`
        };
        const resp = await fetch(endpoint, {
          method: "POST",
          headers,
          body,
        });
        if (!resp.ok) {
          const errorData = await resp.json().catch(() => ({}));
          alert('Ошибка при отправке сообщения VK: ' + (errorData.error || resp.statusText));
          setPendingImages(prev => prev.filter(img => img.tempId !== localTempId));
          setPendingMessages(prev => prev.filter(msg => msg.tempId !== localTempId));
          return;
        }
        // После получения реального сообщения, удаляем pending message (это делается в ChatMessages по WebSocket)
        setTimeout(() => setPendingImages(prev => prev.filter(img => img.tempId !== localTempId)), 5000);
      } else if (fileObj) {
        const formData = new FormData();
        formData.append("chat_id", selectedChat.chat_id);
        formData.append("user_id", selectedChat.user_id);
        formData.append("platform", selectedChat.platform);
        if (text.trim()) formData.append("text", text.trim());
        formData.append("file", fileObj);
        formData.append("reply_to", replyTo ?? "");
        await fetch(`${config.API_URL}/messaging/api/send_message/`, {
          method: "POST",
          headers: { "Authorization": `Bearer ${token}` },
          body: formData,
        });
      } else {
        const payload = {
          chat_id: selectedChat.chat_id,
          user_id: selectedChat.user_id,
          platform: selectedChat.platform,
          text,
          reply_to: replyTo,
        };
        await fetch(`${config.API_URL}/messaging/api/send_message/`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "Authorization": `Bearer ${token}`
          },
          body: JSON.stringify(payload),
        });
      }
    } catch (error) {
      if (localTempId) {
        setPendingImages(prev => prev.filter(img => img.tempId !== localTempId));
        setPendingMessages(prev => prev.filter(msg => msg.tempId !== localTempId));
      }
      throw error;
    }
  }, [selectedChat, user]);

  const handleChangeRole = useCallback(async () => {
    const token = localStorage.getItem('token');
    try {
      const response = await fetch(`${config.API_URL}/management/change_my_role/`, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json",
        },
      });

      if (response.ok) {
        const data = await response.json();
        // Обновляем данные пользователя
        setUser(data.user);
        localStorage.setItem('user', JSON.stringify(data.user));
        // Перезагружаем чаты (можно просто сбросить selectedChat для перезагрузки)
        setSelectedChat(null);
        setChatListKey(prev => prev + 1);
      }
    } catch (error) {
      console.error("Ошибка при смене роли:", error);
    }
  }, []);

  const handleSelectChat = useCallback((chat) => {
    const chatWithId = { ...chat, chat_id: chat.chat_id || chat.id };
    if (chat.platform === 'vk') {
      setSelectedChat({ ...chatWithId, group_id: chatWithId.group_id });
    } else {
      setSelectedChat(chatWithId);
    }
  }, []);

  const handleThemeMenuOpen = (e) => setThemeMenuAnchor(e.currentTarget);
  const handleThemeMenuClose = () => setThemeMenuAnchor(null);
  const handleThemeChange = (key) => {
    setThemeKey(key);
    localStorage.setItem('themeKey', key);
    setThemeMenuAnchor(null);
  };

  const wsContextValue = useMemo(() => wsReady ? wsRef.current : null, [wsReady, wsRef.current]);

  // callback для ChatList, чтобы обновлять сообщения в App
  const handleMessagesUpdate = useCallback((chatId, messages) => {
    setFullChatMessages(prev => ({ ...prev, [chatId]: messages }));
  }, []);
  const handleMessagesCountUpdate = useCallback((chatId, count) => {
    setChatMessagesCount(prev => ({ ...prev, [chatId]: count }));
  }, []);

  if (!localStorage.getItem('token')) {
    return (
      <ThemeProvider theme={theme}>
        <CssBaseline/>
        <ConfigProvider locale={ruRU}>
          <Box sx={{ position: 'absolute', top: 8, right: 16 }}>
            <IconButton onClick={handleThemeMenuOpen} color="inherit">
              <PaletteIcon />
            </IconButton>
            <Menu anchorEl={themeMenuAnchor} open={!!themeMenuAnchor} onClose={handleThemeMenuClose}>
              {themeOptions.map(opt => (
                <MenuItem key={opt.key} selected={themeKey === opt.key} onClick={() => handleThemeChange(opt.key)}>
                  {opt.icon}
                  <span style={{ marginLeft: 8 }}>{opt.label}</span>
                </MenuItem>
              ))}
            </Menu>
          </Box>
          <Login onLogin={handleLogin} />
        </ConfigProvider>
      </ThemeProvider>
    );
  }

  if (mode === "distribution") {
    return (
      <DistributionPanel 
        onBack={() => setMode("chat")}
        onNavigateToAll={() => setMode("all-distribution")}
      />
    );
  }

  if (mode === "all-distribution") {
    return <AllDistributionPanel onBack={() => setMode("distribution")} />;
  }

  if (mode === "vk-settings") {
    return (
      <ThemeProvider theme={theme}>
        <CssBaseline />
        <Box sx={{ display: 'flex', alignItems: 'center', p: 2, borderBottom: '1px solid #ddd' }}>
          <Button onClick={() => setMode("chat")} variant="outlined" sx={{ mr: 2 }}>
            ← Назад к чатам
          </Button>
          <Typography variant="h5">Настройки VK интеграций</Typography>
        </Box>
        <VKIntegrationManager />
      </ThemeProvider>
    );
  }

  return (
    <WebSocketContext.Provider value={wsContextValue}>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        <Box sx={{ display: "flex", height: "100vh", position: "relative" }}>
          {/* Список чатов */}
          <Box sx={{ width: "30%", borderRight: themeKey === 'dark' ? 'none' : "1px solid #ddd", overflowY: "hidden", p: 2, backgroundColor: themeKey === 'dark' ? (theme => theme.palette.background.default) : (theme => theme.palette.chatList?.background || theme.palette.background.default) }}>
            <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2, position: 'relative' }}>
              {/* Кнопка смены темы слева */}
              <Box sx={{ position: 'absolute', left: 0, top: 0 }}>
                <IconButton onClick={handleThemeMenuOpen} color="inherit">
                  <PaletteIcon />
                </IconButton>
                <Menu anchorEl={themeMenuAnchor} open={!!themeMenuAnchor} onClose={handleThemeMenuClose}>
                  {themeOptions.map(opt => (
                    <MenuItem key={opt.key} selected={themeKey === opt.key} onClick={() => handleThemeChange(opt.key)}>
                      {opt.icon}
                      <span style={{ marginLeft: 8 }}>{opt.label}</span>
                    </MenuItem>
                  ))}
                </Menu>
              </Box>
              {user && (
                <Typography variant="body2" color="text.secondary" sx={{ mb: 1, fontStyle: 'italic', ml: 5 }}>
                  {user.lastname} {user.firstname} {user.middlename || ''}
                </Typography>
              )}
              <Typography variant="h5">
                Чаты
              </Typography>
              <Box>
                {['admin', 'senior_manager'].includes(user?.role) && (
                  <>
                    <Tooltip title={user?.role === 'admin' ? 'Стать старшим менеджером' : 'Стать администратором'}>
                      <span>
                        <Button
                          onClick={handleChangeRole}
                          variant="outlined"
                          color="secondary"
                          size="small"
                          sx={{ mr: 1, height: '36.5px', minWidth: '40px' }}
                        >
                          <SwapVertIcon />
                        </Button>
                      </span>
                    </Tooltip>
                    <Button 
                      onClick={() => setMode("distribution")} 
                      variant="outlined" 
                      color="primary" 
                      size="small" 
                      sx={{ mr: 1, height: '36.5px' }}
                    >
                      РАСПРЕДЕЛЕНИЕ
                    </Button>
                  </>
                )}
                <Button variant="outlined" color="error" size="small" sx={{ height: '36.5px' }} onClick={handleLogout}>
                  ВЫЙТИ
                </Button>
              </Box>
            </Box>
            <ChatList
              key={chatListKey}
              ws={wsContextValue}
              onSelectChat={handleSelectChat}
              currentChat={selectedChat}
              onAccountsExtract={setWhatsappAccounts}
              onMarkAsRead={fn => { markChatAsReadLocalRef.current = fn; }}
              onMessagesUpdate={handleMessagesUpdate}
              onMessagesCountUpdate={handleMessagesCountUpdate}
              onRemoveUnreadHighlight={handleRemoveUnreadHighlight}
              unreadChatIds={unreadChatIds}
              onChatsLoaded={setAllChats}
              userRole={user?.role}
            />

            <Fab
              color="primary"
              size="medium"
              onClick={() => setNewChatOpen(true)}
              sx={{ position: "absolute", bottom: 24, left: "calc(30% - 48px)", zIndex: 1000 }}
            >
              <AddIcon />
            </Fab>
          </Box>

          {/* Сообщения */}
          <Box sx={{ width: "70%", display: "flex", flexDirection: "column", overflowY: "hidden", p: 2 }}>
            {selectedChat ? (
              <>
                <Box sx={{ mb: 2, p: 1, borderBottom: isDark ? 'none' : "1px solid #ddd", display: 'flex', alignItems: 'center', gap: 2, bgcolor: isDark ? theme => theme.palette.background.paper : undefined }}>
                  <Avatar
                    src={selectedChat.photo_url || undefined}
                    sx={{ width: 48, height: 48, cursor: 'pointer' }}
                    onClick={() => selectedChat.photo_url && setPhotoDialog({ open: true, url: selectedChat.photo_url })}
                  >
                    {!selectedChat.photo_url && <PersonIcon />}
                  </Avatar>

                  <Box sx={{ flexGrow: 1 }}>
                    <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <Typography variant="h6" sx={{ color: isDark ? '#e3eafc' : undefined }}>
                        {selectedChat.user_url ? (
                          <a href={selectedChat.user_url} target="_blank" rel="noopener noreferrer" style={{ textDecoration: 'none', color: '#1976d2' }}>
                            {selectedChat.name || "Без имени"}
                          </a>
                        ) : selectedChat.name || "Без имени"}
                      </Typography>
                    <Box sx={{ display: 'flex', gap: 1 }}>
                    <Button
                      variant="outlined"
                      size="small"
                      onClick={async () => {
                        const token = localStorage.getItem("token");
                        await fetch(`${config.API_URL}/messaging/api/chats/${selectedChat.chat_id}/no_reply_needed/`, {
                          method: "POST",
                          headers: { "Authorization": `Bearer ${token}` },
                        });
                        // Обновить selectedChat и ChatList (например, сбросить key или refetch)
                        setSelectedChat(prev => prev ? { ...prev, is_no_reply_needed: true } : prev);
                        setChatListKey(k => k + 1); // если используется key для ChatList
                        // Снимаем подсветку зеленым цветом
                        handleRemoveUnreadHighlight(selectedChat.chat_id);
                      }}
                      disabled={selectedChat.is_no_reply_needed}
                    >
                      Не требует ответа
                    </Button>
                      {selectedChat.platform === 'vk' && selectedChat.group_id && (
                        <Button
                          variant="outlined"
                          size="small"
                          color="error"
                          onClick={async () => {
                            const token = localStorage.getItem("token");
                            await fetch(`${config.API_URL}/messaging/api/vk_chats/${selectedChat.chat_id}/${selectedChat.group_id}/clear/`, {
                              method: "POST",
                              headers: { "Authorization": `Bearer ${token}` },
                            });
                            // Обновить selectedChat, чтобы перерисовать сообщения
                            setSelectedChat({ ...selectedChat });
                          }}
                          sx={{ ml: 1 }}
                        >
                          Очистить диалог
                        </Button>
                      )}
                    </Box>
                    </Box>

                    <Typography variant="body2" sx={{ color: isDark ? '#b0b8c9' : 'text.secondary' }}>
                      Аккаунт: {selectedChat.account_name || "Неизвестно"}
                    </Typography>

                    {selectedChat.ad_url && (
                      <Typography variant="body2" sx={{ mt: 1, color: themeKey === 'dark' ? '#e3eafc' : themeKey === 'light' ? '#333' : '#b0b8c9' }}>
                        <a href={selectedChat.ad_url} target="_blank" rel="noopener noreferrer" style={{ textDecoration: 'none', color: themeKey === 'dark' ? '#e3eafc' : themeKey === 'light' ? '#333' : '#b0b8c9' }}>
                          {selectedChat.ad_text || "Объявление"}{selectedChat.ad_price ? ` — ${selectedChat.ad_price} р.` : ""}
                        </a>
                      </Typography>
                    )}
                  </Box>
                </Box>

                <Box id="messages-container"
                  sx={{
                    flexGrow: 1,
                    overflowY: "auto",
                    mb: 2,
                    border: themeKey === 'dark' ? 'none' : themeKey === 'light' ? "1px solid #ddd" : (theme => `1.5px solid ${theme.palette.divider}`),
                    borderRadius: "8px",
                    p: 2,
                    backgroundColor:
                      themeKey === 'dark' ? (theme => theme.palette.background.paper)
                      : themeKey === 'light' ? "#fff"
                      : (theme => theme.palette.background.chatArea || theme.palette.background.paper),
                  }}
                >
                  <ChatMessagesPanel 
                    chatId={selectedChat?.platform === 'vk' ? `vk_${selectedChat?.id?.replace('vk_', '')}` : selectedChat?.chat_id}
                    userId={selectedChat?.platform === 'vk' ? selectedChat?.group_id : selectedChat?.user_id}
                    platform={selectedChat?.platform}
                    onReply={setReplyToMessage}
                    pendingImages={pendingImages}
                    pendingMessages={pendingMessages}
                    setPendingMessages={setPendingMessages}
                    messages={fullChatMessages[selectedChat?.platform === 'vk' ? `vk_${selectedChat?.id?.replace('vk_', '')}` : selectedChat?.chat_id] || []}
                    totalCount={chatMessagesCount[selectedChat?.platform === 'vk' ? `vk_${selectedChat?.id?.replace('vk_', '')}` : selectedChat?.chat_id] || 0}
                  />
                </Box>

                {file && (
                  <Box sx={{ display: 'flex', alignItems: 'center', mb: 1 }}>
                    <Chip label={fileName} onDelete={() => setFile(null)} deleteIcon={<Close />} variant="outlined" />
                    <Typography variant="caption" sx={{ ml: 1, color: 'text.secondary' }}>{(file.size / 1024 / 1024).toFixed(2)} МБ</Typography>
                  </Box>
                )}

                <MessageInput onSend={sendMessage} chatPlatform={selectedChat.platform} replyMessage={replyToMessage} onCancelReply={() => setReplyToMessage(null)} setPendingImages={setPendingImages} pendingImages={pendingImages}/>
              </>
            ) : (
              <Box sx={{ display: "flex", justifyContent: "center", alignItems: "center", flexGrow: 1 }}>
                <Typography variant="h6">Выберите чат</Typography>
              </Box>
            )}
          </Box>

          <Dialog open={photoDialog.open} onClose={() => setPhotoDialog({ open: false, url: null })}>
            <DialogContent>
              <img src={photoDialog.url} alt="Фото профиля" style={{ maxWidth: '100%', maxHeight: '90vh' }} />
            </DialogContent>
          </Dialog>

          <NewChatForm
            users={whatsappAccounts}
            open={newChatOpen}
            setOpen={setNewChatOpen}
            onSendMessage={async ({ client_id, phone_number, text, chat_id }) => {
              const token = localStorage.getItem("token");
              try {
                await fetch(`${config.API_URL}/messaging/api/send_message/`, {
                  method: "POST",
                  headers: {
                    "Content-Type": "application/json",
                    "Authorization": `Bearer ${token}`,
                  },
                  body: JSON.stringify({
                    user_id: client_id,
                    platform: "whatsapp",
                    phone_number,
                    text,
                    chat_id
                  }),
                });
              } catch (err) {
                console.error("Ошибка при создании чата:", err);
              }
              setNewChatOpen(false);
            }}
          />
        </Box>
      </ThemeProvider>
    </WebSocketContext.Provider>
  );
};

export default App;
