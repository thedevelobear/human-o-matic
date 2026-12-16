import { cn } from "cn";
import type { ComponentProps } from "react";

/** One turn of the conversation, the user's at the end of the line. */
export function Message({ className, align = "start", ...props }: ComponentProps<"div"> & { align?: "start" | "end" }) {
  return (
    <div
      data-slot="message"
      data-align={align}
      className={cn("group/message relative flex w-full min-w-0 gap-2 data-[align=end]:flex-row-reverse", className)}
      {...props}
    />
  );
}

export function MessageContent({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      data-slot="message-content"
      className={cn(
        "flex w-full min-w-0 flex-col gap-3 wrap-break-word group-data-[align=end]/message:*:data-slot:self-end",
        className,
      )}
      {...props}
    />
  );
}

/** The box around the user's words. */
export function Bubble({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      data-slot="bubble"
      className={cn("retro-box w-fit max-w-[85%] min-w-0 rounded-2xl bg-muted px-4 py-3 text-foreground", className)}
      {...props}
    />
  );
}
