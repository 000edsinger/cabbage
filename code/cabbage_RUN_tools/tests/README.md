<!-- AI: Claude Code | Opus 5.5 | 2026 November 20 | Purpose: how the import tests work | Human: Eric Edsinger
History:
  2026-11-20  Moved here from a scratch folder in /tmp after the first review, which found the tests outside the
              repository, without assertions, and read by eye (ai_records/reviews/2026-11-20_restructures-*).
  2026-11-26  The tests of RUN-record_human_approval.sh (Eric, 2026-11-25). -->

# tests

Tests of `../RUN-import_human_input.sh`.

```bash
bash code/cabbage_RUN_tools/tests/RUN-test_import_human_input.sh                     # exit 0 only if everything passes
bash code/cabbage_RUN_tools/tests/RUN-test_import_human_input.sh --update-expected   # after reviewing a changed output
bash code/cabbage_RUN_tools/tests/RUN-test_import_human_input.sh --keep              # keep the scratch folder to inspect
```

- **What it does:** it builds small scratch projects in `/tmp/cabbage_import_tests-XXXXXX/`, runs the tool in them, and removes them at the end. Nothing in the project is touched.
- **The cases:** 79, in sections:
  - A: basics. B: the table. C: the numbering of image sets.
  - D: identity by checksum. L: links. G: the layout and the two series.
  - E: `--verify`. F: other projects, such as an old-format map (made with the tool as of commit `a23195f`, taken from git) and a fresh project.
  - K and K2: the locked folders, run with real locks. K2 covers failures, a signal, symlinked folders and the record.
- **Two kinds of check:**
  - **Assertions:** `ASSERT ok` or `ASSERT FAILED` lines, for the properties that matter most, such as locks after failures, exit codes after a signal, and the record's tool checksum.
  - **The reference output:** the whole output is compared with `expected_output.txt`, after times, stamps and checksums are normalized. So any change in a message, a plan, an exit code or a record shows up as a difference.
- **When the output changes on purpose:**
  1. Read the differences the run prints, and the full output file it names.
  2. Run with `--update-expected`.
  3. Review `git diff expected_output.txt` before committing it.

  The reference is only as good as that review.
- **Requires** `python3`, `flock`, `mkfifo`, `pgrep`, and `git` for case T12.

## Tests of `../RUN-record_human_approval.sh`

```bash
bash code/cabbage_RUN_tools/tests/RUN-test_human_approval.sh          # exit 0 only if every check passes; --keep keeps the scratch folder
```

- **What it does:** a scratch project in `/tmp/cabbage_approval_tests-XXXXXX/`, with made-up session transcripts under a scratch home folder (`make_fake_session.py` writes lines shaped like Claude Code's own: the AI's question, a tool result and a harness notice, then the human's answer). The tool is run with `HOME`, `CLAUDECODE` and `CLAUDE_CODE_SESSION_ID` set for it, so it never reads a real session. Nothing in the project is touched.
- **The checks** (22): an answer right after its question is recorded, with where it was found; part of an answer, and a question without its bold marks, are enough; an answer never given, a yes to another question, an approval CABBAGE doesn't know, a folder that is not a run, a session whose transcript is not there, and a name with a tab are refused; `--check` refuses an approval the run doesn't have and a row changed by hand, reads the session's capture in `ai_records/sessions/` when the live transcript is gone, and stops when there is neither; an approval recorded by a person outside an AI session is recorded and checked as such; nothing is added to a finished run; and an approval changes neither the code nor the settings number of a run.
- **The steps that rely on approvals test them too,** with the same helper: `code/phase_01-human_input/tests/RUN-test_step_04-prepare_datasets.sh` and `code/phase_02-segmentation/tests/RUN-test_step_01-sam3.sh`.

## Tests of `../RUN-record_phase_signoff.sh`

```bash
bash code/cabbage_RUN_tools/tests/RUN-test_phase_signoff.sh          # exit 0 only if every check passes; --keep keeps the scratch folder
```

- **What it does** (2026-11-28): a scratch project in `/tmp/cabbage_phase_signoff_tests-XXXXXX/`, a scratch git repository with a made-up phase of two steps and a finished run of each. 14 checks: refused until every step is signed off; recorded when everything holds; refused when a template changed after the signoff, committed or not; refused when a handoff names another run; wrong use. Nothing in the project is touched.
