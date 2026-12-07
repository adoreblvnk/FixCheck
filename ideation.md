# HackRift 2026 Ideation & Architecture Brief

**Window:** Mon 7 Dec 2026 to Fri 11 Dec 2026 (Finals pitches on Day 5 morning, 12 groups)
**Track:** Open Category
**Available Credits:** Adaption Labs (`$1,250`), GCP (`$1,000`), Exa (`$10` onboarding + `$10/mo` starter)

## 1. Sponsor Reality Check

Only integrate APIs where a real developer surface exists. Treat enterprise, government, and retail partners as domain, governance, and judging-lens alignment rather than inventing fake SDK hooks.

### Tier 1: Direct Runtime APIs & Cloud Infrastructure
* **Adaption Labs (`adaptionlabs.ai`, Tech Partner, `$1,250` credits + Best Use of Adaption Award):**
  * **Interfaces:** Python SDK (`pip install adaption`), REST (`https://api.prod.adaptionlabs.ai/api/v1`), Hosted MCP (`https://api.prod.adaptionlabs.ai/api/v1/mcp`), OpenAI-compatible `/responses` and `/chat/completions`.
  * **Adaptive Data:** Generates (`POST /datasets/invent`, up to `5,000` rows/call on Free, `50,000` on Builder) and transforms (`POST /datasets/{id}/adapt`) datasets across `242` regionalized languages (`deduplication`, `reasoning_traces`, `expand`, `hallucination_mitigation`).
  * **AutoScientist:** Automated SFT (`>= 1,000` rows) and DPO (`>= 12,000` rows; `>= 10,000` rows for `>= 26B` models) across `1` to `5` iterations, exporting `.safetensors` LoRA/full checkpoints (`GET /autoscientist/{id}/download`) that you own and can host on GCP.
  * **Hosted Inference Stacks:** `gemma-4-31b-it`, `qwen3.5-397b`, `deepseek-v4-flash`, `glm-5.3-flash`, plus SEA-localized `nemotron-SEA-LION-v4.8-120b-a12b` and `qwen-SEA-LION-v5-397b-a17b-plus`, bundled with `file_search`, `web_search`, and `code_execution`.
  * **Critical Constraints:** AutoScientist training takes **hours** (default SDK timeout is `4h`), so training must launch on Day 1 or Day 2. **Multimodal VLM datasets (`gemma-3-4b-it-VLM`, `Qwen3.5-4B/9B`) cannot use Adaptive Data augmentation** and require `>= 1,000` real image+text rows upfront.
* **Exa (`exa.ai`, Supporting Partner):** `exa-py` / `exa-js`, OpenAI-compatible endpoints, `/search` (`lite` ~`200 ms`, `deep` `4` to `15 s`), `/answer` with citations, `/agent/runs` (JSON-Schema structured research), and `/monitors` (webhook alerts).
* **Google Cloud Platform (`$1,000` user credits) & GDSC / AWS SBG:** Run `L4`/`A100` `vLLM` serving exported Adaption `.safetensors` weights, Cloud Run APIs, Pub/Sub + Postgres/Timescale for sensor streams, and headless MuJoCo/LiveKit rendering.

### Tier 2: Build-Time Developer Tooling
* **AWS Kiro (`kiro.dev`):** Agentic IDE, `kiro-cli` (`--output-format stream-json`, ACP JSON-RPC), MCP/Powers (`50` free credits/mo). Use to accelerate repo scaffolding and specs.
* **Plexus by Retia Labs (`tryplexus.dev`):** Invite-only alpha multiplayer Codex workspace (`No public API/SDK`). Use for team coordination if alpha access is active.

### Tier 3: Non-API Domain & Judging Alignment
* **Confirmed Judge Roster Entities:** NCS Group (Sustainability Director), GovTech Singapore (Director of Digital Transformation Governance), Google (TPM), Voltade, Build Learning, Singapore Computer Society (SCS).
* **Other Partners:** Singtel (connectivity/IoT/CPE), Keyrus AI (enterprise AI governance & human-in-command workflows), NTUC / NTUC Youth (worker augmentation over gig undercutting), YouthTech.sg, **Standard Gen** (`standardgen.com`, SG apparel/retail sponsor with no public tech API).

