---
name: remotion-render-engine-bootstrap
description: Bootstrap and iteratively harden a standalone Remotion render engine for editorial long-form video from a non-Node app or from scratch. Covers scaffold, dynamic manifest ingestion, programmatic rendering, local audio staging, and phased finance/editorial template buildout.
---

# Remotion render engine bootstrap

Use when:
- You want to spin up a standalone Remotion renderer outside an existing app/workspace.
- You are migrating away from a static FFmpeg/PNG scene renderer.
- You need deterministic JSON -> MP4 rendering with future room for editorial beats, avatar poses, and props.

## Key lessons
1. Keep Remotion isolated in its own project/workspace. Do not infect the upstream backend/runtime with Node tooling early.
2. Build in phases: scaffold -> deterministic composition -> manifest ingestion -> audio/beat choreography -> editorial templates -> avatar/props.
3. Do not depend on the stock Remotion CLI for dynamic manifest-driven duration/props if it fights you. Use programmatic rendering with `@remotion/bundler` + `@remotion/renderer`.
4. Normalize local audio into `public/` before render. Remotion is happier when audio is served as static assets.
5. Additive schema changes win. Keep new fields optional/defaulted so old fixtures still render.

## Recommended project shape
- `public/` for static assets and staged audio
- `examples/` for fixture manifests
- `src/engine/` for schemas, transforms, validation, audio staging
- `src/remotion/` for compositions, themes, components
- `src/cli/render.ts` for validate/render entrypoint
- `config/editorial/` for copied catalogs/metadata if migrating assets from another app

## Phase order
### Phase 0 — scaffold + studio boot
- Create standalone project with Remotion + React + TypeScript + Zod.
- Fix `remotion.config.ts` to import `Config` from `@remotion/cli/config`, not `remotion`.
- If Remotion complains about Zod mismatch, pin Zod to the exact version expected by the installed Remotion stack.
- Validate with:
  - `npm install`
  - `npm run lint`
  - `npm run render -- --frames=0-1`
  - `npm run dev`

### Phase 1 — deterministic MVP composition
- Build one clean long-form composition from local/default props only.
- Add safe margins, typography hierarchy, section chrome, side/KPI card, simple deterministic motion.
- Validate full render and smoke render.

### Phase 2 — manifest ingestion
- Introduce `beat-manifest/v1` or equivalent.
- Add transform layer: manifest -> internal render props.
- Add shared validation enforcing total duration == sum(scene durations).
- Programmatic render path:
  - bundle entry with `bundle()`
  - `selectComposition()` with `inputProps`
  - `renderMedia()` with same props
- Expose CLI:
  - `validate --manifest ...`
  - `render --manifest ... --out ...`

### Phase 3 — audio + beat choreography
- Extend audio schema with normalized layer objects:
  - `src`, `volume`, `startFrame`, `trimStartFrames`, `trimEndFrames`, `fadeInFrames`, `fadeOutFrames`
- Support legacy `narrationPath/musicPath` by transforming them into normalized layers.
- Add `src/engine/audio.ts` to stage/copy local audio files into `public/.staged-audio` or use existing `public/...` paths.
- Use beat markers to drive emphasis, paragraph reveals, progress energy, card scale/shift, and other deterministic choreography.
- Use placeholder WAVs when needed to validate the path end-to-end without external dependencies.

### Phase 4 — editorial templates
- Add explicit scene template enum, e.g.:
  - `standard`
  - `headline-stack`
  - `kpi-grid`
  - `comparison-table`
  - `quote-focus`
  - `chart-panel`
  - `summary-recap`
- Add optional payload blocks per scene:
  - `kpis`, `quote`, `comparison`, `summary`
- Add validation tying templates to required payloads.
- Keep backward compatibility by defaulting template to `standard`.

### Phase 5 — avatar + prop integration
- Copy only a curated subset first, not every asset from the source app.
- Prefer target layout:
  - `public/editorial/poses`
  - `public/editorial/props`
  - `config/editorial/*.catalog.json`
- Add additive scene fields:
  - `avatarPose`
  - `props`
  - `shotTemplate`
  - `propLayout`
