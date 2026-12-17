interface IconProps {
  active?: boolean;
  className?: string;
}

export function ChatOutlineIcon({ active = false, className = "h-5 w-5" }: IconProps) {
  const stroke = active ? "#b89a5a" : "#0e1d61";
  const accent = "#b89a5a";
  return (
    <svg viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <path
        d="M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v7A2.5 2.5 0 0 1 17.5 16H9l-4.5 3.5V6.5Z"
        stroke={stroke}
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <path d="M8 9h8M8 12h5" stroke={accent} strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

export function ChangeOutlineIcon({ active = false, className = "h-5 w-5" }: IconProps) {
  const stroke = active ? "#b89a5a" : "#0e1d61";
  const accent = "#b89a5a";
  return (
    <svg viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <rect x="4" y="4" width="7" height="16" rx="1" stroke={stroke} strokeWidth="1.6" />
      <rect x="13" y="4" width="7" height="16" rx="1" stroke={accent} strokeWidth="1.6" />
      <path d="M6.5 9h2M6.5 12h2M15.5 9h2M15.5 12h2M15.5 15h2" stroke={stroke} strokeWidth="1.4" strokeLinecap="round" />
    </svg>
  );
}

export function CasesOutlineIcon({ active = false, className = "h-5 w-5" }: IconProps) {
  const stroke = active ? "#b89a5a" : "#0e1d61";
  const accent = "#b89a5a";
  return (
    <svg viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <path d="M12 4v15M7 19h10" stroke={stroke} strokeWidth="1.6" strokeLinecap="round" />
      <path d="M5 8h14" stroke={accent} strokeWidth="1.6" strokeLinecap="round" />
      <path d="M6.5 8 4 13.5a2.5 2.5 0 0 0 5 0L6.5 8ZM17.5 8 15 13.5a2.5 2.5 0 0 0 5 0L17.5 8Z" stroke={stroke} strokeWidth="1.5" strokeLinejoin="round" />
    </svg>
  );
}

export function MemoryOutlineIcon({ active = false, className = "h-5 w-5" }: IconProps) {
  const stroke = active ? "#b89a5a" : "#0e1d61";
  const accent = "#b89a5a";
  return (
    <svg viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <circle cx="12" cy="12" r="3" stroke={accent} strokeWidth="1.6" />
      <circle cx="6" cy="6.5" r="2" stroke={stroke} strokeWidth="1.5" />
      <circle cx="18" cy="6.5" r="2" stroke={stroke} strokeWidth="1.5" />
      <circle cx="6" cy="17.5" r="2" stroke={stroke} strokeWidth="1.5" />
      <circle cx="18" cy="17.5" r="2" stroke={stroke} strokeWidth="1.5" />
      <path d="M7.6 7.8 9.8 10M16.4 7.8 14.2 10M7.6 16.2 9.8 14M16.4 16.2 14.2 14" stroke={stroke} strokeWidth="1.4" strokeLinecap="round" />
    </svg>
  );
}

export function EvalOutlineIcon({ active = false, className = "h-5 w-5" }: IconProps) {
  const stroke = active ? "#b89a5a" : "#0e1d61";
  const accent = "#b89a5a";
  return (
    <svg viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <path d="M4 19.5h16" stroke={stroke} strokeWidth="1.6" strokeLinecap="round" />
      <rect x="6" y="12" width="3" height="5.5" stroke={stroke} strokeWidth="1.5" />
      <rect x="10.5" y="8.5" width="3" height="9" stroke={accent} strokeWidth="1.5" />
      <rect x="15" y="5" width="3" height="12.5" stroke={stroke} strokeWidth="1.5" />
    </svg>
  );
}

export function CheckOutlineIcon({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 20 20" fill="none" className={className} aria-hidden="true">
      <circle cx="10" cy="10" r="8" stroke="#b89a5a" strokeWidth="1.6" />
      <path d="m6.5 10.2 2.3 2.3 4.7-4.8" stroke="#b89a5a" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
