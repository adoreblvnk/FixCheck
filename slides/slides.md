---
theme: slidev-theme-tahta
title: FixCheck
info: HackRift 2026
themeConfig:
  variant: notebook
transition: slide-left | slide-right
mdc: true
routerMode: hash
layout: lead
index: "01"
bg: mesh
subtitle: "Agentic diagnosis & <em>Robot-Use Agents</em> for repair.<br><br>HackRift 2026"
---

<div class="hero-cover-backdrop">
  <img src="/so101-bench.png" alt="FixCheck SO-101 robot arm opening a Framework Laptop 13 on the repair bench" />
</div>

<!--
[0:00 - 0:12 | 12s]
Hi everyone, this is FixCheck: agentic diagnosis & Robot-Use Agents for repair.
-->

---
layout: default
transition: slide-down | slide-up
ghost: "01"
bg: dots
title: "Repair benches lose <em>hours</em> to intake & hazardous swaps"
---

<div class="split-problem">
  <div class="photo-col">
    <img src="/swollen-battery.png" alt="Swollen Framework Laptop 13 lithium-ion battery" class="rounded-media" />
    <div v-click class="metric-strip anim-scale">
      <span class="metric-big">20-40m</span>
      <span class="metric-desc">lost per drop-off to manual intake</span>
    </div>
  </div>
  <div class="stack-rows">
    <div v-click class="fc-row anim-from-left">
      <div class="mono-kicker">SLOW INTAKE</div>
      <div class="fc-row-title">Manual lookup delays every job</div>
      <div class="fc-row-sub">Hunting <span class="hl-sweep">SKUs, manuals & local prices</span> before touching a tool.</div>
    </div>
    <div v-click class="fc-row anim-from-left">
      <div class="mono-kicker">PHYSICAL RISK</div>
      <div class="fc-row-title">Swollen Li-ion cells are hazardous</div>
      <div class="fc-row-sub">One slip risks <span class="ul-sweep">thermal runaway</span> & ties up senior staff.</div>
    </div>
    <div v-click class="fc-dark-strip anim-from-left">
      Automate intake to BOM, then route hazardous swaps to a <span class="hl-sweep">Robot-Use Agent</span>.
    </div>
  </div>
</div>

<!--
[0:12 - 0:30 | 18s]
When someone drops off a laptop with a swollen battery, a repair bench hits two bottlenecks. First, technicians burn twenty to forty minutes per drop-off hunting exact SKUs, repair guides, and local prices before touching a tool. Second, removing a swollen lithium-ion cell carries real thermal runaway risk. FixCheck automates intake to a verified bill of materials, then routes hazardous swaps to a Robot-Use Agent.
-->

---
layout: default
transition: slide-left | slide-right
ghost: "02"
bg: grid
title: "One pipeline from <em>voice note</em> to autonomous bench"
---

<div class="excalidraw-wrap">
  <img src="/fixcheck-architecture.svg" alt="FixCheck pipeline from Voice & Photos to Robot-Use Agent SO-101" class="excalidraw-svg" />
</div>

<div class="arch-legend">
  <div v-click class="arch-cell anim-drop">
    <span class="mono-kicker">TRANSCRIBE</span>
    <span class="arch-cell-body"><strong>Gemini 4 Hydrogen</strong> turns voice notes into clean intake text.</span>
  </div>
  <div v-click class="arch-cell anim-drop">
    <span class="mono-kicker">DIAGNOSE &amp; CLASSIFY</span>
    <span class="arch-cell-body"><strong>Adaption Labs</strong> identifies fault, SKU &amp; <span class="hl-sweep">safety hazards</span>.</span>
  </div>
  <div v-click class="arch-cell anim-drop">
    <span class="mono-kicker">SOURCE LIVE</span>
    <span class="arch-cell-body"><strong>Exa Search</strong> pulls the repair manual &amp; local part listings.</span>
  </div>
  <div v-click class="arch-cell anim-drop">
    <span class="mono-kicker">REPAIR</span>
    <span class="arch-cell-body">Fail-closed rules route <span class="ul-sweep">HAZARD</span> jobs to the <strong>SO-101</strong> agent.</span>
  </div>
</div>

<!--
[0:30 - 0:45 | 15s]
Here is how FixCheck works end to end. A technician records a quick voice note and snaps two photos. Gemini 4 Hydrogen transcribes the audio, Adaption Labs runs vision diagnosis and classifies safety hazards, and Exa pulls the exact repair manual and local part listings. Fail-closed guardrails then route hazardous battery jobs straight to the SO-101 robot arm.
-->

