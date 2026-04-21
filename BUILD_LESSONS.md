# Build Lessons — FinComply MVP

Reflections on design choices, implementation failures, and assumption traps from this build.

---

## 1. Design Preferences

### What the user actually chose
Out of three clearly differentiated options — Terminal (Bloomberg-dark/monospace), Signal (modern SaaS/glassmorphism), Institutional (white/serif/navy-gold) — the user chose **Signal**.

The pattern is telling: a regulatory compliance professional with deep FINRA expertise did not reach for the "domain-native" aesthetic (Terminal = Bloomberg) or the "institutional trust" aesthetic (navy + Playfair Display). They chose the design that looks like a product they'd want to use, not a system that reminds them of work.

**What Signal got right:**
- Gradient orbs and glassmorphism signal "this is software," not "this is a compliance binder."
- Violet/teal as accent pair — high contrast, readable on dark, avoids the green-on-black "hacker" connotation of Terminal.
- Inter as the body font — neutral, professional, doesn't distract.
- Dense information without feeling heavy: glass cards contain data without enclosing it in bureaucratic boxes.

**What the exploration proved:**
Three genuinely different directions with no overlapping aesthetic — different colors, different fonts, different information density — forced a real decision. If two options had felt similar, the choice would have been arbitrary. Differentiation is not about style variation; it's about making each option represent a different mental model of the product.

---

## 2. Bad Designs & Improvements

### Static mockups with no interaction
All three design options were pure HTML — no component library, no actual routing, no live data. This was appropriate for exploration but created a gap when transitioning to the real build. The Signal landing page had to be re-implemented from scratch in React/Tailwind rather than extracted from the HTML. 

**Improvement:** For next exploration, build with the final stack (React + Tailwind) from the start, even if the page is static. The re-implementation step is wasted motion.

### Three designs instead of two + one hybrid
The Institutional design was so far from the user's domain that it was never a real candidate. A professional building a fintech product for compliance analysts is not going to choose serif fonts and a white background. It consumed design time without being a real option.

**Improvement:** When a user's profile strongly signals one direction, make two genuine candidates and one deliberate contrast. Don't manufacture three equidistant options — that pretends the user has no prior taste.

### The CalendarHeatmap day-of-week offset
The heatmap renders days as a 7-column grid starting from the first day of the month, but doesn't account for which day of the week the month starts on. January 1 is always placed in the first cell regardless of whether it's a Monday or Saturday. For a daily error rate chart, this misaligns the visual rhythm and makes weekly patterns unreadable.

**Fix:** Compute the weekday offset of the month's first day and render blank cells before day 1.

### Error rate gauge as a PieChart
Using Recharts' `PieChart` with `startAngle={180} endAngle={0}` to fake a gauge is a workaround, not a design. It can't easily show threshold bands (green/yellow/red zones) as true segments, and the needle-positioning requires layered absolute positioning that breaks at non-standard aspect ratios.

**Fix:** Build the gauge as a plain SVG arc with `stroke-dasharray` — it takes 30 lines and gives full control over threshold coloring and the needle.

### The `UserOut` type missing from `types.ts`
I defined `UserOut` on the backend (Pydantic schema) but forgot to add the corresponding TypeScript interface to the frontend `types.ts`. The Settings page used it directly. TypeScript would catch this at build time, but in dev mode with `noEmit: true` and relaxed strictness it surfaces as a runtime error.

**Fix:** When adding a backend schema, immediately add the matching frontend interface in the same commit. Treat them as a pair, not as separate steps.

### Kafka → Redis simplification happened too late in the plan
The architecture document specified Kafka. The MVP planner correctly flagged that Kafka adds significant operational complexity for local dev and switched to Redis streams. This was the right call but it happened at planning time after the architecture had already been documented. Anyone reading `ARCHITECTURE.md` first would assume Kafka is required to run the project.

**Fix:** When there's a known simplification for local dev, annotate it in the architecture document explicitly. Don't leave the doc diverged from the actual running system.

---

## 3. How to Avoid Bad Assumptions

### Assumption: the user wants GitHub push
**What happened:** I asked about a GitHub repo URL before the user had indicated they wanted a remote push. They immediately redirected to local-only, `.env` file approach.

**Root cause:** The task framing said "push to GitHub for version control" but the user's actual constraint was simpler — they just wanted the code saved somewhere sensible. I took the literal instruction over the underlying intent.

**Rule:** When a user frames a goal ("version control") with a specific method ("push to GitHub"), ask whether the method is the requirement or just a default assumption. The goal is almost always what matters.

