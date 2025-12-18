const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
const API_BASE_URL = `${BASE_URL}/api/v1/auth`;

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface UserResponse {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  email_verified: boolean;
  created_at: string;
  avatar_url?: string;
  preferences?: Record<string, unknown>;
  role?: "parent" | "child" | "grandparent" | "admin";
}

export interface RegisterData {
  first_name: string;
  last_name: string;
  email: string;
  password: string;
  phone_number: string;
}

/**
 * Parse error response safely
 */
function getErrorMessage(error: any, defaultMessage: string): string {
  if (typeof error === 'string') {
    return error;
  }
  if (error?.detail) {
    if (typeof error.detail === 'string') {
      return error.detail;
    }
    if (error.detail.message) {
      return error.detail.message;
    }
    if (error.detail.error) {
      return error.detail.error;
    }
  }
  if (error?.message) {
    return error.message;
  }
  return defaultMessage;
}

export const authService = {
  async login(email: string, password: string): Promise<LoginResponse> {
    // Normalize inputs to avoid backend 401 due to casing/whitespace mismatches
    const normalizedEmail = email.trim().toLowerCase();
    const normalizedPassword = password.trim();

    const response = await fetch(`${API_BASE_URL}/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ email: normalizedEmail, password: normalizedPassword }),
    });

    if (!response.ok) {
      let errorMessage = `Login failed with status ${response.status}`;
      try {
        const error = await response.json();
        errorMessage = getErrorMessage(error, errorMessage);
      } catch (parseError) {
        // Could not parse error response
        errorMessage = `Authentication failed: ${response.status} ${response.statusText}`;
      }
      throw new Error(errorMessage);
    }

    return response.json();
  },

  async register(formData: FormData): Promise<LoginResponse> {
    const response = await fetch(`${API_BASE_URL}/register`, {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      let errorMessage = "Registration failed";
      try {
        const error = await response.json();
        
        // Handle validation errors (422)
        if (Array.isArray(error.detail)) {
          interface ValidationError {
            loc?: string[];
            type: string;
            msg: string;
          }
          const messages = error.detail
            .map((e: ValidationError) => `${e.loc?.join?.('.') || e.type}: ${e.msg}`)
            .join(', ');
          throw new Error(messages);
        }
        
        errorMessage = getErrorMessage(error, errorMessage);
      } catch (parseError) {
        if (parseError instanceof Error && parseError.message !== errorMessage) {
          throw parseError;
        }
      }
      throw new Error(errorMessage);
    }

    return response.json();
  },

  async getMe(token: string): Promise<UserResponse> {
    const response = await fetch(`${API_BASE_URL}/me`, {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      if (response.status === 401) {
        throw new Error("Token expired or invalid");
      }
      throw new Error(getErrorMessage(error, "Failed to fetch user"));
    }

    return response.json();
  },

  async refreshToken(refresh_token: string): Promise<LoginResponse> {
    const response = await fetch(`${API_BASE_URL}/refresh`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ refresh_token }),
    });

    if (!response.ok) {
      let errorMessage = "Token refresh failed";
      try {
        const error = await response.json();
        errorMessage = getErrorMessage(error, errorMessage);
      } catch (parseError) {
        errorMessage = `Token refresh failed: ${response.status} ${response.statusText}`;
      }
      throw new Error(errorMessage);
    }

    return response.json();
  },
};
