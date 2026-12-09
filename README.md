# FixCheck

> **Short Pitch:** FixCheck pairs agentic multimodal diagnosis & fail-closed safety guardrails with Robot-Use Agents (SO-101) to automate electronics intake, BOM sourcing & hazardous battery swaps.

<p align="center">
  <a href="https://youtu.be/raYFhc9poGE">
    <img src="https://img.youtube.com/vi/raYFhc9poGE/maxresdefault.jpg" alt="FixCheck Demo Video" width="760" />
  </a>
  <br />
  <a href="https://youtu.be/raYFhc9poGE">Watch the FixCheck Demo on YouTube</a>
</p>

## About the Project

### The Problem

When someone drops off a broken laptop with a swollen battery, a repair bench hits two real bottlenecks:

1. **Slow manual intake:** Technicians spend 20 to 40 minutes per drop-off hunting exact part SKUs, repair manuals, and local replacement prices before picking up a tool.
2. **Physical hazard:** Removing a swollen lithium-ion cell carries a real risk of exploding if punctured, tying up senior staff and exposing technicians to avoidable danger.

### What FixCheck Does

FixCheck turns a brief technician voice note and photos into a verified bill of materials, repair guide, safety verdict, and autonomous robotic swap:

1. **Multimodal Intake & Live Pipeline Logs:** Technicians record or drop a voice note and attach photos. **Gemini 4 Hydrogen** transcribes the audio, **Adaption Labs (`gemma-4-31b-it`)** identifies the device, fault, OEM SKU, and hazard indicators, and **Exa** retrieves the live repair manual (iFixit / Framework) and local replacement part listings.
2. **Fail-Closed Safety Guardrails:** Deterministic policy rules evaluate every diagnosis. Ambiguous inputs request a clearer photo (`NEEDS_MORE_INFO`), while hazardous faults such as swollen batteries are flagged `HAZARD` and routed away from manual handling.
3. **Robot-Use Agent Execution & Replay (`SO-101`):** Backed by the **Fast-RUA** Robot-Use Agents architecture ([arXiv:2612.06021v1](https://arxiv.org/html/2612.06021v1)) and **Hebbian Robotics `rua`**, the `SO-101` arm executes a repair using dual-camera closed-loop supervision: picking up the Torx T5 driver, unscrewing 5 captive fasteners, opening the input cover, unplugging and isolating the swollen battery, putting a new battery, closing the cover, and fastening all 5 screws back in.

### HackRift 2026 Pillar Fit

  | Pillar          | How FixCheck Delivers                                                                                                                                |
  | ---             | ---                                                                                                                                                  |
  | **Safe**        | Fail-closed safety guardrails detect swollen lithium-ion hazards and offload physical extraction to the `SO-101` arm with zero human exposure        |
  | **Sustainable** | Makes repairing devices (e.g., an S$87 Framework Laptop 13 battery swap instead of a S$1,200 replacement) fast enough to beat throwing hardware away |
  | **Resilient**   | Retrieves live public repair manuals and local part listings via Exa so repairs never depend on one senior technician's memory                       |
  | **Inclusive**   | Voice-note intake lowers the barrier for any shop technician without requiring manual SKU lookups or specialized search skills                       |

### Beyond Electronics

Electronics repair is just the starting point. Because Robot-Use Agents reason over live vision instead of brittle pre-programmed scripts, the same architecture extends to woodworking, lab benches, and physical craft.

--------------------------------------------------------------------------------

## System Architecture

```mermaid
flowchart TD
    A[Technician Intake: Voice Note + Photos] --> B[Gemini 4 Hydrogen: Audio Transcription]
    B --> C[Adaption Labs gemma-4-31b-it: Vision Diagnosis & Hazard Classification]
    C --> D[Exa Search: Live Service Manual & Local Part BOM]
    D --> E{Deterministic Safety Guardrails}
    E -->|NEEDS_MORE_INFO| F[Prompt for Clearer Close-Up Photo]
    E -->|SAFE_REPAIR| G[Technician Guided Bench Repair]
    E -->|HAZARD| H[Ticket Queue -> Verify Arrived Part]
    H --> I[Robot-Use Agent: Hebbian RUA + SO-101 8-Phase Swap]
    I --> J[Auditable Replay + Chronological Agent Reasoning Log]
```

## Tech Stack

  | Layer                  | Technology                                                                                            |
  | ---                    | ---                                                                                                   |
  | **Backend**            | Python 3.11+, `FastAPI`, `uv`, SQLite, SSE live log streaming                                         |
  | **AI & Retrieval**     | Adaption Labs (`gemma-4-31b-it`), Gemini (`gemini-4-hydrogen`), Exa Search API                        |
  | **Robotics & Physics** | `Hebbian-Robotics/rua`, `MuJoCo`, `SO-101` 6-DOF arm, Framework Laptop 13 CAD + CoACD collision hulls |
  | **Frontend**           | React, TypeScript, Vite (`factory.com` light-industrialist shell + dark CLI telemetry windows)        |
  | **Pitch Deck**         | Slidev (`slides/slides.md`, `slides/script.md`)                                                       |

--------------------------------------------------------------------------------

## Running Locally

### Prerequisites

- Python 3.11+ with [`uv`](https://docs.astral.sh/uv/)
- Node.js 20+
- `.env` in the repository root with:
  - `ADAPTION_API_KEY`
  - `GEMINI_API_KEY`
  - `EXA_API_KEY`

### 1. Install Dependencies

```bash
uv sync
cd frontend && npm install && cd ..
```

### 2. Start Services

```bash
# Terminal 1: Hebbian RUA server
uv run rua serve --port 8792

# Terminal 2: MuJoCo SO-101 Framework Laptop 13 workbench
uv run python sim/run.py

# Terminal 3: FastAPI backend
uv run uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Terminal 4: React frontend
cd frontend && npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173`.

### 3. Pitch Slides

```bash
cd slides && npm install && npm run dev
```

--------------------------------------------------------------------------------

## References

- **Fast-RUA Whitepaper (Dec 2026):** https://arxiv.org/html/2612.06021v1
- **Hebbian Robotics RUA Framework:** https://github.com/Hebbian-Robotics/rua
- **Adaption Labs:** https://adaptionlabs.ai
- **Exa Search API:** https://exa.ai
- **Framework Laptop 13 Open CAD & Guides:** https://guides.frame.work
- **SO-101 Open-Source Robot Arm:** https://github.com/TheRobotStudio/SO-ARM100