### Assumption: Docker is in bash PATH on Windows
**What happened:** `docker --version` returned command not found in the bash shell. Docker Desktop on Windows is in the Windows PATH but not in the Git Bash / WSL-style PATH used by the tools.

**Root cause:** I assumed a POSIX shell environment on what is clearly a Windows 11 machine. The user's env shows `Platform: win32` and `Shell: bash` — but bash on Windows doesn't inherit all Windows PATH entries automatically.

**Rule:** On Windows, always tell the user to run Docker commands in PowerShell or Windows Terminal, not in the Claude Code shell. Never try to verify Docker through the bash tool on a Windows host.

### Assumption: the planner output would be readable in one pass
**What happened:** The Plan agent produced a 53KB JSON file — the second time this has happened in this project. The first time (for the architecture document) required chunked Python subprocess extraction due to a 25,000-token read limit.

**Root cause:** I delegated a large synthesis task to a subagent without scoping its output size. Asking for "a complete plan with every file listed" predictably generates a large document.

**Rule:** When spawning a Planner agent for a large implementation, include `"Keep your output under 15,000 words"` in the prompt. Everything essential can fit in that budget; everything that overflows is noise the Executor doesn't need anyway.

### Assumption: all three agent models exist with the specified dated IDs
**What happened:** The model IDs hardcoded in the `.env.example` (`claude-opus-4-5-20251101`, `claude-haiku-4-5-20251001`, `claude-sonnet-4-5-20251001`) are from a specific training date window. These IDs may be retired, renamed, or unavailable on a given account tier.

**Root cause:** Model IDs in Anthropic's API are versioned by date, and dated aliases are not guaranteed to be stable indefinitely. I should have used the non-dated aliases (`claude-opus-4-5`, `claude-haiku-4-5`) or made the override instructions prominent.

**Rule:** Use the shortest stable model alias available. Document the exact ID used at the time of build and note that overrides are expected. Never treat a dated model ID as permanent.

### Assumption: the 3-option design exploration was sufficient before building
**What happened:** I showed three static HTML mockups, the user picked Signal, and I then built the full React implementation from scratch. The static designs were fine for aesthetic choice but gave no information about interaction patterns, navigation, or information hierarchy under real data.

**Root cause:** Static mockups answer "which color palette?" but not "where does the exception detail live relative to the queue?" or "how does a supervisor find their items without the analyst queue drowning them?"

**Rule:** After an aesthetic direction is selected, do one round of low-fidelity interaction design (even just wireframe-level routes and component sketches) before writing production code. The cost of restructuring a React route tree after the fact is much higher than the cost of sketching it first.

### Assumption: seed data state coverage was representative
**What happened:** The seed SQL pre-populates 20 exceptions across all 20 classes, but the state distribution was ad-hoc — most exceptions are in `ANALYST_QUEUE` or `SUPERVISOR_QUEUE`. There are no exceptions in `PLANNING`, `EXECUTING`, or `EVALUATING` states (because those are transient). The dashboard therefore can't demonstrate the agent loop running in real time without an API key.

**Root cause:** I seeded for "something is in every queue" rather than "every user flow has a demonstrable example."

**Rule:** Seed data should trace user stories, not fill state buckets. For each persona (analyst, supervisor, CCO, examiner), ensure there is at least one exception in the exact state that persona would first encounter. For the agent loop, seed one exception mid-loop (e.g., state `EVALUATING`) with partial agent trace records so the UI shows the animation even without a live API call.

---

## Summary Table

| Category | Issue | Fix |
|----------|-------|-----|
| Design | Static mockups require full reimplementation | Build exploration with final stack |
| Design | CalendarHeatmap ignores weekday offset | Compute first-day-of-month weekday and pad |
| Design | PieChart gauge is a workaround | Use SVG arc directly |
| Implementation | `UserOut` missing from frontend types | Pair backend schema with frontend interface |
| Implementation | Architecture doc diverges from MVP (Kafka vs Redis) | Annotate simplifications in the doc |
| Assumption | GitHub push not actually required | Separate goal from method |
| Assumption | Docker not in bash PATH on Windows | Always use PowerShell for Docker on Windows |
| Assumption | Planner output size unbounded | Cap output in prompt ("under 15k words") |
| Assumption | Dated model IDs are stable | Use shortest stable alias + document at build time |
| Assumption | Aesthetic choice = sufficient design | Add one interaction design pass before code |
| Assumption | Ad-hoc seed data covers all flows | Seed by user story, not by state bucket |
