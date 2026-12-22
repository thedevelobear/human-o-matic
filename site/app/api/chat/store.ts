// The chat's counts, in the one store that every instance of the server shares, Upstash Redis (the M9
// plan's section 9, ADRs 0211 and 0212). It holds an address only as a count's key, for the count's window.

import { Ratelimit } from "@upstash/ratelimit";
import { Redis } from "@upstash/redis";

/** The requests a day of the whole site when CHAT_DAILY_CAP gives no whole number. */
const SITE_A_DAY = 300;

/** Whether there is a store, under the names Vercel's marketplace gives its address and its token. */
export const hasStore = () => Boolean(process.env.KV_REST_API_URL && process.env.KV_REST_API_TOKEN);

function limits() {
  const { KV_REST_API_URL: url, KV_REST_API_TOKEN: token, CHAT_DAILY_CAP: cap = "" } = process.env;
  const redis = new Redis({ url, token, enableTelemetry: false });
  const limit = (name: string, most: number, window: "1 m" | "1 d") =>
    new Ratelimit({ redis, prefix: `chat:${name}`, limiter: Ratelimit.fixedWindow(most, window) });
  return {
    requests: limit("requests", 60, "1 m"),
    messages: limit("messages", 10, "1 m"),
    day: limit("day", 200, "1 d"),
    site: limit("site", /^\d+$/.test(cap) ? Number(cap) : SITE_A_DAY, "1 d"),
  };
}

// Made at the first request, since `next build` loads this file too.
let made: ReturnType<typeof limits> | undefined;

/** Count one more of `who` under a limit, and say whether it is past it. With no store nothing is
 * counted, and with one that doesn't answer it throws, where the library would let the request by. */
export async function isPast(limit: keyof ReturnType<typeof limits>, who: string): Promise<boolean> {
  if (!hasStore()) {
    return false;
  }
  made ??= limits();
  const { success, reason } = await made[limit].limit(who);
  if (reason === "timeout") {
    throw new Error("the store didn't answer in time");
  }
  return !success;
}
