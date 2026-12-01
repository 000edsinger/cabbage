# Phase 2, step 2: correct the segmentation (the human depictions)

AI: Claude Code | Opus 5.5 | 2026 November 26 | Human: Eric Edsinger
Updated 2026-11-30: the human's labels are **human depictions** (framework D64), and no brightness is measured (D63) (Eric, 2026-11-27).

A person corrects SAM 3's outlines (step 1), and this step checks the corrections and turns them into a training set for step 3.
What the person draws or corrects, an outline of an animal or a tag, is a **human depiction**: the same kind of thing as a tool's
depiction (framework D26), made by a person, so that the two are compared like with like. A set of them has a
`depictions_identifier`, `depictions_human_<the table's import identifier>_<details of its file name>` (D64).
Working, not locked in (built 2026-11-26).

**Before the step (in `human/research_notebook/input_preparation/`, on the fly):** choosing images, labeling pages, and correcting
outlines in X-AnyLabeling, which saves one LabelMe file per image. Tool **000** copies every outline from those files into one table,
`cabbage-phase_02-human_depictions-<details>.tsv`, unchanged, with each image's use (train or validation, decided by the human)
and who drew them. An image that shows nothing gets one row with the class `none`. The table is added and imported with
`code/cabbage_RUN_tools/RUN-add_human_input.sh`, which runs this step's check first. A later round is a new table holding all human
depictions so far (one table is one data number).

**The step (`bash RUN-workflow.sh` in a run folder):**

| Script | What it does |
|---|---|
| 001 | Checks the human depictions, every problem at once: the classes (`classes` in the settings, or `none`), outlines inside their image, image sizes and usable parts from phase 1 step 4, train or validation only, no test recording without the run's `final_test` approval (convention 44). |
| 002 | Writes the training set: each image at full resolution (PNG, no metadata), its outlines in the YOLO segmentation format (YOLO's own folder name for them is `labels`), `train` and `val` apart, an image that shows nothing kept with an empty file; a table of counts per class per image. |
| 003 | The run log, with the set's `depictions_identifier`. |

**Settings:** the table of human depictions (`datasets`), the manifest whose prepared copies hold the images (`prepared_by_manifest`),
and the classes. **Handoff:** the training set and its table, read by step 3. **Tests:** `../tests/RUN-test_step_02-correct_segmentation.sh` (17 checks).
