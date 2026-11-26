<!-- ============================================================================
AI:      Claude Code | Opus 5.5 | 2026 November 24
Human:   Eric Edsinger
Purpose: What phase 1 step 2 (describe datasets) does, its inputs, outputs and evaluation points
Scope:   This step template and every run folder copied from it
History:
  2026-11-24  Initial version (Eric: phase 1 in four steps: select, describe, verify, prepare). Scripts 003 to 006, 008 and
              009 are adapted from step 1, make the manifest template, of 2026-11-21 to 2026-11-24, and 002 is extended;
              001 (check the selection) and 007 (contact sheets) are new.
  2026-11-26  Script 008, the light of every image and sheets by brightness, and the manifest's darkest_usable_brightness
              (Eric); the message and the run log are now 009 and 010.
============================================================================ -->

# Phase 1, step 2: describe datasets

## Where this fits

- CABBAGE templates: `code/README.md`. Conventions: `CONVENTIONS.md` 31 to 41.
- In: the imported selection (step 1's list, with the human's `Include` values), named by its identifier in `START_HERE-human_config.yaml`; the map; and the selected files themselves (read only).
- Out: contact sheets of the selected datasets, and the manifest template, for the human. There is no handoff (`output_to_input/`): the template comes back as the human's manifest, imported like any human input.
- Next: the human looks at the sheets, downloads the working copy (`...-updated_00.tsv`) from `human/research_notebook/input_preparation/cabbage_inputs/phase_01/`, describes the datasets, and uploads the result to the same folder with the number raised by one. The AI adds that version, under its own name, to `human/input/added/cabbage_inputs/phase_01/` and imports it, with the human's approval. Step 3 (verify datasets) reads it.

## What it does