- Keep character dominant, max 1 pose and max 2 props per shot initially.
- First shot templates to add:
  - `avatar-hero`
  - `avatar-left-prop-right`
  - `avatar-center-callout`
  - `avatar-vs-comparison`
  - `avatar-risk-warning`
  - `avatar-proof-panel`
- Add validation rules early:
  - avatar-led `shotTemplate` requires `avatarPose`
  - `avatar-vs-comparison` requires `comparison`
  - `avatar-proof-panel` requires at least 1 prop
- Preserve backward compatibility: explicit `shotTemplate` / `avatarPose` / `props` should override any inferred defaults.

### Phase 6 — semantic auto-mapping + cleanup pass
- Add deterministic keyword/rule-based inference for when scenes omit:
  - `shotTemplate`
  - `avatarPose`
  - `props`
  - `propLayout`
- Use existing semantic fields as inputs:
  - `title`
  - `accentLabel`
  - `visualIntent`
  - `editorialTemplate`
  - `quote`
  - `comparison`
  - `summary`
- Keep inference local/deterministic; do not jump to LLM mapping yet.
- Important precedence lesson:
  - headline/quote opener heuristics should resolve to `avatar-hero` before generic risk keywords steal the scene.
  - explicit fields always win over inferred fields.
- For finance-explainer style work, bias visuals toward:
  - white/light backgrounds
  - minimal on-screen text
  - only narrative-helpful copy
  - host/avatar dominance over decorative props

### Phase 7 — refine the 3 shots that matter most first
- Before adding more templates, harden these three:
  - `avatar-hero`
  - `avatar-left-prop-right`
  - `avatar-proof-panel`
- Practical refinement rules:
  - prefer one strong title + one support line over stacked paragraphs
  - KPI/proof elements should be compact pills/cards, not giant info slabs
  - prop labels/captions are usually clutter; hide them unless critical
  - remove decorative template/debug labels from the screen
  - keep props subordinate; they support the message, they do not become the message
- This pass usually matters more than inventing new templates.

### Phase 8 — reference-matching corrective passes
- Once the renderer is no longer obviously broken, stop adding features and start doing corrective passes from visual feedback.
- If the target reference is a Nick-Invests-like explainer style, bias the frame toward:
  - white or near-white background
  - lots of negative space
  - one dominant host/avatar
  - one prop or one tight prop cluster
  - low text density
  - calm explainer motion rather than busy motion-graphics
- Practical corrective loop:
  1. Render a fixture.
  2. Get blunt feedback on only 3 things: text density, avatar framing, prop positioning.
  3. Cut text again.
  4. Re-center/re-scale the avatar.
  5. Reposition props into cleaner lanes with less rotation and less bounce.
- Common experiential findings:
  - if it still feels amateur, there is probably still too much text
  - comparison/table shots are usually the weakest and easiest place for dashboard residue to survive
  - side cards should keep shrinking unless they are carrying essential proof
  - props often need to get simpler and more literal, not more numerous

### Preview / access gotcha
- If using Tailscale Serve or another reverse proxy to expose Remotion Studio, the route can still be correct while the preview is dead.
- Symptom: proxy URL returns 502 while local config looks fine.
- Check whether anything is actually listening on the dev port (commonly 3000) before blaming routing.

## Practical validation commands
- `npm run lint`
- `npm run dev`
- `npm run render -- --frames=0-1`
- `node --experimental-strip-types ./src/cli/render.ts validate --manifest examples/sample-manifest.json`
- `node --experimental-strip-types ./src/cli/render.ts render --manifest examples/sample-manifest.json --out out/sample.mp4`

## Pitfalls
- Wrong Remotion config import breaks TypeScript/CLI startup.
- Dynamic input props may not update duration reliably through the stock Remotion CLI in some setups; prefer programmatic render.
- Local audio paths outside `public/` can silently become annoying; normalize them up front.
- Do not jump to AI-driven shot planning too early. First make deterministic templates and timing feel good.
- Don’t copy archived/incompatible source assets into runtime by default.

## Success criteria
- A fixture manifest validates and renders to MP4 locally.
- Backward-compatible defaults still render.
- Audio, beat markers, and editorial templates all work without external services.
- Asset migration is curated and reversible.
