"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  FileBarChart,
  History,
  LayoutDashboard,
  PlusCircle,
  Settings,
} from "lucide-react";

import { PulihLogo } from "@/components/brand/PulihLogo";
import { cn } from "@/lib/utils";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_ITEMS: readonly NavItem[] = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/reports", label: "Riwayat Laporan", icon: History },
  { href: "/analytics", label: "Analitik Scam", icon: FileBarChart },
];

export function DesktopSidebar(): React.JSX.Element {
  const pathname = usePathname();

  return (
    <aside className="hidden md:flex md:w-64 md:flex-col md:fixed md:inset-y-0 bg-pulih-surface border-r border-pulih-border z-30">
      <div className="flex items-center px-6 h-20 border-b border-pulih-border">
        <Link href="/dashboard" aria-label="PULIH Dashboard">
          <PulihLogo priority />
        </Link>
      </div>

      <div className="flex-1 flex flex-col justify-between p-4">
        <nav className="space-y-2" aria-label="Navigasi utama">
          {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
            const active = pathname === href;
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium transition-colors",
                  active
                    ? "bg-pulih-bg text-pulih-text border border-pulih-border"
                    : "text-pulih-muted hover:text-pulih-text hover:bg-pulih-bg"
                )}
              >
                <Icon className="h-5 w-5 text-pulih-blue" />
                {label}
              </Link>
            );
          })}

          <Link
            href="/reports/new"
            className="flex items-center gap-3 px-4 py-3 bg-gradient-to-r from-pulih-blue to-pulih-green hover:opacity-95 text-white rounded-xl text-sm font-semibold shadow-lg shadow-pulih-blue/20 transition-all"
          >
            <PlusCircle className="h-5 w-5" />
            Lapor Insiden Baru
          </Link>
        </nav>

        <div className="border-t border-pulih-border pt-4">
          <Link
            href="/settings"
            className={cn(
              "flex items-center gap-3 px-4 py-3 rounded-xl text-sm transition-colors",
              pathname === "/settings"
                ? "bg-pulih-bg text-pulih-text"
                : "text-pulih-muted hover:text-pulih-text hover:bg-pulih-bg"
            )}
          >
            <Settings className="h-5 w-5" />
            Pengaturan
          </Link>
        </div>
      </div>
    </aside>
  );
}
