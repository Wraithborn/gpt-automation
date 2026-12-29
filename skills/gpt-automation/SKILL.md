---
name: gpt-automation
description: "AI 部署、检查、运维和驱动 gpt全流程注册机（GPT 协议注册 + 账号编排 + PayCore 协议支付/退款/卡台 + 多地区充值）。当用户要求部署/安装/升级/诊断本项目，或要求导入邮箱、配置代理、启动注册、查看账号/运行记录、支付/退款/充值/支付资格检测时使用。执行前先读本 Skill，再按流程调用 gptctl（统一 JSON CLI）。"
---

# gpt全流程注册机 · AI 部署与驱动 Skill

本项目是一个仓库、同一套部署，包含四个核心域：

1. **最新 GPT 协议注册**：`register-engine-main/sms_tool`，`protocol + passwordless + 邮箱 OTP`，不需要 SMS 接码
2. **账号编排**：邮箱池/账号池、单次注册、全自动批量、代理池、注册结果、运行记录
3. **GPT 支付 / 退款 / 卡台**：`paycore/` + `support_refund/` + `paycore/app/cardplatform.py`
4. **多地区充值**：`paycore/modules/upgrade`、`business`、`redeem`、`shared`、`codex`

统一调用入口：`python3 skills/gpt-automation/scripts/gptctl.py`（全部输出 JSON，参数可加 `--json`）。

支持两种部署目标（同一仓库，不另建项目）：
- **Linux 服务器**：`deploy.sh` + systemd + nginx（默认 `/opt/...`）
- **Windows 本地/单机**：`deploy_windows.ps1` + `start_windows.ps1` / `stop_windows.ps1`（本机进程，127.0.0.1:8765 / 8787，不需要管理员/systemd/nginx；需要 64 位 Python 3.12+）

> **核心原则：先只读检查 → 向人要材料 → validate → plan → 人工确认 → apply → verify。**
> 绝不在聊天中回显真实密钥，绝不把真实凭据提交 GitHub；支付/退款/开卡等资金或账号操作必须有客户明确指令和确认参数。

---

## 一、自动加载与开始条件

当客户说“部署这个项目”“帮我装一下”“升级/检查/启动注册/查一下账号/退款/充值/配置卡台”等时：

1. 先读 [capabilities.json](capabilities.json) 了解可用命令、风险等级和确认要求；
2. 运行 `doctor --json` 与 `deploy checklist --json`；
3. 若缺材料：按 [references/deploy-inputs.md](references/deploy-inputs.md) 生成一份给客户的清单，让客户自己准备；真实值只写本地 `deploy-inputs.local.env`（模板见 `templates/deploy-inputs.example.env`）或目标服务器 `.env`；
4. 不要猜密钥、不要伪造卡台实现、不要把真实值打印在回复中。

---

## 二、AI 标准部署流程

假设仓库已在本机或目标服务器，工作目录为仓库根目录：

### 1. 体检
```bash
python3 skills/gpt-automation/scripts/gptctl.py doctor --json
```
输出包含 `paths`、`services`、`ports`、`checks`、`missing`。缺失项写清给客户。

### 2. 索取部署材料
```bash
python3 skills/gpt-automation/scripts/gptctl.py deploy checklist --json
```
按返回分组向客户要材料（不要一次贴 JSON，给人类看简洁清单）：

- **所有部署必须**：Linux x86_64 服务器 SSH 凭据（host/port/user/password 或私钥路径；如 AI 已在目标机上则不需要）
- **注册主业务必须**：
  - GPT 注册邮箱池文件（`GPTCONTROL_MAILBOX_FILE`；格式按当前引擎：`email----password----client_id----refresh_token` 或 `email----https://...取件链接`）
  - 注册代理池文件（`GPTCONTROL_PROXY_FILE`，每行 `http://user:pass@host:port` 或 `socks5://user:pass@host:port`）
- **支付/卡台业务必须**：
  - `PAYCORE_API_KEY`（部署后在 paycore 生成并填入面板）
  - 卡台接口文档/凭据，或现成 `CardPlatformClient` 适配器文件；公开仓库的 `paycore/app/cardplatform.py` 只是占位层，**不实现它就不能真实开卡/支付**
  - 多地区充值默认地区/币种（可选）
