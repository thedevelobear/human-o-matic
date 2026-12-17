import { cn } from "cn";
import type { ComponentProps } from "react";

/** A text field with its buttons in one box. */
export function InputGroup({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      data-slot="input-group"
      role="group"
      className={cn(
        "relative flex w-full min-w-0 flex-col items-center rounded-2xl border-2 border-input bg-background",
        className,
      )}
      {...props}
    />
  );
}

/** The row of buttons under the field. */
export function InputGroupAddon({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      data-slot="input-group-addon"
      className={cn("flex w-full flex-wrap items-center gap-3 px-3 pb-3", className)}
      {...props}
    />
  );
}

/** The field, as tall as its text up to a few lines. At 16 px, since a phone zooms in on less. */
export function InputGroupTextarea({ className, ...props }: ComponentProps<"textarea">) {
  return (
    <textarea
      data-slot="input-group-control"
      className={cn(
        "field-sizing-content max-h-40 min-h-16 w-full flex-1 resize-none rounded-2xl bg-transparent p-3 text-base placeholder:text-muted-foreground",
        className,
      )}
      {...props}
    />
  );
}
