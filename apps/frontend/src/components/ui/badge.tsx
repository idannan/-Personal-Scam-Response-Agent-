import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

export const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-md border px-2.5 py-0.5 text-xs font-medium",
  {
    variants: {
      tone: {
        neutral: "border-pulih-border bg-pulih-bg text-pulih-muted",
        blue: "border-pulih-blue/40 bg-pulih-blue/10 text-pulih-blue",
        green: "border-risk-low/40 bg-risk-lowBg text-risk-low",
        amber: "border-risk-medium/40 bg-risk-mediumBg text-risk-medium",
        rose: "border-risk-high/40 bg-risk-highBg text-risk-high",
        unknown: "border-risk-unknown/40 bg-risk-unknownBg text-pulih-muted",
      },
    },
    defaultVariants: {
      tone: "neutral",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, tone, ...props }: BadgeProps): React.JSX.Element {
  return <span className={cn(badgeVariants({ tone }), className)} {...props} />;
}
