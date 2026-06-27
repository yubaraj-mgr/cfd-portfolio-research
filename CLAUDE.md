# CLAUDE.md

Project guidance for Claude Code.

## Context Safety Rule

When context reaches 70%+, update `PROJECT_STATE.md` before continuing any major work.

`PROJECT_STATE.md` must include:

* what we are testing
* current strategy rules
* assets/timeframes
* current files/scripts
* latest results
* errors/bugs
* next step

When context reaches 80%+, stop and tell me:
"Context is high. PROJECT_STATE.md is updated. Run /compact now."

Do not continue big backtests, debugging, research, or multi-asset runs at high context without saving state first.
