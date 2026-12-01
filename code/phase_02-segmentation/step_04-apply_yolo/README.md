# Phase 2, step 4: apply the model (and the final test)

AI: Claude Code | Opus 5.5 | 2026 November 30 | Human: Eric Edsinger

Applies the YOLO model trained in step 3 to every usable image of the prepared datasets (phase 1 step 4), on rented GPU machines,
and writes the depictions that phase 3 filters. With the human's depictions of test images, it also scores the model on them: the
final test, the held-out numbers (Eric, 2026-11-30). Working, not locked in (built 2026-11-30; tested with stand-ins).

**Run:** copy the template, set the run's details, record the human's approvals (`upload_to_rented_machines`; `final_test` when test
recordings are among the datasets or test depictions are given; convention 44), then `bash RUN-workflow.sh root@<host>:<port> [...]`.

| Script | Where | What it does |
|---|---|---|
| 000 | here | The add tool's check of a table of human test depictions (`cabbage-phase_02-human_test_depictions-<details>.tsv`, made with step 2's tool 000, image_use test). |
| 001 | here | Checks the settings, finds step 3's model, lists every usable image (as step 1 does: checksums, no video that holds a location, test recordings only with `final_test`), and checks the test depictions. |
| 002 | here, to the machines | Checks the approval, sets up YOLO (the versions step 3 trained with), sends the model and the images (without their metadata) and videos, starts 003, brings the results back as they come, records the machines. Carries on after a stop. |
| 003 | the machines | Reads each image as shown (orientation tag applied; a video frame by frame, as a player turns it) and records every find at least as sure as `lowest_confidence`: class, confidence, box, outline (polygon) and its area and center. |
| 004 | here | Per dataset: the depictions, their outlines (written as the human depictions are) and the images with their counts per class; the set's identifier `depictions_yolo_<run numbers>_<details>` (framework D64). |
| 005 | here | The final test: pairs the model's outlines with the human's as step 3 does (same class, overlap at least `overlap_needed`); right, false finds, misses, precision, recall, mean overlap; overlays. |
| 006 | here | For the human: a plot per dataset of the depictions of each class per image against the manifest's number of individuals, a table of the counts, and overlays of a few images. |
| 007 | here | The run log. |

**Settings:** the manifest (`datasets`), the model (`model_trained_on` and `model_from_run`, the step 3 run its handoff names), the experiment, which datasets and images,
YOLO's image size, lowest confidence and batch, the final test, the overlays, the machines' key and folder.
**Handoff:** the depictions, outlines and images of every dataset, read by phase 3. **Tests:** `../tests/RUN-test_step_04-apply_yolo.sh` (25 checks; stand-ins for the machine and for Ultralytics).
