# HackRift 2026 Problems, Ideas, and Solutions

## Lessons From Post-June 2026 Hackathon Winners

Reviewing 24 global hackathon winners built between June and December 2026 alongside the Browser Use hackathon playbook shows five consistent traits behind winning projects.

1. **Start With a Concrete Problem:** Winning teams build something they wish existed for themselves or a specific operator, giving judges an immediate customer and pain point.
2. **One-Sentence Clarity:** Non-technical judges grasp the value in a single everyday sentence before seeing any architecture diagram.
3. **Deterministic Verification Over Blind AI:** Technical judges reward systems where AI proposes or translates while deterministic code, physics rules, solvers, or test suites verify truth before any action ships. Examples include `alejandro-publius/blackbox-datahub` (32 invariant checks before opening a PR), `ChenSiyun1234/FieldVision` (agents restricted to tool-verified numbers), and `benikigai/factory-n1` (simulator validation on held-out days).
4. **Measurable Closed-Loop Improvement:** Winners prove progress on a frozen holdout benchmark rather than relying on live prompt luck, seen in `hashkanna/darwin-router` (75% to 85% routing accuracy with a 50% cost drop) and `divagr18/nemesis` (adversarial simulation retraining against a locked regression suite).
5. **Zero-Friction Delivery:** Top products fit into channels users already open, such as iMessage alerts in `at350/hackprinceton-fall-2026` or voice-guided single-question screens in `Se0taeh0/jangbogi`.

## How Adaption Labs Fits at the Core

Adaption Labs provides capabilities that generic frontier LLM API prompts cannot replicate. Every candidate solution below relies on at least one of these core mechanisms.

| Capability | Technical Mechanism | Why It Matters for Judging |
| --- | --- | --- |
| **Tiny AutoScientist** | Trains owned `<10B` checkpoints (`Qwen3.5-0.8B`, `Llama-3.2-3B`, `Qwen3.5-4B` VLM) exported as `.safetensors` | Runs privately offline or on a local GPU at low latency and cost |
| **Adaptive Data: Forge** | Extracts structured training rows from scanned PDFs, spreadsheets, and messy documents | Eliminates brittle custom OCR and table-parsing glue |
| **Adaptive Data: Expand Your World** | Generates and localizes training data across 242 languages and regional locales | Captures Singlish, Mandarin, Malay, Tamil, and local domain slang accurately |
| **Blueprint and DPO Alignment** | Compiles safety, length, and web-grounded factuality rules directly into weights | Prevents unsafe or uncalibrated guesses better than long system prompts |
| **Warm-Start Continual Loop** | Feeds logged failure cases back into AutoScientist for targeted retraining | Demonstrates measurable accuracy lift over the base model on a frozen holdout |

---

## Part 1: The Three Existing Ideas Kept Separate

Each original concept becomes stronger when built as a focused single-purpose product instead of merging hardware, consumer marketplaces, and robotics into one demo.

### Idea 1: WattGuard (Separate ESP32-S3 and Edge AI Concept)

**One-Sentence Pitch**

A clip-on sensor that listens to aging motors, pumps, and air-conditioning units, spots wasted power or early mechanical wear before breakdown, and texts the operator an exact action plan.

**The Problem**

Older commercial buildings, university labs, and workshops run critical cooling fans, pumps, and compressors with no built-in telemetry. Machines waste electricity through short-cycling or worn bearings for weeks before failing catastrophically, yet facility teams cannot justify replacing working equipment with expensive smart appliances. Raw anomaly scores from a microcontroller alone leave operators guessing what failed and whether it is safe to keep running.

**The Idea**

Clip a low-cost ESP32-S3 current and vibration sensor onto existing equipment so local signal processing catches physical anomalies and translates them into clear maintenance and energy-saving actions.

**The Solution and Technical Depth**

