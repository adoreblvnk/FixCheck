# FixCheck Pitch & Demo Script

**Event:** HackRift 2026
**Runtime:** 3:00 total (1:05 slides, 1:40 live demo, 0:15 close)
**Deck:** `slides/slides.md` (Slides 1 to 7 presented; Slide 8 is Adaption Labs FAQ; Slide 9 is References)

--------------------------------------------------------------------------------

## Slide 1: FixCheck (0:00 to 0:10, 10s)

Hi everyone, this is FixCheck. Agentic diagnosis and Robot-Use Agents for repair.

## Slide 2: The Problem (0:10 to 0:28, 18s)

When someone drops off a broken laptop with a swollen battery, a repair bench hits two real bottlenecks.

`[Click 1: 20-40m]` First, you burn twenty to forty minutes per drop-off just hunting exact parts, repair guides, and prices.

`[Click 2: Slow intake]` That manual lookup slows down every single job on the bench.

`[Click 3: Physical risk]` Second, a swollen battery carries a risk of exploding

`[Click 4: Bottom strip]` FixCheck automates intake all the way to a verified bill of materials, then hands dangerous repairs to a Robot-Use Agent.

## Slide 3: How FixCheck Works (0:28 to 0:44, 16s)

Here is how the pipeline runs from start to finish.

`[Click 1: Transcribe]` You record a quick voice note and snap photos

`[Click 2: Diagnose & Classify]` Adaption Labs identifies the device and runs the fault diagnosis, also classifies safety hazards.

`[Click 3: Source Live]` Exa pulls the official repair manual and live part listings.

`[Click 4: Repair]` Our guardrails flag the risk as hazardous, but it is still simple enough for SO-101 to handle safely.

## Slide 4: Backed by Robot-Use Agents (0:44 to 1:05, 21s)

Now, most people in this room probably have not even heard of Robot-Use Agents yet, because this whitepaper literally just dropped 6 days ago.

`[Click 1: Fast-RUA diagram overlays whitepaper]` This is where the future of physical work is going, where a Robot-Use Agent uses live vision to figure out how to operate real world tools.

`[Click 2: Closed-loop vision]` With both an overview camera and a wrist camera, it verifies every single grasp in real time.

`[Click 3: Full bench swap]` So it's able to perform a full repair.

`[Click 4: Auditability]` And every step gets logged so you always know why the arm moved.

## Slide 5: Live Demo (1:05 to 2:45, 100s)

`[Pre-stage: FixCheck open at http://localhost:5173 on Intake tab; Queue contains only the completed FC-C754D441 run.]`

`[Action: Switch from Slidev to FixCheck browser tab]`

> **Say:** "Let's run it live."

1. **Intake & Live Logs (1:05 to 1:35, 30s)**
   - `[Click]` **Load sample** → **Run Diagnosis**.
   - **Say:** "The technician sends a pretty vague voice note and photos of a laptop. On the right, you see the live logs streaming as it runs. We transcribe the voice note, Adaption Labs performs the identification of the device and the diagnosis, AI generates the final repair steps, Exa pulls the repair manual and local part prices, and our guardrails flag this as hazardous. Having a multimodal pipeline like this is way more accurate than throwing everything at a single model."

2. **Diagnosis, BOM & Guide (1:35 to 1:55, 20s)**
   - *(UI switches to **Diagnosis** tab.)*
   - **Say:** "Once it finishes, you get the transcript, live replacement part links, and the Framework repair guide."
   - `[Click]` **Add to Queue**.

3. **Queue Handoff (1:55 to 2:05, 10s)**
   - `[Click]` **Mark Parts Ordered** → **Verify Arrived Part**.
   - `[Click]` Select **FC-C754D441**.
   - **Say:** "Once the replacement part arrives and gets verified, it is ready for the Robot-Use Agent."

4. **Robot-Use Agent Replay (2:05 to 2:45, 40s)**
   - `[Click]` **Play** (at **4X**).
   - **Say:** "The arm picks up the T5 driver and unscrews all five fasteners. The agent reasoning log at the top explains what the vision model sees."
   - `[Click]` Toggle **Wrist** briefly during cover open / battery lift, then back to **Overview**.
   - **Say:** "We switch straight into the wrist camera as it opens the lid, pulls the swollen battery out, and puts the fresh battery from the side."
   - `[Click]` Bump speed to **8X** during reassembly.
   - **Say:** "Then it closes the lid, picks up the T5 driver again, and fastens all screws back in."

`[Action: Switch back to Slidev and advance to Slide 6]`

## Slide 6: Impact & Beyond Electronics (2:45 to 2:53, 8s)

We cut intake from thirty minutes down to under thirty seconds, and keeps human hands completely off swollen batteries.

## Slide 7: Closing (2:53 to 3:00, 7s)

FixCheck brings agentic diagnosis and Robot-Use Agents for physical work. This starts with electronics repair, but extends to every other domain. Thank you.

--------------------------------------------------------------------------------

## FAQ Talking Points (For Q&A Only)

### Slide 8: How Adaption Labs Trains & Classifies Safety Guardrails

We use Adaption Labs (`gemma-4-31b-it`) for vision identification and fault classification, which can be fine-tuned via Adaption's post-training pipeline on labeled repair intake pairs (photos and technician notes mapped to fault classes, SKUs, and hazard tags). Those structured hazard tags feed into our deterministic fail-closed guardrails so swollen or ambiguous batteries are always flagged hazardous.
