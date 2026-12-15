import { useId } from "react";

/** The owner's mascot (ADR 0125). Its gradient's id is its own, since a gradient of a mascot that
 * is hidden may not paint another. */
export function Mascot({ className }: { className: string }) {
  const screen = useId();
  return (
    <svg className={className} viewBox="0 0 64 68" fill="none" aria-hidden="true" focusable="false">
      <linearGradient id={screen} x1="15" y1="29" x2="41" y2="46" gradientUnits="userSpaceOnUse">
        <stop offset="0%" stopColor="#F28D35" />
        <stop offset="55%" stopColor="#E2587A" />
        <stop offset="100%" stopColor="#76C893" />
      </linearGradient>
      <path d="M43 37C48 33 50 27 49 21" stroke="#141218" strokeWidth="3.5" strokeLinecap="round" />
      <rect x="41" y="6" width="16" height="16" rx="2" fill="#F7F3EB" stroke="#141218" strokeWidth="2" />
      <rect x="45" y="6" width="7" height="5" fill="#141218" />
      <rect x="44" y="14" width="10" height="7" rx="1" fill="#E8E2D5" stroke="#141218" strokeWidth="1.2" />
      <circle cx="48" cy="22" r="3.5" fill="#FFFFFF" stroke="#141218" strokeWidth="1.8" />
      <rect x="11" y="25" width="34" height="27" rx="6" fill="#FFFFFF" stroke="#141218" strokeWidth="2.3" />
      <rect x="15" y="29" width="26" height="16" rx="3.5" fill={`url(#${screen})`} stroke="#141218" strokeWidth="2" />
      <ellipse cx="24" cy="36.5" rx="2.6" ry="4.2" fill="#141218" />
      <path d="M24.8 34.2L26.5 35.5L24.8 36.8Z" fill="#FFFFFF" />
      <ellipse cx="32" cy="36.5" rx="2.6" ry="4.2" fill="#141218" />
      <path d="M32.8 34.2L34.5 35.5L32.8 36.8Z" fill="#FFFFFF" />
      <path d="M26.5 41.5C27.5 42.8 29.5 42.8 30.5 41.5" stroke="#141218" strokeWidth="1.6" strokeLinecap="round" />
      <line x1="16" y1="48.5" x2="25" y2="48.5" stroke="#141218" strokeWidth="1.5" strokeLinecap="round" />
      <circle cx="34" cy="48.5" r="1.3" fill="#141218" />
      <circle cx="38" cy="48.5" r="1.3" fill="#141218" />
      <rect x="14" y="52" width="28" height="8" rx="2.5" fill="#F7F3EB" stroke="#141218" strokeWidth="2" />
      <line x1="18" y1="55.5" x2="29" y2="55.5" stroke="#141218" strokeWidth="2" strokeLinecap="round" />
      <rect x="33" y="54.5" width="4" height="2.5" rx="0.8" fill="#52B788" stroke="#141218" strokeWidth="1" />
    </svg>
  );
}
