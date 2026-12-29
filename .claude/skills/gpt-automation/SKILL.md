---
name: gpt-automation
description: "部署、体检、运维和驱动 gpt全流程注册机：GPT 协议注册、账号编排、PayCore 协议支付/退款/卡台、多地区充值。部署或操作本项目前先加载。"
---

# gpt-automation（Claude Code 自动发现入口）

支持 Linux x86_64（`deploy.sh`）与 Windows 本地/单机（`deploy_windows.ps1`，Python 3.12+ x64，不需要管理员/systemd/nginx）。目标为 `D:\...` 等 Windows 本地路径时走 Windows 模式。

请先阅读仓库根目录的 `skills/gpt-automation/SKILL.md` 与 `skills/gpt-automation/capabilities.json`，并严格按其中的标准流程调用：

```bash
python3 skills/gpt-automation/scripts/gptctl.py doctor --json
python3 skills/gpt-automation/scripts/gptctl.py deploy checklist --json
```

绝不在回复中回显真实密钥；部署、注册、支付、退款、卡台、删除类操作必须遵守 `capabilities.json` 的风险等级与 `--confirm` 规则，并取得客户明确确认。
