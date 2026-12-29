# 部署材料清单（给客户 / 人工准备）

> 真实凭据只放本地 `deploy-inputs.local.env`（建议 `chmod 600`，已在 `.gitignore` 示例之外忽略）或目标服务器 `/etc`、`.env`。不要把真实值发到聊天或提交 Git。

## 1. 所有部署必须

> Windows 本地模式：不需要 SSH/root/systemd/nginx；需要 64 位 Python 3.12+，其余业务材料相同。运行 `gptctl deploy checklist` 会自动按当前系统返回 Windows 或 Linux 清单；Windows 输入模板见 `templates/deploy-inputs-windows.example.env`。

| 项 | 输入变量 | 说明 |
|---|---|---|
| 服务器 SSH | `DEPLOY_HOST`、`DEPLOY_PORT`（默认 22）、`DEPLOY_USER`（默认 root）、`DEPLOY_PASSWORD` 或 `DEPLOY_KEY_PATH` | AI 远程登录执行部署；若 AI 已在目标机本地执行可省略 |
| 系统 | — | Linux x86_64（Ubuntu 22.04/24.04 推荐），root 或 sudo，Python >= 3.11，建议 >=2 vCPU / 4GB RAM / 20GB 可用磁盘 |
| 源码 | — | 本 `gpt-automation` 仓库或压缩包 |
| 端口 | — | 面板 8891 → 127.0.0.1:8765；PayCore 控制台 8788 → 127.0.0.1:8787（按客户需要放行）。域名/TLS 可选 |

## 2. GPT 注册主业务必须（无需 SMS 接码）

| 项 | 输入变量 | 格式 |
|---|---|---|
| 注册邮箱池 | `GPTCONTROL_MAILBOX_FILE` | 每行一个：`email----password----client_id----refresh_token` 或 `email----https://有效取件链接`（以最新协议引擎实际支持的邮箱来源为准） |
| 注册代理池 | `GPTCONTROL_PROXY_FILE` | 每行 `http://user:pass@host:port` 或 `socks5://user:pass@host:port`；协议注册必须走代理池，不能空 |

材料准备后由 AI 导入面板邮箱池/代理池（`gptctl api POST ... --confirm API` 或引导客户在面板操作）。

## 3. GPT 支付 / 退款 / 卡台业务

| 项 | 输入变量 | 说明 |
|---|---|---|
| PayCore API Key | `PAYCORE_API_KEY` | 部署后在 PayCore 控制台生成/查看，填入面板 `PayCore 通道 → 通道配置`（Base URL 默认 `http://127.0.0.1:8787/v1`） |
| 卡台适配器 | `CARDPLATFORM_ADAPTER_PATH` 或 `CARDPLATFORM_IMPLEMENTED=true` + 凭据字段 | **公开仓库 `paycore/app/cardplatform.py` 只是接口占位，不含任何具体卡台实现**。客户需提供卡台接口文档/账号凭据，由部署 AI/开发按 `CardPlatformClient` 实现（或提供现成适配器文件）。没有适配器时支付/开卡不可用 |
| 卡台凭据字段 | `CARDPLATFORM_BASE_URL`、`CARDPLATFORM_APP_KEY`、`CARDPLATFORM_APP_SECRET` | 字段名以你的适配器实现为准；不要在回复或 Git 中回显 |
| 多地区充值 | 可选：默认地区/币种/支付方式 | `paycore/modules/upgrade`、`business`、`redeem`、`shared`、`codex` 已包含；按客户目标地区配置 |

## 4. 自动退款（可选）

| 项 | 输入变量 | 说明 |
|---|---|---|
| AI API Key | `AI_API_KEY` | 写入 `/opt/support_refund/.env`，用于退款对话回复；留空回退内置规则回复 |
| 退款住宅代理 | `REFUND_PROXY_TEMPLATE` 或 `REFUND_PROXY_URL` | help.openai.com OAuth / ChatKit 使用；机房直连会 Cloudflare 403。模板含 `%s` 时替换为随机会话 ID |

## 5. 模板文件

复制 `templates/deploy-inputs.example.env` 为 `deploy-inputs.local.env` 填写；也可用 JSON 格式（`deploy validate` 支持 `.env` 键值或 JSON）。

客户给 AI 的最小问法：

> “按仓库里的 gpt-automation Skill 部署，先运行 doctor 和 deploy checklist，把缺的材料列给我。”

AI 流程：`doctor` → `deploy checklist` → 让人补材料 → `deploy validate` → `deploy plan` → 客户确认 → `deploy apply --confirm DEPLOY` → 配置支付/退款/导入材料 → `deploy verify`。
