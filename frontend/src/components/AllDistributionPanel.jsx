// src/components/AllDistributionPanel.jsx
import { useEffect, useState } from "react";
import {
  Box,
  Typography,
  Button,
  Table,
  TableHead,
  TableRow,
  TableCell,
  TableBody,
  Paper,
  Tooltip,
  Collapse,
  IconButton
} from "@mui/material";
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import ExpandLessIcon from '@mui/icons-material/ExpandLess';
import config from "../config";
import AvitoIcon from "./icons/AvitoIcon";
import WhatsAppIcon from "@mui/icons-material/WhatsApp";
import VkIcon from "./icons/VkIcon";

const PLATFORM_ICONS = {
  avito: <AvitoIcon style={{ verticalAlign: 'middle', marginRight: 4 }} fontSize="small" />,
  whatsapp: <WhatsAppIcon style={{ color: '#25D366', verticalAlign: 'middle', marginRight: 4 }} fontSize="small" />,
  vk: <VkIcon style={{ color: '#2787F5', verticalAlign: 'middle', marginRight: 4 }} fontSize="small" />,
};

// Градиенты для заголовков, linear-gradient(90deg, ...) для движения слева направо
const WORKPLACE_COLORS = [
  "linear-gradient(90deg, #11998e, #fff, #11998e, #000, #11998e)", // зелёный
  "linear-gradient(90deg, #7b4397, #fff, #7b4397, #000, #7b4397)", // фиолетово-бордовый
  "linear-gradient(90deg, #396afc, #fff, #396afc, #000, #396afc)", // синий
  "linear-gradient(90deg, #b31217, #fff, #b31217, #000, #b31217)", // бордовый
];

const getWorkplaceColor = (idx) => WORKPLACE_COLORS[idx % WORKPLACE_COLORS.length];

const AnimatedBar = ({ children, color, expanded, onClick }) => (
  <Box
    onClick={onClick}
    sx={{
      width: '100%',
      py: 1.5,
      mb: 2,
      borderRadius: 2,
      fontWeight: 700,
      fontSize: 22,
      color: '#fff',
      background: color,
      textAlign: 'center',
      letterSpacing: 1,
      boxShadow: 2,
      textShadow: '0 2px 8px rgba(0,0,0,0.10)',
      userSelect: 'none',
      backgroundSize: '200% 100%',
      backgroundPosition: '0% 0%',
      cursor: 'pointer',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      transition: 'box-shadow 0.2s',
      animation: 'gradient-move 7s linear infinite',
      '&:hover': {
        boxShadow: '0 0 16px 2px rgba(0,0,0,0.15), 0 0 24px 4px #fff8',
        filter: 'brightness(1.08)',
      },
      '@keyframes gradient-move': {
        '0%': { backgroundPosition: '0% 0%' },
        '100%': { backgroundPosition: '100% 0%' },
      },
    }}
  >
    <span style={{ flex: 1 }}>{children}</span>
    <IconButton size="small" sx={{ color: '#fff', ml: 1 }}>
      {expanded ? <ExpandLessIcon /> : <ExpandMoreIcon />}
    </IconButton>
  </Box>
);

