# QRAFT-Net

QRAFT-Net is a fresh research project that aims to develop a multimodal screening support system for children with attention-related difficulties.

## Proposed modalities

- **EEG** measures electrical activity from the scalp.
- **Gameplay behavior** captures how a participant interacts with an attention task.
- **Webcam observations** provide a proposed source of visual observations during the task.

## Scope

The project is intended for screening support. Clinical diagnosis is outside its scope. Keep raw datasets, recordings, credentials, and sensitive participant records outside version control.

## Development status

Phase 5 is complete. The approved Astro Rescue design and mechanics are frozen. The demo includes four missions with twelve 20-second rounds, optional voice and audio assistance from NOVA, and a separate fixed-rule comparison mode. JSON exports preserve replayable scores and playthrough-scoped browser timing anchors for future integration. EEG research inference is complete through Phase 4.6.

Astro Rescue has software verification with synthetic sessions. Clinical validity, numerical equivalence with BALLADEER and synchronization with external devices require separate validation.

Use the [Astro Rescue handover](docs/architecture/ASTRO_RESCUE_HANDOVER.md) to launch the game and replay exports in the browser or Python. See the [project log](PROJECT_STATUS.md) for results and current limitations.

The local virtual EEG monitor provides seeded synthetic acquisition, Phase 4 quality assessment and feature extraction, and a versioned JSON interface. See the [virtual EEG launch and integration guide](docs/architecture/VIRTUAL_EEG.md).

The December review demo coordinates Astro Rescue and simulated EEG under one anonymous session ID and exports a versioned summary. See the [integrated launch, verification and website interface](docs/architecture/DEMO_INTEGRATION.md).

The EEG monitor can also replay a local BALLADEER recording with separate historical provenance. See the [archived replay launch and verification guide](docs/architecture/BALLADEER_EEG_REPLAY.md).

The standalone Phase 6 webcam demo reports local frame quality and coarse head movement. See the [camera launch and optional application handoff](docs/architecture/WEBCAM_OBSERVATIONS.md).

The Phase 10 local review portal launches Astro Rescue in a full-page assessment with optional webcam observations and a choice of synthetic, historical BALLADEER or no EEG. It saves printable, descriptive reports to local SQLite. See the [portal launch and integration handover](docs/architecture/DEMO_PORTAL.md).
