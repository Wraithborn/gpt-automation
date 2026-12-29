# 部署与配置说明（脱敏可部署版）

## 部署目标

- **Linux x86_64 服务器**：使用 `deploy.sh`（systemd + nginx，默认安装到 `/opt/...`）
- **Windows 10/11 或 Windows Server x64 本地/单机**：使用 `deploy_windows.ps1`（PowerShell，Python 3.12+ x64，在当前仓库目录创建 venv 并启动本机进程，不需要管理员/systemd/nginx；面板 `127.0.0.1:8765`、PayCore `127.0.0.1:8787`）。停止/重启见 `stop_windows.ps1` / `start_windows.ps1`。

本包是可交付部署的**脱敏源码**：包含 gpt全流程注册机、内置协议注册引擎、自动退款执行器，以及协议支付后端源码。所有真实凭据、个人/上游身份信息、卡台厂商实现与名称、代理账号、AI Key、硬编码支付公钥、邮箱/账号数据库和日志均已移除。

## 一、一键部署

环境：Linux x86_64、root、Python 3.11+ 且可用 `venv/ensurepip`（Ubuntu/Debian 需 `python3-venv`，`deploy.sh` 会尝试自动安装）、可访问外网；使用 8891 端口需安装 nginx。

```bash
git clone https://github.com/awesdfr/gpt-automation.git
cd gpt-automation
sudo bash deploy.sh
```

`deploy.sh` 会：
1. 把 `outlook-register/`、`support_refund/`、`register-engine-main/`、`paycore/` 复制到 `/opt/`（已有目录自动加时间戳备份）；
2. 创建 `/opt/grt-venv` 并安装注册引擎依赖，初始化默认配置（如缺失）；
3. 创建 `/opt/outlook-register/.venv` 并安装面板依赖；
4. 生成 `/opt/support_refund/.env`（权限 600）模板；
5. 创建 `/opt/paycore/venv`、安装 `paycore/requirements.txt`，启动 `paycore-console.service`（127.0.0.1:8787）；
6. 安装并启动 `outlook-register.service`（127.0.0.1:8765）；
7. 如已安装 nginx，写入 8891 反代配置并重载。

## 二、目录说明

- `outlook-register/`：gpt全流程注册机完整源码（FastAPI + Vue3；含已构建 `webui/static`）
  - `webui/registrar.py` 注册调度；`webui/grt_engine.py` 将 `icloud_relay` / `outlook` 邮箱注册转交内置引擎
  - `webui/refund_api.py` 自动退款接口（`/api/refund/*`）
  - `webui/paycore.py`、`paycore_api.py`、`paycore_keys.py` 对接本机协议支付后端
- `paycore/`：协议支付后端源码（FastAPI，默认 127.0.0.1:8787）
  - `app/cardplatform.py`：**通用卡台适配层占位**，不含任何具体卡台实现或凭据
  - `app/api_v1.py`：OpenAPI v1；`app/server.py`、`scheduler.py`、`db.py`：任务调度与控制台
  - `modules/shared/`、`modules/redeem_processor/`、`modules/codex/`、`modules/upgrade/`、`modules/business/`：协议支付代码
  - 不含 `data/`、`venv/`、`logs/`、`modules/config/` 运行配置
- `support_refund/`：自动退款执行器（`.env.example` 为配置模板）
- `register-engine-main/`：内置 `sms_tool v2026.12.24` 注册协议引擎源码（含 Linux `libsentinel_vm.so`）
- `deploy.sh`、`deploy/`：一键安装脚本与 systemd/nginx 模板
- 可选网关服务模板：`deploy/paycore-gw-ca.service`、`deploy/paycore-gw-jp.service`、`deploy/paycore-tempmail.service`，对应工具在 `paycore/tools/socks5_gateway.py`、`paycore/tools/tempmail_bridge.py`；配置参考 `paycore/config/gateway.env.example`（需自行填写上游代理地址，不能直接使用示例占位值）

> 核心范围：最新 GPT 协议注册（`register-engine-main/sms_tool`，protocol + passwordless + 邮箱 OTP，无需 SMS 接码）、账号编排、GPT 协议支付/退款/卡台对接、多地区充值。旧的 Dango `auth_flow`、短信接码、Roxy 浏览器注册、换绑邮箱池、旧 MoMo 接口等非核心代码已从主项目移除。

