import React, { useState, useEffect, useRef, useCallback, useContext, useMemo } from "react";
import {
  Typography,
  Avatar,
  styled,
  Box,
  Divider,
  CircularProgress,
  Dialog,
  TextField,
  Button, Menu, MenuItem
} from "@mui/material";
import config from "../config";
import {
  InsertDriveFile
} from "@mui/icons-material";
import PersonIcon from '@mui/icons-material/Person';
import { useTheme } from '@mui/material/styles';
import WebSocketContext from '../WebSocketContext';

const RepliedMessagePreview = ({ replied, onClick }) => {
  const theme = useTheme();
  const isDark = theme.palette.mode === 'dark';
  return (
    <Box
      sx={{
        borderLeft: isDark ? '4px solid #3a3f47' : '4px solid #ccc',
        backgroundColor: isDark ? '#232a34' : '#f5f5f5',
        color: isDark ? '#b0b8c9' : 'inherit',
        padding: '4px 8px',
        marginBottom: 1,
        cursor: 'pointer',
        borderRadius: '8px',
        transition: 'background 0.3s, color 0.3s, border 0.3s',
        '&:hover': {
          backgroundColor: isDark ? '#2c3136' : '#eaeaea',
        },
      }}
      onClick={onClick}
    >
      {replied.from_me && (
        <Typography variant="caption" sx={{ color: isDark ? '#7e8a9a' : 'text.secondary' }}>
          Вы:
        </Typography>
      )}
      <Typography
        variant="body2"
        sx={{
          color: isDark ? '#b0b8c9' : 'text.primary',
          whiteSpace: 'nowrap',
          overflow: 'hidden',
          textOverflow: 'ellipsis',
          maxWidth: 240,
        }}
      >
        {replied.text_content || 'Вложение'}
      </Typography>
    </Box>
  );
};

const MessageBubble = styled(Box)(({ theme, isOwn }) => {
  const isDark = theme.palette.mode === 'dark';
  const isLight = theme.palette.mode === 'light' && !theme.palette.bubble;
  // Для тёмной темы — строго старые цвета, игнорируем bubble
  if (isDark) {
    return {
      backgroundColor: isOwn ? '#202c33' : '#2a3942',
      color: '#e9edef',
      borderRadius: 18,
      padding: '12px 18px',
      maxWidth: '75%',
      alignSelf: isOwn ? 'flex-end' : 'flex-start',
      boxShadow: '0 2px 8px 0 rgba(0,0,0,0.18)',
      wordBreak: 'break-word',
      marginBottom: 10,
      position: 'relative',
      transition: 'background 0.3s, color 0.3s, box-shadow 0.3s',
      cursor: 'pointer',
      '&:hover': {
        backgroundColor: isOwn ? '#26343d' : '#32404a',
        boxShadow: '0 4px 16px 0 rgba(0,0,0,0.22)',
      },
    };
  }
  // Для светлой темы — без рамки
  if (isLight) {
    const ownColor = '#dcf8c6';
    const otherColor = '#fff';
    return {
      backgroundColor: isOwn ? ownColor : otherColor,
      color: '#222',
      borderRadius: 18,
      padding: '12px 18px',
      maxWidth: '75%',
      alignSelf: isOwn ? 'flex-end' : 'flex-start',
      boxShadow: '0 1.5px 6px 0 rgba(0,0,0,0.07)',
      wordBreak: 'break-word',
      marginBottom: 10,
      position: 'relative',
      transition: 'background 0.3s, color 0.3s, box-shadow 0.3s',
      cursor: 'pointer',
      '&:hover': {
        backgroundColor: isOwn ? '#c8ecd7' : '#f4f7fa',
        boxShadow: '0 2px 12px 0 rgba(60,145,103,0.10)',
      },
    };
  }
  // Цветные темы — border для входящих, фон насыщеннее
  const ownColor = theme.palette.bubble?.own || '#f48fb1';
  const otherColor = theme.palette.bubble?.other || '#fff0f6';
  const borderColor = theme.palette.bubble?.border || (theme.palette.primary.main === '#ec407a' ? '#e3a5b1' : theme.palette.primary.main === '#009688' ? '#7fd8d8' : '#b39ddb');
  return {
    backgroundColor: isOwn ? ownColor : otherColor,
    color: '#222',
    borderRadius: 18,
    padding: '12px 18px',
    maxWidth: '75%',
    alignSelf: isOwn ? 'flex-end' : 'flex-start',
    boxShadow: '0 1.5px 6px 0 rgba(0,0,0,0.07)',
    wordBreak: 'break-word',
    marginBottom: 10,
    position: 'relative',
    border: isOwn ? 'none' : `1.5px solid ${borderColor}`,
    transition: 'background 0.3s, color 0.3s, box-shadow 0.3s',
    cursor: 'pointer',
    '&:hover': {
      backgroundColor: isOwn
        ? (theme.palette.bubble?.ownHover || '#f06292')
        : (theme.palette.bubble?.otherHover || '#ffd6e0'),
      boxShadow: '0 2px 12px 0 rgba(60,145,103,0.10)',
    },
  };
});

