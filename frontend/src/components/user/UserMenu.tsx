import { LogOut, Settings, User, Moon, Sun } from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useAuthStore } from "@/store/useAuthStore";
import { useNavigate } from "react-router-dom";
import { useToast } from "@/hooks/use-toast";

export function UserMenu() {
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();
  const { toast } = useToast();

  const getInitials = (name?: string) => {
    if (!name) return "U";
    const parts = name.split(" ");
    if (parts.length >= 2) {
      return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    }
    return name[0].toUpperCase();
  };

  const handleLogout = async () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    logout();
    toast({
      title: "Đăng xuất thành công",
      description: "Hẹn gặp lại bạn!",
    });
    navigate("/");
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Avatar className="h-9 w-9 bg-gradient-to-br from-primary to-secondary cursor-pointer hover:ring-2 hover:ring-primary/30 transition-all">
          {user?.avatar && (
            <AvatarImage 
              src={`${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}${user.avatar}`} 
              alt={user?.name} 
            />
          )}
          <AvatarFallback className="bg-transparent text-white font-medium text-sm">
            {getInitials(user?.name)}
          </AvatarFallback>
        </Avatar>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56 bg-white dark:bg-gray-900 border-gray-200 dark:border-gray-800">
        <DropdownMenuLabel>
          <div className="flex flex-col space-y-1">
            <p className="text-sm font-medium leading-none text-gray-900 dark:text-white">{user?.name}</p>
            <p className="text-xs leading-none text-gray-500 dark:text-gray-400">
              {user?.email}
            </p>
          </div>
        </DropdownMenuLabel>
        <DropdownMenuSeparator className="bg-gray-200 dark:bg-gray-800" />
        <DropdownMenuItem 
          onClick={() => navigate("/app/settings")}
          className="cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800"
        >
          <User className="mr-2 h-4 w-4" />
          <span>Hồ sơ</span>
        </DropdownMenuItem>
        <DropdownMenuItem 
          onClick={() => navigate("/app/settings")}
          className="cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800"
        >
          <Settings className="mr-2 h-4 w-4" />
          <span>Cài đặt</span>
        </DropdownMenuItem>
        <DropdownMenuSeparator className="bg-gray-200 dark:bg-gray-800" />
        <DropdownMenuItem 
          onClick={handleLogout} 
          className="text-destructive cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-800"
        >
          <LogOut className="mr-2 h-4 w-4" />
          <span>Đăng xuất</span>
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