## 三、注册协议调用链

```
面板「单次注册 / 全自动批量」
  -> outlook-register/webui/registrar.py start_registration()
  -> outlook-register/webui/grt_engine.py start_registration()
  -> /opt/grt-venv/bin/python -u -m sms_tool
       --count 1 --workers 1
       --registration-driver protocol
       --registration-mode passwordless
       --mailbox-file <临时邮箱文件>
       --output-dir runtime
       --proxy <面板代理>
```
- 成功：从 `/opt/register-engine-main/runtime/accounts.sqlite3` 读取凭证，回写面板 `registered` 表，邮箱池标记 done。
- 失败：面板 runs 表记录 failed 与原因；邮箱池标记 failed。

## 四、首次使用步骤

1. `sudo bash deploy.sh`，确认 `outlook-register` 与 `paycore-console` 服务都是 active；访问 `http://服务器IP:8891/`。
2. 编辑 `/opt/support_refund/.env`：按 `.env.example` 填写自己的 AI Key、住宅代理（用于自动退款）。
3. 打开面板「导入邮箱」导入自己的 Outlook 四件套或 iCloud 取件链接。
4. 打开「代理池」粘贴自己的住宅代理（每行一条）。
5. 「单次注册」或「全自动批量」发起注册；结果写入「注册结果」页。
6. 自动退款在 `PayCore 通道` 页的「自动退款」tab。

## 五、卡台适配（仅使用支付/开卡功能时需要）

- 本包**不含任何具体卡台厂商实现、协议或账号**；`paycore/app/cardplatform.py` 只提供 `CardPlatformClient` 占位接口。
- 部署者打开 `/opt/paycore/app/cardplatform.py`，参考文件顶部返回结构说明，实现自己卡台的 `create_card` / `cancel_card` / `query_card` / `account_balance` / `card_list` / `card_balance` / `increase_limit` / `trade_info` 等方法即可。
- 未实现前调用相关接口返回 `CARD_PLATFORM_NOT_CONFIGURED`，属预期行为；Outlook 注册和自动退款不依赖卡台适配。
- 支付后端控制台监听 `127.0.0.1:8787`；在控制台设置项 `api_v1_keys` 生成 API Key，然后在面板「PayCore 通道 → 通道配置」填 `http://127.0.0.1:8787/v1` 与该 Key。

## 六、脱敏清单

- 具体卡台适配实现（含双签/厂商接口/域名）整体移除，仅保留通用占位接口与通用配置项 `card_base_url` / `card_app_key` / `card_app_secret`（环境变量 `CARD_BASE_URL` / `CARD_APP_KEY` / `CARD_APP_SECRET`，默认空）。
- 代理账号/供应商配置：源码中代理相关默认账号、令牌、网关配置全部置空；运行时配置目录未打包。
- AI Key：`support_refund/.env` 未打包；Key 仅从 `.env` 读取（见 `.env.example`）。
- 硬编码支付公钥已全部移除，改为环境变量 `STRIPE_PUBLISHABLE_KEY`（注册引擎侧支持 `PP_STRIPE_PUBLISHABLE_KEY`）。
- 个人姓名/账单地址已清空，改为 `BILL_NAME` / `BILL_LINE1` / `BILL_CITY` / `BILL_STATE` / `BILL_POSTAL_CODE` / `BILL_COUNTRY` 环境变量。
- 任何上游仓库地址、作者/账号名称、个人邮箱、内部任务号、历史出口 IP、真实代理账号、Cookie/会话/数据库/日志均不在包内。
- 未打包 `tests/`、`docs/`、`.github/`、临时工具脚本、维护脚本、桌面端、原生构建工程及运行配置目录。

## 七、常见问题

- 注册失败提示未配置代理/代理不可用：检查面板「代理池」及网络出口。
- `CARD_PLATFORM_NOT_CONFIGURED`：尚未对接自己的卡台，请实现 `/opt/paycore/app/cardplatform.py` 的 `CardPlatformClient`。
- 自动退款提示未配置代理：检查 `/opt/support_refund/.env`。
- 日志：`journalctl -u outlook-register -n 100 --no-pager`、`journalctl -u paycore-console -n 100 --no-pager` 或 `/opt/outlook-register/logs/webui.*.log`。
