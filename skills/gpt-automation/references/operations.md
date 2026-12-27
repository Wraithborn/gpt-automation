# 日常驱动与 API 参考

所有命令从仓库根目录运行：`python3 skills/gpt-automation/scripts/gptctl.py <command> --json`。

## 只读

```bash
gptctl doctor
gptctl status
gptctl deploy checklist
gptctl deploy plan
gptctl deploy verify
gptctl runs list --limit 20
gptctl paycore settings
gptctl paycore plans
gptctl paycore balance
gptctl paycore accounts
gptctl paycore proxies
gptctl paycore catalog
gptctl paycore orders
gptctl paycore keys
gptctl refund accounts
gptctl refund jobs
gptctl qualification presets
gptctl qualification asn-policy
gptctl qualification accounts
gptctl qualification proxies
gptctl qualification batch
```

## 注册 / 账号编排（客户明确要求后）

```bash
# 启动单次 GPT 协议注册；proxy_pool_file 每行一条代理
gptctl register one --email user@example.com --proxy-pool-file proxies.txt --otp-timeout 180 --confirm REGISTER

# 自动批量：auto-options.json 结构对应面板 /api/auto/start
# 例如 {"proxy_pool":"http://user:pass@host:port","concurrency":2,"target_count":5,"want_2fa":true}
gptctl auto start --options-file auto-options.json --confirm START
gptctl auto status
gptctl auto pause --confirm AUTO
gptctl auto resume --confirm AUTO
gptctl auto stop --confirm AUTO
```

- `register one` 成功返回 `run_id`、`email`；用 `gptctl runs list` 或 `gptctl api GET /api/runs` 查结果。
- 面板进程内 SSE `/api/runs/{run_id}/stream` 给前端实时日志；AI 优先读结构化 runs 列表，避免长时间挂流。

## 通用面板 API

```bash
gptctl api GET /api/stats
gptctl api GET /api/accounts
gptctl api GET /api/registered
gptctl api GET /api/refund/accounts
gptctl api GET /api/auto/status

# 写操作：必须 --confirm API，且先得到客户明确授权
gptctl api POST /api/import --data '{"text":"user@example.com----pass----clientid----rt","kind":"outlook"}' --confirm API
gptctl api POST /api/register --data-file register.json --confirm API
gptctl api POST /api/refund/start --data-file refund.json --confirm API
gptctl api POST /api/paycore/orders --data-file order.json --confirm API
```

API 基地址默认自动选择 `http://127.0.0.1:8891`（回退 8765）；可用 `--base` 或环境变量 `GPTCONTROL_PANEL_URL` 指定。

## 支付 / 退款 / 资格 / 多地区充值

- 只读：`paycore ...`、`refund accounts/jobs`、`qualification ...`
- 真实资金/账号写操作：只能通过 `gptctl api POST/PATCH/DELETE ... --confirm API` 或 `gptctl refund start ... --confirm REFUND`，并且**必须有客户明确指令**。调用前先展示目标接口、关键参数（金额/账号/地区）和影响。
- `gptctl paycore settings` 返回面板保存的 PayCore 通道配置（Key 为掩码）。
- 多地区充值和升级类接口由 `paycore` 后端提供，面板代理路径为 `/api/paycore/...`；通过 `gptctl api` 调用。

## 服务与路径

| 组件 | 默认路径（公开部署） | 服务 | 默认监听 |
|---|---|---|---|
| 注册面板 | `/opt/outlook-register` | `outlook-register.service` | 127.0.0.1:8765，nginx 8891 |
| GPT 注册引擎 | `/opt/register-engine-main` | 子进程 `sms_tool`（由面板启动） | 无固定端口 |
| 协议支付后端 | `/opt/paycore` | `paycore-console.service` | 127.0.0.1:8787，nginx 8788（如配置） |
| 自动退款 | `/opt/support_refund` | 面板内任务子进程 | 无 |

实际服务器如使用不同目录/服务名，用环境变量 `GPTCONTROL_*_ROOT` 配置；`gptctl doctor` 会回退识别 `/opt/GPT-Register-Tool-main`、`/opt/gptpay`、`gptpay-console`。
