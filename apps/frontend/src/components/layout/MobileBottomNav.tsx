"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { History, LayoutDashboard, PlusCircle, User } from "lucide-react";

import { cn } from "@/lib/utils";

interface BottomItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const ITEMS: readonly BottomItem[] = [
  { href: "/dashboard", label: "Beranda", icon: LayoutDashboard },
  { href: "/reports", label: "Riwayat", icon: History },
  { href: "/reports/new", label: "Lapor", icon: PlusCircle },
  { href: "/settings", label: "Profil", icon: User },
];

export function MobileBottomNav(): React.JSX.Element {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Navigasi bawah"
      className="fixed inset-x-0 bottom-0 z-30 flex h-16 items-center justify-around border-t border-pulih-border bg-pulih-bg/95 backdrop-blur md:hidden"
    >
      {ITEMS.map(({ href, label, icon: Icon }) => {
        const active = pathname === href;
        const isReport = href === "/reports/new";
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex flex-col items-center gap-1 text-[11px] font-medium transition-colors",
              isReport
                ? "-mt-3 rounded-xl bg-gradient-to-r from-pulih-blue to-pulih-green px-4 py-2 text-white shadow-pulih-glow"
                : active
                  ? "text-pulih-blue"
                  : "text-pulih-muted"
            )}
          >
            <Icon className="h-5 w-5" />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
