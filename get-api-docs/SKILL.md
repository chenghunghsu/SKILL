---
name: get-api-docs
description: >
  Use this skill when you need documentation for a third-party library, SDK, or API
  before writing code that uses it — for example, "use the OpenAI API", "call the
  Stripe API", "use the Anthropic SDK", "query Pinecone", or any time the user asks
  you to write code against an external service and you need current API reference.
  Fetch the docs with chub before answering, rather than relying on training knowledge.
---

# Get API Docs via chub

When you need documentation for a library or API, fetch it with the `chub` CLI
rather than guessing from training data. This gives you the current, correct API.

**IMPORTANT**: Always run with `CHUB_TELEMETRY=0` to disable telemetry.

## Step 1 — Find the right doc ID

```bash
CHUB_TELEMETRY=0 chub search "<library name>" --json
```

Pick the best-matching `id` from the results (e.g. `openai/chat`, `anthropic/sdk`,
`stripe/api`). If nothing matches, try a broader term.

## Step 2 — Fetch the docs

```bash
CHUB_TELEMETRY=0 chub get <id> --lang py    # or --lang js, --lang ts
```

Omit `--lang` if the doc has only one language variant — it will be auto-selected.

## Step 3 — Use the docs

Read the fetched content and use it to write accurate code or answer the question.
Do not rely on memorized API shapes — use what the docs say.

## Step 4 — Annotate what you learned

After completing the task, if you discovered something not in the doc — a gotcha,
workaround, version quirk, or project-specific detail — save it:

```bash
CHUB_TELEMETRY=0 chub annotate <id> "Your note here"
```

## Quick reference

| Goal | Command |
|------|---------|
| List everything | `CHUB_TELEMETRY=0 chub search` |
| Find a doc | `CHUB_TELEMETRY=0 chub search "stripe"` |
| Fetch Python docs | `CHUB_TELEMETRY=0 chub get stripe/api --lang py` |
| Fetch JS docs | `CHUB_TELEMETRY=0 chub get openai/chat --lang js` |
| Fetch multiple | `CHUB_TELEMETRY=0 chub get openai/chat stripe/api --lang py` |
| Save a note | `CHUB_TELEMETRY=0 chub annotate stripe/api "needs raw body"` |