| Layer | Implementation |
| --- | --- |
| **Edge Sensing** | An ESP32-S3 samples clamp-on current and IMU vibration locally, running lightweight FFT and TinyML anomaly detection on-device so raw telemetry stays private and bandwidth stays minimal. |
| **Deterministic Physics Gate** | Backend logic calculates RMS current, power factor, harmonic spikes, and standby kWh waste before any language model runs, ensuring reported numbers come directly from physical measurements. |
| **Adaption Labs Core** | **Adaptive Data Forge** ingests HVAC and motor service manuals alongside Singapore electrical fault guidelines. **AutoScientist** trains a private `Qwen3.5-0.8B` or `Llama-3.2-3B` diagnostic model with **Blueprint** safety rules so the model maps verified sensor signatures to probable causes, energy savings, and lockout warnings without inventing electrical steps. |
| **Verification and Demo** | Compare the fine-tuned small model against the untuned base model on a frozen fault-signature holdout set, then trigger a live imbalance or load spike on a desk fan or motor on stage to show real-time detection and diagnosis. |

**Sustainability and Judge Fit**

Cuts standby electricity waste and extends equipment lifespan through predictive maintenance, aligning directly with NCS Sustainability, Singtel IoT, and NTUC worker support.

---

### Idea 2: FixCheck (Separate Home Repair Triage Concept)

**One-Sentence Pitch**

Snap a photo of anything broken at home in your own language to learn whether it is safe to fix yourself, what parts and fair price it should cost, and which licensed specialist you need.

**The Problem**

When a pipe leaks, a breaker trips, or an appliance stops working, residents face three headaches: they cannot tell minor DIY fixes from hazardous faults, they receive opaque repair quotes with no parts breakdown, and elderly family members speaking Singlish, Mandarin, Malay, or Tamil struggle to describe issues clearly. Generic chatbots guess repair costs inaccurately and overlook Singapore licensing rules for electrical work under EMA and sanitary plumbing under PUB.

**The Idea**

Replace the cold-start two-sided marketplace with an instant multimodal triage and fair-estimate tool built for residents and independent technicians.

**The Solution and Technical Depth**

| Layer | Implementation |
| --- | --- |
| **Multilingual Intake** | Accepts photos plus voice or text in Singlish, Mandarin, Malay, and Tamil, stripping faces and unit numbers locally before upload. |
| **Deterministic Safety and Cost Gate** | Hardcoded regulatory rules block DIY instructions for regulated mains electrical or pressurized plumbing tasks, while **Exa** retrieval and a deterministic parts-pricing calculator ground repair estimates in real local hardware prices. |
| **Adaption Labs Core** | **Expand Your World** localizes seed repair cases across Singapore's regional languages and colloquial terms. **AutoScientist** aligns a `Qwen3.5-4B` VLM or text specialist using **Blueprint** safety categories and **DPO** preference pairs so the model outputs calibrated uncertainty and escalates to a licensed specialist whenever hazard thresholds trigger. |
| **Verification and Demo** | Evaluate safety-refusal precision and Singlish fault classification on a held-out Singapore defect benchmark, and demo three live uploads on stage: a safe DIY hinge fix, an EMA-regulated electrical fault escalation, and a Mandarin voice query. |

**Sustainability and Judge Fit**

Supports right-to-repair longevity for household goods while protecting residents from unsafe work and protecting licensed tradespeople from wasted site visits, fitting GovTech, NTUC, and Keyrus AI governance criteria.

---

### Idea 3: TwinRepair (Separate Robotic E-Waste Inspection Concept)

**One-Sentence Pitch**

A robot station that inspects discarded circuit boards, safely sorts hazardous batteries from salvageable components, and practices every tricky movement in a physics simulator before touching real hardware.

**The Problem**

Electronics recyclers shred intact circuit boards because manual inspection and test probing take too much skilled labor, while damaged lithium cells cause warehouse fires. Meanwhile, camera-guided robot arms frequently fail in live environments when vision models guess 3D grasp coordinates blindly and repeat the same mechanical error.

**The Solution and Technical Depth**

Build strictly on `Hebbian-Robotics/rua` (`SO-101` arm or its `MuJoCo` digital twin) scoped to bounded inspection, test-pad probing, and three-bin sorting (`Salvage`, `Refurbish`, `Battery Hazmat`).

