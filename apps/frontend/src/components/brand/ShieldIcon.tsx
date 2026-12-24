interface ShieldIconProps {
  className?: string;
}

export function ShieldIcon({ className = "h-9 w-9" }: ShieldIconProps): React.JSX.Element {
  return (
    <svg
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      role="img"
      aria-label="Perisai PULIH"
    >
      <path
        d="M24 3L42 10V23C42 34.5 34.4 42.2 24 45C13.6 42.2 6 34.5 6 23V10L24 3Z"
        stroke="#37A1D9"
        strokeWidth="2.5"
        strokeLinejoin="round"
      />
      <path
        d="M15 24L21.5 30.5L34 17"
        stroke="#30A479"
        strokeWidth="3.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
