# 0146. M5 calibrates the engine again with the Groove MIDI Dataset and trains no model

- **Status:** Accepted
- **Date:** 2026-12-14

- M5 trains no model. There is no PyTorch, no `render/backends/neural.py` and no `train` tool, and the parametric engine stays the only backend.
- M5 fits the three styles again with `tools/calibrate.py fit`, with the [Groove MIDI Dataset](https://magenta.tensorflow.org/datasets/groove), which Magenta's GrooVAE was trained on, added as a source. It uses version 1.0.0's MIDI-only release: 1,150 files by 10 drummers, played on a Roland TD-11 to a click, at the tempo each file gives. Each drummer is a pack ([ADR 0063](0063-a-pack-is-a-source.md)).
- The dataset is read through the built-in `roland-td-17` kit. That kit reads 99.43% of its 446,312 notes. The two crash bows, 49 and 57, are 2,552 notes that no built-in kit names. They stay unmapped and are measured around ([ADR 0059](0059-calibration-measures-files-in-windows-of-at-most-16-bars.md)), and no map changes in M5.
- The dataset tunes three things, and there are no genre styles:
  - the shared velocities and each band's timing, fitted again ([ADR 0148](0148-the-groove-midi-dataset-s-velocities-join-the-shared-fit.md), [ADR 0151](0151-loose-takes-the-groove-midi-dataset-s-grooves-and-every-fitted-clip-is-held-at-the-12-ms-cap.md));
  - the timing drift ([ADR 0149](0149-the-timing-drift-s-spread-is-fitted-on-long-takes-played-to-a-click.md));
  - the fills ([ADR 0150](0150-the-fills-accents-and-crescendo-are-fitted-on-files-labelled-fills-and-the-crescendo-is-held-at-17.md)).
- M5 is one PR. Its gate is M3's exit tests on the new styles, after which the owner listens on their own kit. There is no blind test, and `tools/make_ab.py` doesn't change.

**Why:** The engine already follows its controls and passed M3's and M4's gates. A public set of drummers playing to a click gives what the performed MIDI in `private/` couldn't: long takes to fit the drift on, and files labelled as fills. A model would need far more data, a blind test to be adopted, and a path in the browser, where PyTorch doesn't run ([ADR 0100](0100-the-site-runs-the-engine-in-the-browser-under-pyodide-from-static-files.md)).

**Consequences:**
- [ADR 0012](0012-runtime-dependencies-arrive-with-their-milestone.md)'s line that PyTorch stays in M5 is amended by this ADR, and so is [ADR 0117](0117-m7-is-built-before-m5.md)'s description of M5 as the trained model experiment.
- The plan's M5 section, its "Decisions already made", its architecture, its "Do not" and its Appendix B drop the model.
- M5 adds no dependency.
