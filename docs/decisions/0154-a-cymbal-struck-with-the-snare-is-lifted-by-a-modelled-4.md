# 0154. A cymbal struck with the snare is lifted by a modelled 4

- **Status:** Proposed
- **Date:** 2026-12-14

- A rider or accent cymbal hit, not typed soft, that shares its grid point with a snare hit not typed soft has `with_snare` in its part. It takes a lift of the style's `with_snare`, 4, above its center, and a rider hit with the snare is strong and never swapped ([ADR 0153](0153-a-cymbal-run-is-played-by-one-arm-or-two-and-two-cymbals-together-or-a-cymbal-with-the-snare-are-strong.md)).
- A lift is held: it raises a center at most to 127 less the note's noise, and never lowers one already above that. A rider's lift goes under its hold ([ADR 0077](0077-a-rider-s-strong-hits-are-held-under-127-by-a-spread-of-their-noise.md)), so near the top its weak hits keep the whole gap below the strong ones. This is the backend's rule (`render/backends/parametric.py`).
- `with_snare` is modelled, kept from the placeholder in `tools/fit_styles.py`'s `KEPT`, as the rider gap and accent are ([ADR 0071](0071-the-fit-is-the-default-and-research-fills-what-a-performance-can-t-give.md)). `tools/calibrate.py` measures each groove's lift of rider and accent cymbal hits with the snare over those without, class by class off beat 1. `fit` prints the median over the folders not played on an electronic kit, 0.51 over 1,481 grooves, beside it.
- At the defaults, a rock beat's 8th hats play 111.2 with the snare and 106.0 on beat 3, over four 256-bar takes. A crash on beat 1 plays 3.4 louder with the snare at energy 0.1 and 0.3. From energy 0.5, an accent cymbal's center is already about 127 less its noise, so its lift no longer shows: 0.15 at 0.5 and 0.07 at 0.7.

**Why:** A cymbal struck with the snare is struck harder. The folders not played on an electronic kit, packed near 127, show under a step, so the lift is modelled, as the rider gap and accent are.

**Consequences:** At the defaults and above, a crash on the snare plays no louder than one without. Lifting it there would mean letting its center pass 127 less its noise, which reflection then folds back below 127.
