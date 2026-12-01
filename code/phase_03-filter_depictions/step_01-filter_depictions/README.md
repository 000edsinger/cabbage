# Phase 3, step 1: filter the depictions

AI: Claude Code | Opus 5.5 | 2026 November 30 | Human: Eric Edsinger

Accepts or rejects every depiction of phase 2 step 4, with a reason (framework section 5.5), gives each accepted depiction of an
individual its content type (`individual` or `group`, D26), and links each tag to the depiction it lies in. Nothing is removed: later
phases read only accepted rows. Runs on the analysis machine. Working, not locked in (built 2026-11-30; a first form, Eric: "might be
too liberal but lets see").

**The rules (Eric, 2026-11-30 and 2026-12-01),** areas as shares of the median area of the individual class in the same recording:

| Depiction | Rule | Decision | Reason or content type |
|---|---|---|---|
| individual class | area outside `smallest_share_of_median_area` to `largest_share_of_median_area` (0.25 to 3) | rejected | `size_outside_allowed_range` |
| individual class | area above `group_above_share_of_median_area` (1.6, a trial value): a group | rejected unless `keep_groups` (false) | `group_of_individuals` (content type `group`) |
| individual class | holds more tags than `most_tags_on_an_individual` (1) | rejected | `more_than_one_tag` |
| individual class | holds fewer tags than `fewest_tags_on_an_individual` (1) | rejected | `no_tag` |
| individual class | otherwise: exactly one tag (Eric, 2026-12-01: "sand dollars with single tags", for the pose tools) | accepted | `individual` |
| tag | its center inside an accepted depiction's outline ("the tag is within the individual ROI") | accepted, `belongs_to_depiction_number` | `status_not_applicable` |
| tag | inside a rejected depiction | rejected | `on_a_rejected_depiction` |
| tag | inside none | rejected | `not_on_an_individual` |

Every decision here is `python_rule`. The values are lowercase and in `vocabulary/cabbage_terms.tsv` (proposed until the lock-in).

| Script | What it does |
|---|---|
| 001 | Checks the settings, and finds phase 2 step 4's depictions; its handoff must name `depictions_from_run`. |
| 002 | The rules, dataset by dataset: per dataset the decisions and a table of images (accepted individuals, groups, tags, rejected); one summary with each reason's count. |
| 003 | For the human: a plot per dataset of the accepted individuals, groups and tags per image, and overlays (accepted individual cyan, group yellow, tag magenta, rejected red). |
| 004 | The run log. |

**Handoff:** the decisions of every dataset, read by phase 4. **Tests:** `../tests/RUN-test_step_01-filter_depictions.sh` (20 checks).

**Known loss (Eric, 2026-12-01, accepted for now):** YOLO takes the marks of an earlier labeling technique for tags; the animals that carry them have no triangle tag, so they are rejected. YOLO is to be trained again with the old marks as a class of their own after phases 1 to 5 (`FUTURE.md`).