---
layout: default
transition: slide-down | slide-up
ghost: "03"
bg: grain
title: "Backed by <em>Robot-Use Agents</em>"
---

<div class="rua-split">
  <div class="rua-figure-box">
    <div class="rua-stack-stage">
      <img src="/whitepaper-screenshot.png" alt="Fast-RUA arXiv whitepaper published December 2026" class="rua-paper-base" />
      <div v-click class="rua-overview-overlay anim-scale">
        <img src="/fast-rua-overview.png" alt="Fast-RUA Robot-Use Agents architecture overview from arXiv:2612.06021v1" />
      </div>
    </div>
    <div class="paper-cite">
      Fast-RUA (Dec 2026) · <a href="https://arxiv.org/html/2612.06021v1" target="_blank" rel="noreferrer">arxiv.org/html/2612.06021v1 ↗</a>
    </div>
  </div>
  <div class="stack-rows">
    <div v-click class="fc-row anim-from-right">
      <div class="mono-kicker">CLOSED-LOOP VISION</div>
      <div class="fc-row-title">Sees, reasons &amp; acts</div>
      <div class="fc-row-sub">Overview &amp; wrist cameras <span class="hl-sweep">verify every grasp</span>.</div>
    </div>
    <div v-click class="fc-row anim-from-right">
      <div class="mono-kicker">FULL BENCH SWAP</div>
      <div class="fc-row-title">Disassembly to re-fastening</div>
      <div class="fc-row-sub">Torx T5 unscrewing, cell swap, flush close &amp; re-fastening.</div>
    </div>
    <div v-click class="fc-row anim-from-right">
      <div class="mono-kicker">AUDITABILITY</div>
      <div class="fc-row-title">Every decision logged</div>
      <div class="fc-row-sub">Full <span class="ul-sweep">reasoning log</span> synced to replay.</div>
    </div>
  </div>
</div>

<!--
[0:45 - 1:05 | 20s]
The physical bench runs on Robot-Use Agents, backed by the Fast-RUA whitepaper published just days ago on arXiv. Instead of rigid pre-programmed paths, the agent uses overview and wrist cameras to verify every grasp from Torx T5 unscrewing through swollen battery extraction, fresh cell seating, and re-fastening, while logging why it took every action.
-->

---
layout: default
transition: slide-left | slide-right
ghost: "LIVE"
bg: mesh
title: "FixCheck: <em>live demo</em>"
---

<div class="demo-cli-card">
  <div class="demo-cli-bar">
    <span>FIXCHECK · LIVE WORKFLOW</span>
    <span class="cli-ok">● READY</span>
  </div>
  <div class="demo-cli-body">
    <div><span class="cli-step-num">01</span>Voice note &amp; photos → live reasoning &amp; Exa search logs</div>
    <div><span class="cli-step-num">02</span>Verified BOM, repair guide &amp; HAZARD routing</div>
    <div><span class="cli-step-num">03</span>Queue handoff → SO-101 Robot-Use Agent replay</div>
  </div>
</div>

