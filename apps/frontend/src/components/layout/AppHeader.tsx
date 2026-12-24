"use client";

import { usePathname } from "next/navigation";
import { ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Favicon } from "@/components/brand/Favicon";

const PAGE_TITLES: Readonly<Record<string, string>> = {
  "/dashboard": "Dashboard Pengguna",
  "/reports": "Riwayat Laporan",
  "/reports/new": "Lapor Insiden Baru",
  "/analytics": "Analitik Scam",
  "/settings": "Pengaturan",
};

interface AppHeaderProps {
  title?: string;
}

export function AppHeader({ title }: AppHeaderProps): React.JSX.Element {
  const pathname = usePathname();
  const resolvedTitle = title ?? PAGE_TITLES[pathname] ?? "PULIH";

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-pulih-border bg-pulih-bg/95 px-4 backdrop-blur md:px-8">
      <div className="flex items-center gap-3">
        <Favicon className="h-6 w-6 md:hidden" />
        <h1 className="text-base font-semibold text-pulih-text md:text-lg">
          {resolvedTitle}
        </h1>
      </div>
      <Badge tone="green" className="hidden sm:inline-flex">
        <ShieldCheck className="h-3.5 w-3.5" />
        Human-in-the-Loop Aktif
      </Badge>
    </header>
  );
}
