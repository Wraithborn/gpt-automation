---
name: gpt-automation
description: "Deploy, inspect, and operate gpt-automation (GPT protocol registration, account orchestration, PayCore payment/refund/card platform, multi-region top-up). Read before any deployment or operation task."
---

# gpt-automation

Before acting, read the canonical project skill at `skills/gpt-automation/SKILL.md` and `skills/gpt-automation/capabilities.json` in the repository root. Use the JSON CLI:

```bash
python3 skills/gpt-automation/scripts/gptctl.py doctor --json
python3 skills/gpt-automation/scripts/gptctl.py deploy checklist --json
```

Follow its workflow and confirmation rules. Never echo real secrets or commit credentials, `.env`, databases, or logs. Deployment, registration, payment, refund, card operations and destructive API calls require explicit user confirmation.
