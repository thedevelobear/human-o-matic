// What the chat's route takes of a conversation, and what the chat says once it takes no more (the M9
// plan's section 9, ADR 0213), for the page and its route alike. It touches no DOM and no package, so
// `node --test` loads it.

/** The most characters in a text of the user's, and the most messages of theirs in a conversation. */
export const MOST_TEXT = 500;
export const MOST_MESSAGES = 20;
/** The most bytes of a request, and the most characters in it of a tool's reply, and of any part of
 * a message without one: a text, a reasoning, or a call with its arguments or its error. */
export const MOST_BYTES = 256 * 1024;
const MOST_REPLY = 128 * 1024;
const MOST_PART = 64 * 1024;

/** How every line ends that trying again wouldn't change, so that the page offers the manual mode. */
export const MANUAL_WORKS = "The manual mode works as before.";

export const CLOSED = `The agentic mode is closed for now. ${MANUAL_WORKS}`;
export const NO_CREDIT = `The agentic mode is resting until next month. ${MANUAL_WORKS}`;
export const SITE_SPENT = `The agentic mode is resting until tomorrow. ${MANUAL_WORKS}`;
export const DAY_SPENT = `You've used the assistant as much as one day allows, so come back tomorrow. ${MANUAL_WORKS}`;
export const TOO_FAST = "That's more than the assistant takes in a minute. Wait a minute and try again.";
export const TOO_LONG = `This conversation is longer than the assistant can take. Reload the page to start again. ${MANUAL_WORKS}`;
export const FULL =
  `This conversation has had its ${MOST_MESSAGES} messages. You can still apply what is proposed and download a file ` +
  "offered above. To say more, reload the page, which starts again without your file.";
export const UNREADABLE = "The assistant couldn't read the conversation. Reload the page to start again.";

/** The types of the parts the chat sends, by role. No other role is taken, such as a system's. */
const PARTS: Record<string, RegExp> = {
  user: /^text$/,
  assistant: /^(text|reasoning|step-start|dynamic-tool|tool-\w+)$/,
};

/** A message's texts, as one. */
export const textOf = ({ parts }: { parts: { text?: string }[] }) => parts.map(({ text }) => text).join("\n");

/** Why the route doesn't take `messages`, or "" if it does. They may come from anyone, so nothing
 * of their shape is taken as given, and it may throw on one that has none. */
export function unfit(messages: any): string {
  const known = ({ role, parts }: any) =>
    Object.hasOwn(PARTS, role) && Array.isArray(parts) && parts.every(({ type }) => typeof type === "string" && PARTS[role]!.test(type));
  if (!Array.isArray(messages) || !messages.every(known)) {
    return UNREADABLE;
  }
  const said = messages.filter(({ role }) => role === "user");
  // The page puts word of a file attached in a text of its own, before what the user typed.
  if (!said.length || said.some(({ parts }) => parts.length > 2 || parts.some(({ text }: any) => typeof text !== "string"))) {
    return UNREADABLE;
  }
  if (said.some(({ parts }) => !parts.length || parts.some(({ text }: any) => !text.trim()))) {
    return "There is nothing in that message.";
  }
  if (said.some(({ parts }) => parts.some(({ text }: any) => text.length > MOST_TEXT))) {
    return `A message can be ${MOST_TEXT} characters at most.`;
  }
  if (said.length > MOST_MESSAGES) {
    return FULL;
  }
  // The user's last message, whatever comes after it, since a reply made up there would hide it.
  const last = messages.findLastIndex(({ role }) => role === "user");
  if (messages[last - 1]?.role === "user" && textOf(messages[last - 1]) === textOf(messages[last])) {
    return "That is the same message again.";
  }
  const long = ({ output = null, ...part }: any) =>
    JSON.stringify(output).length > MOST_REPLY || JSON.stringify(part).length > MOST_PART;
  return messages.some(({ parts }) => parts.some(long)) ? TOO_LONG : "";
}
