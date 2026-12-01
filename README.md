<p align="center"><img src="logo/cabbage_logo-256.png" alt="CABBAGE logo" width="200"></p>

# CABBAGE

**Comparative Analysis of Behavior across Biodiversity and Automata using Generalizable Ethograms**

*Status: in development. Phases 1 to 5 (from recordings to filtered tracks of individuals) are built, tested and run end to end on
the authors' first study. Phases 6 to 10 (pose, the physical scene description, behaviors) are planned. Not yet packaged for general use.*

CABBAGE is an open framework and workflow for describing behavior from images, in a way that can be compared across species, setups,
laboratories and robots. It takes videos or time-lapse images of any entity that behaves, an animal, a plant, a cell or a machine,
through ten phases: from choosing the recordings, to finding and following each individual, to a physical description of what each
one does, and only then to named behaviors, an *ethogram*. Every step is fixed, tested code; every result traces back to the exact
files, code, settings and human decisions it came from. A person decides; an AI assistant runs the tools and keeps the record.

## The gap it fills

Tools that find, follow and pose individuals in video now work well: general segmentation models such as SAM 3, trainable detectors
such as YOLO, pose tools such as SLEAP, DeepLabCut and Lightning Pose, and movement-analysis packages such as `movement` and
`animovement`. What is missing is what lies between them and around them:

- **The path from recordings to behavior is mostly ad hoc.** Which images were used, how they were adjusted, which thresholds were
  tried, which outlines a person corrected, which frames were held out: these choices change results and are rarely recorded. Results
  are hard to repeat, and harder to compare.
