#!/usr/bin/env bash
# Netlify "ignore" step: exit 0 = skip this build, exit 1 = build.
# Seb, 15 Dec 2026: every production deploy costs 15 Netlify credits, so a git
# push no longer deploys. Deploys come from the "scheduled-deploy" build hook,
# started by europeanpurpose/scripts/netlify/deploy_check.py (launchd every two
# hours, or right away: python3 scripts/netlify/deploy_check.py <site>). Netlify
# never cancels build-hook builds, so this only stops push (and API) builds.
if [ -n "${INCOMING_HOOK_TITLE:-}" ]; then exit 1; fi
echo "git push: no deploy; deploy_check.py deploys through the scheduled-deploy hook"
exit 0
