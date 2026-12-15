import type { MouseEvent, ReactNode, Ref } from "react";

import { Star, Trash } from "./icons";

interface Props {
  ref: Ref<HTMLDialogElement>;
  id: string;
  title: string;
  /** A line under the title. */
  under?: string;
  /** Wider, for what is read rather than answered. */
  wide?: boolean;
  danger?: boolean;
  describedBy?: string;
  /** What scrolls, of the class `modal-body`. */
  children: ReactNode;
  /** Each a button that closes it with its value, the first focused as it opens. */
  buttons: { value: string; label: string; className: string }[];
  onClose?: (value: string) => void;
}

/** A button of a dialog that changes nothing. */
export const QUIET = "bg-parchment hover:bg-white";

/** The page's one dialog pattern (ADR 0125): its head and its buttons fixed, its body scrolling,
 * over the page blurred, closed by Escape or a click on the blur. */
export function Modal({ ref, id, title, under, wide, danger, describedBy, children, buttons, onClose }: Props) {
  return (
    <dialog
      ref={ref}
      id={`${id}-dialog`}
      aria-labelledby={`${id}-title`}
      aria-describedby={describedBy}
      className={`modal bg-cream retro-box-lg rounded-2xl ${wide ? "max-w-lg" : "max-w-md"} w-[calc(100%-2rem)] text-ink`}
      onClick={closeOutside}
      onClose={(event) => onClose?.(event.currentTarget.returnValue)}
    >
      <form method="dialog">
        <div className="modal-head">
          <div
            className={`w-11 h-11 rounded-2xl ${danger ? "bg-[#FDE8EC] text-[#B91C3C]" : "iridescent-mesh"} border-2 border-ink shadow-[2px_2px_0px_#141218] flex items-center justify-center shrink-0`}
          >
            {danger ? <Trash className="w-6 h-6" /> : <Star className="w-5 h-5" />}
          </div>
          <div className={under ? undefined : "self-center"}>
            <h2 id={`${id}-title`} className="font-display text-xl font-bold text-ink">
              {title}
            </h2>
            {under && <p className="font-mono text-xs text-ink/80 mt-1">{under}</p>}
          </div>
        </div>
        {children}
        <div className="modal-foot">
          {buttons.map(({ value, label, className }, at) => (
            <button
              key={value}
              value={value}
              autoFocus={at === 0}
              className={`retro-btn ${className} text-ink font-bold text-xs sm:text-sm px-4 py-2 rounded-xl`}
            >
              {label}
            </button>
          ))}
        </div>
      </form>
    </dialog>
  );
}

/** Close the dialog on a click outside its box, on the blurred backdrop, as Escape does. */
function closeOutside({ currentTarget: dialog, target, clientX: x, clientY: y }: MouseEvent<HTMLDialogElement>) {
  const box = dialog.getBoundingClientRect();
  if (target === dialog && (x < box.left || x > box.right || y < box.top || y > box.bottom)) {
    dialog.close();
  }
}
