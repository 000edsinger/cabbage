<!-- ============================================================================
AI:      Claude Code | Opus 5.5 | 2026 November 24
Human:   Eric Edsinger
Purpose: What phase 1 step 3 (verify datasets, in rounds) does, its inputs, outputs and evaluation points
Scope:   This step template and every run folder copied from it
History:
  2026-11-24  Initial version, as step 2, review datasets: script 001 (check the manifest; signed off by Eric the same
              day); contact sheets. Same day (Eric): step 3, verify datasets, of four steps (select, describe, verify,
              prepare); the check compares with the selection; the contact sheets script is step 2's; 003 is new; 004 is
              adapted from step 2's run log.  Signed off by Eric the same day.
============================================================================ -->

# Phase 1, step 3: verify datasets (in rounds)

## Where this fits

- CABBAGE templates: `code/README.md`. Conventions: `CONVENTIONS.md` 31 to 41. Rules for rounds: `AI_BEHAVIOR.md`, "Rounds of human input".
- In: one imported version of the manifest (step 2's template with the human's values), named by its identifier in `START_HERE-human_config.yaml`; the selection it was made from; the map; and the datasets themselves (read only).
- Out: contact sheets of the datasets as the manifest describes them, and a message, for the human. There is no handoff (`output_to_input/`): step 4 (prepare datasets) reads the same imported manifest, once the human says everything is right.

## Why (Eric, 2026-11-24)

The contact sheets are a last verification of what the human already knows from going through their data and describing it. CABBAGE makes sure the data coming in are acceptable for processing, at a high level. It doesn't look for the best first or last image, and every image inside the usable part is processed later; removing images from its middle is done outside CABBAGE.

## What it does

| Script | Does | Writes |
|---|---|---|
| `001-python-check_manifest.py` | Checks the manifest and lists every problem at once, by the row's name, the column, the value and what is allowed; also what is worth a look, and what is still empty for later phases. Changes nothing. Also run on its own on a draft, before the import (a round's first check) | `output/1-output/1-manifest_checked.tsv` (the rows with Include Yes, cleaned; only if there are no problems), `1-findings.tsv` |
| `002-python-make_contact_sheets.py` | One contact sheet per dataset (the first 16 images of its usable part, 24 evenly spread, the last 16; all of them if 56 or fewer), turned as the manifest says, and one overview. Counts each video's frames in the file. The same script as step 2's 007; the tests compare the two. Its options are for sheets made on the fly (`AI_BEHAVIOR.md`, "Quick fixes") | `output/2-output/2-contact_sheets/`, `2-overview.jpg`, `2-contact_sheets.tsv` |
| `003-python-write_for_the_human.py` | Writes what the human does in this round; puts a copy of the sheets in `input_preparation/cabbage_inputs/phase_01/<manifest name>-contact_sheets/`, never overwriting a folder there | `output/3-output/3-for_the_human.md` |
| `004-python-write_run_log.py` | The run log (always the last script) | `output/4-output/4-run_log.md`, `4-environment.txt` |

Script 001 on a draft, from the project root:

```bash
python3 code/phase_01-human_input/step_03-verify_datasets/001-python-check_manifest.py --input_project_root . --input_manifest <path of the draft>
```

It says when the manifest may be of an older series (a newer selection imported since, or a newer template of the same selection; Eric, 2026-11-24). It compares a row with the map (identifier, contents checksum, files in place) and with the selection, which it finds by the identifier in the manifest's name; it doesn't compare the other columns that are not for editing with step 2's facts (Eric, 2026-11-24). The columns for the human and their rules are listed in the script as in step 2's script 006; the tests compare the two.

## A round

1. The human uploads a version of the manifest to `input_preparation/cabbage_inputs/phase_01/`, with the number raised by one.
2. The AI runs script 001 on it. Problems go back to the human, all at once.
3. With the human's approval, the AI adds and imports it, and runs a new copy of this step on it (a new version is new data).
4. The human looks at the sheets. If everything is right, the rounds end; if not, the next version starts the next round.

## Settings (START_HERE-human_config.yaml)

- `datasets`: one `dataset_identifier`, that of the imported manifest. The AI fills it in. The run's data number follows it.
- `cores`.

## Running it

As step 2: the import and the configuration are checked before the run gets its identity; a finished run is not run again (its message is printed with the current versions); a run that stopped is finished by running its `RUN-workflow.sh` again. Tests: `code/phase_01-human_input/tests/RUN-test_step_03-verify_datasets.sh`.

## Evaluation points

1. **The manifest:** the version named is the one the human means, with the datasets they mean.
2. **The same way up:** on the overview, every dataset shows the scene the same way round.
3. **The usable part:** each sheet starts and ends where the human said.
4. **The right dataset:** each sheet shows the recording the human thinks it is.
5. **Worth a look:** each item is understood, or corrected in the next version.
