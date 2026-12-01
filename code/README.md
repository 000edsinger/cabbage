<!-- ============================================================================
AI:      Claude Code | Opus 5.5 | 2026 November 17
Human:   Eric Edsinger
Purpose: What code/ holds: CABBAGE phase templates, the copy helper, earlier work in zoo/,
         and the framework skeleton still in development
Scope:   code/. Results are in analysis/, which mirrors this folder.
History:
  2026-11-17  Initial version, written in the restructure that made the project root the
              CABABA project (was code/z_cabab/README.md).
  2026-11-20  cababa_RUN_tools/ got its README and tests/ (the import tests) after the first review.
  2026-11-20  ai_records_tools/ added: the AI-records and backup scripts, moved from
              notebook/ai/ai_human_chat/scripts/ (Eric).
  2026-11-26  RUN-record_human_approval.sh added to the layout (Eric, 2026-11-25).
============================================================================ -->

# code/

This project is a **CABBAGE project**. CABBAGE is Comparative Analysis of Behavior across Biodiversity and Automata using Generalizable Ethograms (Eric; named CABABA on 2026-11-17, renamed CABBAGE on 2026-11-20): the framework, tool and vocabularies, built with Snakemake. Its worked example is *Dendraster* versus *Lytechinus* (with *Mesocentrotus* for now).

- Design: `brainstorms/z_ethogram_framework/ethogram_framework.md`
- Rules: `CONVENTIONS.md`, conventions 31 to 41

## Where this fits

- Project: `README.md`, `AI_GUIDE.md`, `CONVENTIONS.md`
- Inputs: `human/input/imported/`, CABBAGE-named links to the files in `human/input/added/` (conventions 38 and 42)
- Results: `analysis/`, in the same layout (run folders, `output_to_input/`, `zoo/`)

## Layout

```
code/
  ai_records_tools/                            the AI records (session captures, entries) and the Drive backup (README.md)
  cabbage_RUN_tools/                            the project's RUN tools, used by every phase:
    RUN-import_human_input.sh                   imports human/input/added/ under CABBAGE identifiers (run with the human's approval);
                                                 --check is run by every step before anything else (convention 42)
    RUN-add_human_input.sh                      adds one finished file from input_preparation/ and imports it (run with the human's approval)
    RUN-fill_in_manifest.sh                     fills in or carries over the human's values of a manifest, with a record of every cell
    RUN-copy_step_template_to_analysis.sh        makes a run folder (<step>___new-run_details_here) in analysis/ from a step template
    RUN-set_run_details.sh                       gives a new run the details the human chose (the AI asks, with a suggestion)
    RUN-assign_run_identity.sh                   called by RUN-workflow.sh: data, code and settings numbers; renames the folder;
                                                 a folder keeps its first identity, and is refused if it has changed since
    RUN-record_human_approval.sh                 records the human's approval for a run (the AI's question and the human's answer,
                                                 found in the session's transcript) in its human_approvals.tsv; --check is run by
                                                 the steps that rely on one (phase 1 step 4, phase 2 step 1)
    RUN-record_step_signoff.sh                   records the human's lock-in of a step on one finished run (step_signoff.tsv)
    RUN-update_output_to_input.sh                builds a step's handoff from one code version (called after each run of a step that has one)
  phase_NN-<name>/                             one of the ten workflow phases (framework section 5.3)
    step_NN-<name>/                            one step: an independent Snakemake workflow (template)
      README.md
      START_HERE-human_config.yaml             the one file the human edits per run
      RUN-workflow.sh                          the one driver
      Snakefile
      001-<tool>-<details>.<ext> ...           numbered scripts; the last one writes the run log
  z_ethogram_framework/                        framework skeleton in development (z_ = coming up)
  zoo/                                         earlier and supporting work outside CABBAGE (convention 41)
```

## Making and running a run (conventions 34, 35 and 39)

```bash
bash code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh phase_01-human_input/step_01-select_datasets
# makes analysis/phase_01-human_input/step_01-select_datasets/step_01-select_datasets___new-run_details_here/
# the AI asks the human for the run's details, offering a suggestion, and sets the choice:
bash code/cabbage_RUN_tools/RUN-set_run_details.sh analysis/phase_01-human_input/step_01-select_datasets/step_01-select_datasets___new-run_details_here all_imported_input
# edit START_HERE-human_config.yaml in step_01-select_datasets___new-all_imported_input/, then run its RUN-workflow.sh
# the run is renamed when it starts, for example step_01-select_datasets___data_01-code_01-settings_01-all_imported_input
bash code/cabbage_RUN_tools/RUN-update_output_to_input.sh phase_02-segmentation/step_01-sam3 [--code NN]   # rebuild a step's handoff on its own, when needed
```

- **The run folder:** it holds a copy of every script beside the outputs. `copied_from_template.tsv` records the template, the git commit and a checksum of every file at copy time.
- **Templates never run:** `RUN-workflow.sh` refuses to run inside `code/`.
- **Fixes go into the template:** fix the template, then make a new copy (a new run folder; its identity tells it apart from the old one, which can be deleted). Never fix a run folder after the fact (convention 39). A run folder that has run keeps its identity: if its data, code or settings have changed since, the driver refuses it (2026-11-22).
- **At each phase's lock-in,** ask the three questions of `brainstorms/code_ai_and_human.md` (what each of code, pinned model, AI and human did; what was improvised; what held only because someone followed instructions), and add the cases there (Eric, 2026-11-24).
- **Not run by the root `Snakefile`:** CABBAGE steps run on their own, one at a time. The root `Snakefile` runs only `zoo/` and `z_ethogram_framework/`.

