
# QRAFT-Net — Project Status

Last updated: 08 December 2026

## 1. Project Objective
Develop a multimodal screening support system for
children with attention-related difficulties using EEG,
gameplay behaviour and webcam observations.

The system is not a clinical diagnostic tool.

## 2. Current Phase
Phase 1: Project setup complete locally. Awaiting user approval for a commit, push, or Phase 2.

## 3. Development Progress
- [x] Project setup
- [ ] Literature survey
- [ ] Dataset research and validation
- [ ] System architecture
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

## 6. Datasets
- BALLADEER: To be investigated
- Additional EEG datasets: To be investigated

## 7. Experimental Results
No experiments conducted yet.

## 8. Known Issues
None currently identified.

## 9. Next Step
Review the local Phase 1 changes. Wait for user approval before committing, pushing, or starting Phase 2.

## 10. Development Log

### 08 December 2026
- Decided to restart QRAFT-Net from scratch.
- Previous implementation will not be reused automatically.
- Completed and verified the local Phase 1 setup. Dataset research, implementation, and experiments remain pending.
