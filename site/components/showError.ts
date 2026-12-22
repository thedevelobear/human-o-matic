/** Scroll smoothly to what `selector` finds, which says an error, or at once for a reader who asked for
 * less motion. One already in view, with its `scroll-margin`, stays where it is (ADR 0210). */
export function showError(selector: string) {
  const smooth = matchMedia("(prefers-reduced-motion: no-preference)").matches;
  document.querySelector(selector)?.scrollIntoView({ block: "nearest", behavior: smooth ? "smooth" : "instant" });
}
