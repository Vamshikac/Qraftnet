# QRAFT-Net implementation plan

Phase 3 defines the design. Implementation activities below require approval and the applicable evidence and ethics gates. The proposed deployment is an offline-first Python 3.12 research workstation with a restricted portal. Build adapters around shared schemas and start with repeatable fixtures and simple baselines.

## Proposed repository layout

~~~text
docs/
  research/                 BALLADEER evidence and limitations
  architecture/             system, data flow, fusion and validation design
scripts/
  audit_balladeer.py        existing read-only research tool
src/qraftnet/
  contracts/                versioned session and feature schemas
  ingestion/                source and device adapters
  sync/                     clock epochs, anchors and eligibility
  eeg/                      signal preprocessing, quality and features
  behavior/                 trial scoring and quality
  vision/                   optional local observation extraction
  fusion/                   calibration, reliability and abstention
  evaluation/               grouped split and locked metrics
  reporting/                draft reports and provenance
  api/                      study authorization, jobs and metadata
apps/
  task/                     original task client
  portal/                   operator and reviewer interfaces
tests/
  fixtures/                 synthetic sessions only
~~~

Keep datasets, credentials, model artifacts containing participant information and analysis exports outside version control. Select an external storage location under institutional controls. Existing files retain their Phase 2 purpose. The proposed folders are design targets.

## Implementation dependencies

| Boundary | Candidate dependency and acceptance condition |
| --- | --- |
| Contracts and QC | Python 3.12, standard library, candidate Pydantic for typed manifests. Freeze schema versions and fixtures before adapters depend on them. |
| EEG | NumPy and SciPy for arrays and signal operations, with MNE-Python where format or montage handling adds value. Device SDK or streaming transport depends on the chosen hardware. Validate units, timestamps, firmware and packet loss before binding to an SDK. |
| Models and evaluation | scikit-learn for baselines, metrics and calibration. Use grouped splitting and validate serialization with pinned versions and provenance. Review neural tooling only if baseline evidence and data justify it. |
| Task and optional camera | Browser client for the task plus a local capture bridge if hardware requires it. Benchmark input and display latency. Candidate OpenCV for opt-in frame capture and a separately validated local pose estimator. Device access and licensing require verification. |
| Study portal and data | Candidate FastAPI, PostgreSQL and migrations for research metadata. Use separate encrypted restricted storage for raw and large artifacts. Use institution-approved authentication and scoped roles. For initial HTML/PDF reporting, use a versioned template and operator review. |
| Reproducibility | Lock versions when selected, record config/schema/device versions in run manifests, and validate on the target workstation. No architecture dependencies were installed in Phase 3. |

## Sequencing and acceptance gates

| Order after approval | Work package | Evidence needed to advance |
| --- | --- | --- |
| 1 | Contracts, fixture generator and consent workflow | Synthetic session with missing streams, timing resets, partial upload, retries and revocation. Cross-study access denied in tests. |
| 2 | BALLADEER read-only adapter and EEG QC | Reproduce aggregate audit results, validate volts and clocks, compare prespecified QC and features within device strata. |
| 3 | Virtual EEG Hardware Simulation | Verify the shared acquisition interface, paced replay, synthetic signals and injected faults through preprocessing, quality assessment, feature extraction and inference. |
| 4 | Physical EEG Hardware Integration, acquisition bench and independent task/camera pilots | Approved EEG device and safety review, measured marker latency and drift, repeatable original scoring, and camera agreement and missingness checks. Human pilot work requires the approved protocol. |
| 5 | Paired study and offline models | Obtain institutional review, permissions and assent, independently specify the endpoint, and collect synchronized records with the intended equipment. Freeze grouped splits and compare unimodal, equal-weight and quality-guided baselines. |
| 6 | Restricted reporting validation | Demonstrate acceptable uncertainty, coverage and privacy behavior on locked evaluation. Authorize report content and access with the study team. |

First obtain approval for the next phase and confirm the hardware, temporal endpoint and reference measure. Historical event anchors and scoring rules remain open if historical event-level reuse is desired. Cohort, pilot setting, validation thresholds, storage location and retention policy require study decisions. See [system architecture](docs/architecture/SYSTEM_ARCHITECTURE.md), [data flow](docs/architecture/DATA_FLOW.md), [fusion](docs/architecture/FUSION_DESIGN.md) and [validation](docs/architecture/VALIDATION_STRATEGY.md).

## Virtual EEG Hardware Simulation

This dedicated phase precedes Physical EEG Hardware Integration. One acquisition interface will cover connect, start, timestamped sample delivery, stream status, stop and reconnect for both adapters. The virtual adapter will support paced BALLADEER EEG replay at native rate, synthetic EEG at configurable rates, and explicit rate-conversion scenarios with derived provenance. Fault scenarios must include electrode disconnection, flat channels, noise, amplitude artifacts, missing packets, timestamp gaps and connection failures. Deterministic seeds and fault schedules make tests repeatable.

Each stream must declare its origin as synthetic, replayed or physical. Preserve source-rate, units, channel layout, sample counters and source timestamps for replay, with separate emissions on the simulation clock. Synthetic signals have no participant source. Physical capture records actual acquisition metadata and requires bench and protocol verification. Exercise the real preprocessing, quality assessment, feature extraction and inference modules through the shared interface. Simulation qualifies software behavior. Physical acquisition and clinical validation remain compulsory for claims that depend on them.
