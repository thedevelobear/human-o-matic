import { cn } from "cn";
import type { ComponentProps } from "react";

/** One turn of the conversation. */
export function Message({ className, ...props }: ComponentProps<"div">) {
  return <div data-slot="message" className={cn("relative flex w-full min-w-0 gap-2", className)} {...props} />;
}

export function MessageContent({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      data-slot="message-content"
      className={cn("flex w-full min-w-0 flex-col gap-2 wrap-break-word", className)}
      {...props}
    />
  );
}
