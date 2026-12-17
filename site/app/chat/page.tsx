import type { Metadata } from "next";

import { Chat } from "../../components/chat/Chat";

export const metadata: Metadata = { title: "Agentic mode, human-o-matic" };

/** The agentic mode, whose engine starts loading as the page opens. */
export default function ChatPage() {
  return <Chat />;
}