## 2. Critique of the 3 Seed Ideas

### Seed 1: ESP32-S3 + TinyML (Standalone)
* **Buildability (`8/10`) / Live Demo (`5/10`) / Defensibility (`4/10`):** Very easy to ship in `5` days, high risk of looking like a Year 2 poly/FYP lab demo unless tied to expensive Singapore infrastructure failures (eg bearing/pump cavitation, electrical arc/short signatures, pipe leaks).
* **Adaption & GCP Fit (`4.5/10`):** Poor standalone fit. AutoScientist trains `>= 0.8B` models (`Qwen3.5-0.8B`), not sub-`2 MB` INT8 MCU CNNs. Barely burns `$50` of GCP credits.
* **Verdict:** Use ESP32-S3 as the **physical sensor/test-jig edge** feeding a larger diagnostic pipeline, never as the entire product.

### Seed 2: Uber for Handyman (Photo -> AI Diagnosis -> Real-Time Worker Match)
* **Buildability (`9/10`) / Live Demo (`4.5/10`) / Defensibility (`3/10`):** Easy CRUD + VLM call, which means it looks like a thin GPT wrapper. Two-sided consumer marketplaces fail judging on cold-start supply/demand and Carousell/Grab displacement.
* **Singapore Regulatory & Sponsor Friction:** Electrical work (EMA LEW) and sanitary plumbing (PUB licensed plumber) are legally regulated in Singapore. Unverified gig matching creates liability, and NTUC judges dislike race-to-the-bottom gig bidding.
* **Verdict:** Avoid consumer marketplace framing. Keep the multimodal intake + AI diagnosis concept and pivot it into **B2B/B2G estate or repair-bench triage**.

### Seed 3: Centralized Robotic Repair Centre (`Hebbian-Robotics/rua`)
* **Verified Repo Reality (`github.com/Hebbian-Robotics/rua`, `v0.1.11`, MIT):**
  * Built in Rust (`axum` `:8792`, `tonic` `:8793`, `parry3d-f64`, `rsruckig`), Python (`hebbian-rua`), TypeScript viewer (Three.js/URDF + LiveKit + MCAP), and **MuJoCo** simulator (`examples/mujoco_sim/`).
  * **Hardware limit:** Only supports **SO-101** arms (`Feetech STS3215` serial servos, `~3 deg` settle tolerance, compliant TPU/plastic gripper). **Zero ESP32-S3 motor support** out of the box.
  * **Vision limit:** Explicitly uncalibrated (`"Camera extrinsics and the table plane are not verified"`). The VLM guesses world `[x, y, z]` mm from raw JPEGs.
* **Buildability (`3/10` physical, `6/10` MuJoCo) / Defensibility (`3.5/10`):**
  * Physical disassembly, micro-screws, soldering, and ribbon cables are physically impossible on an SO-101 in `5` days, and VLM multi-step grasp accuracy compounds failure on stage (`0.6^6 < 5%`).
  * Unit economics fail for cheap household items (shipping a `$25` kettle to a robot warehouse makes no sense).
  * Frontier VLMs already drive RUA out of the box, leaving Adaption Labs bolted on unless you train a custom structured-diagnosis model.
* **Verdict:** Do **not** pitch general consumer appliance repair or attempt physical arm assembly from scratch in `5` days. Scope `rua` strictly to **bounded visual inspection, test-pad probing, and bin sorting** (physical SO-101 only if already calibrated on your desk; otherwise MuJoCo digital twin synced to physical ESP32-S3 hardware).

## 3. Recommended Pivots (Combining All Strengths)

### Pivot A (Highest Hardware + Robotics Ceiling): `BenchMate`, Autonomous Electronics & E-Waste Intake Triage Station
Combines **ESP32-S3** (real hardware) + **`Hebbian-Robotics/rua`** (inspection/sorting arm or MuJoCo twin) + **Adaption AutoScientist** (private fault-diagnosis & repair-SOP model) + **Exa** (live datasheet retrieval).

