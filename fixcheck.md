# FixCheck: Product and Technical Blueprint

## 1. One-Sentence Pitch

Snap a photo of anything broken at home in your own language to find out if it is safe to fix yourself, what fair parts and repair prices should cost in Singapore, and how an automated repair hub handles devices too complex for DIY.


## Official HackRift Problem Statement Alignment

Problem Statement: "How might we harness AI to make the world more sustainable, inclusive, safe, and resilient by building practical solutions to real-world challenges?"

| Pillar | How FixCheck Delivers | Measurable Proof on Friday |
| --- | --- | --- |
| **Sustainable** | Extends appliance and fixture lifespans through Right-to-Repair triage while routing complex electronics via `rua` into component recovery rather than landfill | Count of items kept out of trash and estimated e-waste weight diverted across 5-day user uploads |
| **Inclusive** | Built natively for Singlish, Mandarin, Malay, and Tamil via Adaption `Expand Your World` so elderly residents and multilingual households receive accurate guidance | Breakdown of real user uploads tested across local languages and non-technical testers |
| **Safe** | Hardcodes deterministic `EMA LEW` electrical and `PUB` plumbing lockouts alongside `DPO` refusal alignment and `Battery Hazmat` sorting | Refusal precision on hazardous faults in the frozen Singapore evaluation benchmark |
| **Resilient** | Shields households from inflated quotes and premature replacement while running on team-owned `.safetensors` weights with local PII stripping rather than fragile generic prompts | Fair-quote dollars saved across real testers and self-hosted low-latency inference stability |
## 2. The Problem and Customer Validation

Residents in Singapore face three bottlenecks when appliances, fixtures, or electronics break at home:

1. **Unclear safety boundaries:** Homeowners struggle to separate simple DIY tasks such as tightening a cabinet hinge from hazardous or regulated work such as mains wiring under the Energy Market Authority (EMA) or sanitary plumbing under PUB.
2. **Opaque repair pricing:** Without an itemized parts breakdown, residents cannot tell a fair technician quote from an inflated one.
3. **Language barriers:** Elderly residents and multilingual households describing faults in Singlish, Mandarin, Malay, or Tamil get generic or inaccurate answers from standard chatbots.

**5-Day Customer Acquisition Goal**

We validate the problem directly with real users starting Day 1, deploy a mobile-friendly web app by Day 2, collect at least 50 real fault uploads and user interviews across campus and local households by Day 4, and feed real user misclassifications back into model training before Friday's pitch.

## 3. Core System Architecture

FixCheck keeps its consumer triage loop fast and reliable while isolating the `Hebbian-Robotics/rua` 3D simulation behind the complex-repair escalation button.

```mermaid
flowchart LR
    U[User Photo + Voice/Text in EN, Singlish, ZH, MS, TA] --> P[Local PII Stripper: faces and unit numbers]
    P --> V[Multimodal Visual Extractor: defect tags and device class]
    V --> S[Adaption Fine-Tuned Triage Model: Qwen3.5-4B / gemma-3-4b-it]
    S --> G{Deterministic SG Safety and Licensing Gate}
    G -->|Safe DIY| E[Exa Live SG Parts Pricing + Step-by-Step Guide]
    G -->|Regulated EMA / PUB| L[Licensed Specialist Referral Ticket + Fair Quote Range]
    G -->|Too Complex Electronics / Hardware| R[Structured Fault Ticket -> RUA SO-101 3D Intake Twin]
```

### Layer 1: Multilingual Intake and Privacy Guard

- Accepts mobile photos alongside text or voice descriptions in English, Singlish, Mandarin, Malay, and Tamil.
- Redacts faces, NRIC details, and house or unit numbers on upload before any cloud inference runs.
- Extracts structured visual defect attributes (device type, visible corrosion, burn marks, swollen battery, connector damage) using an inference vision model (`gemma-4-31b-it` or `qwen-SEA-LION-v5-397b-a17b-plus` on Adaption Inference Stacks).

### Layer 2: Adaption Labs Fine-Tuned Triage Core

Because Adaption's `Adaptive Data` expansion (`expand`, `translate`, `localize`) operates on text datasets rather than raw image rows, FixCheck splits vision attribute extraction from the fine-tuned domain reasoning model:

1. **Seed Dataset (200 rows):** Curated Singapore household defects covering appliances, plumbing fixtures, furniture, and consumer electronics, paired with local Singlish idioms, safety labels, parts lists, and escalation tiers.
2. **Adaptive Data Pipeline:** Uses **Expand Your World** (`localize` and `translate`) across Singapore English, Mandarin, Malay, and Tamil locales, then expands to `15,000` to `20,000` training rows with **Blueprint** behavioral controls enforcing concise output, uncertainty flags, and safety refusals.
3. **AutoScientist Training (`SFT` and `DPO`):** Trains `Qwen/Qwen3.5-4B` or `google/gemma-3-4b-it` using `AutoScientist`, producing an owned `.safetensors` checkpoint hosted on GPU via `vLLM` (or `Inference Stacks`).
4. **Day 3 `warm_start` Loop:** Real Singlish phrasing errors and edge cases logged from Day 2 testers are added to `Adaptive Data` for a second `warm_start` run, creating verifiable before-and-after gains on a frozen evaluation split.

