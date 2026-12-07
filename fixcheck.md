# FixCheck

Snap a photo of any broken device in your own language to see if it is safe to fix yourself, get an itemized Bill of Materials (BOM) with fair parts pricing and `x402` ordering, or send it to a kiosk where `SO-101` fixes it.

## HackRift Problem Statement Fit

| Pillar | How FixCheck Delivers | Proof on Friday |
| --- | --- | --- |
| **Sustainable** | Extends broken electronics lifespans instead of throwing devices away | Count of fixable devices saved across 5-day testers |
| **Inclusive** | Multilingual intake (English, Mandarin, Malay, Tamil, Singlish) powered by Adaption Labs | Real defect uploads tested across local languages |
| **Safe** | Deterministic safety guardrails and failsafes block hazardous DIY such as swollen batteries or live mains rails | Safety-guardrail accuracy on a frozen hazard test set |
| **Resilient** | Runs on our own custom-trained model exported from Adaption AutoScientist (`gemma-3-4b-it`, runnable locally on 16GB unified memory) | Win-rate and guardrail gains over the untuned base model |

## The Problem

1. **Unsafe DIY guesswork:** Everyday users cannot tell a simple firmware or part swap apart from a hazardous battery or high-voltage fault.
2. **Opaque repair pricing:** Repair shops rarely share an itemized BOM, leaving customers guessing whether a quote is fair (inspired by sending Carousell laptop-repair clients itemized parts slips).
3. **Language barriers:** Older relatives and multilingual households struggle to describe device errors clearly in English-only tools.

**5-Day Validation:** Interview parents, older relatives, and campus households starting Day 1, ship the mobile web app on Day 2, collect 50+ real device uploads and user feedback by Day 4, and feed real cases back into model training.

## System Architecture

```mermaid
flowchart TD
    U[Device Photo + Multilingual Text/Voice] --> V[Visual Fault & LED Blink Extractor]
    V --> M[Adaption Custom Model: gemma-3-4b-it]
    M --> G{Deterministic Safety Guardrails}
    G -->|Unsafe Battery or Mains| H[Hazard Failsafe: Block DIY & Route Safely]
    G -->|Safe DIY| D[Itemized BOM + Exa Fair Pricing + x402 Ordering + Guide]
    G -->|Too Complex e.g. Bricked Router / Hub| K[Kiosk Queue: ESP32 Jig + RUA SO-101 Recovery]
```

### Core Components

1. **Adaption Labs Custom Model:** Uses `Adaptive Data` (`Forge` on device manuals and LED blink-code tables, `Expand Your World` for local languages, `Blueprint` for safety failsafes) and `AutoScientist` (`SFT` + `DPO`) to train our own `gemma-3-4b-it` checkpoint, plus a Day 3 `warm_start` pass on Day 2 tester feedback.
2. **Deterministic Safety Guardrails:** Hardcoded rules verify hazards (swollen Li-ion cells, scorched mains rails) before any repair step renders, removing LLM guesswork on safety boundaries.
3. **Itemized BOM, Exa Pricing, and `x402` Ordering:** Generates an itemized BOM, pulls real Singapore parts pricing via `Exa`, and executes `x402` agentic checkout to order needed spare parts.
4. **Kiosk Fix (`rua` + Physical Rig):** Devices an average person cannot fix at home (such as bricked Wi-Fi routers, smart hubs, and Android TV boxes) route to `Hebbian-Robotics/rua` (`SO-101` simulation) synced with a physical ESP32-S3 servo/relay rig on stage that presses the reset pinhole, toggles power, reflashes firmware, and confirms boot via camera.

## Sponsor Stack

| Sponsor | Role |
| --- | --- |
| **Adaption Labs** | Multilingual dataset localization, manual ingestion (`Forge`), guardrail alignment, `AutoScientist` custom model training, and Day 3 `warm_start` |
| **Exa** | Live Singapore parts pricing and official recovery manual lookup |
| **Plexus (Retia Labs)** | Shared team coding workspace |
| **Kiro** | Spec checks for deterministic guardrails and API contracts |

## 5-Day Plan

| Day | Build | Users and Proof |
| --- | --- | --- |
| **Day 1 (Mon)** | Write 200-row device fault seed, expand via Adaption, launch `AutoScientist` training | Interview 10 relatives and campus users about broken devices and past quotes |
| **Day 2 (Tue)** | Deploy `gemma-3-4b-it` endpoint, deterministic guardrails, `Exa` BOM pricing, `x402` flow, and mobile UI | Launch app to friends, family, and campus groups; collect 25+ uploads |
| **Day 3 (Wed)** | Wire physical ESP32-S3 reset/power jig on target router + `rua` `SO-101` view; run `warm_start` pass | Reach 50+ uploads and gather real user feedback |
| **Day 4 (Thu)** | Run frozen holdout benchmark (custom model vs. base model), freeze code, record backup video | Compile active user count, devices saved, and user quotes |
| **Day 5 (Fri)** | Live pitch: user proof, Safe DIY + BOM/`x402` order, physical router + `SO-101` recovery, Adaption metrics | Submit Best Use of Adaption form |