- **自动退款可选**：`AI_API_KEY`、`REFUND_PROXY_TEMPLATE` 或 `REFUND_PROXY_URL`
- **不要**让客户在聊天里贴真实密钥；引导写入 `deploy-inputs.local.env`（chmod 600，加入 `.gitignore`，不提交）

### 3. 校验材料
```bash
python3 skills/gpt-automation/scripts/gptctl.py deploy validate --inputs deploy-inputs.local.env --json
```
- 只看 `core_ready` / `missing` / `warnings`；输出里密钥是掩码
- 缺项就向客户追加索要，补齐后再继续
- 支付/退款材料可以部署后补齐；core_ready 即可开始部署

### 4. 生成计划并请客户确认
```bash
python3 skills/gpt-automation/scripts/gptctl.py deploy plan --json
```
用人类可读方式总结：会安装什么、是否备份旧目录、是否重启服务、回滚方式。**必须等客户明确确认后才能执行下一步。**

### 5. 执行部署（已确认）
在目标 Linux 服务器上（root / sudo）：
```bash
python3 skills/gpt-automation/scripts/gptctl.py deploy apply --repo-root . --confirm DEPLOY --json
```
实际执行 `bash deploy.sh`：复制 `/opt/outlook-register`、`/opt/register-engine-main`、`/opt/paycore`、`/opt/support_refund`，创建 venv，安装 systemd 服务，配置 nginx 8891 反代。已有 `/opt/<dir>` 会被备份为 `.bak-<timestamp>`。

### 6. 部署后配置
1. 支付后端：确认 `paycore-console` active（127.0.0.1:8787；nginx 8788）。取得/生成 PayCore API Key，在面板 `PayCore 通道 → 通道配置` 填入（Base URL 保持 `http://127.0.0.1:8787/v1`）。
2. 卡台：客户提供文档/凭据后，修改目标服务器 `/opt/paycore/app/cardplatform.py` 实现 `CardPlatformClient`（不要把真实密钥写进 Git）。
3. 退款（可选）：编辑 `/opt/support_refund/.env`（chmod 600）填写 `AI_API_KEY`、`REFUND_PROXY_TEMPLATE` 或 `REFUND_PROXY_URL`。
4. 业务材料：在面板导入邮箱池、代理池；或在客户确认后用 `gptctl api` 调用接口。
5. 验证：
```bash
python3 skills/gpt-automation/scripts/gptctl.py deploy verify --json
```

---

## 三、日常运维与驱动

所有命令在仓库根目录执行，输出 JSON。默认只读命令无需确认；写操作需要对应 `--confirm`。

### 只读检查
```bash
python3 skills/gpt-automation/scripts/gptctl.py status --json
python3 skills/gpt-automation/scripts/gptctl.py runs list --limit 20 --json
python3 skills/gpt-automation/scripts/gptctl.py paycore settings --json
python3 skills/gpt-automation/scripts/gptctl.py paycore balance --json
python3 skills/gpt-automation/scripts/gptctl.py refund accounts --json
python3 skills/gpt-automation/scripts/gptctl.py refund jobs --json
python3 skills/gpt-automation/scripts/gptctl.py qualification presets --json
```
通用只读 API：
```bash
python3 skills/gpt-automation/scripts/gptctl.py api GET /api/stats --json
```

### 注册（需客户明确要求 + 确认参数）
```bash
# 单次 GPT 协议注册
python3 skills/gpt-automation/scripts/gptctl.py register one --email <email> --proxy-pool-file proxies.txt --confirm REGISTER --json

# 全自动批量（options JSON 对应 /api/auto/start 请求体）
python3 skills/gpt-automation/scripts/gptctl.py auto start --options-file auto-options.json --confirm START --json
python3 skills/gpt-automation/scripts/gptctl.py auto status --json
python3 skills/gpt-automation/scripts/gptctl.py auto pause --confirm AUTO --json
python3 skills/gpt-automation/scripts/gptctl.py auto resume --confirm AUTO --json
python3 skills/gpt-automation/scripts/gptctl.py auto stop --confirm AUTO --json
```
**不要自动开始注册**；只有客户明确说“开始注册/启动自动循环”并确认后才执行。

