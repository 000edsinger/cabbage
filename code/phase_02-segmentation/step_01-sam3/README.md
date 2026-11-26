<!-- ============================================================================
AI:      Claude Code | Opus 5.5 | 2026 November 24
Human:   Eric Edsinger
Purpose: What phase 2 step 1 (SAM 3) does, what the human prepares, its inputs, outputs
         and evaluation points
Scope:   This step template and every run folder copied from it
History:
  2026-11-17  Initial version (built before any GPU machine existed; never run).
  2026-11-25  First real run (400 images). Crops added (Eric): working in tests with stand-ins.
  2026-11-26  The human's approvals (sending the images, the final test) are the run's own, in human_approvals.tsv,
              not settings (Eric, 2026-11-25).
  2026-11-24  Rewritten for phase 1 step 4's prepared datasets. Working in tests with stand-ins for the
              GPU machines and SAM 3; not yet run on a real one, not locked in.
============================================================================ -->

# Phase 2, step 1: segment images with SAM 3

**Working, not locked in.** Run once on a real GPU machine, without crops (2026-11-25, 400 images); crops are tested with stand-ins only.

## Where this fits

- CABBAGE templates: `code/README.md`. Conventions: `CONVENTIONS.md` 31 to 41.
- In: the datasets that phase 1 step 4 prepared (`analysis/phase_01-human_input/output_to_input/step_04-prepare_datasets/<manifest identifier>/`), named in `START_HERE-human_config.yaml` by the manifest's identifier.
- Out: `analysis/phase_02-segmentation/output_to_input/step_01-sam3/<manifest identifier>/`: the depictions and masks of every dataset, overlays and counts.
- Next: phase 3 filters the depictions. Planned within phase 2: human correction of masks (step 2) and a model trained on them (step 3).

## What it does

**SAM 3** (Meta, github.com/facebookresearch/sam3) finds every object matching a text prompt such as "sand dollar". Each object found is a **depiction** (framework section 5.4). It needs a GPU, so it runs on one or more rented machines (Runpod pods), over SSH.

| Script | Runs on | Does | Writes |
|---|---|---|---|
| `001-python-list_images_to_segment.py` | here | Checks every setting and prepared file, and lists the images and frames of the usable parts. Also run by `RUN-workflow.sh` before the run gets its identity | `output/1-output/1-<manifest>-datasets_to_segment.tsv`, `1-<manifest>-images_to_segment.tsv` |
| `002-python-segment_on_gpu_machines.py` | here | Shares the datasets out between the machines, sets up each one, sends its images and videos, starts 003 there, and brings the results back as they come | `output/2-output/2-<manifest>-results/`, `2-gpu_machine_record.txt` |
| `003-python-segment_with_sam3.py` | GPU machines | SAM 3 on every image and prompt; one line of results per image | (brought back by 002) |
| `004-python-write_depictions.py` | here | Checks that every image has its results; the depictions, the masks and the images (with their brightness) of every dataset | `output/4-output/4-<manifest>-<dataset>-depictions.tsv`, `...-masks.tsv`, `...-images.tsv`, `...-crops.tsv` |
| `005-python-draw_overlays_and_count.py` | here | Overlays of a sample, one sheet per dataset and prompt (also copied to `input_preparation/cabbage_inputs/phase_02/`), and counts of every image | `output/5-output/` |
| `006-python-write_run_log.py` | here | The run log (always the last script) | `output/6-output/` |

- **Crops** (Eric, 2026-11-25; optional, `crops` in the configuration): SAM 3 makes every image 1008 x 1008 pixels, so a small thing in a large image has few pixels left. What it finds in the whole image is cropped from the full-resolution image, and SAM 3 is asked about each crop, with its own prompts and threshold. This happens on the GPU machine, from the images already there.
  - Finds of the whole image and of the crops are **all kept**, in the whole image's coordinates. `found_in` says which is which, `overlap_with_the_find_cropped` how well a crop's find matches the one it was made around, and `reaches_crop_edge` whether it may be cut off. The filter phase decides what to use. The crops are in `4-...-crops.tsv`.
  - **Crops are neither turned nor mirrored** (Eric, 2026-11-25). Whatever reads a number or a mark has to do so in any orientation, or fail where it can be seen.
  - The overlays and counts are of the whole images only.