* **Problem:** Telcos (Singtel CPE routers/ONUs), ITAD/e-waste recyclers (NCS/sustainability), and enterprise repair depots bleed margin manually testing, diagnosing, and sorting returned electronics, while swollen Li-ion cells and shorted boards pose fire hazards.
* **Pipeline:**
  1. **ESP32-S3 Smart Test Jig (Physical Hardware):** Plugs into the Device-Under-Test (or fixture pogo pins) to measure rail voltages, current-draw curves, continuity/shorts, and temperature/gas anomalies, running a lightweight edge anomaly trigger and streaming telemetry over WebSocket/MQTT to GCP Pub/Sub.
  2. **Adaption Fine-Tuned Diagnostic & Repair-Planner (`Qwen3.5-4B` or `gemma-3-4b-it`):** Uses *Adaptive Data* (`15,000` to `20,000` synthetic + datasheet-grounded text rows) mapping `(ESP32 electrical telemetry + visual defect tags + device model)` to structured JSON: probable faulty component, safety hazard flag, replacement BOM, and technician step-by-step SOP. Trained via *AutoScientist*, exported as `.safetensors`, and served privately on a **GCP `L4` GPU (`vLLM`)** so enterprise hardware IP stays off third-party clouds.
  3. **Exa Retrieval (`exa-py`):** Pulls live component datasheets, teardown guides, and recall bulletins on demand as context for the Adaption model.
  4. **`Hebbian-Robotics/rua` Station (Bounded Primitives Only):** Overhead + wrist cameras inspect the board, fixed ArUco/grid coordinates eliminate blind VLM 3D guessing, and the arm executes reliable pick/probe/sort actions into `PASS`, `REPAIR_BENCH`, or `HAZMAT_BATTERY` bins (live SO-101 if you own one calibrated today, or MuJoCo twin synced directly to the live ESP32-S3 rig).
* **Sponsor & Judge Alignment:**
  * **Adaption Labs:** Clear justification for fine-tuned `< 10B` model (win-rate curve vs base model + local `.safetensors` privacy + `< 300 ms` latency).
  * **NCS (Sustainability) & Singtel:** Circular economy e-waste/CPE refurbishment automation.
  * **GovTech & Keyrus AI:** Air-gapped owned weights, deterministic audit trail (`MCAP` + `SQLite` logs), human-in-command technician approval before dangerous power-on.
  * **NTUC:** Augments repair technicians with pre-diagnosed BOMs and SOPs.

### Pivot B (Zero Hardware Risk, Highest SG Civic/Enterprise Score): `EstatePulse`, Multilingual Citizen-to-Crew Fault Triage & Compliance Router
Pivots Seed 2 from a thin Uber clone into **B2B/B2G estate and municipal facility triage** (HDB Town Councils, MCSTs, NCS/Singtel sites), adding an **ESP32-S3** acoustic/vibration/leak sensor node to eliminate cold-start manual reporting.

* **Pipeline:**
  1. **Dual Intake (Citizen + Edge Sensor):** Residents submit a defect photo plus Singlish, Mandarin, Malay, or Tamil text/voice (`SEA-LION` stack via Adaption), while an **ESP32-S3** demo sensor mounted on a pipe/motor rig auto-triggers tickets on abnormal vibration, water leak, or noise spikes.
  2. **Cybersec Privacy Gateway (Your Security Edge):** Strips faces, unit numbers, and NRIC/PII locally on upload and attaches cryptographic capture provenance before any cloud processing.
  3. **Adaption Fine-Tuned SG Jurisdiction & Compliance Model (`Qwen3.5-4B` / `gemma-3-4b-it`):** Synthesize `15,000` to `20,000` SG estate maintenance rows with *Adaptive Data* (`242` languages + domain rules) covering Singlish idioms, HDB vs Town Council vs PUB vs EMA vs homeowner boundaries, hazard severity, parts manifest, and mandatory SG licensing (`EMA LEW` grades, `PUB` licensed plumber). Export `.safetensors` and serve on GCP `L4`.
  4. **Exa Live Grounding + Crew Dispatch:** `exa-py` fetches current HDB/EMA/PUB advisories and hardware part pricing, then routes the pre-packed job to **certified internal/contractor crews** (fleet dispatch, not gig undercutting).
