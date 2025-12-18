import { useAuthStore } from '@/store/useAuthStore';

const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export const API_BASE_URL = `${BASE_URL}/api/v1`;
export const AUTH_API_URL = `${BASE_URL}/api/v1/auth`;
export const BUDGET_API_URL = `${BASE_URL}/api/v1/budget`;
export const REPORT_API_URL = `${BASE_URL}/api/v1/report`;
export const REPORTS_API_URL = `${BASE_URL}/api/v1/reports`;
export const FIN_ED_API_URL = `${BASE_URL}/api/v1/education`;

export const getAuthHeaders = (): HeadersInit => {
  const accessToken = localStorage.getItem('access_token') || useAuthStore.getState().accessToken;
  
  return {
    'Content-Type': 'application/json',
    ...(accessToken && { 'Authorization': `Bearer ${accessToken}` }),
  };
};

export const apiRequest = async <T>(
  url: string,
  options: RequestInit = {}
): Promise<T> => {
  const response = await fetch(url, {
    ...options,
    headers: {
      ...getAuthHeaders(),
      ...options.headers,
    },
  });

  if (!response.ok) {
    if (response.status === 401 || response.status === 403) {
      localStorage.removeItem('access_token');
      localStorage.removeItem('refresh_token');
      // App routes auth screens under /auth/*
      window.location.href = '/auth/login';
      throw new Error('Session expired or unauthorized. Please login again.');
    }
    
    let message = `HTTP ${response.status}`;
    try {
      const data = await response.json();
      const detail = data.detail;
      
      if (typeof detail === 'string') {
        message = detail;
      } else if (detail && typeof detail === 'object' && 'message' in detail) {
        message = detail.message;
      } else {
        message = response.statusText || message;
      }
    } catch {
      message = response.statusText || message;
    }
    throw new Error(message);
  }

  // Handle 204 No Content and other empty responses
  if (response.status === 204 || response.headers.get('content-length') === '0') {
    return undefined as T;
  }

  // Check if response has content to parse
  const contentType = response.headers.get('content-type');
  if (!contentType || !contentType.includes('application/json')) {
    // Return empty object for non-JSON responses (e.g., text/plain)
    return undefined as T;
  }

  // Try to parse JSON, but handle empty body gracefully
  const text = await response.text();
  if (!text || text.trim() === '') {
    return undefined as T;
  }

  try {
    return JSON.parse(text) as T;
  } catch {
    // If JSON parse fails, return undefined (for DELETE 204, etc.)
    return undefined as T;
  }
};
