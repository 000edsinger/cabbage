# Phase 5, step 2: filter the tracks

AI: Claude Code | Opus 5.5 | 2026 December 1 | Human: Eric Edsinger

Accepts or rejects every joined track of step 1, with a reason (framework section 5.5). For now one rule (Eric, 2026-12-01): a
joined track with depictions in fewer than `shortest_track_in_images` (50) images is rejected, `track_shorter_than_allowed`. The
depictions of the accepted tracks are what later phases (pose: DLC, SLEAP, Lightning Pose) start from. Runs on the analysis machine.
Working, not locked in (built 2026-12-01). The values of the settings are to be explored later (`FUTURE.md`).

| Script | What it does |
|---|---|
| 001 | Checks the settings; finds step 1's joined tracks (its handoff must name `joins_from_run`). |
| 002 | The rule, per dataset: the decisions about the joined tracks, and the depictions of the accepted tracks; one summary. |
| 003 | For the human: the accepted tracks as lines over the images, and their paths on the middle image. |
| 004 | The run log. |

**Handoff:** the decisions and the depictions of the accepted tracks. **Tests:** `../tests/RUN-test_phase_05.sh` (14 checks, with step 1).