| Script | Does | Writes |
|---|---|---|
| `001-python-check_selection.py` | Checks the selection (two columns, the path and `Include`) and lists every problem at once, by the row's path and line; looks up each selected dataset in the map; records what the step starts from and its tools. Also run on its own, on a draft, before the import | `output/1-output/1-selection_checked.tsv`, `1-findings.tsv`, `1-input_check.tsv` |
| `002-python-filter_and_expand_rows_from_map.py` | One row per file or image set, for everything imported, and then for the selected datasets, in the selection's order | `output/2-output/2-rows_of_everything_imported.tsv`, `2-rows_of_the_selection.tsv` |
| `003-python-read_video_facts.py` | ffprobe on every video header: size, frames, duration, the frame rate the file reports, rotation tag (clockwise), recording time (Apple's `creationdate` only), the file's own creation time (apart), camera, number of video streams | `output/3-output/3-video_facts.tsv` |
| `004-python-read_image_facts.py` | Pillow on every single image and every image of every set (headers and EXIF only): size and orientation tag as stored, format, time taken, camera; a summary per set; Live Photo pairs among the selected | `output/4-output/4-image_facts.tsv`, `4-image_set_images/`, `4-live_photo_pairs.tsv` |
| `005-python-read_companion_files.py` | Files that recording apps write beside an image set (first reader: Skyflow exports), looked up among everything imported, since they are not datasets themselves | `output/5-output/5-companion_facts.tsv`, `5-image_set_capture_times/` |
| `006-python-write_manifest_template.py` | Joins everything into the template (69 columns; the map's bookkeeping columns are left out); fills in the interval where it was found, with its evidence; a report of what is worth a look | `output/6-output/6-cabbage-phase_01-human_manifest_template-selection_<identifier>.tsv`, `6-template_report.md` |
| `007-python-make_contact_sheets.py` | One contact sheet per dataset and one overview, as a viewer shows the files (the template's rotations are still empty). The same script as in step 3; the tests compare the two | `output/7-output/7-contact_sheets/`, `7-overview.jpg`, `7-contact_sheets.tsv` |
| `008-python-measure_light.py` | The brightness (average gray value, 0 to 255) and contrast of every image and every video frame of the selected datasets, measured on a small copy (Eric, 2026-11-26); sheets of images at ten steps of brightness, as they are and brightened for the eye, one for all datasets and one per dataset, for the human to choose `darkest_usable_brightness` | `output/8-output/8-brightness_of_every_image.tsv`, `8-light_summary.tsv`, `8-light_sheets/` |
| `009-python-write_for_the_human.py` | Writes what the human does next; puts the working copy of the template, and a copy of the sheets (the sheets by brightness in their folder `light/`), in `input_preparation/cabbage_inputs/phase_01/`, never overwriting anything there | `output/9-output/9-for_the_human.md` |
| `010-python-write_run_log.py` | The run log (always the last script) | `output/10-output/10-run_log.md`, `10-environment.txt` |

## The template

One row per selected dataset. First `Added_File_Name` and `Added_Path`; then the 33 columns for the human, each header starting "Human Input Required:" or, if it may stay empty, "Human Input Optional:", with `Include` first; then what is of use from the map; then the facts found. Each header says whether the column is **per dataset** or **the same for every row of this setup** (one CABBAGE project per imaging setup), which step or phase first needs it, and the allowed values.

The interval is filled in from, in this order: the capture times in companion files; the images' EXIF times, only if every image gives a fraction of a second (whole seconds are good only to about a second) and the times are in image order; the recording app's interval setting, a nominal value, which `Interval_Evidence` names as such. An interval of 0 is never filled in, nor one for a set of a single image. Possible gaps come from the capture times where there are any, otherwise from the EXIF times. The report lists intervals found but not filled in, sets with no interval worked out, image sets with an orientation tag, and sets whose times are not in order (Eric, 2026-11-22). Headers hold no double quotes, so that a spreadsheet saving the table as tab-separated text leaves them as they are.

A dataset that cannot be read stops the step at the contact sheets, by name: it is fixed or left out of the selection first.

## Settings (START_HERE-human_config.yaml)

- `datasets`: one `dataset_identifier`, that of the imported selection. The AI fills it in. The run's data number follows it, so each version of a selection is new data.
- `cores`.

## Running it

- `RUN-workflow.sh` checks the import and that the configuration names an imported selection, then gives the run its identity, then runs Snakemake, then prints the evaluation points and, last, the message for the human. A run refused by these checks leaves no identity behind.
- A finished run is not run again: its `RUN-workflow.sh` prints its evaluation points and its message, with the manifest's latest version and next name worked out now. A run that stopped before finishing is finished by running its `RUN-workflow.sh` again.
- Tests: `code/phase_01-human_input/tests/RUN-test_step_02-describe_datasets.sh`.

## Notes on the method

- Nothing is decoded: ffprobe and Pillow read headers and metadata only. The contact sheets are the only exception: they decode the images and frames they show.
- Times are written in UTC where the file gives its time zone, and also as recorded.
- A file that cannot be read gets its problem in `Read_Problem`; the step does not stop. Paths in problem texts are relative to the project, and every value is kept to one table cell (no tabs or line breaks).
- Video rotation tags are given clockwise (0, 90, 180 or 270), like `Rotation_In_Degrees_Clockwise`: ffprobe's display-matrix value is counterclockwise and is converted (a portrait phone video's -90 is 90).
- HEIC images: pillow-heif turns the picture and resets the tag when reading; script 004 gives the size and tag as stored, like every other format.
- Image times with and without a time zone are not compared: no interval is worked out for a set mixing them, and companion capture times (UTC) are compared only with EXIF times that have a zone.
- Skyflow's `frames.dat` layout is not published; script 005 says how it was worked out and what it checks.

## Evaluation points

1. **Rows:** every dataset selected has one row, and the counts by kind look right.
2. **Facts:** a few known videos and image sets show the sizes, times and intervals the human knows them to have.
3. **Worth a look:** every item in the report's list is understood, or noted for the manifest.
4. **Contact sheets:** the overview and one sheet per dataset are there, and each shows the dataset the human thinks it is.
5. **The working copy:** the message names the manifest to work on and the next version's name; any earlier manifests it lists are not this one.
6. **Then the manifest:** the human describes each dataset, with the sheets beside them.
