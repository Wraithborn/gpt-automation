# 常见排查

## 1. `doctor` 报源码路径缺失

- 公开部署路径：`/opt/outlook-register`、`/opt/register-engine-main`、`/opt/paycore`、`/opt/support_refund`
- 若在旧式/Live 部署：设置环境变量，例如：
  - `GPTCONTROL_ENGINE_ROOT=/opt/GPT-Register-Tool-main`
  - `GPTCONTROL_PAYCORE_ROOT=/opt/gptpay`
- 或先执行 `deploy apply --repo-root . --confirm DEPLOY` 完成安装。

## 2. 面板 HTTP 不可达

- `systemctl status outlook-register --no-pager`
- `journalctl -u outlook-register -n 80 --no-pager`
- 检查端口：`ss -lntp | grep -E '8765|8891'`
- nginx 反代：`nginx -t`、`systemctl reload nginx`
- 若 nginx 未装，可直接访问 `http://127.0.0.1:8765`，并设置 `GPTCONTROL_PANEL_URL=http://127.0.0.1:8765`

## 3. PayCore 控制台 8788/8787 不通

- `systemctl status paycore-console --no-pager`（或旧名 `gptpay-console`）
- `journalctl -u paycore-console -n 80 --no-pager`
- `gptctl paycore settings` 查看面板中保存的 Base URL 与 configured 状态
- 面板默认调用 `http://127.0.0.1:8787/v1`；首次需在 PayCore 生成 API Key 并填入面板
- 支付/开卡失败提示 `CARD_PLATFORM_NOT_CONFIGURED`：公开仓库的 `cardplatform.py` 只是占位，需要客户提供卡台文档/凭据并实现适配器

## 4. 注册启动返回 400/422

- “纯协议注册必须走代理池”：先在面板「代理池」填写可用代理，或通过 `register one --proxy-pool-file` / `auto-options.json` 提供
- `driver` 只接受 `protocol`；Roxy 浏览器注册已移除
- 邮箱来源只支持当前 GPT 协议引擎的 `outlook` / `icloud_relay`；其他旧 provider 已移除
- 检查邮箱池是否有 `available` 账号：`gptctl status` / `gptctl api GET /api/stats`

## 5. 自动退款提示代理/Cloudflare

- 编辑 `/opt/support_refund/.env`：配置 `AI_API_KEY` 与 `REFUND_PROXY_TEMPLATE`（或 `REFUND_PROXY_URL`），`chmod 600`
- `REFUND_PROXY_TEMPLATE` 含 `%s` 会替换随机会话 ID
- 未配置住宅代理时不要反复重试；先让客户提供可用住宅代理

## 6. 升级/重装会覆盖数据吗？

- `deploy.sh` 对已有 `/opt/<dir>` 会先重命名为 `.bak-<时间戳>`，再复制新源码
- 新复制源码里的 `data/`、`webui/*.db` 可能与旧数据不同；生产升级前必须另行备份数据库并确认是否恢复旧数据
- 不要直接删除 `.bak-*`；确认新服务正常后再清理

## 7. 成功标准

- `gptctl doctor` 返回 `ok:true`
- `gptctl status`：`outlook-register` active、nginx active、`/api/health` & `/api/stats` 200、PayCore 控制台可达
- `gptctl deploy verify` 返回 `ok:true`
- 注册/支付/退款业务按客户确认后的命令执行，不自动消费额度或资金
