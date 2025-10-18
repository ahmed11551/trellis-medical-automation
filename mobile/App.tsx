import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  Alert,
  Image,
  Dimensions,
  StatusBar,
} from 'react-native';
import { NavigationContainer } from '@react-navigation/native';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { createStackNavigator } from '@react-navigation/stack';
import Icon from 'react-native-vector-icons/MaterialIcons';
import { PaperProvider, Card, Title, Paragraph, Button, FAB } from 'react-native-paper';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useQuery, useMutation, useQueryClient } from 'react-query';
import { useForm, Controller } from 'react-hook-form';
import { launchImageLibrary, launchCamera } from 'react-native-image-picker';
import DocumentPicker from 'react-native-document-picker';
import PushNotification from 'react-native-push-notification';
import NetInfo from '@react-native-netinfo/netinfo';

// API конфигурация
const API_BASE_URL = 'http://localhost:8000';

// Типы
interface User {
  id: number;
  email: string;
  name: string;
  role: string;
  is_active: boolean;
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

interface Document {
  id: number;
  filename: string;
  status: string;
  confidence_score: number;
  created_at: string;
  patient_id?: number;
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

// API функции
const api = {
  async login(email: string, password: string) {
    const response = await fetch(`${API_BASE_URL}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });
    return response.json();
  },

  async getProfile(token: string) {
    const response = await fetch(`${API_BASE_URL}/auth/me`, {
      headers: { 'Authorization': `Bearer ${token}` },
    });
    return response.json();
  },

  async getPatients(token: string) {
    const response = await fetch(`${API_BASE_URL}/patients`, {
      headers: { 'Authorization': `Bearer ${token}` },
    });
    return response.json();
  },

  async getDocuments(token: string) {
    const response = await fetch(`${API_BASE_URL}/documents`, {
      headers: { 'Authorization': `Bearer ${token}` },
    });
    return response.json();
  },

  async getPriorAuths(token: string) {
    const response = await fetch(`${API_BASE_URL}/prior-auths`, {
      headers: { 'Authorization': `Bearer ${token}` },
    });
    return response.json();
  },

  async uploadDocument(token: string, file: any, patientId?: number) {
    const formData = new FormData();
    formData.append('file', file);
    if (patientId) formData.append('patient_id', patientId.toString());

    const response = await fetch(`${API_BASE_URL}/documents/upload`, {
      method: 'POST',
      headers: { 'Authorization': `Bearer ${token}` },
      body: formData,
    });
    return response.json();
  },

  async createPriorAuth(token: string, data: any) {
    const response = await fetch(`${API_BASE_URL}/prior-auths`, {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(data),
    });
    return response.json();
  },

  async approvePriorAuth(token: string, id: number) {
    const response = await fetch(`${API_BASE_URL}/prior-auths/${id}/approve`, {
      method: 'PUT',
      headers: { 'Authorization': `Bearer ${token}` },
    });
    return response.json();
  },
};

// Контекст аутентификации
const AuthContext = React.createContext<{
  user: User | null;
  token: string | null;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}>({
  user: null,
  token: null,
  login: async () => {},
  logout: () => {},
});

// Провайдер аутентификации
const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);

  useEffect(() => {
    loadStoredAuth();
  }, []);

  const loadStoredAuth = async () => {
    try {
      const storedToken = await AsyncStorage.getItem('auth_token');
      if (storedToken) {
        setToken(storedToken);
        const profile = await api.getProfile(storedToken);
        setUser(profile);
      }
    } catch (error) {
      console.error('Error loading stored auth:', error);
    }
  };

  const login = async (email: string, password: string) => {
    try {
      const response = await api.login(email, password);
      setToken(response.access_token);
      await AsyncStorage.setItem('auth_token', response.access_token);
      
      const profile = await api.getProfile(response.access_token);
      setUser(profile);
    } catch (error) {
      throw error;
    }
  };

  const logout = async () => {
    setUser(null);
    setToken(null);
    await AsyncStorage.removeItem('auth_token');
  };

  return (
    <AuthContext.Provider value={{ user, token, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

// Экран входа
const LoginScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const { login } = React.useContext(AuthContext);
  const { control, handleSubmit, formState: { errors } } = useForm();

  const onSubmit = async (data: any) => {
    try {
      await login(data.email, data.password);
    } catch (error) {
      Alert.alert('Ошибка', 'Неверный email или пароль');
    }
  };

  return (
    <View style={styles.container}>
      <StatusBar barStyle="dark-content" backgroundColor="#fff" />
      <View style={styles.loginContainer}>
        <Text style={styles.title}>Trellis Mobile</Text>
        <Text style={styles.subtitle}>Автоматизация медицинских процессов</Text>
        
        <Controller
          control={control}
          name="email"
          rules={{ required: 'Email обязателен' }}
          render={({ field: { onChange, value } }) => (
            <TextInput
              style={styles.input}
              placeholder="Email"
              value={value}
              onChangeText={onChange}
              keyboardType="email-address"
              autoCapitalize="none"
            />
          )}
        />
        {errors.email && <Text style={styles.error}>{errors.email.message}</Text>}

        <Controller
          control={control}
          name="password"
          rules={{ required: 'Пароль обязателен' }}
          render={({ field: { onChange, value } }) => (
            <TextInput
              style={styles.input}
              placeholder="Пароль"
              value={value}
              onChangeText={onChange}
              secureTextEntry
            />
          )}
        />
        {errors.password && <Text style={styles.error}>{errors.password.message}</Text>}

        <Button
          mode="contained"
          onPress={handleSubmit(onSubmit)}
          style={styles.loginButton}
        >
          Войти
        </Button>
      </View>
    </View>
  );
};

// Главный экран
const DashboardScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const { user, token } = React.useContext(AuthContext);
  const queryClient = useQueryClient();

  const { data: analytics } = useQuery(
    'analytics',
    async () => {
      const response = await fetch(`${API_BASE_URL}/analytics/overview`, {
        headers: { 'Authorization': `Bearer ${token}` },
      });
      return response.json();
    },
    { enabled: !!token }
  );

  return (
    <ScrollView style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.welcomeText}>Добро пожаловать, {user?.name}!</Text>
        <Text style={styles.roleText}>{user?.role}</Text>
      </View>

      {analytics && (
        <View style={styles.statsContainer}>
          <Card style={styles.statCard}>
            <Card.Content>
              <Title>Документы</Title>
              <Paragraph>{analytics.total_documents}</Paragraph>
            </Card.Content>
          </Card>
          
          <Card style={styles.statCard}>
            <Card.Content>
              <Title>Пациенты</Title>
              <Paragraph>{analytics.total_patients}</Paragraph>
            </Card.Content>
          </Card>
          
          <Card style={styles.statCard}>
            <Card.Content>
              <Title>Разрешения</Title>
              <Paragraph>{analytics.total_prior_auths}</Paragraph>
            </Card.Content>
          </Card>
          
          <Card style={styles.statCard}>
            <Card.Content>
              <Title>Одобрено</Title>
              <Paragraph>{analytics.approval_rate}%</Paragraph>
            </Card.Content>
          </Card>
        </View>
      )}

      <View style={styles.quickActions}>
        <TouchableOpacity
          style={styles.actionButton}
          onPress={() => navigation.navigate('Documents')}
        >
          <Icon name="description" size={24} color="#fff" />
          <Text style={styles.actionText}>Документы</Text>
        </TouchableOpacity>
        
        <TouchableOpacity
          style={styles.actionButton}
          onPress={() => navigation.navigate('Patients')}
        >
          <Icon name="people" size={24} color="#fff" />
          <Text style={styles.actionText}>Пациенты</Text>
        </TouchableOpacity>
        
        <TouchableOpacity
          style={styles.actionButton}
          onPress={() => navigation.navigate('PriorAuths')}
        >
          <Icon name="assignment" size={24} color="#fff" />
          <Text style={styles.actionText}>Разрешения</Text>
        </TouchableOpacity>
      </View>
    </ScrollView>
  );
};

// Экран документов
const DocumentsScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const { token } = React.useContext(AuthContext);
  const queryClient = useQueryClient();

  const { data: documents, isLoading } = useQuery(
    'documents',
    () => api.getDocuments(token!),
    { enabled: !!token }
  );

  const uploadDocument = useMutation(
    async (file: any) => {
      return api.uploadDocument(token!, file);
    },
    {
      onSuccess: () => {
        queryClient.invalidateQueries('documents');
        Alert.alert('Успех', 'Документ загружен');
      },
      onError: () => {
        Alert.alert('Ошибка', 'Не удалось загрузить документ');
      },
    }
  );

  const handleImagePicker = () => {
    const options = {
      mediaType: 'photo' as const,
      includeBase64: true,
      maxHeight: 2000,
      maxWidth: 2000,
    };

    launchImageLibrary(options, (response) => {
      if (response.assets && response.assets[0]) {
        const file = {
          uri: response.assets[0].uri,
          type: response.assets[0].type,
          name: response.assets[0].fileName || 'image.jpg',
        };
        uploadDocument.mutate(file);
      }
    });
  };

  const handleCamera = () => {
    const options = {
      mediaType: 'photo' as const,
      includeBase64: true,
      maxHeight: 2000,
      maxWidth: 2000,
    };

    launchCamera(options, (response) => {
      if (response.assets && response.assets[0]) {
        const file = {
          uri: response.assets[0].uri,
          type: response.assets[0].type,
          name: response.assets[0].fileName || 'photo.jpg',
        };
        uploadDocument.mutate(file);
      }
    });
  };

  const handleDocumentPicker = async () => {
    try {
      const result = await DocumentPicker.pick({
        type: [DocumentPicker.types.pdf, DocumentPicker.types.images],
      });
      
      if (result[0]) {
        const file = {
          uri: result[0].uri,
          type: result[0].type,
          name: result[0].name,
        };
        uploadDocument.mutate(file);
      }
    } catch (error) {
      console.error('Document picker error:', error);
    }
  };

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.screenTitle}>Документы</Text>
      </View>

      <View style={styles.uploadButtons}>
        <Button
          mode="contained"
          onPress={handleImagePicker}
          style={styles.uploadButton}
        >
          <Icon name="photo-library" size={20} color="#fff" />
          <Text style={styles.buttonText}> Галерея</Text>
        </Button>
        
        <Button
          mode="contained"
          onPress={handleCamera}
          style={styles.uploadButton}
        >
          <Icon name="camera-alt" size={20} color="#fff" />
          <Text style={styles.buttonText}> Камера</Text>
        </Button>
        
        <Button
          mode="contained"
          onPress={handleDocumentPicker}
          style={styles.uploadButton}
        >
          <Icon name="folder-open" size={20} color="#fff" />
          <Text style={styles.buttonText}> Файлы</Text>
        </Button>
      </View>

      <ScrollView style={styles.listContainer}>
        {isLoading ? (
          <Text>Загрузка...</Text>
        ) : (
          documents?.map((doc: Document) => (
            <Card key={doc.id} style={styles.documentCard}>
              <Card.Content>
                <Title>{doc.filename}</Title>
                <Paragraph>Статус: {doc.status}</Paragraph>
                <Paragraph>Уверенность: {(doc.confidence_score * 100).toFixed(1)}%</Paragraph>
                <Paragraph>Создан: {new Date(doc.created_at).toLocaleDateString()}</Paragraph>
              </Card.Content>
            </Card>
          ))
        )}
      </ScrollView>
    </View>
  );
};

// Экран пациентов
const PatientsScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const { token } = React.useContext(AuthContext);

  const { data: patients, isLoading } = useQuery(
    'patients',
    () => api.getPatients(token!),
    { enabled: !!token }
  );

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.screenTitle}>Пациенты</Text>
      </View>

      <ScrollView style={styles.listContainer}>
        {isLoading ? (
          <Text>Загрузка...</Text>
        ) : (
          patients?.map((patient: Patient) => (
            <Card key={patient.id} style={styles.patientCard}>
              <Card.Content>
                <Title>{patient.first_name} {patient.last_name}</Title>
                <Paragraph>Дата рождения: {new Date(patient.date_of_birth).toLocaleDateString()}</Paragraph>
                <Paragraph>Пол: {patient.gender}</Paragraph>
                {patient.phone && <Paragraph>Телефон: {patient.phone}</Paragraph>}
                {patient.email && <Paragraph>Email: {patient.email}</Paragraph>}
              </Card.Content>
            </Card>
          ))
        )}
      </ScrollView>
    </View>
  );
};

// Экран предварительных разрешений
const PriorAuthsScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const { token } = React.useContext(AuthContext);
  const queryClient = useQueryClient();

  const { data: priorAuths, isLoading } = useQuery(
    'priorAuths',
    () => api.getPriorAuths(token!),
    { enabled: !!token }
  );

  const approvePriorAuth = useMutation(
    async (id: number) => {
      return api.approvePriorAuth(token!, id);
    },
    {
      onSuccess: () => {
        queryClient.invalidateQueries('priorAuths');
        Alert.alert('Успех', 'Разрешение одобрено');
      },
      onError: () => {
        Alert.alert('Ошибка', 'Не удалось одобрить разрешение');
      },
    }
  );

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.screenTitle}>Предварительные разрешения</Text>
      </View>

      <ScrollView style={styles.listContainer}>
        {isLoading ? (
          <Text>Загрузка...</Text>
        ) : (
          priorAuths?.map((auth: PriorAuth) => (
            <Card key={auth.id} style={styles.authCard}>
              <Card.Content>
                <Title>Процедура: {auth.procedure_code}</Title>
                <Paragraph>Диагноз: {auth.diagnosis_code}</Paragraph>
                <Paragraph>Страховая: {auth.insurance_provider}</Paragraph>
                <Paragraph>Статус: {auth.status}</Paragraph>
                <Paragraph>Создан: {new Date(auth.created_at).toLocaleDateString()}</Paragraph>
                
                {auth.status === 'pending' && (
                  <Button
                    mode="contained"
                    onPress={() => approvePriorAuth.mutate(auth.id)}
                    style={styles.approveButton}
                  >
                    Одобрить
                  </Button>
                )}
              </Card.Content>
            </Card>
          ))
        )}
      </ScrollView>
    </View>
  );
};

// Навигация
const Tab = createBottomTabNavigator();
const Stack = createStackNavigator();

const MainTabs = () => (
  <Tab.Navigator
    screenOptions={({ route }) => ({
      tabBarIcon: ({ focused, color, size }) => {
        let iconName: string;

        if (route.name === 'Dashboard') {
          iconName = 'dashboard';
        } else if (route.name === 'Documents') {
          iconName = 'description';
        } else if (route.name === 'Patients') {
          iconName = 'people';
        } else if (route.name === 'PriorAuths') {
          iconName = 'assignment';
        } else {
          iconName = 'help';
        }

        return <Icon name={iconName} size={size} color={color} />;
      },
      tabBarActiveTintColor: '#2196F3',
      tabBarInactiveTintColor: 'gray',
    })}
  >
    <Tab.Screen name="Dashboard" component={DashboardScreen} options={{ title: 'Главная' }} />
    <Tab.Screen name="Documents" component={DocumentsScreen} options={{ title: 'Документы' }} />
    <Tab.Screen name="Patients" component={PatientsScreen} options={{ title: 'Пациенты' }} />
    <Tab.Screen name="PriorAuths" component={PriorAuthsScreen} options={{ title: 'Разрешения' }} />
  </Tab.Navigator>
);

const AppNavigator = () => {
  const { user } = React.useContext(AuthContext);

  return (
    <NavigationContainer>
      <Stack.Navigator screenOptions={{ headerShown: false }}>
        {user ? (
          <Stack.Screen name="Main" component={MainTabs} />
        ) : (
          <Stack.Screen name="Login" component={LoginScreen} />
        )}
      </Stack.Navigator>
    </NavigationContainer>
  );
};

// Главный компонент приложения
const App: React.FC = () => {
  useEffect(() => {
    // Настройка push уведомлений
    PushNotification.configure({
      onNotification: function(notification) {
        console.log('NOTIFICATION:', notification);
      },
      requestPermissions: true,
    });

    // Проверка подключения к интернету
    const unsubscribe = NetInfo.addEventListener(state => {
      if (!state.isConnected) {
        Alert.alert('Нет подключения', 'Проверьте подключение к интернету');
      }
    });

    return unsubscribe;
  }, []);

  return (
    <PaperProvider>
      <AuthProvider>
        <AppNavigator />
      </AuthProvider>
    </PaperProvider>
  );
};

// Стили
const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f5f5f5',
  },
  loginContainer: {
    flex: 1,
    justifyContent: 'center',
    padding: 20,
  },
  title: {
    fontSize: 32,
    fontWeight: 'bold',
    textAlign: 'center',
    marginBottom: 10,
    color: '#2196F3',
  },
  subtitle: {
    fontSize: 16,
    textAlign: 'center',
    marginBottom: 40,
    color: '#666',
  },
  input: {
    borderWidth: 1,
    borderColor: '#ddd',
    borderRadius: 8,
    padding: 12,
    marginBottom: 10,
    backgroundColor: '#fff',
  },
  error: {
    color: 'red',
    marginBottom: 10,
  },
  loginButton: {
    marginTop: 20,
    paddingVertical: 8,
  },
  header: {
    padding: 20,
    backgroundColor: '#fff',
    borderBottomWidth: 1,
    borderBottomColor: '#eee',
  },
  welcomeText: {
    fontSize: 24,
    fontWeight: 'bold',
    color: '#333',
  },
  roleText: {
    fontSize: 16,
    color: '#666',
    marginTop: 5,
  },
  screenTitle: {
    fontSize: 24,
    fontWeight: 'bold',
    color: '#333',
  },
  statsContainer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    padding: 10,
  },
  statCard: {
    width: '48%',
    margin: '1%',
  },
  quickActions: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    padding: 20,
  },
  actionButton: {
    backgroundColor: '#2196F3',
    padding: 20,
    borderRadius: 10,
    alignItems: 'center',
    width: '48%',
    margin: '1%',
  },
  actionText: {
    color: '#fff',
    marginTop: 10,
    fontWeight: 'bold',
  },
  uploadButtons: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    padding: 20,
  },
  uploadButton: {
    margin: 5,
    flex: 1,
  },
  buttonText: {
    color: '#fff',
  },
  listContainer: {
    flex: 1,
    padding: 10,
  },
  documentCard: {
    marginBottom: 10,
  },
  patientCard: {
    marginBottom: 10,
  },
  authCard: {
    marginBottom: 10,
  },
  approveButton: {
    marginTop: 10,
  },
});

export default App;
