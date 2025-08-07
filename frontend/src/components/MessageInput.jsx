import React, { useState, useRef, useEffect, useCallback } from "react";
import {
  Stack,
  TextField,
  Button,
  IconButton,
  Popover,
  Typography,
  Box,
  List,
  ListItem,
  ListItemText,
  CircularProgress,
} from "@mui/material";
import { AttachFile, Category, Delete, Mic, Stop } from "@mui/icons-material";
import config from "../config";
import { useTheme } from '@mui/material/styles';
import { v4 as uuidv4 } from 'uuid';


const MessageInput = React.memo(({ onSend, chatPlatform, replyMessage, onCancelReply, setPendingImages, pendingImages }) => {
  const [message, setMessage] = useState("");
  const [file, setFile] = useState(null);
  const fileInputRef = useRef(null);
  const [anchorEl, setAnchorEl] = useState(null);
  const [templates, setTemplates] = useState([]);
  const [showInlineTemplates, setShowInlineTemplates] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [audioChunks, setAudioChunks] = useState([]);
  const [recordingTime, setRecordingTime] = useState(0);
  const mediaRecorderRef = useRef(null);
  const timerRef = useRef(null);
  const [isVoiceRecordingFile, setIsVoiceRecordingFile] = useState(false);
  const theme = useTheme();
  const [sendError, setSendError] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);

  const fetchTemplates = useCallback(async () => {
    const token = localStorage.getItem("token");
    const res = await fetch(`${config.API_URL}/management/templates/`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const data = await res.json();
    setTemplates(data);
  }, []);

  useEffect(() => {
    fetchTemplates();
  }, [fetchTemplates]);

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream, {
        mimeType: 'audio/webm;codecs=opus',
      });
      mediaRecorderRef.current = mediaRecorder;
      const chunks = [];
      setAudioChunks(chunks);

      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) {
          chunks.push(e.data);
        }
      };
      mediaRecorder.onstop = () => {
        const audioBlob = new Blob(chunks, { type: 'audio/webm' });
        const audioFile = new File([audioBlob], 'voice-message.webm', {
          type: 'audio/webm',
        });

        if (!isValidFile(audioFile)) return;

        setFile(audioFile);
        setIsVoiceRecordingFile(true);
      };

      mediaRecorder.start();
      setIsRecording(true);
      setRecordingTime(0);

      // Таймер записи
      timerRef.current = setInterval(() => {
        setRecordingTime((prev) => prev + 1);
      }, 1000);
    } catch (error) {
      console.error("Error accessing microphone:", error);
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      mediaRecorderRef.current.stream.getTracks().forEach((track) => track.stop());
      clearInterval(timerRef.current);
      setIsRecording(false);
    }
  };

  const handleRecordVoice = () => {
    if (isRecording) {
      stopRecording();
    } else {
      startRecording();
    }
  };

  const formatTime = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  };

  const handleChange = (e) => {
    const value = e.target.value;
    setMessage(value);
    setShowInlineTemplates(value.startsWith("/"));
  };

  const handleSend = async () => {
    if (message.trim() || file) {
      try {
        let tempId = null;
        if (file && chatPlatform === 'vk') {
          tempId = uuidv4();
          setPendingImages(prev => [...prev, { tempId, file }]);
        }
        await onSend(
          message,
          file,
          replyMessage
            ? `${replyMessage.from_me}_${replyMessage.chat_id}_${replyMessage.message_id}`
            : null,
          tempId
        );
        setMessage('');
        setFile(null);
        if (fileInputRef.current) fileInputRef.current.value = '';
        onCancelReply?.();
        setSendError(null);
        setImagePreview(null);
      } catch (error) {
        setSendError(error?.message || 'Ошибка при отправке');
        console.error('Ошибка при отправке:', error);
      }
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleUseTemplate = async (text, attachment) => {
    let blobFile = null;

    if (attachment) {
      const response = await fetch(
        `${config.MINIO_URL}/${config.MINIO_BUCKET_NAME}/${attachment}`
      );
      const blob = await response.blob();
      blobFile = new File([blob], attachment.split("/").pop(), { type: blob.type });
    }

    setMessage(text);
    setFile(blobFile);
    setShowInlineTemplates(false);
    setAnchorEl(null);
  };

  const handlePaste = useCallback((e) => {
    const items = e.clipboardData?.items;
    if (!items) return;

    for (const item of items) {
      if (item.type.startsWith("image/")) {
        const blob = item.getAsFile();
        if (blob && isValidFile(blob)) {
          setFile(blob);
        }
        break;
      }
    }
  }, []);
  const isValidFile = (file) => {
    const MAX_SIZE_MB = 20;
    const isImage = file.type.startsWith("image/");
    const isAudio = file.type.startsWith("audio/") || ["audio/webm", "audio/ogg", "audio/mpeg"].includes(file.type);
    const isTooLarge = file.size > MAX_SIZE_MB * 1024 * 1024;

    if (isTooLarge) {
      alert("Файл превышает 20MB.");
      return false;
    }

    if (chatPlatform === "avito" && !isImage) {
      alert("В чатах Авито разрешены только изображения.");
      return false;
    }
    if (chatPlatform === "vk" && !(isImage || isAudio)) {
      alert("В VK разрешены только изображения и аудио.");
      return false;
    }
    return true;
  };

  useEffect(() => {
    window.addEventListener("paste", handlePaste);
    return () => {
      window.removeEventListener("paste", handlePaste);
      if (isRecording) stopRecording();
    };
  }, [handlePaste, isRecording]);

  useEffect(() => {
    if (file && file.type.startsWith('image/')) {
      const reader = new FileReader();
      reader.onload = (e) => setImagePreview(e.target.result);
      reader.readAsDataURL(file);
    } else {
      setImagePreview(null);
    }
  }, [file]);

  return (
    <Box
      sx={{
        p: 1,
        borderTop: `1px solid ${theme.palette.divider}`,
        backgroundColor: theme.palette.background.paper,
        borderRadius: 2,
        boxShadow: theme.palette.mode === 'dark' ? 6 : 1,
        transition: 'background-color 0.2s',
      }}
      onDrop={e => {
        e.preventDefault();
        const file = e.dataTransfer.files[0];
        if (file && isValidFile(file)) {
          setFile(file);
          setIsVoiceRecordingFile(false);
        }
      }}
      onDragOver={e => e.preventDefault()}
    >
      {sendError && (
        <Box sx={{ color: 'red', mb: 1 }}>{sendError}</Box>
      )}
      {replyMessage && (
        <Box sx={{ p: 1, mb: 1, borderLeft: '4px solid #1976d2', backgroundColor: '#f0f0f0', borderRadius: 1 }}>
          <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <Typography variant="body2" color="text.secondary">
              Ответ на: {replyMessage.text_content?.slice(0, 50) || 'Вложение'}
            </Typography>
            <Button size="small" onClick={onCancelReply}>✕</Button>
          </Box>
        </Box>
      )}
      {imagePreview && (
        <Box sx={{ display: 'flex', alignItems: 'center', mb: 1, gap: 2 }}>
          <img src={imagePreview} alt="preview" style={{ maxHeight: 80, maxWidth: 120, borderRadius: 8, border: '1px solid #ccc' }} onError={e => { e.target.onerror = null; e.target.src = '/fallback.png'; }} />
          <Box>
            <div style={{ fontSize: 13, color: '#555' }}>{file?.name}</div>
            <Button size="small" color="error" onClick={() => { setFile(null); setImagePreview(null); if (fileInputRef.current) fileInputRef.current.value = ''; }}>
              Удалить
            </Button>
          </Box>
        </Box>
      )}
      {/* Превью аудиосообщения для VK */}
      {file && file.type === 'audio/webm' && chatPlatform === 'vk' && (
        <Box sx={{ display: 'flex', alignItems: 'center', mb: 1, gap: 2 }}>
          <audio controls src={URL.createObjectURL(file)} style={{ maxWidth: 200 }} />
          <Box>
            <div style={{ fontSize: 13, color: '#555' }}>{file.name}</div>
            <Button size="small" color="error" onClick={() => { setFile(null); if (fileInputRef.current) fileInputRef.current.value = ''; }}>
              Удалить
            </Button>
          </Box>
        </Box>
      )}
      <Stack direction="row" spacing={1} alignItems="center">
        {/* Кнопки слева от поля ввода */}
        <IconButton component="label" color="primary" sx={{ border: `1px solid ${theme.palette.divider}`, bgcolor: theme.palette.action.hover, '&:hover': { bgcolor: theme.palette.action.selected } }}>
          <AttachFile />
          <input
            ref={fileInputRef}
            type="file"
            hidden
            accept={chatPlatform === 'vk' ? 'image/*,audio/*' : undefined}
            onChange={(e) => {
              const selectedFile = e.target.files[0];
              if (!selectedFile || !isValidFile(selectedFile)) return;
              setFile(selectedFile);
              setIsVoiceRecordingFile(false);
            }}
            disabled={!!file}
          />
        </IconButton>
        <IconButton
          onClick={(e) => setAnchorEl(e.currentTarget)}
          color="primary"
          sx={{ border: `1px solid ${theme.palette.divider}`, bgcolor: theme.palette.action.hover, '&:hover': { bgcolor: theme.palette.action.selected } }}
        >
          <Category />
        </IconButton>
        {/* Поле ввода сообщения */}
        <TextField
          fullWidth
          autoComplete="off"
          label="Введите сообщение"
          variant="outlined"
          size="small"
          value={message}
          onChange={handleChange}
          onKeyDown={handleKeyDown}
          multiline
          InputProps={{
            style: {
              background: theme.palette.background.paper,
              color: theme.palette.text.primary,
              borderRadius: 8,
            },
          }}
          InputLabelProps={{
            style: {
              color: theme.palette.text.secondary,
            },
          }}
          sx={{
            '& .MuiOutlinedInput-root': {
              '& fieldset': {
                borderColor: theme.palette.divider,
              },
              '&:hover fieldset': {
                borderColor: theme.palette.primary.main,
              },
              '&.Mui-focused fieldset': {
                borderColor: theme.palette.primary.main,
              },
            },
            '& input, & textarea': {
              color: theme.palette.text.primary,
              background: 'none',
            },
          }}
        />
        {/* Кнопки справа от поля ввода */}
        <Button
          variant="contained"
          color="primary"
          onClick={handleSend}
          disabled={!message.trim() && !file}
          sx={{
            boxShadow: theme.palette.mode === 'dark' ? 4 : 1,
            transition: 'background 0.2s',
          }}
        >
          Отправить
        </Button>
        <IconButton
          onClick={handleRecordVoice}
          color={isRecording ? "secondary" : "primary"}
          sx={{ border: `1px solid ${theme.palette.divider}`, bgcolor: theme.palette.action.hover, '&:hover': { bgcolor: theme.palette.action.selected } }}
        >
          {isRecording ? <Stop /> : <Mic />}
        </IconButton>
      </Stack>

      {/* Отображение информации о записи или прикреплённом файле */}
      {isRecording && (
        <Box sx={{ mt: 1, display: "flex", alignItems: "center", gap: 1 }}>
          <CircularProgress size={20} color="secondary" />
          <Typography variant="body2" color="textSecondary">
            Идёт запись: {formatTime(recordingTime)}
          </Typography>
          <Button size="small" onClick={stopRecording}>
            Завершить
          </Button>
        </Box>
      )}

      {file && !isRecording && (
        <Typography
          variant="body2"
          sx={{ mt: 1, display: "flex", alignItems: "center", gap: 1 }}
        >
          {isVoiceRecordingFile
            ? "🎤 Голосовое сообщение"
            : `📎 ${file.name}`}
          <IconButton
            size="small"
            onClick={() => {
              setFile(null);
              setIsVoiceRecordingFile(false);
              if (fileInputRef.current) fileInputRef.current.value = "";
            }}
          >
            <Delete fontSize="small" />
          </IconButton>
        </Typography>
      )}

      {showInlineTemplates && templates.length > 0 && (
        <Box
          sx={{
            mt: 1,
            border: "1px solid #ccc",
            borderRadius: 1,
            backgroundColor: "#fff",
            maxHeight: 200,
            overflowY: "auto",
          }}
        >
          {templates.map((tpl) => (
            <ListItem
              key={tpl.id}
              button
              onClick={() => handleUseTemplate(tpl.text, tpl.attachment)}
            >
              <ListItemText
                primary={
                  <Typography noWrap sx={{ maxWidth: "180px" }}>
                    {tpl.name}
                  </Typography>
                }
                secondary={
                  <Typography
                    variant="body2"
                    sx={{
                      whiteSpace: "nowrap",
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      maxWidth: "180px",
                    }}
                  >
                    {tpl.text}
                  </Typography>
                }
              />
            </ListItem>
          ))}
        </Box>
      )}

      <Popover
        open={Boolean(anchorEl)}
        anchorEl={anchorEl}
        onClose={() => setAnchorEl(null)}
        anchorOrigin={{ vertical: "top", horizontal: "left" }}
        transformOrigin={{ vertical: "bottom", horizontal: "left" }}
      >
        <Box sx={{ p: 2, minWidth: 400, maxWidth: 400, width: "100%" }}>
          <List dense>
            {templates.map((tpl) => (
              <ListItem
                key={tpl.id}
                disableGutters
                button
                onClick={() => handleUseTemplate(tpl.text, tpl.attachment)}
              >
                <ListItemText
                  primary={tpl.name}
                  secondary={tpl.text}
                  primaryTypographyProps={{ noWrap: true }}
                  secondaryTypographyProps={{
                    noWrap: true,
                    sx: {
                      whiteSpace: "nowrap",
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                    },
                  }}
                />
              </ListItem>
            ))}
          </List>
        </Box>
      </Popover>

      {file && (
        <Box sx={{ mt: 1, mb: 1 }}>
          <img src={URL.createObjectURL(file)} alt="preview" style={{ maxWidth: 200, maxHeight: 200, borderRadius: 8 }} onError={e => { e.target.onerror = null; e.target.src = '/fallback.png'; }} />
        </Box>
      )}
    </Box>
  );
});

export default MessageInput;