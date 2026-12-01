# Phase 4, step 1: track by position

AI: Claude Code | Opus 5.5 | 2026 December 1 | Human: Eric Edsinger

Links phase 3's accepted depictions of individuals across images into tracks, by position (framework section 5.6). A track is a
hypothesis that its depictions show the same individual. Runs on the analysis machine. Working, not locked in (built 2026-12-01).

**Why CABBAGE tracks at all** (framework D65, Eric, 2026-12-01): multi-animal SLEAP and DeepLabCut track their own detections, but
(1) tracking is cheap here: a sand dollar moves about a hundredth of its radius between images, other animals are a radius or more
away; (2) tracks make per-individual crops possible, which Lightning Pose needs and which let SLEAP and DeepLabCut run on single
animals; (3) phase 3's filtering (single sand dollars with exactly one tag) carries over; (4) tracks from segmentation and from a pose
tool can be compared.

**Linking (Eric, 2026-12-01):** image by image, a depiction joins the open track whose last position is nearest, within
`farthest_link_in_radii` (0.5) body radii; nearest pairs first, each track and depiction once per image. A track may skip
`longest_gap_in_images` (10) images where its animal was rejected or missed; after more it ends, and the animal starts a new track.
Tag numbers are not used (identity across recordings comes later, D56).

| Script | What it does |
|---|---|
| 001 | Checks the settings; finds phase 3's decisions (its handoff must name `decisions_from_run`) and the depictions of phase 2 step 4 they are about (the same `depictions_identifier`). |
| 002 | The linking, dataset by dataset: each accepted depiction with its `track_number`, its link distance and the images skipped; a table of tracks (first and last image, length, gaps); one summary. |
| 003 | For the human: per dataset, the tracks as lines over the images, and every track's path drawn on the middle image. |
| 004 | The run log. |

**Handoff:** the tracks of every dataset, read by phase 5. **Tests:** `../tests/RUN-test_step_01-track_by_position.sh` (13 checks).
