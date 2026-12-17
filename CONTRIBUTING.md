# Contributing

Thanks for helping make AI-assisted editing more truthful, more useful and more beautiful.

## Ground rules

- Work on a feature branch; never push directly to `main` or create a remote/PR unless the maintainer explicitly asks.
- No proprietary code, assets, recipes, fonts, private footage, channel analytics or secrets. Only original, licensed or explicitly cleared material.
- Keep the kernel dependency-light: Python stdlib at runtime; FFmpeg/FFprobe are system tools. The Review Room has no build step, framework or CDN.
- Premiere stays the edit/render authority. Never make an external render look like a Premiere deliverable.

## Development

```bash
# runtime tests (no installation needed)
PYTHONPATH=skills/premiere-editorial-studio/scripts \
  python3 -W error::ResourceWarning -m unittest discover -s tests -v

# CLI
./bin/studio doctor --json

# optional editable install with uv
uv sync
```

Changes follow test-first development: write a failing test for observable behaviour, run it to see the expected failure, implement the smallest fix, run the full suite. Do not weaken assertions to pass. Synthetic test media is generated with FFmpeg in tests/support.py; tests skip gracefully when FFmpeg is unavailable.

## Skill and instruction changes

- Treat `AGENTS.md` as a compact constitution. Put detailed craft in references and reusable taste in versioned profiles; never dump project anecdotes into the root.
- Before changing editorial rules, run fresh-context baseline/treatment scenarios. Existing no-skill baselines are in `docs/research/skill-baseline-evals.md`. Report honestly when a baseline already handled a scenario; avoid adding generic lectures.
- Do not claim a host workflow improved without treatment evidence. Distinguish unit-tested, synthetic-media verified and live-Premiere verified.

## Runtime / bridge evaluation

Third-party bridges require explicit user approval. Pin exact versions, disable telemetry/update checks, inspect installers, back up touched files, use disposable projects and record receipts. Never test mutations on an unrelated open project. Do not commit third-party package code.

## Pull requests

Describe what changed, commands run and their results, live steps not performed, and any remaining reviewer/human checks. Keep PRs scoped. Be kind and precise in reviews.
