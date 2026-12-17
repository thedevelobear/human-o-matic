// Lets a test import the app's own components: each `.tsx` goes through the compiler the app is
// built with, Next.js's, and an import without an extension finds its file, as in the app's build.

import { createRequire, registerHooks } from "node:module";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const app = createRequire(new URL("../../site/package.json", import.meta.url));
const { loadBindings, transformSync } = app("next/dist/build/swc/index.js");
await loadBindings();

const OPTIONS = {
  jsc: {
    parser: { syntax: "typescript", tsx: true },
    transform: { react: { runtime: "automatic" } },
    target: "esnext",
  },
  module: { type: "es6" },
};

registerHooks({
  resolve(specifier, context, next) {
    try {
      return next(specifier, context);
    } catch (error) {
      if (error.code !== "ERR_MODULE_NOT_FOUND" || !specifier.startsWith(".")) {
        throw error;
      }
      return next(`${specifier}.tsx`, context);
    }
  },
  load(url, context, next) {
    return url.endsWith(".tsx")
      ? { format: "module", shortCircuit: true, source: transformSync(readFileSync(fileURLToPath(url), "utf8"), OPTIONS).code }
      : next(url, context);
  },
});
