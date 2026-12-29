# AGENTS.md — 给 AI 编程代理的仓库入口

本仓库是 **gpt全流程注册机**：最新 GPT 协议注册（`register-engine-main/sms_tool`，protocol + passwordless + 邮箱 OTP，无需 SMS 接码）+ 账号编排 + PayCore 协议支付/退款/卡台 + 多地区充值。

部署目标支持 **Linux x86_64**（`deploy.sh`）和 **Windows 本地/单机**（`deploy_windows.ps1`，Python 3.12+ x64，不需要管理员/systemd/nginx）。如果用户给的是 `D:\...` 这类 Windows 本地路径，走 Windows 模式，不要尝试运行 Linux 的 `deploy.sh`。

## 强制规则：先加载项目 Skill

当用户要求**部署、安装、升级、体检、诊断、导入邮箱/代理、启动 GPT 注册、查看账号/运行记录、支付、退款、卡台对接、多地区充值**等任何本项目的使用或运维任务时：

1. **先读取 `skills/gpt-automation/SKILL.md`**（以及 `skills/gpt-automation/capabilities.json`）再行动；这是本项目的 AI 控制面 Skill。
2. 使用统一 CLI（全部 JSON 输出）：
   ```bash
   python3 skills/gpt-automation/scripts/gptctl.py doctor --json
   python3 skills/gpt-automation/scripts/gptctl.py deploy checklist --json
   ```
3. 按 Skill 标准流程：
   `doctor` → `deploy checklist`（缺材料就让人准备）→ `deploy validate` → `deploy plan` → **用户明确确认** → `deploy apply --confirm DEPLOY` → 配置支付/退款 → `deploy verify`
4. **绝不在回复中回显密码、API Key、卡台 secret、Cookie、TOTP、邮箱/代理密码或私钥；绝不把真实凭据、`.env`、数据库写入 Git。**
5. `register one`、`auto start/pause/resume/stop`、`refund start`、非 GET `api`、`deploy apply` 必须得到客户明确指令并使用对应 `--confirm`；真实支付/退款/开卡等资金操作不得擅自执行。
6. `paycore/app/cardplatform.py` 只是通用占位层；没有客户提供的卡台文档/凭据及适配实现时，明确告知支付/开卡不可用，不要伪造实现。

Skill 入口：`skills/gpt-automation/SKILL.md`
