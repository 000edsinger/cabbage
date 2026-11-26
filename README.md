<p align="center"><img src="logo/cabbage_logo-256.png" alt="CABBAGE logo" width="200"></p>

# CABBAGE

**Comparative Analysis of Behavior across Biodiversity and Automata using Generalizable Ethograms**

*Status: in development. Phases 1 and 2 are built and tested; phases 3 to 10 are planned. Not yet for general use.*

## Abstract

Describing behavior, what an organism or a machine physically does, remains largely manual and specific to each study, species and lab. Tools for finding, tracking and posing individuals in video now exist and work well. But the path from raw recordings to a description of behavior still depends on many choices that are rarely recorded: which images were used, how they were adjusted, which settings were tried, which corrections a person made. This absence makes results hard to repeat, and hard to compare across species or systems. CABBAGE is an open workflow that takes videos or time-lapse images of any entity that behaves (an animal, a plant, a cell, a robot) through ten phases, from choosing the data to an *ethogram*, a structured catalog of behaviors. Every step is code, run from a copy of a fixed template, and every result can be traced to the exact file, code version, setting and human decision it came from. A person decides; an AI assistant runs the tools and keeps the record. CABBAGE is being developed using behavior data of the sand dollar *Dendraster excentricus* and the sea urchins *Mesocentrotus franciscanus* and *Lytechinus pictus*.

## Why

- **Behavior is physical, at any scale.** CABBAGE treats behavior as what an entity does with its body: position, posture and movement in time. The same description fits a sea urchin and a robot, so behaviors can be compared across biodiversity and automata.
- **Reproducibility is mostly lost in the small choices.** A recording adjusted by hand, a threshold tried twice, an outline corrected in a drawing program: these change results and are usually unrecorded. CABBAGE records each one.
- **People and AI assistants work differently.** Code is deterministic; an AI assistant is not; research needs both to be transparent. In CABBAGE the assistant runs fixed, tested code and never decides a value. Every human decision is asked for once, and recorded with the run.

## What it does

| Phase | What | Status |
|---|---|---|
| 1 | Choose and describe the recordings: what to use, how each is adjusted to the same orientation, the usable part, how dark is too dark, training and test recordings | built |
| 2 | Find each individual in each image: a general segmentation model (SAM 3), corrected by a person, then a model trained on the corrections (YOLO) | built |
| 3 | Decide which outlines are individuals | planned |
| 4 | Follow each individual through time (tracks) | planned |
| 5 | Check and correct the tracks | planned |
| 6 | Find body points (pose), with tools such as SLEAP, DeepLabCut or Lightning Pose | planned |
| 7 | Check the poses | planned |
| 8 | Describe position, direction and movement in real units, handing the results on to the open movement-analysis packages `movement` (Python) and `animovement` (R) | planned |
| 9 | Find simple behaviors | planned |
| 10 | Build complex behaviors from simple ones | planned |

## How it works

- **Your data come in once, through an import** that gives every file a permanent identifier and a checksum. Originals are never changed.
- **Each step is a Snakemake workflow,** copied from a template into a run folder of its own. The folder is named by three numbers: its data, its code and its settings. The same numbers mean the same result.
- **Each step ends with a short message** saying what to look at and what to do next, and with a run log recording software, inputs, outputs and every attempt.
- **Human decisions are recorded,** each as the question asked and the answer given, checked against the conversation's record.
- **Steps that need a GPU run on a rented machine.** CABBAGE connects, installs, sends the images without their metadata, runs, and brings the results back. Test recordings are kept untouched until a person approves the final test.
- **Every step has its own tests.**

## Status and limits

CABBAGE is research software in active development. Phases 1 and 2 run on the authors' study. The interfaces will change, and the protocol for users is being written. It is not yet packaged for installation. Some project documents that the code's comments refer to (such as `CONVENTIONS.md` and `AI_BEHAVIOR.md`) are not yet public.

## What is here

| Path | What it is |
|---|---|
| `code/cabbage_RUN_tools/` | the tools that import data, copy step templates into run folders, give each run its identity, and record human input and approvals |
| `code/phase_01-human_input/` | phase 1, in four steps: select, describe, verify, prepare |
| `code/phase_02-segmentation/` | phase 2, in three steps: SAM 3, the human's corrections, YOLO |
| `code/*/tests/` | the tests of each step and tool |
| `environment.yml` | the software environment (conda) |

## Citing

A preprint describing CABBAGE and its first application is in preparation. Until then, please cite this repository (see "Cite this repository").

## Authors

Eric Edsinger and Isabella King.

CABBAGE was developed with Claude, an AI assistant made by Anthropic, which wrote much of the code under the authors' direction. The authors designed it, decided every choice, and are responsible for it.

## License

MIT, for the code and documentation. The logo is a licensed illustration (Vecteezy) and is not covered by the MIT license. CABBAGE installs and runs other tools under their own licenses; for example, YOLO (Ultralytics) is AGPL-3.0, and its terms apply to its use.
