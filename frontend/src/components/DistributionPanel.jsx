import { useState, useEffect } from "react";
import {
  Box,
  Typography,
  Button,
  Table,
  TableHead,
  TableRow,
  TableCell,
  TableBody,
  Select,
  MenuItem,
  Checkbox,
  ListItemText,
  Tooltip,
  Chip,
} from "@mui/material";
import config from "../config";

const PLATFORM_LABELS = {
  avito: "Авито",
  whatsapp: "WhatsApp",
  vk: "ВКонтакте",
};

const DistributionPanel = ({ onBack, onNavigateToAll }) => {
  const [accountsData, setAccountsData] = useState([]);
  const [userData, setUserData] = useState([]);
  const [assignments, setAssignments] = useState({});
  const [currentWorkplace, setCurrentWorkplace] = useState("");

  useEffect(() => {
    const token = localStorage.getItem("token");
    fetch(`${config.API_URL}/management/destribution/`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((res) => {
        if (!res.ok) {
          if (res.status === 401) throw new Error('Требуется авторизация');
          throw new Error('Ошибка загрузки данных');
        }
        return res.json();
      })
      .then((data) => {
        setAccountsData(data.result.accounts_data);
        setUserData(data.result.user_data);
        setCurrentWorkplace(data.result.workplace || "Не указан");
        const initialAssignments = {};
        data.result.current_distribution.forEach((dist) => {
          if (!initialAssignments[dist.account_id]) {
            initialAssignments[dist.account_id] = [];
          }
          initialAssignments[dist.account_id].push(dist.user_id);
        });
        setAssignments(initialAssignments);
      })
      .catch((err) => {
        setAccountsData([]);
        setUserData([]);
        setCurrentWorkplace('');
        alert(err.message);
      });
  }, []);

  const handleAssign = (accountId, userIds) => {
    setAssignments((prev) => ({ ...prev, [accountId]: userIds }));
  };

  const handleSave = async () => {
    const token = localStorage.getItem("token");
    const distributionMap = {};

    Object.entries(assignments).forEach(([account_user_id, user_ids]) => {
      const platform = accountsData.find((a) => a.user_id == account_user_id)?.platform || "";
      user_ids.forEach((user_id) => {
        if (!distributionMap[user_id]) distributionMap[user_id] = [];
        distributionMap[user_id].push({
          account_user_id,
          account_platform: platform,
        });
      });
    });

    const formatted = Object.entries(distributionMap).map(([user_id, accounts]) => ({
      [user_id]: accounts,
    }));

    await fetch(`${config.API_URL}/management/distribute_users/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ distribution: formatted }),
    });
    alert("Распределение сохранено");
  };

  return (
    <Box sx={{ p: 3 }}>
      <Box sx={{ 
        display: 'flex', 
        justifyContent: 'space-between', 
        alignItems: 'center',
        mb: 2,
        flexWrap: 'wrap',
        gap: 2
      }}>
        <Typography variant="h5">
          Распределение аккаунтов
        </Typography>
        
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
          <Typography variant="subtitle1">
            Ваш текущий адрес:
          </Typography>
          <Chip 
            label={currentWorkplace} 
            color="primary"
            variant="outlined"
            sx={{ 
              fontSize: '1rem',
              padding: '0.5rem',
              borderWidth: '2px'
            }}
          />
        </Box>
      </Box>

      <Box sx={{ display: 'flex', gap: 2, mb: 2 }}>
        <Button variant="outlined" onClick={onBack}>
          Назад к чатам
        </Button>
        <Button 
          onClick={onNavigateToAll} 
          variant="outlined"
          sx={{ ml: 2 }}
        >
          Показать распределение по всем точкам
        </Button>
      </Box>
      <Table size="small">
        <TableHead>
          <TableRow>
            <TableCell>Аккаунт</TableCell>
            <TableCell>Платформа</TableCell>
            <TableCell sx={{ width: 320 }}>Ответственные</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {accountsData.map((acc) => {
            const selectedUsers = assignments[acc.user_id] || [];
            const selectedNames = selectedUsers
              .map((id) => userData.find((u) => u.user_id === id)?.name)
              .filter(Boolean);
            const label = selectedNames.length
              ? selectedNames.join(", ")
              : "--- Нет ответственных ---";
            const displayName = acc.platform === 'vk' ? acc.name : acc.name;
            return (
              <TableRow key={`${acc.platform}-${acc.user_id}`}>
                <TableCell>{displayName}</TableCell>
                <TableCell>{PLATFORM_LABELS[acc.platform] || acc.platform}</TableCell>
                <TableCell>
                  <Tooltip title={label} placement="top-start">
                    <Select
                      multiple
                      value={selectedUsers}
                      onChange={(e) => handleAssign(acc.user_id, e.target.value)}
                      renderValue={() =>
                        label.length > 35 ? `${label.slice(0, 35)}...` : label
                      }
                      fullWidth
                      size="small"
                      MenuProps={{
                        PaperProps: {
                          style: {
                            maxHeight: 240,
                          },
                        },
                      }}
                      sx={{
                        minWidth: 280,
                        maxWidth: 280,
                        whiteSpace: "nowrap",
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        display: "block",
                      }}
                    >
                      {userData.map((user) => (
                        <MenuItem key={user.user_id} value={user.user_id}>
                          <Checkbox checked={selectedUsers.includes(user.user_id)} />
                          <ListItemText primary={user.name} />
                        </MenuItem>
                      ))}
                    </Select>
                  </Tooltip>
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
      <Button variant="contained" sx={{ mt: 2 }} onClick={handleSave}>
        Сохранить
      </Button>
    </Box>
  );
};

export default DistributionPanel;