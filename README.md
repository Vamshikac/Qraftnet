# QRAFT-Net

QRAFT-Net is a fresh research project that aims to develop a multimodal screening support system for children with attention-related difficulties.

## Proposed modalities

- **EEG** measures electrical activity from the scalp.
- **Gameplay behavior** captures how a participant interacts with an attention task.
- **Webcam observations** provide a proposed source of visual observations during the task.

## Scope

The project is intended for screening support. Clinical diagnosis is outside its scope. Keep raw datasets, recordings, credentials, and sensitive participant records outside version control.

## Development status

See [ML_PROGRESS.md](ML_PROGRESS.md) for the consolidated six-task handoff, experiment results, and demo verification. See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the earlier development log.

## Local session lab

The Windows launcher `Launch-QRAFTNet.cmd` opens the local Astro Rescue
session lab with optional webcam observations and a clearly labelled EEG
digital twin. The dashboard and report display quality-gated research
observations. See the [local session architecture](docs/architecture/LOCAL_SESSION_LAB.md)
for the platform setup, synchronization, model compatibility and limitations.

- [Virtual EEG modes and demo](docs/architecture/VIRTUAL_EEG.md)
- [Local archive API, launch, and frontend handoff](docs/architecture/DEMO_ARCHIVE.md)
