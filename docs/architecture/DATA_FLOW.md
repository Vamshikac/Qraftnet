# QRAFT-Net data flow and contracts

The capture workstation runs the task, EEG adapter and optional camera feature extractor. Clinical or school systems are outside the initial deployment. Run capture independently of portal connectivity and reconcile authenticated uploads after offline sessions when authorized.

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant S as Session coordinator
    participant D as Device and task adapters
    participant V as Restricted storage
    participant A as Analysis worker
    participant P as Research portal
    O->>S: Verify assent and guardian permission
    S->>D: Start consented streams with study session ID
    D->>S: Samples, events, clock anchors and gaps
    S->>V: Finalize checksummed session manifest
    A->>V: Read approved session and analysis config
    A->>A: Align, validate windows, then extract features
    A->>P: Publish a versioned draft result with QC
    O->>P: Review report and authorize release
~~~

## Timing and window contracts

| Record | Required contents |
| --- | --- |
| Session manifest | Study-scoped pseudonym and session ID, consent version and modality permissions, task and schema versions, device configs, object checksums, expected streams, status and missing reasons. |
| EEG chunk | Stream ID, sample index and sequence, native and receipt timestamps, clock epoch, channel schema and units, reference, rate and device flags. Preserve gaps and reconnect epochs. |
| Game event | Session, block and trial keys, stimulus class, actual render onset/offset estimate, response timestamp and input source, corrections, timeout, visibility and interruption flags. Keep planned and observed times distinct. |
| Camera window | Stream epoch and time bounds, expected and usable frames, coarse derived observation, coverage score and missing reason. Use camera timestamps where available and record capture latency uncertainty. |
| Feature window | Shared half-open interval, sample and trial coverage, feature version, filter delay, alignment residual, modality availability and QC, provenance and feature validity masks. |
| Analysis result | Target definition, model and calibration version, available modalities, weights, estimate and uncertainty or abstention, quality and coverage, report status. |

Use a session-monotonic reference. Fit device-to-reference offset and drift using shared markers before and during acquisition, including known bench pulses or display-marker tests as appropriate. Track residuals and acquisition latency separately. Validate a tolerance per feature and prediction horizon before enabling cross-stream windows. Refit or quarantine after reset. If an anchor is missing, continue with eligible within-stream analysis or a declared coarse session summary. Preserve BALLADEER session-folder matching separately from the prospective clock contract.

The Astro Rescue client now emits playthrough-scoped browser anchors for this future adapter boundary. They support game-side event identity and within-document timing. A paired external clock observation is still needed to estimate offset and drift. The current game neither starts nor aligns external devices. [Astro Rescue integration handover](ASTRO_RESCUE_HANDOVER.md)

For the local demo, a surrounding coordinator uses the game session UUID to start and stop synthetic EEG. It records a software-only clock estimate and exports separately derived features and availability in `qraftnet-demo-session-v1`. The demo supplies no external time validation or live predictions. [Demo session contract](DEMO_INTEGRATION.md)

Use a versioned session lifecycle: created, permission verified, capturing, finalized or interrupted, processed, and reviewed. Reject unverified consent and camera scopes. A finalized manifest records expected versus received checksummed streams. Retry uploads idempotently using session, stream and sequence keys. Duplicate identical chunks are accepted once and conflicting chunks enter review. Partial sessions get explicit status. Version derivatives by source checksum, schema, config and analysis run. Persist metadata transactionally and keep pending objects outside the reportable set until verified.

## Privacy and retention

- Collect only fields needed for the approved study. Provide age-appropriate information and language options, obtain institutional ethics review and record guardian permission and child assent as applicable. Respect refusal to participate or to use camera. Explain withdrawal and any limits on removing data from previously released aggregates. [ICMR guidelines for research involving children](https://www.icmr.gov.in/icmrobject/custom_data/pdf/resource-guidelines/National_Ethical_Guidelines_for_BioMedical_Research_Involving_Children_0.pdf)
- Separate identity and contact details from the research database. Use purpose-based access with study/session authorization and logged access and export. Restrict camera to permitted local processing, with raw recording disabled by default. Prohibit raw dataset or participant data in Git, test fixtures, shared logs, and public dashboards.
- Encrypt storage and transfer, manage keys outside the application repository, and limit staff access by role. Keep security logs pseudonymous and free of raw payloads. Decide hosting, retention, backup purge and incident handling with the study institution before collection. Track withdrawal or expiry across source objects, derived data and reports, with restricted deletion evidence.
- Relational entities are study, consent-scope reference, participant pseudonym, session, device config, stream manifest, QC summary, analysis run, report version and access event. Keep signal samples and large feature assets in restricted object storage with versioned metadata references. Review any data release for small cells or reidentification.

## Planned acquisition provenance

A common stream contract will identify the source as synthetic, BALLADEER replay or physical acquisition. Replay preserves original sample metadata and records separate paced emission timestamps. Synthetic streams record the generator, seed and injected fault schedule. Physical streams retain device timestamps and measured anchors. Configurable rates and simulated failures are controlled integration inputs. Physical clock, electrode and clinical checks require real acquisition evidence.
