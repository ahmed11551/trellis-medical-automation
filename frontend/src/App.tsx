import React, { useState, useEffect } from 'react';
import {
  AppBar,
  Toolbar,
  Typography,
  Container,
  Grid,
  Card,
  CardContent,
  CardActions,
  Button,
  TextField,
  Box,
  Chip,
  LinearProgress,
  Alert,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  Divider,
  Paper,
  Tabs,
  Tab,
  IconButton,
  Menu,
  MenuItem
} from '@mui/material';
import {
  Upload as UploadIcon,
  Document as DocumentIcon,
  Person as PersonIcon,
  CheckCircle as CheckCircleIcon,
  Cancel as CancelIcon,
  Analytics as AnalyticsIcon,
  Settings as SettingsIcon,
  Menu as MenuIcon,
  Dashboard as DashboardIcon,
  Assignment as AssignmentIcon,
  People as PeopleIcon
} from '@mui/icons-material';
import { styled } from '@mui/material/styles';

// Стилизованные компоненты
const StyledCard = styled(Card)(({ theme }) => ({
  height: '100%',
  display: 'flex',
  flexDirection: 'column',
  transition: 'transform 0.2s ease-in-out',
  '&:hover': {
    transform: 'translateY(-4px)',
    boxShadow: theme.shadows[8],
  },
}));

const StyledPaper = styled(Paper)(({ theme }) => ({
  padding: theme.spacing(3),
  marginBottom: theme.spacing(2),
}));

// Интерфейсы TypeScript
interface Document {
  id: number;
  filename: string;
  status: string;
  confidence_score: number;
  created_at: string;
  patient_id?: number;
}

interface Patient {
  id: number;
  first_name: string;
  last_name: string;
  date_of_birth: string;
  gender: string;
  phone?: string;
  email?: string;
}

interface PriorAuth {
  id: number;
  patient_id: number;
  procedure_code: string;
  diagnosis_code: string;
  insurance_provider: string;
  status: string;
  created_at: string;
}

interface Analytics {
  total_documents: number;
  total_patients: number;
  total_prior_auths: number;
  approved_prior_auths: number;
  approval_rate: number;
}