const AllDistributionPanel = ({ onBack }) => {
  const [data, setData] = useState([]);
  const [expanded, setExpanded] = useState({});

  useEffect(() => {
    const token = localStorage.getItem("token");
    fetch(`${config.API_URL}/management/all_distribution/`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((res) => res.json())
      .then((res) => {
        setData(res.result || []);
        // По умолчанию все секции открыты
        const exp = {};
        (res.result || []).forEach((w, idx) => {
          exp[w.workplace] = true;
        });
        exp['unassigned'] = true;
        setExpanded(exp);
      });
  }, []);

  // Определяем нераспределённые аккаунты (у которых нет workplace или Без точки)
  const unassigned = data.find(w => w.workplace === 'Без точки');
  const workplaces = data.filter(w => w.workplace !== 'Без точки');

  // Собираем всех сотрудников по всем точкам
  const allUsers = new Set();
  data.forEach(w => w.users.forEach(u => allUsers.add(u.user_name)));
  const users = Array.from(allUsers);

  // Максимальное количество аккаунтов на одной точке для ширины таблицы
  const getMaxAccounts = (workplace) => {
    const wp = data.find(w => w.workplace === workplace);
    if (!wp) return 0;
    return Math.max(...wp.users.map(u => u.accounts.length || 0), 1);
  };

  // Проверка: есть ли реально нераспределённые аккаунты
  const hasUnassigned = unassigned && unassigned.users.some(u => u.accounts.length > 0);

  return (
    <Box sx={{ p: 3 }}>
      <Button variant="outlined" onClick={onBack} sx={{ mb: 2 }}>
        Назад
      </Button>
      {/* Нераспределённые аккаунты */}
      <AnimatedBar
        color={getWorkplaceColor(0)}
        expanded={expanded['unassigned']}
        onClick={() => setExpanded(e => ({ ...e, unassigned: !e.unassigned }))}
      >
        Нераспределённые аккаунты
      </AnimatedBar>
      <Collapse in={expanded['unassigned']}>
        {unassigned && unassigned.users.length > 0 ? (
          <Paper sx={{ p: 2, mb: 4 }}>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell sx={{ fontWeight: "bold" }}>Платформа</TableCell>
                  {[...Array(Math.max(...unassigned.users.map(u => u.accounts.length)))].map((_, idx) => (
                    <TableCell key={idx} sx={{ fontWeight: "bold" }}>Аккаунт {idx + 1}</TableCell>
                  ))}
                </TableRow>
              </TableHead>
              <TableBody>
                {unassigned.users.map(user => (
                  <TableRow key={user.user_name}>
                    <TableCell sx={{ fontWeight: 600, fontSize: 18 }}>
                      {PLATFORM_ICONS[user.user_name.toLowerCase()]}
                      {user.user_name}
                    </TableCell>
                    {[...Array(Math.max(...unassigned.users.map(u => u.accounts.length)))].map((_, idx) => (
                      <TableCell key={idx}>
                        {user.accounts[idx] ? (
                          <Tooltip title={user.accounts[idx].name}>
                            <span style={{ display: 'inline-flex', alignItems: 'center' }}>
                              {PLATFORM_ICONS[user.accounts[idx].platform]}
                              {user.accounts[idx].name}
                            </span>
                          </Tooltip>
                        ) : (
                          <span style={{ color: '#bbb' }}>—</span>
                        )}
                      </TableCell>
                    ))}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Paper>
        ) : null}
      </Collapse>
      {/* По точкам */}
      {workplaces.map((wp, idx) => (
        <Box key={wp.workplace} sx={{ mb: 5 }}>
          <AnimatedBar
            color={getWorkplaceColor(idx + 1)}
            expanded={expanded[wp.workplace]}
            onClick={() => setExpanded(e => ({ ...e, [wp.workplace]: !e[wp.workplace] }))}
          >
            {wp.workplace}
          </AnimatedBar>
          <Collapse in={expanded[wp.workplace]}>
            <Paper sx={{ p: 2 }}>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell sx={{ fontWeight: "bold" }}>№</TableCell>
                    <TableCell sx={{ fontWeight: "bold" }}>Сотрудник</TableCell>
                    {[...Array(getMaxAccounts(wp.workplace))].map((_, idx) => (
                      <TableCell key={idx} sx={{ fontWeight: "bold" }}>Аккаунт {idx + 1}</TableCell>
                    ))}
                  </TableRow>
                </TableHead>
                <TableBody>
                  {users
                    .filter(user_name => !['Avito', 'Whatsapp', 'Vk'].includes(user_name))
                    // Сортировка: сначала с аккаунтами, потом без
                    .sort((a, b) => {
                      const aHas = (wp.users.find(u => u.user_name === a)?.accounts.length || 0) > 0;
                      const bHas = (wp.users.find(u => u.user_name === b)?.accounts.length || 0) > 0;
                      if (aHas === bHas) return 0;
                      return aHas ? -1 : 1;
                    })
                    .map((user_name, rowIdx) => {
                      const user = wp.users.find(u => u.user_name === user_name);
                      return (
                        <TableRow key={user_name}>
                          <TableCell>{rowIdx + 1}</TableCell>
                          <TableCell><b>{user_name}</b></TableCell>
                          {[...Array(getMaxAccounts(wp.workplace))].map((_, idx) => (
                            <TableCell key={idx}>
                              {user && user.accounts[idx] ? (
                                <Tooltip title={user.accounts[idx].name}>
                                  <span style={{ display: 'inline-flex', alignItems: 'center' }}>
                                    {PLATFORM_ICONS[user.accounts[idx].platform]}
                                    {user.accounts[idx].name}
                                  </span>
                                </Tooltip>
                              ) : (
                                <span style={{ color: '#bbb' }}>—</span>
                              )}
                            </TableCell>
                          ))}
                        </TableRow>
                      );
                    })}
                </TableBody>
              </Table>
            </Paper>
          </Collapse>
        </Box>
      ))}
    </Box>
  );
};

export default AllDistributionPanel;