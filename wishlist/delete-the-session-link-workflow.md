# Delete the session link workflow

`.github/workflows/session_link_check.yml` is a no-op kept only for the apps that have not yet synced the removal of their `check_session_link.yml` caller (the session check now lives in the description workflow, for PRs of type `llm`). Once every app in `apps.json` has merged its sync PR and no longer has `check_session_link.yml`, delete the workflow, and `OBSOLETE_CALLERS` in `scripts/sync_apps.py` and its test with it.