const TimeStamp = styled(Typography)(({ theme }) => {
  const isDark = theme.palette.mode === 'dark';
  const isLight = theme.palette.mode === 'light' && !theme.palette.bubble;
  let color = isDark ? '#7e8a9a' : isLight ? '#667781' : (theme.palette.bubble?.time || '#a05b7c');
  return {
    fontSize: '0.75rem',
    color,
    position: 'absolute',
    bottom: '4px',
    right: '8px',
    display: 'flex',
    alignItems: 'center',
    gap: '4px',
    transition: 'color 0.3s',
  };
});

const MediaContainer = styled(Box)({
  position: 'relative',
  margin: '8px 0',
  borderRadius: '8px',
  overflow: 'hidden',
});

const DateDivider = styled(Divider)(({ theme }) => ({
  '&::before, &::after': {
    borderColor: theme.palette.grey[500],
  },
  margin: '16px 0',
}));

const MESSAGES_LIMIT = 30;

const ChatBox = styled(Box)(({ theme }) => ({
  display: 'flex',
  flexDirection: 'column',
  gap: 1.5,
  padding: 24,
  background: theme.palette.mode === 'dark'
    ? 'linear-gradient(135deg, #232526 0%, #414345 100%)'
    : 'linear-gradient(135deg, #f8fafc 0%, #e0e7ef 100%)',
  height: '100%',
  borderRadius: 24,
  boxShadow: theme.palette.mode === 'dark'
    ? '0 4px 32px 0 rgba(0,0,0,0.45)'
    : '0 4px 32px 0 rgba(60,145,103,0.10)',
  overflowY: 'auto',
  border: 'none',
  transition: 'background 0.4s, box-shadow 0.3s',
  '&::-webkit-scrollbar': {
    width: 10,
    background: 'transparent',
  },
  '&::-webkit-scrollbar-thumb': {
    background: theme.palette.mode === 'dark' ? '#2a3942' : '#bdbdbd',
    borderRadius: 8,
    border: '2px solid transparent',
    backgroundClip: 'padding-box',
    transition: 'background 0.3s',
  },
  '&::-webkit-scrollbar-thumb:hover': {
    background: theme.palette.mode === 'dark' ? '#32404a' : '#9e9e9e',
  },
}));

const ModernAvatar = styled(Avatar)(({ theme }) => ({
  width: 40,
  height: 40,
  boxShadow: theme.palette.mode === 'dark'
    ? '0 2px 8px 0 rgba(0,0,0,0.25)'
    : '0 2px 8px 0 rgba(60,145,103,0.10)',
  border: theme.palette.mode === 'dark' ? '2px solid #2a3942' : '2px solid #fff',
  background: theme.palette.mode === 'dark'
    ? 'linear-gradient(135deg, #2a3942 0%, #3C9167 100%)'
    : 'linear-gradient(135deg, #e0e7ef 0%, #3C9167 100%)',
  color: theme.palette.mode === 'dark' ? '#b0b8c9' : '#fff',
  transition: 'background 0.3s, color 0.3s, box-shadow 0.3s',
}));

