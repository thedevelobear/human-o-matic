import type { ComponentProps, ReactNode } from "react";

import { Spinner } from "./manual/icons";

interface Props extends ComponentProps<"button"> {
  /** Whether what it was clicked for is under way. */
  working: boolean;
  /** What it ends with, whose place the ring takes. */
  icon?: ReactNode;
}

/** A button that shows while the system does what it was clicked for (ADR 0209). It then does nothing
 * more, and isn't `disabled`, which would take the focus from it. */
export function WorkButton({ working, icon, children, onClick, ...props }: Props) {
  const mark = working ? <Spinner /> : icon;
  return (
    <button
      {...props}
      aria-busy={working || undefined}
      aria-disabled={working || undefined}
      // A form's button too, whose click sends the form, as Enter in its fields does.
      onClick={working ? (event) => event.preventDefault() : onClick}
    >
      {children}
      {mark && <> {mark}</>}
    </button>
  );
}
