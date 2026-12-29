---
name: gpt-automation
description: "Deploy, inspect, and operate gpt-automation (GPT protocol registration, account orchestration, PayCore payment/refund/card platform, multi-region top-up). Read before any deployment or operation task."
---

# gpt-automation

Supports Linux x86_64 (`deploy.sh`) and Windows local/single-machine (`deploy_windows.ps1`, Python 3.12+ x64, no admin/systemd/nginx required). For a Windows local path such as `D:\...`, use the Windows workflow.

Before acting, read the canonical project skill at `skills/gpt-automation/SKILL.md` and `skills/gpt-automation/capabilities.json` in the repository root. Use the JSON CLI:

```bash
python3 skills/gpt-automation/scripts/gptctl.py doctor --json
python3 skills/gpt-automation/scripts/gptctl.py deploy checklist --json
```

Follow its workflow and confirmation rules. Never echo real secrets or commit credentials, `.env`, databases, or logs. Deployment, registration, payment, refund, card operations and destructive API calls require explicit user confirmation.
