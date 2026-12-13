# Virtual EEG hardware simulation

Task 5 replaces the planned headband, BioAmp and Arduino Uno hardware for the
project demonstration. QRAFT-Net's existing dashboard uses the synthetic twin.
The new acquisition adapter and CLI exercise recorded replay independently.
The game, webcam and frontend are unchanged.

## Modes and provenance

| Mode | Origin tag | Processing |
| --- | --- | --- |
| Synthetic | `synthetic_digital_twin` | Generated four-channel signal with virtual hardware |
| Lossless replay | `balladeer_lossless_replay` | Original released EEG samples replayed unchanged |
| Hardware replay | `balladeer_simulated_hardware` | Original released input passed through simulated conditioning, digitization and faults |

The virtual headband applies seeded contact noise and optional electrode
disconnects or flat channels. The BioAmp applies causal AC coupling, gain and
rail clipping. The Arduino stage simulates a 10-bit ADC, reconstructs
microvolts, and delivers packets on a monotonic playback clock. This is a
software approximation of the acquisition chain. Packet delivery uses Python
objects. There is no serial device, firmware, physical transfer function or
live physiological measurement.

The adapter exposes connect, start, stop, reconnect, and status. Each start
establishes a new playback epoch. Packets carry sequence, scheduled and
observed emission times, and per-sample timestamp and counter. Paced packets
are released after their last sample's scheduled time. Native-rate replay
preserves the source montage, units, rate, timestamps and counters. Hardware
replay uses a separate sample time axis and retains the original timestamp
for each corresponding native-rate sample. Optional 128, 256 or 500 Hz
conversion uses offline polyphase resampling. It requires contiguous, finite,
approximately uniformly sampled input and a continuous source counter. The
derived stream retains the source rate and montage. Converted samples have
no one-to-one original sample timestamp.

Available fault controls include seeded Gaussian noise, electrode dropout,
flatline, amplitude saturation, dropped packets, time gaps and connection
failure. The original EEG preprocessing and Welch feature extractor consume
the delivered samples. QC records clipped or missing cells and dropped
samples. Expected-sample coverage includes transport loss. The virtual
hardware default gain is a demonstration parameter, and its usable range
depends on the source amplitude.

## Demonstration

Run these defaults from Qraftnet's repository root in its pinned environment.
The recorded examples use the existing local BALLADEER subset outside Git.
Without `--recording`, the command selects the first original Attention
Robots EPOC X recording in the verified inventory. A supported original CSV
can be selected using its external absolute path.

```powershell
$root = '../BALLADEER-local/matched-eeg-view/BALLADEER ADHD DATASET'
& .\.venv\Scripts\python.exe -B scripts/demo_virtual_eeg.py --seconds 16 --paced --noise-uv 1
& .\.venv\Scripts\python.exe -B scripts/demo_virtual_eeg.py --mode lossless --dataset $root
& .\.venv\Scripts\python.exe -B scripts/demo_virtual_eeg.py --mode hardware-replay --dataset $root --gain 15 --noise-uv 2 --dropout 0 1000 256 --drop-packet 40
```

The CLI prints technical summaries without raw samples, participant keys,
recording paths, or predictions. Recorded modes run faster than real time
unless `--paced` is set. The CLI accepts a local, explicitly trusted
Phase 4.6 bundle via `--trusted-bundle` only in lossless mode. Complete,
compatible replays pass through the existing model's quality gate. The
output reports whether scoring was available and keeps the result private.
Synthetic data, hardware-altered replay and incompatible or incomplete
replay are withheld. No Phase 4.6 bundle was available in this workspace for
a real-bundle demonstration.

The shared acquisition contract can later map its monotonic emission time
to a session origin for the game, webcam and technical reliability pipeline.
A historical source clock records when a prior measurement was acquired.
Its playback clock marks when the emulator emitted it. Playback time
provides no evidence of synchronization with a new player. Keeping these
clocks and source tags separate is required when coordinating session data.

## Verification

Original and lossless replay samples, QC, feature values and support counts
matched exactly for one whole 128 Hz BALLADEER recording. All 40,048 samples
were delivered and all 238 summary cells were finite. At gain 15, with one
packet lost and 256 detached cells injected, 40,016 samples arrived, 878
cells clipped, and 238 feature cells remained finite at 97.16% expected
coverage. The same fault settings at the default gain clipped 76,122 cells
and produced no usable windows. Both hardware-altered runs withheld model
inference. These are technical software checks, with no accuracy estimates
or clinical interpretation. Unit tests exercise pacing, preservation,
reconnect, faults, rate conversion and inference withholding.
