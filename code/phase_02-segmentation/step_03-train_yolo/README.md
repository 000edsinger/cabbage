# Phase 2, step 3: train YOLO

AI: Claude Code | Opus 5.5 | 2026 November 26 | Human: Eric Edsinger

Trains a YOLO segmentation model (Ultralytics, AGPL-3.0) on step 2's training set, on a rented GPU machine, and evaluates it on the
validation images (no longer by brightness, framework D63, 2026-11-30). Working, not locked in (built 2026-11-26; tested with stand-ins, not yet on a real machine).

**Run:** copy the template, set the run's details, record the human's approval of sending the training images
(`RUN-record_human_approval.sh <run> upload_to_rented_machines ...`, convention 44), then `bash RUN-workflow.sh root@<host>:<port>`.

| Script | Where | What it does |
|---|---|---|
| 001 | here | Checks the settings and finds step 2's training set (train and validation images, each with its outlines). |
| 002 | here, to the machine | Checks the approval, sets up YOLO (Python 3.12, uv; versions in `yolo_gpu_requirements.txt`), sends the training set, starts 003, reports each epoch, brings everything back, records the machine. |
| 003 | the machine | Trains (turned at random up to `turn_up_to_degrees`, never mirrored; each outline whole unless `merge_overlapping_outlines`, Ultralytics' `overlap_mask`, 2026-11-30), keeps the best model, scores it on the validation images, and records the outlines it finds in each of them. |
| 004 | here | Pairs the model's outlines with the human's (same class, overlap at least `overlap_needed`, confidence at least `lowest_confidence`): right, false finds, misses, precision, recall, mean overlap, per image and per class; overlays (green the human, magenta the model). |
| 005 | here | The run log. |

The working folder on the machine is `/root/cabbage` by default: some pods' `/workspace` is network storage that refuses the copying
(2026-11-26). If the machine stops, run again with a running machine's address: training starts again. Stop the pod afterwards.
**Tests:** `../tests/RUN-test_step_03-train_yolo.sh` (25 checks, after a step 2 run; stand-ins for the machine and for Ultralytics).
