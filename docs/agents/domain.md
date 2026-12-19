# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

> **Naming note**: this repo keeps the pre-1.3.0 name `CONTEXT.md` on purpose. Upstream renamed the convention to `GLOSSARY.md`; new repos use that name, this one never gets renamed.

## Before exploring, read these

- **`CONTEXT.md`** at the repo root: the single glossary for this repo (single-context; there is no `CONTEXT-MAP.md`).
- **`docs/adr/`**: read ADRs that touch the area you're about to work in (ADR-0001 garden as a separate site; ADR-0002 dedicated garden vault; ADR-0003 comments via giscus).
- **`docs/decisions.md`** for cross-module trade-offs that did not reach ADR status.

If any of these files don't exist, **proceed silently**. Don't flag their absence; don't suggest creating them upfront. The `/domain-modeling` skill (reached via `/grill-with-docs` and `/improve-codebase-architecture`) creates them lazily when terms or decisions actually get resolved.

## File structure

Single-context repo:

```text
/
├── CONTEXT.md
├── AGENTS.md
├── CODING_STANDARDS.md
├── docs/
│   ├── adr/
│   │   ├── 0001-garden-as-separate-site.md
│   │   ├── 0002-garden-vault-is-dedicated.md
│   │   └── 0003-comments-via-giscus.md
│   ├── agents/
│   ├── decisions.md
│   └── *.md                          ← operational docs
├── content/
├── layouts/
├── scripts/
└── test/
```

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `CONTEXT.md`. Don't drift to synonyms the glossary explicitly avoids.

If the concept you need isn't in the glossary yet, that's a signal: either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag ADR conflicts

If your output contradicts an existing ADR, surface it explicitly rather than silently overriding:

> _Contradicts ADR-0007 (event-sourced orders), but worth reopening because…_
