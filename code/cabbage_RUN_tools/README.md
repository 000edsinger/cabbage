<!-- AI: Claude Code | Opus 5.5 | 2026 November 20 | Purpose: what the CABBAGE RUN tools are | Human: Eric Edsinger
History:
  2026-11-20  Initial version, after the first review found this folder without a README (convention 11).
  2026-11-24  RUN-add_human_input.sh and RUN-fill_in_manifest.sh added (Eric).
  2026-11-26  RUN-carry_over_selection.sh added (Eric).
  2026-11-22  RUN-record_step_signoff.sh added; identity kept and refusals that name what changed; per-project import lock.
  2026-11-26  RUN-record_human_approval.sh added: the human's approvals for a run, checked against the session's transcript (Eric, 2026-11-25). -->

# cabbage_RUN_tools

The project's RUN tools, used by every phase. Each tool's header gives its usage and rules. The AI runs them, and asks for the human's approval where the permission rules or `AI_BEHAVIOR.md` require it.

| Tool | What it does |
|---|---|
| `RUN-import_human_input.sh` | Imports `human/input/added/` under CABBAGE identifiers, keeping the map and a record of each import. Its modes: `--dry-run` shows the plan; `--check` is the quick test that every step runs first (convention 42); `--verify` reads every file again first. It locks the folders of `added/` and `imported/`, and stops on names with a tab or line break. Its lock file is per project. The rules are in `human/README.md`. |
| `RUN-add_human_input.sh` | Adds one finished file from `input_preparation/cabbage_inputs/phase_NN/` to `human/input/added/` and imports it: the step's check first, the folder unlocked only for the copy, and the copy taken back if the dry run shows anything but this one new file (Eric, 2026-11-24). The AI runs it with the human's approval. |
| `RUN-fill_in_manifest.sh` | Fills in or carries over the human's values of a phase 1 manifest from other tables (an earlier manifest, a list of values) into its next version, with a record of every cell (Eric, 2026-11-24). |
| `RUN-carry_over_selection.sh` | Carries the human's earlier choices (Include Yes) from an earlier phase 1 selection list into a new one, by path, into its next version, with a record of every row changed (Eric, 2026-11-26). |
| `RUN-copy_step_template_to_analysis.sh` | Makes a run folder (`<step>___new-run_details_here`) in `analysis/` from a step template in `code/`. |
| `RUN-set_run_details.sh` | Gives a new run folder the details the human chose, replacing the placeholder. The AI asks, offering a suggestion (Eric, 2026-11-21). |
| `RUN-assign_run_identity.sh` | Called by each step's `RUN-workflow.sh`, after the import check. It numbers the run's data, code and settings, and renames the run folder. A folder keeps the identity it was first given (`run_identity.tsv`, never rewritten): if its data, code or settings have changed since, it refuses, naming what changed (Eric, 2026-11-22). |
| `RUN-record_human_approval.sh` | Records a human's approval for a run (`datasets_verified`, `upload_to_rented_machines`, `final_test`) in the run's `human_approvals.tsv`: the AI's question and the human's answer, as asked and given, the session and the time. Run from an AI session, it records only if it finds the answer in one of the human's messages right after the AI's message with the question, in the session's transcript; `--check` finds them again each time a step relies on the approval (Eric, 2026-11-25). The table counts toward neither the code nor the settings number. It guards against mistakes, not against an AI set on forging an approval (its header says why). |
| `RUN-record_step_signoff.sh` | Records the human's lock-in of a step on one finished run in `analysis/<phase>/<step>/step_signoff.tsv` (Eric, 2026-11-22). The AI runs it once the human has signed the step off in the conversation. |
| `RUN-record_phase_signoff.sh` | Records the human's signoff of a phase, which locks it in, in `analysis/<phase>/phase_signoff.tsv`, after checking that every step is signed off on a finished run, that each template is still that run's code and is committed, and that each handoff names the signed-off run (Eric, 2026-11-28; framework D62, convention 37). |
| `RUN-update_output_to_input.sh` | Builds a step's handoff (`output_to_input/`) from one code version. It's called after each run of a step that has a handoff (phase 1 step 1 has none), and can be run on its own when needed. |

How the tools fit together: `code/README.md`.

## tests/

`tests/RUN-test_import_human_input.sh` tests the import tool in scratch projects under `/tmp` (80 cases). `tests/RUN-test_manifest_tools.sh` tests `RUN-add_human_input.sh`, `RUN-fill_in_manifest.sh` and `RUN-carry_over_selection.sh` (26 checks). `tests/RUN-test_human_approval.sh` tests `RUN-record_human_approval.sh` with made-up session transcripts under a scratch home folder (`tests/make_fake_session.py`; 22 checks). The other run tools are tested by `code/phase_01-human_input/tests/RUN-test_step_01-select_datasets.sh`. Run it after any change to the import tool. It exits 0 only when every assertion passes and the output matches `tests/expected_output.txt` (see `tests/README.md`).
