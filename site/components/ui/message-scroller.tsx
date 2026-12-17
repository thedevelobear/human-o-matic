"use client";

import { MessageScroller as MessageScrollerPrimitive, useMessageScroller } from "@shadcn/react/message-scroller";
import { cn } from "cn";
import { ArrowDownIcon } from "lucide-react";
import type { ComponentProps } from "react";

import { Button } from "./button";

export { useMessageScroller };
export const MessageScrollerProvider = MessageScrollerPrimitive.Provider;

export function MessageScroller({ className, ...props }: ComponentProps<typeof MessageScrollerPrimitive.Root>) {
  return (
    <MessageScrollerPrimitive.Root
      data-slot="message-scroller"
      className={cn("relative flex size-full min-h-0 flex-col overflow-hidden", className)}
      {...props}
    />
  );
}

export function MessageScrollerViewport({ className, ...props }: ComponentProps<typeof MessageScrollerPrimitive.Viewport>) {
  return (
    <MessageScrollerPrimitive.Viewport
      data-slot="message-scroller-viewport"
      className={cn(
        "size-full min-h-0 min-w-0 overflow-y-auto overscroll-contain contain-content data-pending-scroll:invisible",
        className,
      )}
      {...props}
    />
  );
}

export function MessageScrollerContent({ className, ...props }: ComponentProps<typeof MessageScrollerPrimitive.Content>) {
  return (
    <MessageScrollerPrimitive.Content
      data-slot="message-scroller-content"
      className={cn("flex h-max min-h-full flex-col gap-5", className)}
      {...props}
    />
  );
}

export function MessageScrollerItem({ className, ...props }: ComponentProps<typeof MessageScrollerPrimitive.Item>) {
  return (
    <MessageScrollerPrimitive.Item
      data-slot="message-scroller-item"
      className={cn("min-w-0 shrink-0", className)}
      {...props}
    />
  );
}

/** Back to the end of the conversation, there only while the reader is away from it. It jumps,
 * since a smooth scroll of the part's would move for a reader who asked for less motion too. */
export function MessageScrollerButton({ className, ...props }: ComponentProps<typeof MessageScrollerPrimitive.Button>) {
  return (
    <MessageScrollerPrimitive.Button
      data-slot="message-scroller-button"
      behavior="auto"
      className={cn("absolute bottom-4 left-1/2 -translate-x-1/2 data-[active=false]:invisible", className)}
      render={<Button variant="outline" size="icon" />}
      {...props}
    >
      <ArrowDownIcon aria-hidden="true" />
      <span className="sr-only">Go to the end of the conversation</span>
    </MessageScrollerPrimitive.Button>
  );
}
