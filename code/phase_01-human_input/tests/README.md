<!-- ============================================================================
AI:      Claude Code | Opus 5.5 | 2026 November 21
Human:   Eric Edsinger
Purpose: The tests of phase 1's steps
Scope:   code/phase_01-human_input/tests/
History:
  2026-11-21  Initial version: the tests of step 1 (make the manifest template), part of locking it in (Eric).
  2026-11-22  89 checks: the cases from the Fable review of 2026-11-21 (Eric). Then 130: the cases from the deep
              reviews by Fable and Opus of 2026-11-22.
  2026-11-24  The tests of the four steps of phase 1 (Eric); those of step 1, make the manifest template, went into them.
============================================================================ -->

# Tests of phase 1

The tests sit beside the step templates, not inside them, so they are not copied into every run folder and do not change a run's code number.

| File | Does |
|---|---|
| `RUN-test_step_01-select_datasets.sh` | Tests step 1, select datasets (72 checks): its scripts, a full run, the working copy and the message, the run log, failures, a new import, the run identity, the signoff |
| `RUN-test_step_02-describe_datasets.sh` | Tests step 2, describe datasets (134 checks): the selection check on drafts, every fact of videos, images and companion files, the template, a full run on an imported selection, the message and the copies for the human, the run log, other selections and failures |
| `check_step_02_selection_check.py` | The test cases of step 2's script 001, called by the script above |
| `RUN-test_step_03-verify_datasets.sh` | Tests step 3, verify datasets (153 checks): the manifest check on drafts, the contact sheets, a first and a second round on imported manifests, the message and the copies for the human, the run log, failures |
| `check_step_03_manifest_check.py` | The test cases of step 3's script 001, called by the script above: that its columns and rules are those of step 2's template; versions that pass (line endings, quotes, column order); every kind of problem; the selection; refusals; what a run gets |
| `check_contact_sheets.py` | The test cases of the contact sheets script (step 2's 007 and step 3's 002, the same), called by the same script: frame N of a video and image N of a set are the right ones, every rotation, mirror and stored turn, which images are chosen, whole runs of every kind of dataset, problems (nothing left behind), originals unchanged |
| `make_test_data.py` | Makes the test data: six tiny videos (a phone video with Apple's recording time and a file creation time, an exported time-lapse with only a file creation time, videos turned both ways, one with two video streams, an unreadable one); image sets with EXIF times (one with a turned image and a 30-second gap; one named with spaces and brackets, in whole seconds without a time zone; one mixing times with and without a zone; one with no readable image; one turned; one in reverse time order; one with an image without a time); three Skyflow-like exports (`config.plist`, `frames.dat`: one with two recording segments, images and previews; one of a single image; one whose `frames.dat` does not match its images; one with another record size; one with an unreadable `config.plist`); single images (PNG, HEIC, a multi-picture JPEG, an iPhone-like JPEG with an HDR gain map, a turned HEIC, EXIF time zones written `-0700` and blank, an unreadable file) and other files |
| `check_live_photo_pairing.py` | Checks Live Photo pairing with a stand-in for exiftool, and that script 004 stops when exiftool fails or leaves out a file. A test still with Apple's `ContentIdentifier` cannot be made (Apple keeps it in its maker notes), so reading real Apple files was checked on this study's 25 pairs instead (2026-11-21) |

Run from anywhere, with the conda environment `movement_primitives_ethogram`:

```bash
for step in 01-select_datasets 02-describe_datasets 03-verify_datasets; do bash code/phase_01-human_input/tests/RUN-test_step_${step}.sh | tail -1; done
```

Together they take about a minute and write nothing into `code/`. Not tested, by choice: images over Pillow's 179-megapixel limit (a test image would need hundreds of megabytes of memory), and an interrupted run. Run them after any change to the steps' scripts, and before a run whose results are kept.
