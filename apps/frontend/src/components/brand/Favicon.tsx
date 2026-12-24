import { ShieldIcon } from "./ShieldIcon";

interface FaviconProps {
  className?: string;
}

export function Favicon({ className = "h-6 w-6" }: FaviconProps): React.JSX.Element {
  return <ShieldIcon className={className} />;
}