- **Test recordings are refused** (`data_split` in the manifest) until the human says that a run is the final test (Eric, 2026-11-25): the run's `final_test` approval.
- **The human's approvals are the run's own, not settings** (Eric, 2026-11-25): sending the images (`upload_to_rented_machines`, always needed) and the final test (`final_test`). The AI asks one specific question and, once the human has answered, records the question and the answer with `bash code/cabbage_RUN_tools/RUN-record_human_approval.sh <run folder> <approval> "<given by>" "<question>" "<answer>"`, which finds both in the session's transcript. They are kept in the run's `human_approvals.tsv`, which counts toward neither the code nor the settings number; scripts 001 and 002 check them again (002 just before anything is sent), and the run log copies them in full.
- **Videos** are sent as they are and read frame by frame on the machine; frame N is image N. No image copies of them are made.
- **Brightness** of every image: the average of its gray values, 0 to 255, over all its pixels (Eric, 2026-11-24). Nothing is left out because of it. Beside the counts it tells an image too dark to see anything in from one in which SAM 3 missed an individual; later it may serve as a threshold.
- **Nothing found is not absence:** an image with no depiction is in the images table, with 0.
- **The tables** are all lowercase, with no empty cell; where there is no value, a `status_` term says why (Eric, 2026-11-24).
- **Images of more than 8 bits a value** are refused for now: how they are scaled to 8 bits changes the results, and is to be a setting.
- **Masks** are COCO run-length encoding, one row per depiction, in one table per dataset.
- **The machines are named when the run starts:** `bash RUN-workflow.sh root@<host>:<port> ...`. They are no part of the run's settings.
- **If a machine stops,** running `RUN-workflow.sh` again, with the addresses as they are now, carries on with only what is not yet done: on the same machine, another one, or more of them.
- **What leaves this machine:** the pictures, under their CABBAGE identifiers. Images are sent without metadata (no location, camera or time); the compressed picture is the same. A video that holds a location is refused.

## What the human prepares

1. **Hugging Face:** access to `facebook/sam3`, and a token (Read) of that account.
2. **Runpod:** one or more pods from a PyTorch template (CUDA 12.8 or newer), with SSH over exposed TCP, the public half of `private_key_file` in the account's SSH keys, and a volume on `/workspace`.
3. **On each pod, once:** `<remote_folder>/environment/bin/hf auth login`, and the token pasted there. The first run sets up SAM 3, then says that this is needed. The token is never in any file here.
4. **The choices in the configuration:** the text prompts, the threshold, which datasets and images, and `experiment_identifier`.
5. **The approval of sending these unpublished images to the rented machines** (convention 26), given in answer to the AI's question and recorded as the run's `upload_to_rented_machines` approval (above).

Start with a test (`images: choose: evenly_spread`), look at the overlays, choose the prompt and the threshold, then run all images: another settings number of the same data. To segment chosen images, such as those picked for labeling, use `images: choose: listed` with the image numbers of each dataset (Eric, 2026-11-25).

## Evaluation points

1. **Overlays:** one mask per individual, covering its whole body.
2. **Counts:** look first at the datasets whose counts differ most from the expected number, and at the brightness of the images with fewer: too dark to see is no fault of SAM 3.
3. **Merged or split:** two individuals in one mask, or one individual in two.
4. **False depictions:** tags, bricks, tubing, shadows or reflections masked as individuals.
5. **The pods:** stopped.

## Not yet verified

Tests: `code/phase_02-segmentation/tests/RUN-test_step_01-sam3.sh` (stand-ins for the machines and for SAM 3). Only a real run can show:

- that SAM 3 gives something useful for crops, and reads numbers in them;
- that one loaded SAM 3 model can serve several thresholds (as its source suggests);
- the speed and the memory crops need.

The first real run (2026-11-25, without crops) showed that the packages install, that the results have the expected shapes, and about 0.7 seconds per image for 13 prompts (NVIDIA A100).