<!--
[1:05 - 2:45 | 1:40 LIVE DEMO]
Switch to FixCheck browser tab (http://localhost:5173):
1. Click Load sample -> Run Diagnosis -> narrate live LOGS tab ([Gemini], [Adaption], [Exa], Guardrails).
2. Auto-switches to DIAGNOSIS -> highlight transcript, BOM, Open guide -> click Add to Queue.
3. On Queue -> Mark Parts Ordered -> Verify Arrived Part -> click completed FC-C754D441 run.
4. Click Play (4X -> 8X), toggle Wrist & Overview, point to AGENT REASONING scrolling at top while SO-101 unscrews, opens lid, swaps battery, closes lid, and fastens all 5 Torx T5 screws back in.
-->

---
layout: stats
transition: slide-down | slide-up
ghost: "04"
bg: dots
title: "Faster, safer repairs &amp; <em>physical work beyond electronics</em>"
stats:
  - { value: "<30", unit: "s", label: "voice note to verified BOM & repair guide", icon: "lucide:zap", tone: info }
  - { value: 0, unit: " exposure", label: "to swollen cells on hazardous swaps", icon: "lucide:shield-check", tone: good }
---

<div v-click class="fc-dark-strip anim-scale" style="margin-top: 1.4rem;">
  Beyond electronics, <strong>Robot-Use Agents</strong> generalize to <span class="hl-sweep">woodworking, lab benches &amp; physical craft</span>.
</div>

<!--
[2:45 - 2:53 | 8s]
FixCheck cuts intake from thirty minutes to under thirty seconds and takes technicians out of harm's way on hazardous swaps. Beyond electronics, Robot-Use Agents generalize to woodworking, lab benches, and any hands-on workshop.
-->

---
layout: default
transition: slide-left | slide-right
ghost: "END"
bg: mesh
---
<div class="closing-stage">
  <div class="closing-mark">FIXCHECK</div>
  <h1 class="closing-headline">Agentic diagnosis &amp; <em>Robot-Use Agents</em> for physical work.</h1>
  <p class="closing-sub">Starting with electronics repair. Built for every workshop bench.</p>
</div>

<!--
[2:53 - 3:00 | 7s]
FixCheck: agentic diagnosis and Robot-Use Agents for physical work. Starting with electronics repair, built for every workshop bench. Thank you.
-->

---
layout: default
transition: slide-down | slide-up
ghost: "FAQ"
bg: dots
title: "FAQ: <em>Adaption Labs</em> classification &amp; training"
---

<div class="faq-grid">
  <div class="fc-row">
    <div class="mono-kicker">BASE MODEL</div>
    <div class="fc-row-title">Local-ready vision backbone</div>
    <div class="fc-row-sub">Runs <strong>gemma-4-31b-it</strong> via Adaption Labs for multimodal fault &amp; SKU detection.</div>
  </div>
  <div class="fc-row">
    <div class="mono-kicker">FINE-TUNING PATH</div>
    <div class="fc-row-title">Trained on labeled repair intakes</div>
    <div class="fc-row-sub">Pairs intake photos &amp; notes with fault classes, SKUs &amp; hazard labels via Adaption post-training.</div>
  </div>
  <div class="fc-row">
    <div class="mono-kicker">FAIL-CLOSED SAFETY</div>
    <div class="fc-row-title">Deterministic guardrail layer</div>
    <div class="fc-row-sub">Model emits structured hazard flags; deterministic rules enforce <strong>HAZARD</strong> routing with zero silent pass-through.</div>
  </div>
</div>

---
layout: default
transition: slide-left | slide-right
ghost: "REF"
bg: grid
title: "<em>References</em>"
---

<div class="ref-list">
  <a class="ref-item" href="https://arxiv.org/html/2612.06021v1" target="_blank" rel="noreferrer">
    <span class="mono-kicker">WHITEPAPER · DEC 2026</span>
    <span class="ref-title">Fast-RUA: Robot-Use Agents</span>
    <span class="ref-url">https://arxiv.org/html/2612.06021v1</span>
  </a>

  <a class="ref-item" href="https://github.com/Hebbian-Robotics/rua" target="_blank" rel="noreferrer">
    <span class="mono-kicker">ROBOT FRAMEWORK</span>
    <span class="ref-title">Hebbian Robotics RUA SDK &amp; Runtime</span>
    <span class="ref-url">https://github.com/Hebbian-Robotics/rua</span>
  </a>

  <a class="ref-item" href="https://adaptionlabs.ai" target="_blank" rel="noreferrer">
    <span class="mono-kicker">VISION &amp; SAFETY MODEL</span>
    <span class="ref-title">Adaption Labs (gemma-4-31b-it)</span>
    <span class="ref-url">https://adaptionlabs.ai</span>
  </a>

  <a class="ref-item" href="https://exa.ai" target="_blank" rel="noreferrer">
    <span class="mono-kicker">LIVE WEB RETRIEVAL</span>
    <span class="ref-title">Exa Search API (Manuals &amp; Local Parts)</span>
    <span class="ref-url">https://exa.ai</span>
  </a>

  <a class="ref-item" href="https://guides.frame.work" target="_blank" rel="noreferrer">
    <span class="mono-kicker">REPAIR DOCUMENTATION &amp; CAD</span>
    <span class="ref-title">Framework Laptop 13 Guides &amp; Open CAD</span>
    <span class="ref-url">https://guides.frame.work</span>
  </a>

  <a class="ref-item" href="https://github.com/TheRobotStudio/SO-ARM100" target="_blank" rel="noreferrer">
    <span class="mono-kicker">OPEN-SOURCE HARDWARE</span>
    <span class="ref-title">SO-101 6-DOF Manipulator Arm</span>
    <span class="ref-url">https://github.com/TheRobotStudio/SO-ARM100</span>
  </a>
</div>