const ModernDateDivider = styled(DateDivider)(({ theme }) => ({
  margin: '24px 0 12px 0',
  '& .MuiTypography-root': {
    background: theme.palette.mode === 'dark'
      ? 'rgba(44, 62, 80, 0.85)'
      : 'rgba(255,255,255,0.85)',
    color: theme.palette.mode === 'dark' ? '#e3eafc' : '#3C9167',
    borderRadius: 20,
    padding: '4px 16px',
    fontWeight: 600,
    fontSize: 14,
    letterSpacing: 1,
    boxShadow: theme.palette.mode === 'dark'
      ? '0 1px 4px 0 rgba(0,0,0,0.18)'
      : '0 1px 4px 0 rgba(60,145,103,0.10)',
    transition: 'background 0.3s, color 0.3s',
  },
}));

const ChatMessagesPanel = ({ chatId, userId, platform, onReply, pendingImages, pendingMessages, setPendingMessages }) => {
  const theme = useTheme();
  const [messages, setMessages] = useState([]);
  const [hasMore, setHasMore] = useState(true);
  const [loading, setLoading] = useState(false);
  const containerRef = useRef(null);
  const ws = useContext(WebSocketContext);
  const [error, setError] = useState(null);
  const [lightboxSrc, setLightboxSrc] = useState(null);
  const messageRefs = useRef({});
  const [contextMenu, setContextMenu] = useState(null);
  const [totalCount, setTotalCount] = useState(0);
  const [editModal, setEditModal] = useState({ open: false, message: null });
  const [editText, setEditText] = useState("");

  // --- Автоскролл вниз только при первой загрузке чата (offset === 0) ---
  const isFirstLoadRef = useRef(true);

  useEffect(() => {
    if (!containerRef.current) return;
    if (isFirstLoadRef.current && messages.length > 0 && !loading) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
      isFirstLoadRef.current = false;
    }
  }, [chatId, messages.length, loading]);

  // Сброс isFirstLoadRef при смене чата
  useEffect(() => {
    isFirstLoadRef.current = true;
  }, [chatId]);

  // --- Сохраняем и восстанавливаем позицию скролла только при подгрузке вверх ---
  const prevScrollHeightRef = useRef(0);
  const prevMsgCountRef = useRef(0);
  const prevLoadingRef = useRef(false);

  useEffect(() => {
    // Сохраняем scrollHeight только если подгружаем вверх (loading -> true, hasMore, не первая загрузка)
    if (loading && hasMore && !isFirstLoadRef.current && messages.length > prevMsgCountRef.current) {
      const el = containerRef.current;
      if (el) {
        prevScrollHeightRef.current = el.scrollHeight;
      }
    }
    prevMsgCountRef.current = messages.length;
    prevLoadingRef.current = loading;
  }, [loading, hasMore, messages.length]);

  useEffect(() => {
    // Восстанавливаем scrollTop только если это не первая загрузка (подгрузка вверх)
    if (!loading && hasMore && !isFirstLoadRef.current && prevScrollHeightRef.current && messages.length > prevMsgCountRef.current) {
      const el = containerRef.current;
      if (el) {
        const diff = el.scrollHeight - prevScrollHeightRef.current;
        el.scrollTop = diff;
      }
      prevScrollHeightRef.current = 0;
    }
    prevMsgCountRef.current = messages.length;
  }, [loading, hasMore, messages.length]);

  // Загружаем последние 30 сообщений при открытии чата
  useEffect(() => {
    setMessages([]);
    setHasMore(true);
    setError(null);
    setTotalCount(0);
    if (!ws || !chatId) return;
    setLoading(true);
    ws.send(JSON.stringify({ type: 'get_chat_messages', chat_id: chatId, offset: 0, limit: MESSAGES_LIMIT }));
  }, [ws, chatId]);

  // Обработка новых сообщений от сервера
  useEffect(() => {
    if (!ws) return;
    const onMessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.event === 'chat_messages' && data.chat_id === chatId) {
          setTotalCount(data.totalCount || 0);
          setMessages(prev => {
            let merged;
            if (data.offset === 0) {
              merged = data.messages || [];
            } else {
              merged = [...(data.messages || []), ...prev];
            }
            // Сортировка по дате (от старых к новым)
            merged = merged.sort((a, b) => new Date(a.created_at) - new Date(b.created_at));
            return merged;
          });
          setHasMore(((data.messages || []).length + (data.offset || 0)) < (data.totalCount || 0));
          setLoading(false);
        }
        // --- Добавлено: обработка события new_message ---
        if (data.event === 'new_message' && data.chat_id === chatId && data.message) {
          setMessages(prev => {
            // Не добавлять дубликаты
            if (prev.some(m => m.id === data.message.id)) return prev;
            return [...prev, data.message].sort((a, b) => new Date(a.created_at) - new Date(b.created_at));
          });
          // Автоскролл вниз, если чат был внизу
          setTimeout(() => {
            if (containerRef.current) {
              const el = containerRef.current;
              if (el.scrollHeight - el.scrollTop - el.clientHeight < 100) {
                el.scrollTop = el.scrollHeight;
              }
            }
          }, 100);
        }
        // --- конец добавления ---
      } catch (e) {}
    };
    ws.addEventListener('message', onMessage);
    return () => ws.removeEventListener('message', onMessage);
  }, [ws, chatId]);

  // Подгрузка сообщений при прокрутке вверх (теперь при достижении середины или чуть ниже)
  const handleScroll = useCallback(() => {
    if (!containerRef.current || loading || !hasMore) return;
    const el = containerRef.current;
    // Подгружаем, если скролл выше 75% (то есть ближе к верху)
    if (el.scrollTop < el.scrollHeight * 0.25 && messages.length < totalCount) {
      setLoading(true);
      ws.send(JSON.stringify({ type: 'get_chat_messages', chat_id: chatId, offset: messages.length, limit: MESSAGES_LIMIT }));
    }
  }, [ws, chatId, messages, totalCount, loading, hasMore]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    el.addEventListener('scroll', handleScroll);
    return () => el.removeEventListener('scroll', handleScroll);
  }, [handleScroll]);

  if (error) {
    return (
      <Box sx={{ p: 4, textAlign: 'center', color: 'error.main' }}>{error}</Box>
    );
  }

  if (!Array.isArray(messages)) {
    return (
      <Box sx={{ p: 4, textAlign: 'center', color: 'error.main' }}>
        Ошибка загрузки сообщений (некорректный формат данных)
      </Box>
    );
  }

  const scrollToBottom = useCallback(() => {
    containerRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  const groupMsgsByDate = (messages) => {
    const groups = [];
    let currentDate = null;

    messages.forEach((msg) => {
      const msgDate = new Date(msg.created_at).toDateString();
      
      if (msgDate !== currentDate) {
        currentDate = msgDate;
        groups.push({
          date: new Date(msg.created_at),
          messages: [msg]
        });
      } else {
        groups[groups.length - 1].messages.push(msg);
      }
    });

    return groups;
  };

  const formatDate = (date) => {
    const today = new Date();
    const yesterday = new Date(today);
    yesterday.setDate(yesterday.getDate() - 1);

    if (date.toDateString() === today.toDateString()) {
      return "СЕГОДНЯ";
    } else if (date.toDateString() === yesterday.toDateString()) {
      return "ВЧЕРА";
    } else {
      return date.toLocaleDateString("ru-RU", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric"
      });
    }
  };

  useEffect(() => {
    const style = document.createElement("style");
    style.innerHTML = `
      @keyframes highlightFade {
        0% { background-color: #f6ff8f; }
        100% { background-color: transparent; }
      }
      .highlighted-message {
        animation: highlightFade 2s ease-in-out;
        border-radius: 6px;
      }
    `;
    document.head.appendChild(style);
  }, []);

  const renderMedia = (message) => {
    // Собираем все вложения: attachments + media_url
    let allMedia = [];
    if (Array.isArray(message.attachments) && message.attachments.length > 0) {
      allMedia = message.attachments;
    } else if (message.media_url) {
      // Если media_url — строка, определяем тип по message_type
      allMedia = [{
        type: message.message_type,
        media_url: message.media_url,
        file_size: message.file_size,
      }];
    }
    if (!allMedia.length) return null;
    return allMedia.map((att, idx) => {
      // Универсальный рендер для всех платформ
      if (!att.media_url || att.media_url === 'None' || att.media_url === '' || att.media_url === null) return null;
      let url = att.media_url;
      // Для WhatsApp/Avito — если url не абсолютный, добавляем MINIO_URL
      if (!/^https?:\/\//.test(url) && config.MINIO_URL) {
        url = `${config.MINIO_URL}/${config.MINIO_BUCKET_NAME}/${url}`;
      }
      // Определяем тип вложения
      const type = (att.type || message.message_type || '').toLowerCase();
      if (type === 'image' || type === 'photo') {
        return (
          <MediaContainer key={idx}>
            <img
              src={url}
              alt="img"
              onClick={() => setLightboxSrc(url)}
              style={{ maxWidth: '300px', maxHeight: '300px', borderRadius: '8px', cursor: 'pointer', background: '#eee' }}
              onError={e => { e.target.style.display = 'none'; }}
            />
          </MediaContainer>
        );
      }
      if (type === 'video') {
        return (
          <MediaContainer key={idx}>
            <video controls style={{ maxWidth: '300px', maxHeight: '300px', borderRadius: '8px' }}>
              <source src={url} type="video/mp4" />
            </video>
          </MediaContainer>
        );
      }
      if (type === 'audio' || type === 'voice') {
        return (
          <MediaContainer key={idx}>
            <audio controls style={{ maxWidth: 250 }}>
              <source src={url} type="audio/mpeg" />
            </audio>
          </MediaContainer>
        );
      }
      if (type === 'doc' || type === 'file' || type === 'document') {
        const fileName = url.split('/').pop();
        const fileSize = att.file_size ? formatFileSize(att.file_size) : null;
        return (
          <Box
            key={idx}
            sx={{
              backgroundColor: '#BADBAD',
              borderRadius: '8px',
              padding: '12px',
              display: 'flex',
              alignItems: 'center',
              gap: '12px',
              width: 'fit-content',
              maxWidth: '300px',
              boxShadow: '0 1px 2px rgba(0,0,0,0.1)',
              transition: 'background-color 0.2s',
              '&:hover': { backgroundColor: '#C1E1C1' },
              cursor: 'pointer',
              color: theme.palette.mode === 'dark' ? '#e3eafc' : 'inherit'
            }}
            onClick={() => window.open(url, '_blank')}
          >
            <InsertDriveFile fontSize="large" color="action" />
            <Box sx={{ overflow: 'hidden' }}>
              <Typography variant="body2" noWrap sx={{ fontWeight: 500, color: 'text.primary' }}>{fileName}</Typography>
              {fileSize && <Typography variant="caption" color="text.secondary">{fileSize}</Typography>}
            </Box>
          </Box>
        );
      }
      // Fallback: просто ссылка
      return (
        <Box key={idx} sx={{ my: 1 }}>
          <a href={url} target="_blank" rel="noopener noreferrer">Скачать вложение</a>
        </Box>
      );
    });
  };

  const formatTime = (dateString) => {
    const date = new Date(dateString);
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  const handleEditSubmit = async () => {
    if (!editModal.message) return;
    const { chat_id, user_id, platform, message_id } = editModal.message;
    const token = localStorage.getItem("token");

    try {
      await fetch(`${config.API_URL}/api/chats/${chat_id}/${user_id}/${platform}/${message_id}/edit_message/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${token}`,
        },
        body: JSON.stringify({ message: editText }),
      });
      setEditModal({ open: false, message: null });
    } catch (err) {
      console.error("Ошибка редактирования:", err);
    }
  };

  useEffect(() => {
    // Глобальный стиль для ссылок внутри сообщений
    const style = document.createElement('style');
    style.innerHTML = `
      .MuiBox-root a, .MuiTypography-root a {
        color: #1976d2;
        transition: color 0.3s;
      }
      body[data-theme='dark'] .MuiBox-root a, body[data-theme='dark'] .MuiTypography-root a {
        color: #90caf9 !important;
      }
    `;
    document.head.appendChild(style);
    return () => document.head.removeChild(style);
  }, []);

  return (
    <>
      {lightboxSrc && (
        <Box
          onClick={() => setLightboxSrc(null)}
          sx={{
            position: 'fixed',
            top: 0,
            left: 0,
            width: '100vw',
            height: '100vh',
            backgroundColor: 'rgba(0,0,0,0.8)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 9999,
            cursor: 'zoom-out',
          }}
        >
          <img
            src={lightboxSrc}
            alt="full"
            style={{ maxWidth: '90%', maxHeight: '90%', borderRadius: '8px' }}
          />
        </Box>
      )}

      <ChatBox 
        ref={containerRef}
        sx={{ 
          display: 'flex', 
          flexDirection: 'column', 
          gap: 1.5,
          p: 2,
          bgcolor: theme.palette.background.default,
          height: '100%',
          backgroundImage: 'none',
          overflowY: 'auto',
          borderRadius: 3,
          boxShadow: 'none',
          border: 'none',
          transition: 'background 0.3s',
          '&::-webkit-scrollbar': { width: '8px', transition: 'background 0.3s' },
          '&::-webkit-scrollbar-track': { bgcolor: theme.palette.mode === 'dark' ? '#202c33' : '#e0e0e0', borderRadius: 4, transition: 'background 0.3s' },
          '&::-webkit-scrollbar-thumb': { bgcolor: theme.palette.mode === 'dark' ? '#2a3942' : '#bdbdbd', borderRadius: 4, transition: 'background 0.3s', '&:hover': { bgcolor: theme.palette.mode === 'dark' ? '#32404a' : '#9e9e9e' } }
        }}
      >
        <Box sx={{ flexGrow: 1, display: 'flex', flexDirection: 'column', justifyContent: 'flex-end' }}>
          {loading && <CircularProgress size={24} />}
          {groupMsgsByDate(messages).map((group, index) => (
            <React.Fragment key={group.date}>
              <ModernDateDivider>
                <Typography variant="caption" sx={{ bgcolor: 'background.paper', px: 2, color: theme => theme.palette.mode === 'dark' ? '#e3eafc !important' : 'text.secondary', borderRadius: '16px', transition: 'color 0.3s' }}>
                  {formatDate(group.date)}
                </Typography>
              </ModernDateDivider>

              {group.messages.map((msg) => (
                <Box
                  key={`${msg.id}-${msg.created_at}`}
                  data-msg-id={msg.message_id || msg.id}
                  sx={{ display: 'flex', alignItems: 'flex-end', gap: 1, flexDirection: msg.from_me ? 'row-reverse' : 'row' }}
                  ref={(el) => (messageRefs.current[msg.id] = el)}
                >
                  {!msg.from_me && (
                    <ModernAvatar
                      sx={{ width: 32, height: 32, bgcolor: theme.palette.mode === 'dark' ? '#2d3a33' : '#3C9167', color: theme.palette.mode === 'dark' ? '#b0b8c9' : '#fff', transition: 'background 0.3s, color 0.3s' }}
                      src={msg.sender && msg.sender.avatar_url ? msg.sender.avatar_url : undefined}
                      onError={e => { e.target.onerror = null; e.target.src = ''; }}
                    >
                      <PersonIcon fontSize="small" />
                    </ModernAvatar>
                  )}
                  <MessageBubble
                    isOwn={msg.from_me}
                    isUnread={!msg.from_me && msg.is_read === false}
                    onContextMenu={(e) => {
                      if (platform === 'whatsapp') {
                        e.preventDefault();
                        setContextMenu({ mouseX: e.clientX, mouseY: e.clientY, message: msg });
                      }
                    }}
                  >
                    {msg.replied_message && (
                      <RepliedMessagePreview
                        replied={msg.replied_message}
                        onClick={() => {
                          const el = messageRefs.current[msg.replied_message?.id];
                          if (el) {
                            el.scrollIntoView({ behavior: 'smooth', block: 'center' });
                            el.classList.add('highlighted-message');
                            setTimeout(() => el.classList.remove('highlighted-message'), 2000);
                          }
                        }}
                      />
                    )}
                    {renderMedia(msg)}
                    {msg.text_content && (
                      <Typography
                        variant="body1"
                        sx={{ pr: 1, mb: 0.5, textAlign: msg.from_me ? 'right' : 'left', width: '100%', whiteSpace: 'pre-line', color: theme.palette.mode === 'dark' ? '#e3eafc' : 'inherit',
                          '& a': { color: theme.palette.mode === 'dark' ? '#90caf9' : '#1976d2', textDecoration: 'none' }
                        }}
                      >
                        {msg.text_content}
                      </Typography>
                    )}
                      <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: msg.from_me ? 'flex-end' : 'flex-start', mt: 0.5 }}>
                      {msg.sender && (
                        <Typography component="span" variant="caption" sx={{ fontWeight: 400, color: theme.palette.mode === 'dark' ? '#7e8a9a' : '#222', fontSize: '0.65rem', mb: 0.2, display: 'block', transition: 'color 0.3s' }}>
                          {platform === 'vk'
                            ? (msg.sender.screen_name || msg.sender.name || "Неизвестный пользователь")
                            : ([msg.sender?.lastname ?? '', msg.sender?.firstname ?? ''].filter(Boolean).join(" ") || "Неизвестный пользователь")
                          }
                        </Typography>
                      )}
                      <Typography component="span" variant="caption" sx={{ fontSize: '0.65rem', color: '#667781' }}>
                        {formatTime(msg.created_at)}
                        {msg.from_me && <span style={{ marginLeft: 4, fontSize: '0.6rem' }}>✓</span>}
                        {msg.is_deleted ? (
                          <span style={{ marginLeft: 8, fontStyle: 'italic' }}>удалено</span>
                        ) : msg.is_edit ? (
                          <span style={{ marginLeft: 8, fontStyle: 'italic' }}>изменено</span>
                        ) : null}
                      </Typography>
                    </Box>
                  </MessageBubble>
                </Box>
              ))}
            </React.Fragment>
          ))}
        </Box>
      </ChatBox>
      <Dialog open={editModal.open} onClose={() => setEditModal({ open: false, message: null })}>
        <Box sx={{ p: 2, display: 'flex', flexDirection: 'column', gap: 2, minWidth: 400 }}>
        <Typography variant="h6">Редактировать сообщение</Typography>
        <TextField
          fullWidth
          multiline
          value={editText}
          onChange={(e) => setEditText(e.target.value)}
          label="Сообщение"
        />
        <Box sx={{ display: 'flex', justifyContent: 'flex-end', gap: 1 }}>
          <Button onClick={() => setEditModal({ open: false, message: null })}>Отмена</Button>
          <Button variant="contained" onClick={handleEditSubmit}>Отправить</Button>
        </Box>
      </Box>
    </Dialog>
        {contextMenu && (
          <Menu
            open={!!contextMenu}
            onClose={() => setContextMenu(null)}
            anchorReference="anchorPosition"
            anchorPosition={
              contextMenu
                ? { top: contextMenu.mouseY, left: contextMenu.mouseX }
                : undefined
            }
          >
            {contextMenu &&
              Date.now() - new Date(contextMenu.message.created_at).getTime() <= 60000 &&
              contextMenu.message.from_me && (
                <MenuItem
                  onClick={() => {
                    const msg = contextMenu.message;
                    setEditModal({
                      open: true,
                      message: {
                        chat_id: msg.chat_id,
                        user_id: userId,
                        platform: msg.platform,
                        message_id: msg.message_id,
                      },
                    });
                    setEditText(msg.text_content);
                    setContextMenu(null);
                  }}
                >
                  Изменить
                </MenuItem>
            )}
            {contextMenu && (
              <MenuItem
                onClick={() => {
                  onReply?.({
                    message_id: contextMenu.message.message_id,
                    chat_id: chatId,
                    user_id: userId,
                    platform: platform,
                    from_me: contextMenu.message.from_me,
                    text_content: contextMenu.message.text_content
                  });
                  setContextMenu(null);
                }}
              >
                Ответить
              </MenuItem>
            )}
          </Menu>
        )}
    </>
  );
};

export default ChatMessagesPanel;