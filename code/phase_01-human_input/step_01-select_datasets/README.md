<!-- ============================================================================
AI:      Claude Code | Opus 5.5 | 2026 November 24
Human:   Eric Edsinger
Purpose: What phase 1 step 1 (select datasets) does, its inputs, outputs and evaluation points
Scope:   This step template and every run folder copied from it
History:
  2026-11-24  Initial version (Eric: phase 1 in four steps: select, describe, verify, prepare). Its scripts are adapted
              from step 1, make the manifest template, of 2026-11-21 to 2026-11-24; script 003 is new. Same day (Eric): the list has two columns, the path and Include.
============================================================================ -->

# Phase 1, step 1: select datasets

## Where this fits

- CABBAGE templates: `code/README.md`. Conventions: `CONVENTIONS.md` 31 to 41.
- In: the map of the imported human input, `human/input/imported/human_input_identifiers.tsv` (the files themselves are not read).
- Out: the selection list, for the human. There is no handoff (`output_to_input/`): the list comes back as the human's selection, imported like any human input.
- Next: the human downloads the working copy (`...-updated_00.tsv`) from `human/research_notebook/input_preparation/cabbage_inputs/phase_01/`, sets `Include` to Yes on the datasets to analyze, and uploads the result to the same folder with the number raised by one. The AI adds that version, under its own name, to `human/input/added/cabbage_inputs/phase_01/` and imports it, with the human's approval. Step 2 (describe datasets) reads it.

## Why (Eric, 2026-11-24)

Choosing comes before describing. Most of what is imported is not for behavior analysis, and describing a dataset is easier once it has been seen. So this list has two columns, the path and `Include`: nothing in it that the human should not touch, and nothing they don't need for choosing. CABBAGE looks up everything else in the map, from the path. Facts about the files are read in step 2, for the selected datasets only.

## What it does

| Script | Does | Writes |
|---|---|---|
| `001-python-check_inputs.py` | Checks the map's columns; records the import the list is made from (the run's data, given by the Snakefile from `run_identity.tsv`) | `output/1-output/1-input_check.tsv` |
| `002-python-filter_and_expand_rows_from_map.py` | One row per single file or image set, with the map's columns, the number of images in each set and the kind of each row; retired identifiers left out | `output/2-output/2-rows_filtered_from_map_and_expanded.tsv` |
| `003-python-write_selection_list.py` | The list: `Added_Path` (for an image set, its folder) and `Include` (No on every row), grouped by kind: image sets, videos, single images, tables, documents, other files. Only what was added in `outside_data/`: files the human made for CABBAGE are not datasets | `output/3-output/3-cabbage-phase_01-human_dataset_selection-import_<YYYYMMDD_HHMMSS>.tsv` |
| `004-python-write_for_the_human.py` | Writes what the human does next, and puts the working copy in `human/research_notebook/input_preparation/cabbage_inputs/phase_01/` as `<list name>-updated_00.tsv`, never overwriting a file there. If an earlier run on the same import left a different `-updated_00`, this run's copy is named with the run's identity, and the message says so. `RUN-workflow.sh` prints the message as the run's last output | `output/4-output/4-for_the_human.md` |
| `005-python-write_run_log.py` | Records origin, identity, every attempt, the protocol version, changes since copying, software (and the whole environment), the run tools' state, input and output, what the human was told, and last the evaluation points (always the last script) | `output/5-output/5-run_log.md`, `5-environment.txt` |

## Settings (START_HERE-human_config.yaml)

- `data: latest_import`: the step always reads the whole imported input, as of the latest import that changed it. The run's data number follows that import.
- `cores`.

## Running it

- `RUN-workflow.sh` checks the import first, then gives the run its identity, then runs Snakemake, then prints the evaluation points and, last, the message for the human. A run refused by the import check leaves no identity behind.
- A finished run is not run again (its run log exists): its `RUN-workflow.sh` changes nothing, and prints its evaluation points and its message with the list's latest version and next name worked out now. A run that stopped before finishing is finished by running its `RUN-workflow.sh` again.
- Tests: `code/phase_01-human_input/tests/RUN-test_step_01-select_datasets.sh`.

## Evaluation points

1. **Rows:** everything added in `outside_data/` has one row per file or image set, and the counts by kind look right.
2. **The working copy:** the message names the list to work on and the next version's name; any earlier tables it lists are not this one.
3. **Then the selection:** the human sets `Include` to Yes on the datasets of one imaging setup, and the AI adds and imports it with their approval.
