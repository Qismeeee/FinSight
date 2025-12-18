import { Outlet } from "react-router-dom";
import { MainSidebar } from "@/components/layout/MainSidebar";
import { BottomNav } from "@/components/layout/BottomNav";
import { AppHeader } from "@/components/layout/AppHeader";

export function AppLayout() {
  return (
    <div className="flex min-h-screen w-full bg-background">
      <MainSidebar />

      <div className="flex-1 flex flex-col min-h-screen lg:ml-64">
        <AppHeader />

        <main className="flex-1 overflow-auto pb-16 lg:pb-0">
          <Outlet />
        </main>

        <BottomNav />
      </div>
    </div>
  );
}