### Layer 3: Deterministic Safety Gate and Exa Pricing Grounding

The language model never makes final legal or cost claims alone:

- **Deterministic Regulatory Gate:** Hardcoded rules map electrical mains, distribution boards, and storage water heaters to `EMA` Licensed Electrical Worker (`LEW`) requirements, map potable or sanitary pipework to `PUB` licensed plumbers, and lock out DIY instructions whenever swollen lithium batteries or scorched mains traces appear.
- **Exa Live Parts Retrieval (`exa-py`):** Runs fast `lite` lookups (`~200 ms`) across Singapore hardware suppliers, Shopee SG, and Carousell to attach real replacement part links and market price ranges so repair estimates stay grounded in current local prices.

### Layer 4: Automated Repair-Hub Digital Twin (`Hebbian-Robotics/rua`)

When FixCheck determines a device is unsafe or too complex for homeowner DIY, the user taps **Send to Repair Hub** to generate a structured fault ticket (`device_class`, `hazard_flag`, `suspected_subsystem`, `recommended_station`) and preview how an automated repair depot processes the intake:

- Uses `Hebbian-Robotics/rua` (`v0.1.11`, MIT) with its built-in `MuJoCo` simulation (`examples/mujoco_sim/`) and Three.js `SO-101` URDF viewer (`examples/typescript/viewer`) with zero custom 3D modeling.
- Scopes the `SO-101` digital twin honestly to **bounded intake primitives**: positioning the unit under an overhead inspection camera, probing external test pads, and routing the item into `Refurbish Bench`, `Parts Harvest`, or `Battery Hazmat` bins inside fixed `parry3d` workspace bounds.

## 4. Sponsor Usage Summary

| Sponsor | Integration in FixCheck |
| --- | --- |
| **Adaption Labs** | Core dataset localization (`242` locales), `Blueprint` safety alignment, `AutoScientist` SFT/DPO model training, Day 3 `warm_start` iteration, and `Inference Stacks` |
| **Exa** | Real-time Singapore replacement part pricing, product listings, and official HDB/EMA/PUB guideline retrieval |
| **Plexus (Retia Labs)** | Shared team coding session for parallel frontend, backend, and dataset tasks |
| **Kiro** | Spec-driven validation and CLI checks for the deterministic safety gate and API contracts |

## 5. 5-Day Execution and Traction Plan

| Day | Engineering Deliverables | Customer and Traction Deliverables |
| --- | --- | --- |
| **Day 1 (Mon 7 Dec)** | Claim Adaption `$1,250` referral credits, verify `adaption` and `exa-py` keys, write 200-row Singapore defect seed, run `Adaptive Data` expansion, and launch overnight `AutoScientist` training | Interview 10 students, parents, and staff about recent home repairs and confusing quotes; collect initial defect photos |
| **Day 2 (Tue 8 Dec)** | Attend Adaption workshop (`13:00` SGT), pull trained `.safetensors` checkpoint, deploy backend + Exa pricing + EMA/PUB gate + mobile web UI | Share live FixCheck link in campus chats, family groups, and HackRift channels; reach 25+ real photo uploads |
| **Day 3 (Wed 9 Dec)** | Wire `Hebbian-Robotics/rua` (`MuJoCo` + Three.js `SO-101` viewer) to the complex-repair escalation ticket; run `warm_start` AutoScientist pass on Day 2 failure logs | Reach 50+ triaged repairs across English, Singlish, Mandarin, Malay, and Tamil; collect 3 user testimonials and quote-saving examples |
| **Day 4 (Thu 10 Dec)** | Freeze features by afternoon; run locked holdout benchmark comparing base model vs. `AutoScientist` on safety-refusal precision and SG localization; record backup demo video | Finalize user traction metrics (total active testers, uploads triaged, hazards flagged, user quotes) |
| **Day 5 (Fri 11 Dec)** | Present 1-sentence pitch, live multilingual demo, RUA 3D escalation preview, Adaption holdout charts, and real 5-day user traction; submit Best Use of Adaption form | Close pitch with verified customer evidence |

## 6. Demo Flow for Friday Finals

1. **One-Sentence Hook and User Proof:** State what FixCheck does in one sentence, then show real photos, active user counts, and verbatim quotes from Singapore residents who tested it during the week.
2. **Live Case 1 (Safe DIY in Singlish or Mandarin):** Upload a minor household fault photo with colloquial text, showing instant multilingual instructions and real `Exa`-grounded SG hardware part prices.
3. **Live Case 2 (Regulatory Safety Lockout):** Upload an electrical mains fault, showing the deterministic `EMA LEW` safety refusal and fair specialist quote range.
4. **Live Case 3 (Complex Device -> `rua` Digital Twin):** Upload a damaged circuit board or small electronic device, triggering the structured fault ticket and live `SO-101` `MuJoCo` intake-sorting visualization.
5. **Technical Proof Slide:** Display the `AutoScientist` win-rate and safety-refusal lift over the untuned base model on the frozen Singapore holdout benchmark.