* **Sponsor & Judge Alignment:** Direct hit for **GovTech** (OneService triage + PII redaction), **NCS** (Smart Estates), **NTUC** (certified workforce protection + zero wasted truck rolls), **Singtel** (IoT estate sensors), **SCS / Keyrus** (AI governance).

## 4. Decision Matrix & Credit Burn Plan

* **Pick Pivot A (`BenchMate`) if:** You want hardware + robotics spectacle on Friday, you already have an ESP32-S3 on hand, and either own a calibrated SO-101 or frame `rua`'s MuJoCo station honestly as a digital twin driven by real ESP32-S3 electrical measurements.
* **Pick Pivot B (`EstatePulse`) if:** You want maximum execution certainty, zero robotics mechanical risk, and the cleanest narrative fit for GovTech, NCS, NTUC, and Singtel judges.

### How to Spend Credits Without Waste
* **Adaption Labs (`$1,250`):**
  * **Day 1 Night (`$150` to `$300`):** Build a `200`-row high-signal seed JSONL for your chosen domain (pure text/structured telemetry so *Adaptive Data* works), expand via `adapt` to `15,000` to `20,000` rows, and launch an *AutoScientist* `instruction` (SFT) run on `Qwen3.5-4B` or `gemma-3-4b-it` (`max_iterations=3`).
  * **Day 2 (`$200` to `$400`):** Inspect head-to-head win-rate metrics, run a second SFT or `alignment` (DPO) pass if needed, download the `.safetensors` `.tgz` checkpoint, and capture eval screenshots for Friday slides.
  * **Day 2 to 5 (`$50` to `$150`):** Use `qwen-SEA-LION-v5-397b-a17b-plus` or `gemma-4-31b-it` Inference Stacks for multimodal image inspection / Singlish normalization feeding your fine-tuned text model.
* **GCP (`$1,000`):**
  * Provision `g2-standard-4` / `g2-standard-8` (`NVIDIA L4` 24 GB) in `asia-southeast1` running `vLLM` serving your exported Adaption `.safetensors` weights (`< 300 ms` local-region latency).
  * Deploy backend API on Cloud Run, telemetry on Pub/Sub + Cloud SQL/Timescale, and (if Pivot A) headless MuJoCo + LiveKit SFU on GCE.
* **Exa (`$20`):** Run `exa-py` `lite` (`~200 ms`) lookups for component datasheets (Pivot A) or HDB/EMA/PUB compliance docs (Pivot B).

## 5. 5-Day Execution Schedule (Mon 7 Dec to Fri 11 Dec)

* **Mon 7 Dec (Today):** Lock Pivot A vs Pivot B. Claim Adaption referral credits (`https://adaptionlabs.ai/app/auth/referral?ref=05da01b084aba66b23be9f15`), test `adaption` + `exa-py` keys, write the `200`-row seed dataset, expand to `15k+` rows, and kick off *AutoScientist* before sleeping (`4h+` training).
* **Tue 8 Dec:** Attend Adaption technical workshop (`13:00` to `13:30` SGT). Pull `.safetensors` checkpoint, spin up GCP `L4` `vLLM` endpoint, wire ESP32-S3 firmware (voltage/current/sensor stream over USB or Wi-Fi) and `rua` (if Pivot A, run `examples/mujoco_sim` + `examples/typescript/viewer` locally first).
* **Wed 9 Dec:** Integrate Exa retrieval, PII redaction / safety checks, and frontend dashboard (`SvelteKit` or `Next.js` + `rua` viewer if Pivot A). Verify end-to-end latency and failure fallbacks.
* **Thu 10 Dec:** Freeze features by afternoon. Capture AutoScientist vs baseline benchmark charts, stress-test demo on hotspot Wi-Fi (no reliance on shaky venue Wi-Fi for LiveKit), record backup demo video.
* **Fri 11 Dec:** Morning pitch (`5` min live demo + Adaption win-rate slide + GCP/Adaption architecture) and submit Best Use of Adaption form (`https://forms.cloud.microsoft/r/F7xdjFLBKU`).
