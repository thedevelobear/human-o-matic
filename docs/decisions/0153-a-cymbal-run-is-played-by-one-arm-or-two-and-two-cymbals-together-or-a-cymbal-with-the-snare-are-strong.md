# 0153. A cymbal run is played by one arm or two, and two cymbals together, or a cymbal with the snare, are strong

- **Status:** Proposed
- **Date:** 2026-12-14

- A rider run is still one drum's hits at most a half note apart ([ADR 0047](0047-roles-come-from-canonical-families-and-the-score.md)). How it is played:
  - **On a triplet grid, one arm.** A run most of whose hits are in beats whose grid is a triplet, as 8th triplets and shuffles are, is played on the quarter-note grid. The snare vote of [ADR 0047](0047-roles-come-from-canonical-families-and-the-score.md) picks the strong beats, as before M5: over a backbeat, 2 and 4 with the snare. The triplet notes between the beats are weak.
  - **Otherwise, by its middle gap,** the lower median of the gaps between its distinct ticks:
    - **One arm** when the gap is an 8th or more. The run's grid is the slowest of a half note, a quarter and an 8th that the gap fills. Its hits on that grid alternate strong and weak, and its hits off the grid are weak:
      - on a half-note grid, beat 1 is strong and beat 3 weak;
      - on an 8th grid, the beats are strong and the "and"s weak;
      - on a quarter grid, the snare vote picks the strong parity: over a backbeat, 2 and 4 with the snare; without a snare, the tie gives 1 and 3.
    - **Two arms** when the gap is under an 8th, on a 16th grid: straight 16ths and faster straight runs. One arm plays the 8ths, strong on the beat and weak on the "and". The other plays the 16ths between, strong on the "e" and weak on the "a". A part names its `arm`, 0 or 1.
- **Fixed strong.** A rider hit is strong and never swapped weak when it shares its grid point with another cymbal's hit, both not typed soft, or with a snare hit not typed soft. A crash ridden in quarters with a china joining it plays both strong, as two arms do.
- **Flip rate.** The other alternating hits are still swapped one at a time with the chance about 0.13 ([ADR 0047](0047-roles-come-from-canonical-families-and-the-score.md)). Alone, a run's neighbours flip about 0.775 of the time: a crash ridden alone in quarters or 8ths flips 0.78. Over a backbeat, the hits with the snare are never swapped, so the beats between them flip about 0.87 of the time. Over four 256-bar takes at the defaults, a ride flips 0.876 in quarters, 0.861 in 8th triplets and 0.877 in a shuffle. A rock beat's 8th hats flip 0.812, since half their alternating hits are off the snare. So a run over a backbeat may flip up to about 0.90, where [ADR 0052](0052-each-control-is-tested-against-the-statistic-it-mainly-drives.md) holds 0.70 to 0.85, and a test holds the three rides between 0.70 and 0.90.

**Why:**
- A drummer's arm rises and falls hit by hit, louder, softer, louder.
- A run in 8ths is one arm, and straight 16ths need two, each with its own swing. A triplet ride is one arm, accenting the beats. A 16th grid doesn't fit triplets: read as two arms, a triplet ride gave every beat strong and flipped only 0.15 of the time.
- A hit struck with the snare, or beside a second cymbal, is struck harder.
- A run over a backbeat flipping 0.87 to 0.90 is still not strict alternation, which would flip every time.

**Consequences:**
- [ADR 0047](0047-roles-come-from-canonical-families-and-the-score.md)'s reading that only quarter-note hits alternate in 8th and 16th runs is amended, and so is Appendix A's "alternate the quarter accents only".
- [ADR 0052](0052-each-control-is-tested-against-the-statistic-it-mainly-drives.md)'s flip rate of 0.70 to 0.85 is amended: up to about 0.90 for a run over a backbeat. The plan's Verification says the same.
- The rider gap, measured as the mean of strong hits less the mean of weak ones, grows: over M3's exit groove, `groove` takes it from 7.7 to 15.0, where it took it from 5.8 to 13.0.
- A run that changes from 8ths to 16ths is read by its middle gap as a whole, and a run partly on triplets by where most of its hits are.