- **Behavior names don't travel.** A human ethogram's categories bundle motion, context and interpretation ("a relatively straight path
  with clear directional intent"), and belong to one kind of body. They cannot be applied to another species, or to a robot, without
  deciding again what they mean.
- **There is no shared physical layer.** Each tool writes its own formats in its own frame of reference. To our knowledge, no current
  animal-behavior tool provides the scene's, the camera's and each entity's frames of reference together, the pattern established in
  robotics, geodesy and biomechanics.
- **AI assistants now do much of the work, and their part goes unrecorded.** Code is the same every time; an AI is not. Research needs
  both to be transparent.

CABBAGE adds the missing parts: a fixed series of phases whose **tables are the contract** (so tools can be swapped and compared),
a **physical description layer** that is the same for any body, a **controlled vocabulary**, and a **complete record** of every step,
setting and decision, whoever or whatever made it.

## The framework

**Central tenet: behavior is defined by what an entity does physically, not by what kind of body or control system does it.** What makes
something behavior is that the entity itself produces it. An entity with or without neurons can behave: animals with nervous systems or
without, single cells, plants, robots. So the description starts from movement, media and contact, and named behaviors come afterwards,
as patterns in that description. Function and intent are never part of translating images into a description.

```
 Environment    physical reality
     |  a camera views part of it, over a span of time
 Scene          the camera-viewed part of the environment
     |  recorded as images (stills, or a sequence: video)
 Images         the data
     |  LAYER 1, image description (phases 2 to 7), in pixels
 Depictions     regions of pixels: found, filtered, linked across images into tracks, given body points
     |  LAYER 2, scene description (phase 8), in real units, using the user's documentation
 Entities       the things in the scene, their properties and relations, over time
     |  phases 9 and 10
 Behaviors      named patterns in the scene description
```

The description layer is the same for a sand dollar, a ciliate or a robot, so it is where comparison becomes possible. Behavior names
differ by field and species, so they sit above it.

| Phase | What it does | Status |
|---|---|---|
| 1 | **User input.** Choose the recordings and describe them in a controlled vocabulary: orientation, the usable part, the interval between images, training and test recordings, the individuals, the camera | built, run |
| 2 | **Segmentation.** A general model (SAM 3) proposes outlines; a person corrects them; a model trained on the corrections (YOLO) finds every individual and tag in every image; a final test on held-out recordings, outlined by hand | built, run |
| 3 | **Filter depictions.** Accept or reject every outline by rules, with a reason; content type (individual or group); tags linked to the individual they lie on | built, run |
| 4 | **Track.** Link accepted depictions across images into tracks | built, run |
| 5 | **Filter tracks.** Join track pieces broken by brief losses; reject tracks too short to trust | built, run |
| 6 | **Pose.** Body points, with SLEAP, DeepLabCut or Lightning Pose, on crops of each tracked individual | planned |
| 7 | **Filter poses** | planned |
| 8 | **Describe the scene.** Position, direction and movement in real units, in the scene's, camera's and entity's frames; movement modalities, contact and media; handed on to `movement` and `animovement` | planned |
| 9 | **Simple behaviors**, as rule files over the description, or learned from a few examples | planned |
| 10 | **Complex behaviors**, built from simple ones | planned |

Every filter (phases 3, 5 and 7) works the same way: each row is accepted or rejected with a reason, and nothing is deleted. Later phases
read only accepted rows; the rejected ones stay, so what was left out, and why, is always visible.

## Features

**Recorded, repeatable runs**
- **Your data come in once, through an import** that gives every file a permanent identifier and a checksum. Originals are never changed;
  imported folders are locked.
- **Each step is a Snakemake workflow** copied from a tested template into a run folder of its own, named by three numbers: its **data**,
  its **code** and its **settings** (`step_03-train_yolo___data_01-code_02-settings_01-round_1`). The same numbers mean the same result; a
  changed script or setting gets a new number automatically.
- **Each run writes a log:** where it came from, every file changed after copying, the software, inputs and outputs, and points for the
  person to evaluate.
- **Steps hand on through one code version at a time,** and the next step checks it reads the run it was told to.

**People decide, and the record shows it**
- **Every step is signed off, then every phase is locked in,** on a finished run made by committed code. A locked phase doesn't change
  quietly: any later change gets a new code number and new signoffs.
- **Approvals are recorded, not written into settings:** sending images to a rented machine, touching held-out test recordings. Each is the
  question asked and the answer given, checked against the conversation's record.
- **Held-out data come first.** Test recordings are refused by every step until a person approves the final test; test outlines are drawn
  by hand without seeing any model's output.
- **Settings are separate from code,** so a value can be explored without touching the code, and each value's effect is traceable.

**A shared language**
- **The tables are the contract.** Whatever makes a table (a tool, a rule, a person), its columns stay the same, so tools can be swapped and
  compared, and a hand-made table is as valid as a tool's. A person's outlines and a model's are both *depictions*, compared like with like.
- **A controlled vocabulary in two registries:** terms (the values tables use, such as `accepted`, `group`, `no_tag`) and column headers.
  Every value is a full word; where a value is missing, a `status_` term says why.
- **Identities are CABBAGE's, labels are the user's.** CABBAGE's identifiers (of datasets, runs, sets of depictions, entities) are fixed
  patterns; the user's own names for things are kept in a map beside them and never computed with.
- **Three frames of reference:** the scene (fixed by gravity and a recorded viewpoint), each camera, and each entity, all right-handed, with
  positions in named frames and units in the column names.

**Built to run anywhere it needs to**
- **Steps that need a GPU run on a rented machine.** CABBAGE connects, installs pinned versions, sends the images without their metadata,
  runs, carries on after a stop, and brings everything back.
- **Every step has its own tests,** with stand-ins for the GPU machine and the models, so the logic is checked without a GPU.

## First application

CABBAGE is being developed on recordings of the sand dollar *Dendraster excentricus* in a small arena (time-lapse image sets and videos),
with the sea urchins *Mesocentrotus franciscanus* and *Lytechinus pictus* to follow as a second imaging setup. Phases 1 to 5 have run end
to end on 16 recordings, from the recordings to tracks of individually tagged sand dollars, with a final test of the segmentation on
held-out recordings outlined by hand. A preprint describing CABBAGE and this application is in preparation.

## How it is used

In practice a person works with an AI assistant: the assistant explains each step, proposes settings, runs the code and keeps the record;
the person makes every choice and signs off. The same steps run without an AI:

```bash
conda activate movement_primitives_ethogram                          # software: environment.yml
bash code/cabbage_RUN_tools/RUN-import_human_input.sh                # import what you added (identifiers, checksums, locks)
bash code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh phase_01-human_input/step_01-select_datasets
bash code/cabbage_RUN_tools/RUN-set_run_details.sh <the new run folder> <details you choose>
bash <the run folder>/RUN-workflow.sh                                # checks, identity, the workflow, the handoff, the run log
bash code/cabbage_RUN_tools/RUN-record_step_signoff.sh <the run folder> "<your name>"
```

## What is here

| Path | What it is |
|---|---|
| `code/cabbage_RUN_tools/` | the tools that import data, copy step templates into run folders, give each run its identity, record human input, approvals and signoffs, and build the handoffs |
| `code/phase_01-human_input/` | phase 1, four steps: select, describe, verify, prepare |
| `code/phase_02-segmentation/` | phase 2, four steps: SAM 3, the human's corrections, train YOLO, apply YOLO with the final test |
| `code/phase_03-filter_depictions/` | phase 3: filter depictions |
| `code/phase_04-track_depictions/` | phase 4: track by position |
| `code/phase_05-filter_tracks/` | phase 5, two steps: join tracks, filter tracks |
| `code/*/tests/` | the tests of each step and tool |
| `code/README.md` | the phases, their steps and their status |
| `environment.yml` | the software environment (conda) |

## Status and limits

CABBAGE is research software in active development. Interfaces will change, and a protocol for users is being written. It is not yet
packaged for installation. Some project documents that the code's comments refer to (the framework design, the conventions, the
controlled vocabulary, the rules for AI assistants) are not yet public; they are planned to be released with the preprint.

## Citing

A preprint is in preparation. Until then, please cite this repository (see "Cite this repository").

## Authors

Eric Edsinger and Isabella King.

CABBAGE was developed with Claude, an AI assistant made by Anthropic, which wrote much of the code under the authors' direction. The
authors designed it, decided every choice, and are responsible for it.

## License

MIT, for the code and documentation. The logo is a licensed illustration (Vecteezy) and is not covered by the MIT license. CABBAGE installs
and runs other tools under their own licenses; for example, YOLO (Ultralytics) is AGPL-3.0, and its terms apply to its use.