## Phases and steps so far

| Phase | Step | Status |
|---|---|---|
| `phase_01-human_input` | Four steps (Eric, 2026-11-24). `step_01-select_datasets`: a short list of everything imported, from which the human selects the datasets. `step_02-describe_datasets`: the facts and contact sheets of the selected datasets, and the manifest template for the human to describe them in. `step_03-verify_datasets`, in rounds: checks the manifest and shows the datasets as it describes them. `step_04-prepare_datasets`: prepared copies, turned without loss | **Fresh start on 2026-11-26** (Eric): all earlier runs moved to `analysis/x_before_restart_20261126/`, and the steps walked through again one by one, with the protocol. Step 1 signed off by Eric Edsinger on 2026-11-26, on run `step_01-select_datasets___data_02-code_02-settings_01-zen_garden` (commit 74d2f6e). Step 2 signed off by Eric Edsinger on 2026-11-27, on run `step_02-describe_datasets___data_01-code_04-settings_01-zen_garden` (commit 5027709; the light taken out, framework D63). Step 3 signed off by Eric Edsinger on 2026-11-28, on run `step_03-verify_datasets___data_01-code_01-settings_01-zen_garden` (manifest `cabbage_input_0000000006`, round 1). Step 4 signed off by Eric Edsinger on 2026-11-28, on run `step_04-prepare_datasets___data_01-code_01-settings_01-zen_garden` (15 GB of prepared copies, handed to phase 2). All four steps signed off. **Phase 1 signed off and locked in by Eric Edsinger on 2026-11-28** (commit 68721f7; `analysis/phase_01-human_input/phase_signoff.tsv`) |
| `phase_02-segmentation` | `step_01-sam3`: SAM 3 on rented GPU machines, from text prompts, giving depictions, masks, and overlay sheets and counts for review. Then human mask correction (step 2), a model trained on the corrected masks, YOLO or similar (step 3) (Eric, 2026-11-17), and the model applied to every usable image, with the final test (step 4, `step_04-apply_yolo`; Eric, 2026-11-30) | Fresh start on 2026-11-26, after phase 1. Steps 1 to 3 walked through and signed off by Eric on 2026-11-30 (round 1: 32 images, 579 human depictions; YOLO 73 of 75 animals and 71 of 71 tags on the validation images). First locked in on 2026-12-01 UTC (commit 3c9df7a); then step 3 trained again with each outline whole (`merge_overlapping_outlines: false`: animals had been learned without their tags) and step 4 run again on all 16 recordings with the final test (animals precision 0.969, recall 0.833; tags 0.844, 0.794). **Signed off and locked in again by Eric on 2026-12-01 UTC** (commit 00e21a2; `analysis/phase_02-segmentation/phase_signoff.tsv`) |
| `phase_03-filter_depictions` | `step_01-filter_depictions`: every depiction of phase 2 step 4 accepted or rejected by rules, with a reason; accepted animals given their content type (individual or group); each tag linked to the animal whose outline holds it (Eric, 2026-11-30) | Built and tested on 2026-11-30 (20 checks). Rules set by Eric on 2026-11-30 and 2026-12-01: sizes 0.25 to 3 times the recording's median, groups rejected, exactly one tag on an individual. Run on all 16 recordings: 366,619 single-tagged sand dollars accepted over 60,746 images. **Signed off and locked in by Eric on 2026-12-01 UTC** (commit f7a3d9a; `analysis/phase_03-filter_depictions/phase_signoff.tsv`) |
| `phase_04-track_depictions` | `step_01-track_by_position`: phase 3's accepted depictions linked across images into tracks, nearest pairs first within 0.5 body radii, across gaps of up to 10 images (Eric, 2026-12-01; why CABBAGE tracks: framework D65) | Built and tested on 2026-12-01 (13 checks). Run on all 16 recordings: daylight recordings followed through (in 16.10.51, 8 tracks over half the recording hold 91% of tracked depictions); long and night-heavy recordings break up, mostly where phase 3 rejects a still animal for a few images. **Signed off and locked in by Eric on 2026-12-01 UTC** (commit 1d4beda; `analysis/phase_04-track_depictions/phase_signoff.tsv`); joining pieces across longer gaps goes to phase 5 |
| `phase_05-filter_tracks` | `step_01-join_tracks`: phase 4's track pieces joined where one ends and another starts later in the same place (within 0.5 radii, at most 100 images later); `step_02-filter_tracks`: joined tracks shorter than 50 images rejected; the depictions of the accepted tracks are what pose starts from (Eric, 2026-12-01) | Built and tested on 2026-12-01 (14 checks). Run on all 16 recordings: 1,738 pieces joined into 1,071 tracks (667 joins); 513 accepted, holding 361,295 of 366,654 tracked depictions (98.5%). **Signed off and locked in by Eric on 2026-12-01 UTC** (commit 526701d; `analysis/phase_05-filter_tracks/phase_signoff.tsv`) |
| phases 3 to 10 | see the framework, section 5.3 | planned |

`z_ethogram_framework/` still holds the earlier ten-part stub skeleton (`rules.smk`), the documentation check script and the untested SAM 3 scripts. Each moves into the phase layout as its phase is built.
