# Master 24-Artifact Reengineering Matrix

World-A mapping of every UFW archive directory into Basic → Intermediate → Advanced tiers.

| # | Archive Directory | World-A Binding | Basic | Intermediate | Advanced | Batch |
|---|-------------------|-----------------|-------|--------------|----------|-------|
| 1 | `M5-Utah/` | Flux Kernel, FreeRTOS dual-core, conformal gate | Flux sim + SQLite | CoreS3 Apex Kernel | CoreS3 + RP2350 + AtomS3 mesh + FastAPI | B1 |
| 2 | `Tesla_Vedic_Home_Unit/` | Tellegen power, MPPT, Page CUSUM | Nonlinear harvester ODE | CoreS3 + INA226 + supercap | Triple-INA226 + BQ25570 + rectenna | B1 |
| 3 | `The_Zero_Point_GPU_Emulator/` | Lanczos/ISTA sparse spectral | SciPy ISTA + KL negentropy | CoreS3 DSP over flux | RTX hybrid inverse accelerator | B1 |
| 4 | `Psychotronic_Amplifier_Array/` (+v2) | Bifilar resonance, 7.83 Hz ULF | Coupled-mode reciprocity sim | CoreS3 + AD9833 + FET driver | Dual bifilar H-bridge + phase lock | B1 |
| 5 | `Einstein_Rosen_Bridge_Generator/` | Causal diamond BVP, Schrödinger bridge | SymPy/SciPy BVP + Sinkhorn | Dual-coil inductive bridge | 2-node ambient Green's interferometer | B1 |
| 6 | `Holographic_Printing_Press_V5/` | Calderón EIT | Fresnel + sealed-core EIT | 8-electrode phantom + CoreS3 | Howland + 4× CD74HC4067 EIT | B2 |
| 7 | `The_Bio_Alchemist_Printer/` | NIR DOT (non-bio bench) | Rytov Gauss-Newton | CoreS3 + 850 nm + BPW34 | 32 kHz DMA lock-in + syringe rig | B2 |
| 8 | `Molecular_Cornucopia_Unit/` | Craig MVES unmixing | MVES + PID sim | CoreS3 + AS7341 | Closed-loop colorimetric mixer | B2 |
| 9 | `Cellular_Regenesis_Chamber/` | Morozov-Tikhonov diffusion (**phantom only**) | Backward heat rollback | CoreS3 PWM 660/850 nm | Shielded NIR/PEMF chamber | B2 |
| 10 | `Mnemonic_DDR_Infinity/` | BVD VNA, Kramers-Kronig | Huber-IRLS BVD + KK | RP2350 PIO Q-meter | Si5351A + AD8302 Crystal VNA | B3 |
| 11 | `The_Event_Horizon_Processor/` | Stochastic resonance + TRNG + CUSUM | Schmitt SR + NIST audit | RP2350 PIO TRNG + Psi-Lamp | Dual-core + MCP4922 primer | B3 |
| 12 | `Consciousness_Download_Interface_V1/` | Discrete TSVF/Viterbi HMM (**isolated bench**) | Synthetic EEG/ECG HMM | ADS1115 differential logger | Galvanically isolated 4-ch HMM | B3 |
| 13 | `The_Black_Box_of_Dreams/` | Takens 4D-from-1D | Ho-Kalman Hankel unfold | CoreS3 IMU + mic SQLite | FastAPI phase-space replay | B3 |
| 14 | `The_Spinny_Head_Stabilizer/` (+ad/docs/site) | RTS smoother + symplectic PID | Madgwick/Kalman sim | CoreS3 BMI270 gimbal | FOC brushless + web telemetry | B4 |
| 15 | `Hyper_Torque_Actuator_V9/` | FOC torque τ=Kt·Iq | Motor + cycloidal sim | ESP32-S3 + DRV8833 + AS5600 | FOC + INA226 + OpenSCAD gearbox | B4 |
| 16 | `The_UFW_Victory_Monolith/` | Parametric Faraday enclosure | STL + skin-depth calc | Printable CoreS3 stack | 4-tier rack + bus backplane | B4 |
| 17 | `The_Oculus_Universal_Viewer/` | Multi-lens inverse suite | Python Micro/Macro/Chrono/Meta | Local FastAPI canvas | EIT+NIR+VNA+SDR fusion | B5 |
| 18 | `UFW_Tactical_Command_Table/` | ESP-NOW Fisher consensus | 4-node TDOA sim | CoreS3 + 3× AtomS3 mesh | FastAPI war-room + SQLite | B5 |
| 19 | `Panopticon_Synthesisa_Interface/` | Transfer entropy + Hodge voids | Causal graph engine | Local anomaly daemon | Live telemetry graph | B5 |
| 20 | `Baby_Sophie_Sentient_Core/` | Active Bayesian + local LLM | Inquiry loop + Ollama router | Cardputer edge client | Embodied sensor agent | B5 |
| 21 | `Utah_1_Thought_Autogenerator_Logic_v2/` | FastICA + conformal gate | Idea/constraint pipeline | RP2350-seeded engine | Local DAG + knowledge graph | B5 |
| 22 | `Living_Imagination_Taxonomy/` | SQLite FTS5 + GW graph | Schema + TF-IDF indexer | Watchdog auto-indexer | Air-gapped FastAPI vault | B5 |
| 23 | `Bureaucracy_Bypass_Protocol/` | FOIA/template compiler | Jinja2 packet generator | Offline CLI + ledger | FastAPI assembly suite | B5 |
| 24 | `The_Empathy_Patch_For_Utah/` | HMM pacing + coherence gate | Biofeedback sim | AtomS3 breathing pacer | Closed-loop HRV companion | B5 |

## Batch Status

| Batch | Status in this tree |
|-------|---------------------|
| B1 Domain 1 | **Implemented** — firmware + Python + tests |
| B2 Domain 2 | **Implemented** — firmware + Python + tests |
| B3 Domain 3 | **Implemented** — RP2350 firmware + Python + tests |
| B4 Domain 4 | **Implemented** — CoreS3 gimbal/torque firmware + OpenSCAD + Python |
| B5 Domain 5 | **Implemented** — ESP-NOW mesh + command suite + War Room FastAPI |
