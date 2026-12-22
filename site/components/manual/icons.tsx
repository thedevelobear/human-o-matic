import type { ReactNode, SVGProps } from "react";

/** A drawing of the page, hidden from assistive technology. */
function Icon({ children, ...attributes }: SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" aria-hidden="true" focusable="false" {...attributes}>
      {children}
    </svg>
  );
}

const ROUND = { strokeLinecap: "round", strokeLinejoin: "round" } as const;

/** The arrow of a button that moves on. */
export function Next() {
  return (
    <Icon className="w-5 h-5" stroke="#141218" strokeWidth="2.6" {...ROUND}>
      <line x1="5" y1="12" x2="19" y2="12" />
      <polyline points="12 5 19 12 12 19" />
    </Icon>
  );
}

/** A ring that turns, in a button that works, still for a reader who asked for less motion. */
export function Spinner({ className = "" }: { className?: string }) {
  return (
    <Icon className={`inline-block size-[1.1em] shrink-0 motion-safe:animate-spin ${className}`} strokeWidth="3" {...ROUND}>
      <circle cx="12" cy="12" r="9" opacity="0.25" />
      <path d="M21 12a9 9 0 0 0-9-9" />
    </Icon>
  );
}

/** A four-point star. */
export function Star({ className }: { className: string }) {
  return (
    <Icon className={className} stroke="none">
      <path d="M12 2L14.2 9.8L22 12L14.2 14.2L12 22L9.8 14.2L2 12L9.8 9.8L12 2Z" fill="#F7F3EB" stroke="#141218" strokeWidth="1.8" />
    </Icon>
  );
}

/** The star beside a round's title. */
export function Sparkle() {
  return (
    <Icon className="w-5 h-5 animate-sparkle shrink-0" stroke="none">
      <path d="M12 1L14.5 9.5L23 12L14.5 14.5L12 23L9.5 14.5L1 12L9.5 9.5L12 1Z" fill="#F28D35" />
    </Icon>
  );
}

export function Trash({ className }: { className: string }) {
  return (
    <Icon className={className} strokeWidth="2.2" {...ROUND}>
      <polyline points="3 6 5 6 21 6" />
      <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
      <path d="M10 11v6M14 11v6" />
    </Icon>
  );
}

const STICKS = (
  <>
    <path d="M4 4l16 12M20 4L4 16" />
    <circle cx="12" cy="18" r="3" />
  </>
);

export const TAB_ICONS: Record<"reperform" | "remap" | "guitarpro", ReactNode> = {
  reperform: (
    <Icon className="w-4 h-4 shrink-0" strokeWidth="2.3">
      {STICKS}
    </Icon>
  ),
  remap: (
    <Icon className="w-4 h-4 shrink-0" strokeWidth="2.2" {...ROUND}>
      <polyline points="17 3 21 7 17 11" />
      <line x1="3" y1="7" x2="21" y2="7" />
      <polyline points="7 13 3 17 7 21" />
      <line x1="21" y1="17" x2="3" y2="17" />
    </Icon>
  ),
  guitarpro: (
    <Icon className="w-4 h-4 shrink-0" strokeWidth="2.2" {...ROUND}>
      <path d="M9 18V5l12-2v13" />
      <circle cx="6" cy="18" r="3" />
      <circle cx="18" cy="16" r="3" />
    </Icon>
  ),
};

const STEP = "w-3.5 h-3.5 shrink-0";

export const STEP_ICONS = {
  file: (
    <Icon className={STEP} strokeWidth="2.2">
      <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z" />
      <polyline points="17 21 17 13 7 13 7 21" />
      <polyline points="7 3 7 8 15 8" />
    </Icon>
  ),
  kits: (
    <Icon className={STEP} strokeWidth="2.2">
      <ellipse cx="12" cy="7" rx="9" ry="4" />
      <path d="M3 7v10c0 2.2 4 4 9 4s9-1.8 9-4V7" />
      <line x1="7" y1="10.5" x2="7" y2="19.5" />
      <line x1="17" y1="10.5" x2="17" y2="19.5" />
    </Icon>
  ),
  check: (
    <Icon className={STEP} strokeWidth="2.5">
      <polyline points="20 6 9 17 4 12" />
    </Icon>
  ),
  drummer: (
    <Icon className={STEP} strokeWidth="2.3">
      {STICKS}
    </Icon>
  ),
  sections: (
    <Icon className={STEP} strokeWidth="2.2">
      <rect x="3" y="4" width="5" height="16" rx="1" />
      <rect x="10" y="4" width="4" height="16" rx="1" />
      <rect x="16" y="4" width="5" height="16" rx="1" />
    </Icon>
  ),
  review: (
    <Icon className={STEP} strokeWidth="2.2">
      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
      <circle cx="12" cy="12" r="3" />
    </Icon>
  ),
  download: (
    <Icon className={STEP} strokeWidth="2.2">
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
      <polyline points="7 10 12 15 17 10" />
      <line x1="12" y1="15" x2="12" y2="3" />
    </Icon>
  ),
};
