/**
 * User Store - Zustand store for user context and preferences
 */
import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface UserContext {
  age?: number;
  income_level?: string;
  investment_experience?: string;
}

interface UserStore {
  userContext: UserContext;
  setUserContext: (context: UserContext) => void;
  clearUserContext: () => void;
}

export const useUserStore = create<UserStore>()(
  persist(
    (set) => ({
      userContext: {},

      setUserContext: (context) => {
        set({ userContext: context });
      },

      clearUserContext: () => {
        set({ userContext: {} });
      },
    }),
    {
      name: 'finsight-user-context',
    }
  )
);
