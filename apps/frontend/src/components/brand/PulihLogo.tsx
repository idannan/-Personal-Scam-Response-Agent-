import Image from "next/image";

import { cn } from "@/lib/utils";

interface PulihLogoProps {
  className?: string;
  imageSize?: number;
  showWordmark?: boolean;
  priority?: boolean;
}

export function PulihLogo({
  className,
  imageSize = 48,
  showWordmark = true,
  priority = false,
}: PulihLogoProps): React.JSX.Element {
  return (
    <span className={cn("inline-flex items-center gap-3", className)}>
      <Image
        src="/logo.png"
        alt="Logo PULIH"
        width={imageSize}
        height={imageSize}
        priority={priority}
        className="object-contain"
      />
      {showWordmark ? (
        <span className="font-bold text-xl tracking-wider text-pulih-green">
          PULIH
        </span>
      ) : null}
    </span>
  );
}