// Главный компонент приложения
const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState(0);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [priorAuths, setPriorAuths] = useState<PriorAuth[]>([]);
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadDialogOpen, setUploadDialogOpen] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null);

  const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

  // Загрузка данных
  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    setLoading(true);
    try {
      const [docsRes, patientsRes, priorAuthsRes, analyticsRes] = await Promise.all([
        fetch(`${API_BASE_URL}/documents`),
        fetch(`${API_BASE_URL}/patients`),
        fetch(`${API_BASE_URL}/prior-auths`),
        fetch(`${API_BASE_URL}/analytics/overview`)
      ]);

      if (docsRes.ok) setDocuments(await docsRes.json());
      if (patientsRes.ok) setPatients(await patientsRes.json());
      if (priorAuthsRes.ok) setPriorAuths(await priorAuthsRes.json());
      if (analyticsRes.ok) setAnalytics(await analyticsRes.json());

    } catch (err) {
      setError('Ошибка загрузки данных');
    } finally {
      setLoading(false);
    }
  };

  // Загрузка файла
  const handleFileUpload = async () => {
    if (!selectedFile) return;

    setLoading(true);
    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
      const response = await fetch(`${API_BASE_URL}/documents/upload`, {
        method: 'POST',
        body: formData,
      });

      if (response.ok) {
        const newDocument = await response.json();
        setDocuments(prev => [newDocument, ...prev]);
        setUploadDialogOpen(false);
        setSelectedFile(null);
        loadData(); // Обновляем аналитику
      } else {
        setError('Ошибка загрузки файла');
      }
    } catch (err) {
      setError('Ошибка загрузки файла');
    } finally {
      setLoading(false);
    }
  };

  // Одобрение предварительного разрешения
  const handleApprovePriorAuth = async (id: number) => {
    try {
      const response = await fetch(`${API_BASE_URL}/prior-auths/${id}/approve`, {
        method: 'PUT',
      });

      if (response.ok) {
        setPriorAuths(prev => 
          prev.map(pa => pa.id === id ? { ...pa, status: 'approved' } : pa)
        );
        loadData(); // Обновляем аналитику
      }
    } catch (err) {
      setError('Ошибка одобрения разрешения');
    }
  };

  // Отклонение предварительного разрешения
  const handleDenyPriorAuth = async (id: number) => {
    try {
      const response = await fetch(`${API_BASE_URL}/prior-auths/${id}/deny`, {
        method: 'PUT',
      });

      if (response.ok) {
        setPriorAuths(prev => 
          prev.map(pa => pa.id === id ? { ...pa, status: 'denied' } : pa)
        );
        loadData(); // Обновляем аналитику
      }
    } catch (err) {
      setError('Ошибка отклонения разрешения');
    }
  };

  // Компонент дашборда
  const DashboardTab = () => (
    <Grid container spacing={3}>
      {/* Статистические карточки */}
      <Grid item xs={12} sm={6} md={3}>
        <StyledCard>
          <CardContent>
            <Box display="flex" alignItems="center" mb={2}>
              <DocumentIcon color="primary" sx={{ mr: 1 }} />
              <Typography variant="h6">Документы</Typography>
            </Box>
            <Typography variant="h4" color="primary">
              {analytics?.total_documents || 0}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Обработано документов
            </Typography>
          </CardContent>
        </StyledCard>
      </Grid>

      <Grid item xs={12} sm={6} md={3}>
        <StyledCard>
          <CardContent>
            <Box display="flex" alignItems="center" mb={2}>
              <PeopleIcon color="primary" sx={{ mr: 1 }} />
              <Typography variant="h6">Пациенты</Typography>
            </Box>
            <Typography variant="h4" color="primary">
              {analytics?.total_patients || 0}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Всего пациентов
            </Typography>
          </CardContent>
        </StyledCard>
      </Grid>

      <Grid item xs={12} sm={6} md={3}>
        <StyledCard>
          <CardContent>
            <Box display="flex" alignItems="center" mb={2}>
              <AssignmentIcon color="primary" sx={{ mr: 1 }} />
              <Typography variant="h6">Разрешения</Typography>
            </Box>
            <Typography variant="h4" color="primary">
              {analytics?.total_prior_auths || 0}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Предварительные разрешения
            </Typography>
          </CardContent>
        </StyledCard>
      </Grid>

      <Grid item xs={12} sm={6} md={3}>
        <StyledCard>
          <CardContent>
            <Box display="flex" alignItems="center" mb={2}>
              <CheckCircleIcon color="success" sx={{ mr: 1 }} />
              <Typography variant="h6">Одобрено</Typography>
            </Box>
            <Typography variant="h4" color="success.main">
              {analytics?.approval_rate?.toFixed(1) || 0}%
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Процент одобрения
            </Typography>
          </CardContent>
        </StyledCard>
      </Grid>

      {/* Последние документы */}
      <Grid item xs={12}>
        <StyledPaper>
          <Typography variant="h6" gutterBottom>
            Последние документы
          </Typography>
          <List>
            {documents.slice(0, 5).map((doc) => (
              <ListItem key={doc.id}>
                <ListItemIcon>
                  <DocumentIcon />
                </ListItemIcon>
                <ListItemText
                  primary={doc.filename}
                  secondary={`Статус: ${doc.status} • Уверенность: ${(doc.confidence_score * 100).toFixed(1)}%`}
                />
                <Chip
                  label={doc.status}
                  color={doc.status === 'processed' ? 'success' : 'default'}
                  size="small"
                />
              </ListItem>
            ))}
          </List>
        </StyledPaper>
      </Grid>
    </Grid>
  );

  // Компонент документов
  const DocumentsTab = () => (
    <Grid container spacing={3}>
      <Grid item xs={12}>
        <Box display="flex" justifyContent="space-between" alignItems="center" mb={2}>
          <Typography variant="h5">Документы</Typography>
          <Button
            variant="contained"
            startIcon={<UploadIcon />}
            onClick={() => setUploadDialogOpen(true)}
          >
            Загрузить документ
          </Button>
        </Box>
      </Grid>

      {documents.map((doc) => (
        <Grid item xs={12} sm={6} md={4} key={doc.id}>
          <StyledCard>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                {doc.filename}
              </Typography>
              <Typography variant="body2" color="text.secondary" gutterBottom>
                Статус: {doc.status}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Уверенность: {(doc.confidence_score * 100).toFixed(1)}%
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Создан: {new Date(doc.created_at).toLocaleDateString()}
              </Typography>
            </CardContent>
            <CardActions>
              <Button size="small">Просмотр</Button>
              <Button size="small">Скачать</Button>
            </CardActions>
          </StyledCard>
        </Grid>
      ))}
    </Grid>
  );

  // Компонент предварительных разрешений
  const PriorAuthsTab = () => (
    <Grid container spacing={3}>
      <Grid item xs={12}>
        <Typography variant="h5" gutterBottom>
          Предварительные разрешения
        </Typography>
      </Grid>

      {priorAuths.map((pa) => (
        <Grid item xs={12} key={pa.id}>
          <StyledCard>
            <CardContent>
              <Box display="flex" justifyContent="space-between" alignItems="start">
                <Box>
                  <Typography variant="h6" gutterBottom>
                    Процедура: {pa.procedure_code}
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    Диагноз: {pa.diagnosis_code}
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    Страховая: {pa.insurance_provider}
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    Создан: {new Date(pa.created_at).toLocaleDateString()}
                  </Typography>
                </Box>
                <Chip
                  label={pa.status}
                  color={
                    pa.status === 'approved' ? 'success' :
                    pa.status === 'denied' ? 'error' : 'default'
                  }
                />
              </Box>
            </CardContent>
            {pa.status === 'pending' && (
              <CardActions>
                <Button
                  size="small"
                  color="success"
                  startIcon={<CheckCircleIcon />}
                  onClick={() => handleApprovePriorAuth(pa.id)}
                >
                  Одобрить
                </Button>
                <Button
                  size="small"
                  color="error"
                  startIcon={<CancelIcon />}
                  onClick={() => handleDenyPriorAuth(pa.id)}
                >
                  Отклонить
                </Button>
              </CardActions>
            )}
          </StyledCard>
        </Grid>
      ))}
    </Grid>
  );

  return (
    <Box sx={{ flexGrow: 1 }}>
      {/* Шапка приложения */}
      <AppBar position="static">
        <Toolbar>
          <Typography variant="h6" component="div" sx={{ flexGrow: 1 }}>
            Trellis - Автоматизация медицинских процессов
          </Typography>
          <IconButton
            color="inherit"
            onClick={(e) => setAnchorEl(e.currentTarget)}
          >
            <MenuIcon />
          </IconButton>
          <Menu
            anchorEl={anchorEl}
            open={Boolean(anchorEl)}
            onClose={() => setAnchorEl(null)}
          >
            <MenuItem onClick={() => setAnchorEl(null)}>
              <SettingsIcon sx={{ mr: 1 }} />
              Настройки
            </MenuItem>
          </Menu>
        </Toolbar>
      </AppBar>

      <Container maxWidth="xl" sx={{ mt: 3 }}>
        {/* Ошибки */}
        {error && (
          <Alert severity="error" onClose={() => setError(null)} sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}

        {/* Прогресс загрузки */}
        {loading && <LinearProgress sx={{ mb: 2 }} />}

        {/* Вкладки */}
        <Box sx={{ borderBottom: 1, borderColor: 'divider', mb: 3 }}>
          <Tabs value={currentTab} onChange={(e, newValue) => setCurrentTab(newValue)}>
            <Tab icon={<DashboardIcon />} label="Дашборд" />
            <Tab icon={<DocumentIcon />} label="Документы" />
            <Tab icon={<AssignmentIcon />} label="Разрешения" />
            <Tab icon={<PeopleIcon />} label="Пациенты" />
          </Tabs>
        </Box>

        {/* Содержимое вкладок */}
        {currentTab === 0 && <DashboardTab />}
        {currentTab === 1 && <DocumentsTab />}
        {currentTab === 2 && <PriorAuthsTab />}
        {currentTab === 3 && (
          <Grid container spacing={3}>
            <Grid item xs={12}>
              <Typography variant="h5" gutterBottom>
                Пациенты
              </Typography>
            </Grid>
            {patients.map((patient) => (
              <Grid item xs={12} sm={6} md={4} key={patient.id}>
                <StyledCard>
                  <CardContent>
                    <Typography variant="h6" gutterBottom>
                      {patient.first_name} {patient.last_name}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      Дата рождения: {new Date(patient.date_of_birth).toLocaleDateString()}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      Пол: {patient.gender}
                    </Typography>
                    {patient.phone && (
                      <Typography variant="body2" color="text.secondary">
                        Телефон: {patient.phone}
                      </Typography>
                    )}
                    {patient.email && (
                      <Typography variant="body2" color="text.secondary">
                        Email: {patient.email}
                      </Typography>
                    )}
                  </CardContent>
                </StyledCard>
              </Grid>
            ))}
          </Grid>
        )}

        {/* Диалог загрузки файла */}
        <Dialog open={uploadDialogOpen} onClose={() => setUploadDialogOpen(false)}>
          <DialogTitle>Загрузка документа</DialogTitle>
          <DialogContent>
            <TextField
              type="file"
              fullWidth
              margin="normal"
              onChange={(e) => {
                const file = (e.target as HTMLInputElement).files?.[0];
                setSelectedFile(file || null);
              }}
            />
          </DialogContent>
          <DialogActions>
            <Button onClick={() => setUploadDialogOpen(false)}>Отмена</Button>
            <Button onClick={handleFileUpload} disabled={!selectedFile}>
              Загрузить
            </Button>
          </DialogActions>
        </Dialog>
      </Container>
    </Box>
  );
};

export default App;
