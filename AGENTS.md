# Firmware builder work

Read CONTEXT.md and relevant docs/adr records before exploration. Local specs and
tickets are tracked under `.scratch/<feature>/spec.md` and
`.scratch/<feature>/issues/NN-title.md`. Use a `Status:` line with one of
needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix; record completion
separately as `Resolution: completed` with evidence under Comments.

For Phase 1, read docs/phase1-plan.md and .scratch/isolated-fish/spec.md.
Use only Sol, Astra or Luna. Only the root orchestrator may create agents.
Preserve other workers' edits. Root owns independent Standards/Spec reviews and
GitHub delivery. Keep generated firmware, credentials, private profiles and
private source outside public commits. Builds use existing toolchains; never
bootstrap or silently upgrade dependencies. Use codex/ branches; no force pushes.