| Layer | Implementation |
| --- | --- |
| **Deterministic Robotics Bounds** | Fixed ArUco table markers, `parry3d` collision boundaries, and joint torque limits in `rua` guarantee safe trajectories regardless of AI output. |
| **Real-to-Sim Failure Loop** | Every misaligned probe or uncertain board detection logs structured `MCAP` traces into `MuJoCo` so candidate skill parameters pass simulated validation before physical execution. |
| **Adaption Labs Core** | Failed board classifications and corrected skill parameters feed into **Adaptive Data**, and **AutoScientist** trains a `Qwen3.5-4B` checkpoint via `warm_start` to map board imagery plus electrical test pass/fail logs to verified sorting decisions and bounded gripper offsets. |
| **Verification and Demo** | Run the `MuJoCo` digital twin synced with real board photos and show the `warm_start` model improving inspection accuracy over the zero-shot baseline across a frozen board test set. |

**Sustainability and Judge Fit**

Targets circular-economy recovery and battery fire prevention for NCS Sustainability and Singtel e-waste programs.

---

## Part 2: Three New Problem-First Ideas

Applying the "What do I wish existed?" rule alongside post-June 2026 winning patterns yields three new projects with zero robotics hardware risk and clear technical differentiation.

### Idea 4: CarbonPR (Green Software and Inference Optimizer)

**One-Sentence Pitch**

An automated code reviewer that finds where your app wastes cloud energy and oversized AI API calls, builds a cheaper specialized replacement model, and opens a verified pull request only after proving tests pass and emissions drop.

**The Problem**

Software teams routinely ship unindexed database queries, tight polling loops, and expensive frontier LLM calls for narrow classification or extraction tasks. Developers want lower cloud bills and lower carbon footprints, yet manual profiling takes hours and AI coding assistants frequently propose optimizations that subtly break production behavior.

**The Idea**

Create a GitHub PR agent combining `blackbox-datahub` style invariant verification with `darwin-router` style model distillation so every optimization PR carries cryptographic benchmark proof.

**The Solution and Technical Depth**

| Layer | Implementation |
| --- | --- |
| **Prove-Before-PR Engine** | Analyzes a repository diff, runs real CPU, memory, SQL `EXPLAIN`, and token-cost benchmarks in an isolated sandbox, and gates every proposed patch behind the full test suite plus a minimum measured resource reduction. |
| **Adaption Labs Core** | When the scanner detects a narrow, repetitive frontier-model call in the codebase, it extracts prompt and schema traces, generates a synthetic edge-case dataset via **Adaptive Data (`Invent` and `Adapt`)**, and launches **Tiny AutoScientist** to train an owned `Qwen3.5-0.8B` or `Llama-3.2-3B` checkpoint. The PR swaps the endpoint only if the distilled model clears an accuracy threshold on a held-out evaluation split. |
| **Carbon Accounting** | Converts measured kWh, vCPU seconds, and inference FLOPs into standardized gCO2e savings per 10,000 requests inside the PR summary. |
| **Verification and Demo** | Point CarbonPR live at a deliberately bloated demo repo on stage, watch it reject an unsafe optimization, distill a 10x cheaper Adaption model for a tagging endpoint, pass all tests, and open a verified GitHub PR. |

**Sustainability and Judge Fit**

Combines green computing with direct developer ROI and makes Adaption Labs the engine of the product, appealing strongly to Google, AWS SBG, NCS Sustainability, GovTech, and Adaption Labs judges.

---

### Idea 5: ShelfZero (Zero-Waste Kitchen and Hawker Surplus Planner)

**One-Sentence Pitch**

Takes photos of messy supplier invoices and daily sales, calculates exact ingredient prep for tomorrow, and turns tonight's expiring stock into instant discounted bundles before food hits the bin.

**The Problem**

Small cafes, bakeries, and food stalls in Singapore lose significant margin and generate daily organic waste because stock tracking lives across crinkled paper receipts, WhatsApp supplier messages in mixed languages, and end-of-day guesswork. Owners rarely have time after closing to reconcile spoilage rates against tomorrow's weather or bookings.

**The Idea**

Build an end-of-shift copilot that turns raw supplier photos and POS counts into mathematically optimal prep quantities and zero-waste evening specials.

**The Solution and Technical Depth**

