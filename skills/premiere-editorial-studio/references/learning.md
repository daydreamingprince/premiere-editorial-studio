# Learning protocol — grow without self-poisoning

`AGENTS.md` is the compact constitution. The studio grows through versioned craft references, style profiles and private lessons, not by accumulating every project's anecdote in the root instructions.

## Lesson ledger

Storage: `<workspace>/.studio/knowledge/lessons.jsonl`, one JSON object per line, append-only under fsync. Never edit or delete a line; supersede with a new record. Private/local by default.

Python callers can use `append_lesson(workspace, record)` and `list_lessons(workspace, status)` from `studio.lessons`; the CLI below wraps the same validated ledger. Required fields: `scope` (`project` | `profile` | `studio`), `observation` (specific), `evidence` (non-empty list/reference), `proposal`, optional `project`, `confidence`, `status` (`candidate` | `approved` | `rejected` | `superseded`). CLI adds `id` and `created_at`.

```bash
./bin/studio lesson add --scope project --project rooftop-vlog \
  --observation 'Reviewer asked for the hook to start on the action, not the wind-up.' \
  --evidence 'review comment c_… on cut_01; user asked for earlier motion' \
  --proposal 'For this project, test opening on the first body movement.' --confidence medium --json

./bin/studio lesson list --json
./bin/studio lesson list --status approved --json
```

## Scope and promotion

1. **Project** — valid immediately only for that project's next revision. Example: ‘this client wants the logo absent until the end.’
2. **Profile** — a reusable tendency for one style lane (e.g. warm-creator-ad pacing on mobile). Needs evidence from real review/iteration plus the user's approval. Keep as a candidate patch until then.
3. **Studio** — foundational authority/workflow or a rule demonstrated across suitable projects/formats. Stronger evidence, explicit user approval, version bump, changelog and an example/counterexample check. Never generalise from one video, one performance metric or one loud comment.

Evidence quality: a timestamped user review comment is strong evidence of preference for that project; it is weaker evidence of audience preference. Retention/analytics can support a hypothesis but are confounded by topic, thumbnail, distribution, audience, season and luck. Record analytics only with user consent; do not upload channel data.

## Promotion mechanics in this repository

- Private taste stays under `.studio/`; never commit it automatically.
- To propose a tracked profile/reference change, write the candidate lesson with evidence, show the user the concrete diff, get approval, bump the relevant version, update `CHANGELOG.md`, and add/adjust a test or worked example where practical. Public contributions must be rights-cleared and original.
- Update `AGENTS.md` only when authority/workflow actually changes or when a new durable knowledge file must be routed. Its compact size is a feature; put specifics in references/profiles.
- Rejected lessons stay in the ledger with the reason (e.g. `status: rejected`). This prevents the same bad advice returning under a new name.
- Supersede obsolete rules rather than silently rewriting history; link old/new IDs in the new record.

## After each real project

1. Ask: what did the user change, accept or reject in review? Which issues were technical vs subjective?
2. Record at most a few high-signal candidates, each tied to a comment/version/metric.
3. If a profile was newly authored from references, calibrate it after first feedback; do not call it validated before a real delivery.
4. Keep a short retrospective in the project state; do not flood the user with process logs.

## Treatment evaluation for skill changes

Before and after editing a skill/instruction, run fresh-context pressure scenarios without and with the change. Baseline evidence lives in `docs/research/skill-baseline-evals.md`; treatment results are in `docs/research/skill-treatment-evals.md`. The baseline already handled proof, privacy, runtime-fallback, reference-overfit and overgeneralisation pressures well. Its vague-brief behaviour (proceed with stated assumptions) was superseded by the user's approval of `autonomous_then_review`, so no behavioural improvement is claimed. Treatment agents successfully retrieved concrete workflow details from the skill in 5/6 cases; one used only the constitution. Keep rules aimed at real gaps/operational clarity; do not bloat the skill with generic lectures. Record outputs, failures and limitations honestly.
