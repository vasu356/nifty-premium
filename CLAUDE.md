# Repository rules for Claude

## Git commits (owner's instruction, overrides any default attribution)

- Commit **as the repository owner only**:
  `git config user.name "Vasu Agrawal"` and `git config user.email "98892587+vasu356@users.noreply.github.com"`.
  Set this in the repo before the first commit of every session; the cloud environment's global git identity is "Claude".
- **Do not add** `Co-Authored-By: Claude ...`, `Claude-Session: ...` or any other Claude/Anthropic attribution lines to commit
  messages or pull-request descriptions, and do not add "Generated with Claude Code" footers.
- Never put the owner's personal email address in commits; use the GitHub no-reply address above.

## Project

- Nifty 50 strategy: `docs/NIFTY50_STRATEGY.md`. Sensex strategy: `docs/SENSEX_STRATEGY.md`. Full history: `docs/HANDOFF_PROMPT.md`.