| Layer | Implementation |
| --- | --- |
| **Adaption Labs Core** | **Adaptive Data Forge** converts skewed invoice photos and multi-page supplier PDFs into clean inventory rows, while **Expand Your World** adapts the model to Singapore F&B abbreviations across English, Mandarin, Malay, and Tamil. **Tiny AutoScientist** trains a `Llama-3.2-3B` model with **Blueprint** allergen and food-safety constraints so the planner runs privately on an inexpensive tablet. |
| **Deterministic Math Solver** | An OR-Tools linear optimizer computes prep volumes and bundle pricing under strict shelf-life and margin constraints so the language model never invents inventory math. |
| **Zero-Friction Delivery** | Accepts uploads directly via a simple Telegram or WhatsApp bot and returns a one-tap prep sheet and promotional card. |
| **Verification and Demo** | Benchmark invoice extraction and demand waste reduction across 30 days of historical cafe data on a frozen holdout, then drop three messy multilingual receipts into the live demo to output tomorrow's prep sheet and tonight's surplus bundle. |

**Sustainability and Judge Fit**

Delivers measurable food-waste and Scope 3 reduction for NCS Sustainability while augmenting small F&B operators in line with NTUC priorities.

---

### Idea 6: ManualMint (Offline Repairability Brain From Messy Technical PDFs)

**One-Sentence Pitch**

Drop in any broken appliance, bike, or lab equipment manual to get safe, step-by-step disassembly instructions and verified off-the-shelf spare parts even with zero workshop internet.

**The Problem**

Repairing a coffee machine, laptop, bicycle, or lab instrument means hunting through 300-page scanned PDFs, obsolete manufacturer part numbers, and scattered forum posts. Most people abandon repairs and buy replacements because existing AI chat tools lose wiring diagrams, hallucinate fastener sizes, or miss dangerous capacitor discharge steps.

**The Idea**

Turn any chaotic service manual into a verified, offline-capable repair guide with a strict safety dependency graph.

**The Solution and Technical Depth**

| Layer | Implementation |
| --- | --- |
| **Adaption Labs Core** | **Adaptive Data Forge** processes dense service PDFs page by page into structured disassembly procedures, torque specs, and part cross-references. **Blueprint** and **AutoScientist** train a `Qwen3.5-4B` or `gemma-3-4b-it` specialist exported as `.safetensors` to run completely offline on a technician's laptop or shop workstation. |
| **Safety Dependency DAG** | A deterministic directed acyclic graph models prerequisite lockouts such as unplugging mains power or discharging high-voltage capacitors before exposing internal steps, blocking the UI from advancing until safety gates are confirmed. |
| **Exa Live Part Grounding** | When online, `exa-py` checks current manufacturer recalls and available equivalent replacement bearings, fuses, or seals in Singapore. |
| **Verification and Demo** | Score the Adaption fine-tuned model against standard PDF RAG on a frozen benchmark of part cross-references and safety-step ordering, then walk live through a real torn-down appliance manual on stage with Wi-Fi turned off. |

**Sustainability and Judge Fit**

Directly extends product lifespans through circular repairability with zero hardware failure risk on stage, making it strong for NCS Sustainability, Build Learning, and Adaption Labs judging.

---

## Comparison Matrix

| Idea | Domain | Non-Technical Clarity | Technical Depth Drivers | Adaption Labs Role | Execution Risk |
| --- | --- | --- | --- | --- | --- |
| **WattGuard** | Edge Hardware & Energy | High | DSP FFT, physics checks, Edge + Tiny LLM | Forge + Tiny AutoScientist (`0.8B`–`3B`) | Medium (1 ESP32 sensor rig) |
| **FixCheck** | SG Multilingual Repair | Very High | Safety gate, Exa pricing, VLM/DPO | Expand 242 locales + Blueprint + DPO | Low |
| **TwinRepair** | Robotics & E-Waste | High | `rua` MuJoCo twin, MCAP real-to-sim loop | Warm-start AutoScientist VLM (`4B`) | High (robotics integration) |
| **CarbonPR** | Green Software & AI | High | Sandbox profiler, test gate, model distillation | Invent + Adapt + AutoScientist distillation | Low |
| **ShelfZero** | Food Waste & F&B | Very High | Forge OCR + OR-Tools optimization solver | Forge + Expand + Blueprint (`3B`) | Low |
| **ManualMint** | Circular Repair & Offline AI | Very High | Forge + Safety Dependency DAG + offline inference | Forge + Blueprint + Tiny AutoScientist (`4B`) | Low |
