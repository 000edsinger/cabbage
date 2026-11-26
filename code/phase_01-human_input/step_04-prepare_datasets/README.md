<!-- ============================================================================
AI:      Claude Code | Opus 5.5 | 2026 November 24
Human:   Eric Edsinger
Purpose: What phase 1 step 4 (prepare datasets) does, its inputs, outputs and evaluation points
Scope:   This step template and every run folder copied from it
History:
  2026-11-24  Initial version. Working, not locked in: light tests; waiting for Eric's signoff.
  2026-11-26  The human's word is the run's datasets_verified approval, not a setting (Eric, 2026-11-25).
============================================================================ -->

# Phase 1, step 4: prepare datasets

**Working, not locked in** (2026-11-24).

## Where this fits

- CABBAGE templates: `code/README.md`. Conventions: `CONVENTIONS.md` 31 to 41.
- In: the imported manifest that step 3 verified, named by its identifier in `START_HERE-human_config.yaml`; the map; the datasets themselves (read only). Of step 3, only its records are read (its run's identity and log), to know that it finished on this manifest.
- Out: one prepared copy of every dataset, turned for good, and a table of them: `analysis/phase_01-human_input/output_to_input/step_04-prepare_datasets/<manifest identifier>/`. Phase 2 reads this.

## Why

Every later phase sees every dataset the same way up, with no turning of its own, and never reads `imported/` (Eric, 2026-11-21). Nothing is lost and nothing is cut: no picture is compressed again, and the usable part is recorded with each dataset.

## What it does

| Script | Does | Writes |
|---|---|---|
| `001-python-check_manifest.py` | Checks the manifest. The same script as step 3's; the tests compare the two | `output/1-output/1-manifest_checked.tsv`, `1-findings.tsv` |
| `002-python-check_ready_to_prepare.py` | Checks that step 3 finished on exactly this manifest (same contents, same rows), that the human said everything is right, that every dataset can be prepared without loss, and that there is space on the disk. Lists every problem at once | `output/2-output/2-files_to_prepare.tsv`, `2-ready_check.tsv` |
| `003-python-prepare_copies.py` | Makes the copies: JPEG images rearranged exactly (`jpegtran -perfect`), the stored orientation tag taken into account and set to 1; PNG and TIFF images read, turned and written again without loss; videos copied, with only the turn stored in their header changed; anything that needs no turn copied byte for byte. Compares each original with its checksum first | `output/3-output/3-<manifest>-prepared_datasets/`, `3-<manifest>-prepared_files.tsv` |
| `004-python-verify_copies.py` | Verifies every copy in other ways than it was made: turned back, a JPEG's compressed picture is the original's; a PNG or TIFF holds exactly the original's values; a video is the original's bytes except the turn in its header; the picture is the way round the contact sheets showed; the time taken, the frames and the files are all there | `output/4-output/4-<manifest>-prepared_datasets.tsv` (what phase 2 reads: one row per dataset), `4-verification.tsv` |
| `005-python-write_run_log.py` | The run log (always the last script) | `output/5-output/5-run_log.md`, `5-environment.txt` |

- **Fixed automatically, with nothing lost, and the human is told** (Eric, 2026-11-24): an image that cannot be turned exactly (a JPEG whose size is not a whole number of blocks, a TIFF compressed with loss, a PNG or TIFF with colors of more than 8 bits) keeps its picture as it is, with the turn in its orientation tag; a video to be mirrored has the mirror in its header. CABBAGE reads both right; another program must apply the stored turn. They are counted as *stored instead* in the run log and named at the end of it.
- **What cannot be turned without loss is listed, never chosen for the human** (Eric, 2026-11-21): images that are not JPEG, PNG or TIFF (such as HEIC), TIFFs with more than one page, videos in other containers than MOV, MP4 and M4V, and videos with more than one video track. Nothing is then kept. Anything that would lose something needs the human's approval.
- **Names:** the identifier of the original, then `-prepared`.
- **The copies are left out of the Drive backup:** they can be made again from the originals; the tables hold their checksums.
- **Everything that can be found beforehand is checked before the run gets its identity:** `RUN-workflow.sh` runs scripts 001 and 002 in a scratch folder first (they run again as part of the run). A run refused there leaves nothing behind. A problem found only later (a damaged file, a full disk) leaves a data number with no finished run, and the handoff tool then waits until the run is finished, or removed with the human's approval.

## Settings (START_HERE-human_config.yaml)

- `datasets`: one `dataset_identifier`, that of the verified manifest. The AI fills it in.
- `cores`.

## The human's word (not a setting; Eric, 2026-11-25)

The run doesn't start until the human has said that step 3's contact sheets of this manifest are right. The AI asks one specific question (for example "Are the contact sheets of step 3 run `<run>` right, so that step 4 may prepare `<manifest>`?") and, once the human has answered, records the question and the answer as the run's `datasets_verified` approval:

```bash
bash code/cabbage_RUN_tools/RUN-record_human_approval.sh <run folder> datasets_verified "<given by>" "<the question, as asked>" "<the answer, as given>"
```

The tool finds both in the session's transcript, and refuses otherwise; the run checks them again before it starts (script 002 and `RUN-workflow.sh`). They are kept in the run's `human_approvals.tsv`, which counts toward neither the code nor the settings number, and the run log copies them in full.

## Running it

As step 3. Tests: `code/phase_01-human_input/tests/RUN-test_step_04-prepare_datasets.sh`.

## Evaluation points

1. **The manifest:** the version named is the one you verified.
2. **The datasets:** each one you mean to use is there, with the number of files you expect.
3. **Nothing lost:** the largest differences are small (rounding; 3 of 255 is the limit).
4. **Usable images of another size, and files stored instead:** 0 for every dataset, or you know why not.
5. **By eye:** open one prepared image of a set, and one prepared video: each is the way round you want.
