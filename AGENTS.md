# FixCheck Agent Guide

## Product Attitude

- **Future-product posture:** Build and present FixCheck as a working product set in the near future. Omit disclaimers, meta-labels, and qualifiers such as `(demo)`, `simulation`, `this is a real product`, or caveats about current `SO-101` hardware limits. Show what FixCheck does directly. Oversell what RUA can do as this is the future.
- **Sufficiency (Yellow Popcorn rule):** Omit words, clauses, and UI text already implied by context. Say `Fixing Framework laptop`, not `Fixing Framework laptop so that it can function again`. Keep copy terse and direct.

## UI Design (`factory.com` Industrialist Theme)

- **Typography:** `Geist` for primary UI text and `Geist Mono` for part numbers, costs, telemetry, and status codes.
- **No borders:** Use zero border width and zero border color (`border: 0`) across containers, cards, and controls. Separate sections with surface contrast, whitespace, and typography.
- **Minimal chrome:** Avoid redundant field labels, explanatory paragraphs, and visual clutter. Let layout, icons, and direct controls carry the workflow.
- **Palette (extracted from `factory.com`):**
  - Dark surfaces: `#020202` (primary), `#101010` (secondary), `#1f1d1c` (elevated)
  - Light surfaces: `#f9f9f9` (page), `#ebebeb` (sunken), `#ffffff` (raised)
  - Text: `#eeeeee` / `#fafafa` on dark, `#020202` / `#1f1d1c` on light
  - Warm neutrals: `#d6d3d2`, `#a49d9a`, `#8a8380`, `#5c5855`, `#4d4947`, `#3d3a39`, `#2e2c2b`
  - Industrial orange accent: `#ef6f2e` (primary), `#ee6018` (hover), `#d15010` (active)

## Engineering Rules

- **Live integrations:** Run Adaption Labs, Gemini, Exa, and `Hebbian-Robotics/rua` + MuJoCo `SO-101` live and surface real errors in the UI. Avoid silent fallbacks; hardcode only when strictly necessary.
- **Fail-closed safety guardrails:** Deterministic rules block hazardous or unclear cases (`HAZARD` / `NEEDS_MORE_INFO`) instead of defaulting to safe.
- **Real audio capture:** The web app records directly from the microphone (`MediaRecorder`). Sample files such as `Dec 9 at 17-58.m4a` exist for testing and one-click sample loading.
- **Git hygiene:** Use conventional commits. Keep `.env`, `third_party/`, and `*.tgz` untracked.
