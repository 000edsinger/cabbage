# Phase 5, step 1: join the tracks

AI: Claude Code | Opus 5.5 | 2026 December 1 | Human: Eric Edsinger

Joins the pieces of phase 4's tracks where one ends and another starts later in the same place (Eric, 2026-12-01). Phase 4's tracks
broke where phase 3 rejected a still animal for more images than the gap allowed (in 10.33.46, 179 breaks: in the images between, 45%
`more_than_one_tag`, 24% `no_tag`, 28% nothing found). Runs on the analysis machine. Working, not locked in (built 2026-12-01).

**Joining:** the start of a later track at most `farthest_join_in_radii` (0.5) body radii from the end of an earlier one, and at most
`longest_join_gap_in_images` (100) images later; nearest pairs first, then the shortest gap; each end and start once. Chains become
joined tracks, a hypothesis that their pieces show one individual. The risk, kept small by the gap limit: another animal settling
exactly where one vanished. At night animals move while unseen, so joining by place does not follow them (D63).

| Script | What it does |
|---|---|
| 001 | Checks the settings; finds phase 4's tracks (its handoff must name `tracks_from_run`) and the depictions they link. |
| 002 | The joining, per dataset: the joins (each piece, its order, the join's distance and gap), each depiction with its piece and joined track, a table of joined tracks; one summary. |
| 003 | For the human: the joined tracks as lines over the images, and their paths on the middle image. |
| 004 | The run log. |

**Handoff:** the joined tracks, read by step 2. **Tests:** `../tests/RUN-test_phase_05.sh` (14 checks, with step 2).
