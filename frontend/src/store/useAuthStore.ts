import { create } from "zustand";
import { User } from "@/types";
import { authService, UserResponse } from "@/services/authService";

interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  accessToken: string | null;
  refreshToken: string | null;
  setUser: (user: User | null) => void;
  setTokens: (accessToken: string, refreshToken: string) => void;
  updateAvatar: (avatarUrl: string) => void;
  login: (email: string, password: string) => Promise<void>;
  register: (formData: FormData) => Promise<void>;
  logout: () => void;
  loadFromStorage: () => Promise<void>;
}

const mapUserResponse = (userResponse: UserResponse): User => ({
  id: userResponse.id,
  name: `${userResponse.first_name || ''} ${userResponse.last_name || ''}`.trim(),
  email: userResponse.email,
  phone: '',  // Phone is not returned by backend UserProfile
  role: userResponse.role || 'parent',  // Use backend role or default to 'parent'
  avatar: userResponse.avatar_url,
});

export const useAuthStore = create<AuthState>((set, get) => ({
  user: null,
  isAuthenticated: false,
  isLoading: true,
  accessToken: null,
  refreshToken: null,

  setUser: (user) => set({ user, isAuthenticated: !!user }),

  updateAvatar: (avatarUrl) => {
    const currentUser = get().user;
    if (currentUser) {
      set({ user: { ...currentUser, avatar: avatarUrl } });
    }
  },

  setTokens: (accessToken, refreshToken) => {
    localStorage.setItem("access_token", accessToken);
    localStorage.setItem("refresh_token", refreshToken);
    set({ accessToken, refreshToken });
  },

  login: async (email: string, password: string) => {
    const response = await authService.login(email, password);
    get().setTokens(response.access_token, response.refresh_token);

    const userResponse = await authService.getMe(response.access_token);
    const user = mapUserResponse(userResponse);

    set({ user, isAuthenticated: true });
  },

  register: async (formData: FormData) => {
    const response = await authService.register(formData);
    get().setTokens(response.access_token, response.refresh_token);

    const userResponse = await authService.getMe(response.access_token);
    const user = mapUserResponse(userResponse);

    set({ user, isAuthenticated: true });
  },

  logout: () => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
    set({
      user: null,
      isAuthenticated: false,
      accessToken: null,
      refreshToken: null,
    });
  },

  loadFromStorage: async () => {
    const accessToken = localStorage.getItem("access_token");
    const refreshToken = localStorage.getItem("refresh_token");

    if (accessToken && refreshToken) {
      try {
         const userResponse = await authService.getMe(accessToken);
         const user = mapUserResponse(userResponse);
         set({ user, isAuthenticated: true, isLoading: false, accessToken, refreshToken });
       } catch (error) {
         // Log error details properly
         const errorMessage = error instanceof Error ? error.message : String(error);
         console.error("Failed to load user from storage:", errorMessage);
         
         // Try to refresh token if it's expired
         if (errorMessage.includes("Token expired")) {
           try {
             const newTokens = await authService.refreshToken(refreshToken);
             localStorage.setItem("access_token", newTokens.access_token);
             localStorage.setItem("refresh_token", newTokens.refresh_token);
             
             // Retry with new token
             const userResponse = await authService.getMe(newTokens.access_token);
             const user = mapUserResponse(userResponse);
             set({ user, isAuthenticated: true, isLoading: false, accessToken: newTokens.access_token, refreshToken: newTokens.refresh_token });
             return;
           } catch (refreshError) {
             const refreshErrorMsg = refreshError instanceof Error ? refreshError.message : String(refreshError);
             console.error("Token refresh failed:", refreshErrorMsg);
           }
         }
         
         // Clear invalid tokens
         localStorage.removeItem("access_token");
         localStorage.removeItem("refresh_token");
         set({ isLoading: false });
       }
    } else {
      set({ isLoading: false });
    }
  },
}));
