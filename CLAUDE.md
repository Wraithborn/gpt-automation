# CLAUDE.md

For any deployment, installation, upgrade, diagnosis, registration, account orchestration, payment, refund, card-platform integration, or multi-region top-up request in this repository:

Deployment target matters: Linux servers use `deploy.sh` (systemd/nginx, `/opt/...`); Windows local paths (e.g. `D:\...`) use `deploy_windows.ps1` (local processes, Python 3.12+ x64, no admin/systemd/nginx needed). Windows local mode is fully supported by `gptctl.py` (`deploy checklist` returns `mode: windows-local`).

**First read and follow `skills/gpt-automation/SKILL.md` and `skills/gpt-automation/capabilities.json`.**

Quick start:

```bash
python3 skills/gpt-automation/scripts/gptctl.py doctor --json
python3 skills/gpt-automation/scripts/gptctl.py deploy checklist --json
```

Then follow the Skill workflow: doctor -> deploy checklist -> ask the human for missing materials -> deploy validate -> deploy plan -> explicit human confirmation -> deploy apply --confirm DEPLOY -> configure payment/refund -> deploy verify.

Never echo real secrets; never commit `.env` / real credentials / databases. Registration, payment, refund, card issuing, destructive API calls and deployment require explicit user confirmation (see `capabilities.json`).
