# 0153. A cymbal run is played by one arm or two, and two cymbals together, or a cymbal with the snare, are strong

- **Status:** Proposed
- **Date:** 2026-12-14

- A rider run is still one drum's hits at most a half note apart ([ADR 0047](0047-roles-come-from-canonical-families-and-the-score.md)). Its middle gap, the lower median of the gaps between its distinct ticks, picks how it is played:
  - **One arm** when the gap is an 8th or more. The run's grid is the slowest of a half note, a quarter and an 8th that the gap fills. Its hits on that grid alternate strong and weak, and its hits off the grid are weak:
    - on a half-note grid, beat 1 is strong and beat 3 weak;
    - on an 8th grid, the beats are strong and the "and"s weak;
    - on a quarter grid, the snare vote of [ADR 0047](0047-roles-come-from-canonical-families-and-the-score.md) still picks the strong parity: over a backbeat, 2 and 4 with the snare; without a snare, the tie gives 1 and 3.
  - **Two arms** when the gap is under an 8th, on a 16th grid. One arm plays the 8ths, strong on the beat and weak on the "and". The other plays the 16ths between, strong on the "e" and weak on the "a". A part names its `arm`, 0 or 1.
- **Fixed strong.** A rider hit is strong and never swapped weak when it shares its grid point with another cymbal's hit, both not typed soft, or with a snare hit not typed soft. A crash ridden in quarters with a china joining it plays both strong, as two arms do.
- The other alternating hits are still swapped one at a time with the chance about 0.13 ([ADR 0047](0047-roles-come-from-canonical-families-and-the-score.md)). Over a rock beat's 8th hats, the strong hits with the snare are never swapped, so neighbours flip about 0.82 of the time. A crash ridden alone in quarters or 8ths flips about 0.78.

**Why:** A drummer's arm rises and falls hit by hit, louder, softer, louder. A run in 8ths is one arm, and 16ths need two, each with its own swing. A hit struck with the snare, or beside a second cymbal, is struck harder.

**Consequences:**
- [ADR 0047](0047-roles-come-from-canonical-families-and-the-score.md)'s reading that only quarter-note hits alternate in 8th and 16th runs is amended, and so is Appendix A's "alternate the quarter accents only".
- The rider gap, measured as the mean of strong hits less the mean of weak ones, grows: over M3's exit groove, `groove` takes it from 7.7 to 15.0, where it took it from 5.8 to 13.0.
- A run that changes from 8ths to 16ths is read by its middle gap as a whole.
