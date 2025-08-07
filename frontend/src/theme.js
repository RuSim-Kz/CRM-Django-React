import { createTheme } from '@mui/material/styles';

// Светлая тема
export const lightTheme = createTheme({
  palette: {
    mode: 'light',
    background: {
      default: '#edeae6', // основной фон белый
      paper: '#fff',     // карточки, сообщения и т.д.
    },
    primary: {
      main: '#1976d2',
    },
    secondary: {
      main: '#9c27b0',
    },
    text: {
      primary: '#222',
      secondary: '#555',
    },
    divider: '#e0e0e0',
  },
});

// Тёмная тема
export const darkTheme = createTheme({
  palette: {
    mode: 'dark',
    background: {
      default: '#181A20',
      paper: '#23272b',
    },
    primary: {
      main: '#2196f3',
    },
    secondary: {
      main: '#90caf9',
    },
    text: {
      primary: '#e3eafc',
      secondary: '#b0b8c9',
      disabled: '#6c7a89',
    },
    divider: '#23272b',
  },
});

export const tealTheme = createTheme({
  palette: {
    mode: 'light',
    background: {
      default: '#e0f7fa',
      paper: '#b2ebf2',
      chatArea: '#c2e4e7',
    },
    primary: { main: '#009688' },
    secondary: { main: '#4dd0e1' },
    text: {
      primary: '#004d40',
      secondary: '#00796b',
      disabled: '#80cbc4',
    },
    divider: '#b2ebf2',
    bubble: {
      own: '#7fd8d8',
      ownHover: '#5fc9c9',
      other: '#e0f7fa',
      otherHover: '#b2ebf2',
      time: '#4b7b7b',
      border: '#7fd8d8',
    },
    chatList: {
      background: '#e0f7fa',
      backgroundHover: '#b2ebf2',
      selected: '#b2ebf2',
      selectedHover: '#a0e9de',
      unread: '#b2f7ef',
      unreadHover: '#a0e9de',
    },
  },
});

export const pinkTheme = createTheme({
  palette: {
    mode: 'light',
    background: {
      default: '#fff0f6',
      paper: '#ffd6e0',
      chatArea: '#f8c6d8',
    },
    primary: { main: '#ec407a' },
    secondary: { main: '#f06292' },
    text: {
      primary: '#ad1457',
      secondary: '#d81b60',
      disabled: '#f8bbd0',
    },
    divider: '#ffd6e0',
    bubble: {
      own: '#f48fb1',
      ownHover: '#f06292',
      other: '#fff0f6',
      otherHover: '#ffd6e0',
      time: '#a05b7c',
      border: '#e3a5b1',
    },
    chatList: {
      background: '#fff0f6',
      backgroundHover: '#ffd6e0',
      selected: '#ffd6e0',
      selectedHover: '#ffb6c1',
      unread: '#ffb6c1',
      unreadHover: '#ffd6e0',
    },
  },
});

export const violetTheme = createTheme({
  palette: {
    mode: 'light',
    background: {
      default: '#ede7f6',
      paper: '#d1c4e9',
      chatArea: '#b39ddb',
    },
    primary: { main: '#7c4dff' },
    secondary: { main: '#b388ff' },
    text: {
      primary: '#4527a0',
      secondary: '#7e57c2',
      disabled: '#b39ddb',
    },
    divider: '#d1c4e9',
    bubble: {
      own: '#9575cd',
      ownHover: '#7e57c2',
      other: '#ede7f6',
      otherHover: '#d1c4e9',
      time: '#6a5ca4',
      border: '#b39ddb',
    },
    chatList: {
      background: '#ede7f6',
      backgroundHover: '#d1c4e9',
      selected: '#d1c4e9',
      selectedHover: '#b39ddb',
      unread: '#b388ff',
      unreadHover: '#d1c4e9',
    },
  },
}); 