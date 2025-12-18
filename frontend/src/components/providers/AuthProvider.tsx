import { useEffect } from "react";
import { useAuthStore } from "@/store/useAuthStore";

export const AuthProvider = ({ children }: { children: React.ReactNode }) => {
  const loadFromStorage = useAuthStore((state) => state.loadFromStorage);

  useEffect(() => {
    loadFromStorage();
  }, [loadFromStorage]);

  return <>{children}</>;
};
