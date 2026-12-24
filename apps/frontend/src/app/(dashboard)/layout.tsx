import { AppHeader } from "@/components/layout/AppHeader";
import { DesktopSidebar } from "@/components/layout/DesktopSidebar";
import { MobileBottomNav } from "@/components/layout/MobileBottomNav";

export default function DashboardLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>): React.JSX.Element {
  return (
    <div className="min-h-screen bg-pulih-bg text-pulih-text">
      <DesktopSidebar />
      <div className="md:pl-64">
        <AppHeader />
        <main className="mx-auto max-w-7xl px-4 py-6 pb-24 md:px-8 md:pb-10">
          {children}
        </main>
      </div>
      <MobileBottomNav />
    </div>
  );
}
