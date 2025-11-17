import axios from 'axios';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add token to requests if available
api.interceptors.request.use((config) => {
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

// Handle unauthorized responses
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      if (typeof window !== 'undefined') {
        localStorage.removeItem('token');
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

export default api;

export interface Limiter {
  id: string;
  name: string;
  limiter_code: string;
  base_url: string;
  budget_limit: number;
  period_type: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface LimiterStats {
  limiter_id: string;
  limiter_name: string;
  period_type: string;
  budget_limit: number;
  current_spend: number;
  remaining_budget: number;
  usage_percentage: number;
  period_start: string;
  period_end: string;
  total_requests: number;
  is_active: boolean;
}

export interface UserStats {
  user_id: string;
  limiter_id?: string;
  limiter_name?: string;
  total_requests: number;
  total_tokens: number;
  total_cost: number;
  requests_today: number;
  tokens_today: number;
  requests_this_minute: number;
  tokens_this_minute: number;
  last_request?: string;
}

export interface CreateLimiterRequest {
  name: string;
  budget_limit: number;
  period_type: string;
  base_url?: string;
}

export interface UpdateLimiterRequest {
  name?: string;
  budget_limit?: number;
  period_type?: string;
  base_url?: string;
  is_active?: boolean;
}

// Auth API
export const authAPI = {
  login: async (username: string, password: string) => {
    const response = await api.post('/api/auth/login', { username, password });
    return response.data;
  },
  logout: async () => {
    const response = await api.post('/api/auth/logout');
    return response.data;
  },
  me: async () => {
    const response = await api.get('/api/auth/me');
    return response.data;
  },
};

// Limiters API
export const limitersAPI = {
  list: async (): Promise<Limiter[]> => {
    const response = await api.get('/api/limiters');
    return response.data;
  },
  get: async (id: string): Promise<Limiter> => {
    const response = await api.get(`/api/limiters/${id}`);
    return response.data;
  },
  create: async (data: CreateLimiterRequest): Promise<Limiter> => {
    const response = await api.post('/api/limiters', data);
    return response.data;
  },
  update: async (id: string, data: UpdateLimiterRequest): Promise<Limiter> => {
    const response = await api.put(`/api/limiters/${id}`, data);
    return response.data;
  },
  delete: async (id: string): Promise<void> => {
    await api.delete(`/api/limiters/${id}`);
  },
  getStats: async (id: string): Promise<LimiterStats> => {
    const response = await api.get(`/api/limiters/${id}/stats`);
    return response.data;
  },
};

// Stats API
export const statsAPI = {
  getAll: async (): Promise<UserStats[]> => {
    const response = await api.get('/api/stats');
    return response.data;
  },
  getUser: async (userId: string): Promise<UserStats> => {
    const response = await api.get(`/api/stats/${userId}`);
    return response.data;
  },
};
