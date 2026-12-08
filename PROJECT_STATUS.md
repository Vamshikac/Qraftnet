
# QRAFT-Net — Project Status

Last updated: 08 December 2026

## 1. Project Objective
Develop a multimodal screening support system for
children with attention-related difficulties using EEG,
gameplay behaviour and webcam observations.

The system is not a clinical diagnostic tool.

## 2. Current Phase
Phase 3: System architecture and technical design documented. Awaiting approval before implementation or Phase 4.

## 3. Development Progress
- [x] Project setup
- [ ] Literature survey
- [x] Dataset research and validation
- [x] System architecture and technical design
- [ ] EEG preprocessing and model training
- [ ] Attention assessment game
- [ ] Webcam module
- [ ] QRAFT-Net fusion
- [ ] Physical hardware integration
- [ ] Website and database
- [ ] Report generation
- [ ] Final testing

## 4. Completed Work
- Verified the existing Git repository on main with origin configured for Vamshikac/Qraftnet.
- Created the local .venv with Python 3.12.10.
- Added .gitignore and a README that describes the objective, proposed modalities, scope, and development status.

### Setup verification

- The default python command reported Python 3.15.0. The Python launcher selected Python 3.12.10 for .venv.
- The virtual environment's interpreter reported Python 3.12.10, resolved its prefix to .venv, and had a distinct base prefix. Imports of pathlib, ssl, and sqlite3 succeeded.
- Git ignore checks passed for 15 paths expected to be ignored and five paths expected to remain visible.
- Git status on main showed the local setup files as unstaged changes. Git excluded .venv from the normal status output.

## 5. Technical Decisions
- Programming language: Python. Use Python 3.12 for compatibility.
- Local environment: .venv created with the standard library venv module and without pip bootstrapping. No project dependencies were installed.
- Version control: Git and GitHub
- Development: Codex
- Planning and research: ChatGPT
- Proposed architecture: local-first capture, clock-verified windows, device-specific EEG adapters, optional local camera processing, calibrated late fusion and abstention, and researcher-reviewed reports.
- BALLADEER audit: Python 3.12 standard library, read-only local inputs, aggregate output, and explicit technical QC thresholds. Session pairing and event synchronization require different evidence.

## 6. Datasets
- BALLADEER: Public Figshare v2, CC BY 4.0. The supplied archive and extracted copy were inspected in place. See [the research and inventory report](docs/research/BALLADEER_RESEARCH.md) for reproducible audit instructions.
- Matched the local ZIP against both Figshare version checksums and verified 1,927 extracted entry sizes. Audited all 683 EEG CSVs and 108,768,505 rows, and verified 546 baseline pairs across 153 unique participants. Eleven participants pass the stricter artifact sensitivity screen. Exact event synchronization is unverified.
- Local records support EEG and behavior research with task-specific pairing checks. Tobii gaze is available in limited forms. The proposed webcam branch and local population validation require paired data with the intended setup.
- [Feature mapping](docs/research/DATASET_FEATURE_MAPPING.md) and [limitations](docs/research/DATASET_LIMITATIONS.md) document source definitions and decisions for later research.
- Additional EEG datasets: To be investigated

## 7. Experimental Results
No experiments conducted yet.

## 8. Known Issues
- Both official Figshare versions have identical archive checksums. Their 158 participants reconcile exactly to the local task folders. The paper reports 164 participants, and public sources do not explain the six-person difference in the comparison recruitment count. Recruitment group and assessment status encode different outcomes.
- Same-session paths identify 153 unique candidate participants. Available timing data do not independently validate event-level lag or drift. The Robots block exports and Tobii object logs do not supply a shared trigger.
- The published Robots working-speed formulation could not be reproduced from the decimal block fields and maxBots values using the tested transformations. Per-session stimulus layouts, exact block scoring, and the release build remain undocumented.
- The intended temporal outcome, EEG hardware specification, independent synchronization anchors and use-specific EEG window decisions remain open.

## 9. Next Step
Review the Phase 3 design. Confirm the proposed temporal endpoint, independent comparator, hardware and ethics-reviewed study protocol before starting implementation. Wait for user approval before committing Phase 3 or starting Phase 4.

## 10. Development Log

### 08 December 2026
- Decided to restart QRAFT-Net from scratch.
- Previous implementation will not be reused automatically.
- Completed and verified the local Phase 1 setup. Dataset research, implementation, and experiments remain pending.

- Pushed Phase 1 commit fe8d9a53565b2267b30e3305e5431c92bb69ac73 to origin/main and verified the local worktree was clean with matching local and remote hashes before starting Phase 2.
- Produced the three Phase 2 research documents after reviewing the literature, official release metadata and supplied local files. No training or implementation was undertaken.

- Completed the full BALLADEER audit using the aggregate-only scripts/audit_balladeer.py. The full scan, targeted 256 Hz counter recheck, behavior-only validation and synthetic fixtures passed. Added verified cohort, EEG, pairing, timing, scoring and gaze results to the existing research documents. Reviewed deliverables for publication and replaced machine-specific paths with local configuration variables.

- Pushed Phase 2 commit 83d71ab7a0080725675c66c0ba14abdc3c8c4080 to origin/main. Verified a clean and synchronized worktree before starting Phase 3.
- Documented the proposed architecture, data contracts, fusion, validation, and implementation sequence. See [architecture](docs/architecture/SYSTEM_ARCHITECTURE.md) and [implementation plan](IMPLEMENTATION_PLAN.md). Implementation, data collection and model evaluation remain pending.