### 支付 / 退款 / 资格 / 多地区充值
只读查询用 `paycore`、`refund accounts/jobs`、`qualification` 等命令。资金/写操作统一用 `api` 或 `refund start`，**必须有客户明确指令**：
```bash
python3 skills/gpt-automation/scripts/gptctl.py api POST /api/refund/start --data-file refund-payload.json --confirm API --json
python3 skills/gpt-automation/scripts/gptctl.py refund start --data-file refund-payload.json --confirm REFUND --json
```
支付/下单/充值/改配置等写接口通过 `gptctl api <METHOD> /api/... --data-file ... --confirm API` 调用，调用前先向客户说明目标、参数、金额/影响。

---

## 四、安全红线

- **绝不回显**：密码、API Key、卡台 appSecret、Cookie、TOTP、邮箱密码、代理账号密码、私钥、支付/退款敏感载荷。只显示缺失/已设置/掩码。
- **绝不提交**：`deploy-inputs.local.env`、`.env`、真实 `cardplatform.py` 凭据、Cookie、数据库、日志。只提交 `.example` 模板。
- **必须确认**：`deploy apply`（DEPLOY）、`register one`（REGISTER）、`auto start`（START）、`auto pause/resume/stop`（AUTO）、非 GET `api`（API）、`refund start`（REFUND）。
- **资金/账号高风险操作**（真实支付、开卡、退款、销卡、兑换、改密码、删除账号、覆盖数据库）只能在客户明确指令后执行，并先展示计划；没有客户明确指令时只做只读检查。
- **先备份再改**：部署/升级前保留数据库和旧 `/opt` 目录备份；不要静默覆盖已有生产数据。
- **不要伪造卡台实现**：`cardplatform.py` 是接口占位，必须由客户提供真实卡台文档/凭据后实现；未配置时明确告诉客户支付/开卡不可用。

---

## 五、参考文件（按需读取，避免一次塞满上下文）

- [references/deploy-inputs.md](references/deploy-inputs.md) — 部署材料清单与填写说明
- [references/operations.md](references/operations.md) — 面板/PayCore API 与命令示例
- [references/troubleshooting.md](references/troubleshooting.md) — 常见部署/运行问题
- [capabilities.json](capabilities.json) — 机器可读能力/风险/确认要求
- [templates/deploy-inputs.example.env](templates/deploy-inputs.example.env) — 部署输入模板（无真实密钥）

---

## 六、Windows 本地模式（客户把项目放到 `D:\...` 时）

当目标路径是 Windows 本地目录（例如 `D:\注册机\九思 gpt注册机`）时，**不要执行 `deploy.sh`**，改走 Windows 模式：

1. 先确认环境：
   ```powershell
   py -3.12 --version   # 或 python --version；需要 64 位 Python 3.12+
   python skills\gpt-automation\scripts\gptctl.py doctor --json
   python skills\gpt-automation\scripts\gptctl.py deploy checklist --json
   ```
   `gptctl` 会自动识别 Windows 并返回 `mode: windows-local`（不需要 SSH 凭据）。
2. 客户把材料写入 `deploy-inputs.local.env` 后：
   ```powershell
   python skills\gpt-automation\scripts\gptctl.py deploy validate --inputs deploy-inputs.local.env --json
   python skills\gpt-automation\scripts\gptctl.py deploy plan --json
   ```
3. 客户明确确认后部署：
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File deploy_windows.ps1 -InstallRoot . -ConfirmDeploy
   # 或统一入口：
   python skills\gpt-automation\scripts\gptctl.py deploy apply --repo-root . --confirm DEPLOY --json
   ```
   脚本会在当前仓库目录创建 `grt-venv`、`outlook-register\.venv`、`paycore\venv`，安装依赖并启动：
   - 面板：`http://127.0.0.1:8765/`
   - PayCore：`http://127.0.0.1:8787/`
4. 停止/重启：
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File stop_windows.ps1 -InstallRoot .
   powershell -NoProfile -ExecutionPolicy Bypass -File start_windows.ps1 -InstallRoot .
   ```
5. 验收：
   ```powershell
   python skills\gpt-automation\scripts\gptctl.py deploy verify --json
   ```
   Windows 模式仍使用同一套 GPT 协议注册、账号编排、PayCore、退款和多地区充值代码；真实凭据只留在本机，不提交仓库。
