#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gptctl — gpt全流程注册机 AI 控制面 CLI（Python 标准库，无第三方依赖）。

设计目标：
- 给 AI / Skill 一个稳定、结构化、可审计的调用入口；
- 所有命令输出 JSON；只读命令可直接执行，写/资金/删除类动作要求显式 --confirm；
- 默认不回显密钥；部署前先 doctor / deploy checklist / deploy validate / deploy plan。

环境变量：
  GPTCONTROL_PANEL_URL   面板地址，默认自动探测 http://127.0.0.1:8891 或 :8765
  GPTCONTROL_PAYCORE_URL 支付控制台，默认 http://127.0.0.1:8788 或 :8787
  GPTCONTROL_PANEL_ROOT  面板目录，默认 /opt/outlook-register
  GPTCONTROL_ENGINE_ROOT 注册引擎目录，默认 /opt/register-engine-main（回退 /opt/GPT-Register-Tool-main）
  GPTCONTROL_PAYCORE_ROOT 协议支付目录，默认 /opt/paycore（回退 /opt/gptpay）
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VERSION = "1.0.0"
REPO_ROOT = Path(__file__).resolve().parents[3]
SKILL_DIR = Path(__file__).resolve().parents[1]
IS_WINDOWS = os.name == "nt" or platform.system().lower() == "windows"


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def emit(obj, code: int = 0) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))
    raise SystemExit(code)


def fail(message: str, code: int = 1, **extra) -> None:
    emit({"ok": False, "error": message, **extra}, code)


def mask(value) -> str:
    s = str(value or "")
    if not s:
        return ""
    return "*** set(len=%d) ***" % len(s)


def read_json_file(path: str):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def parse_inputs(path: str) -> dict:
    p = Path(path)
    if not p.is_file():
        fail("inputs 文件不存在: %s" % path)
    text = p.read_text(encoding="utf-8-sig")
    if p.suffix.lower() == ".json" or text.lstrip().startswith("{"):
        try:
            data = json.loads(text)
        except Exception as exc:
            fail("inputs JSON 解析失败: %s" % exc)
        if not isinstance(data, dict):
            fail("inputs 顶层必须是 JSON object")
        return data
    data = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        data[k] = v
    return data


def find_first(paths) -> Path | None:
    for p in paths:
        if p and Path(p).exists():
            return Path(p)
    return None


def detect_dirs() -> dict:
    panel = find_first([env("GPTCONTROL_PANEL_ROOT"), "/opt/outlook-register", str(REPO_ROOT / "outlook-register")])
    engine = find_first([
        env("GPTCONTROL_ENGINE_ROOT"), "/opt/register-engine-main", "/opt/GPT-Register-Tool-main",
        str(REPO_ROOT / "register-engine-main"),
    ])
    paycore = find_first([
        env("GPTCONTROL_PAYCORE_ROOT"), "/opt/paycore", "/opt/gptpay", str(REPO_ROOT / "paycore"),
    ])
    refund = find_first([env("GPTCONTROL_REFUND_ROOT"), "/opt/support_refund", str(REPO_ROOT / "support_refund")])
    return {
        "panel": str(panel) if panel else "",
        "engine": str(engine) if engine else "",
        "paycore": str(paycore) if paycore else "",
        "support_refund": str(refund) if refund else "",
    }


def service_state(name: str) -> str:
    if not shutil.which("systemctl"):
        return "unknown(no-systemctl)"
    try:
        r = subprocess.run(["systemctl", "is-active", name], capture_output=True, text=True, timeout=5)
        return (r.stdout or r.stderr).strip() or "unknown"
    except Exception as exc:
        return "unknown(%s)" % type(exc).__name__


def port_open(host: str, port: int, timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def http_request(method: str, url: str, payload=None, timeout: float = 10.0, max_chars: int = 30000) -> dict:
    headers = {"Accept": "application/json", "User-Agent": "gptctl/%s" % VERSION}
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(max_chars + 1)
            text = raw.decode("utf-8", errors="replace")
            try:
                body = json.loads(text)
            except Exception:
                body = {"text": text[:max_chars]}
            return {"ok": True, "status": resp.status, "body": body}
    except urllib.error.HTTPError as exc:
        raw = exc.read(max_chars).decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except Exception:
            body = {"text": raw[:max_chars]}
        return {"ok": False, "status": exc.code, "body": body}
    except Exception as exc:
        return {"ok": False, "status": 0, "error": "%s: %s" % (type(exc).__name__, exc)}


def candidate_panel_urls():
    env_url = env("GPTCONTROL_PANEL_URL")
    if env_url:
        return [env_url.rstrip("/")]
    return ["http://127.0.0.1:8891", "http://127.0.0.1:8765"]


def pick_panel_base() -> str:
    for base in candidate_panel_urls():
        r = http_request("GET", base + "/api/ready", timeout=1.5)
        if r.get("ok"):
            return base
    return candidate_panel_urls()[0]


def pick_paycore_base() -> str:
    env_url = env("GPTCONTROL_PAYCORE_URL")
    if env_url:
        return env_url.rstrip("/")
    for base in ("http://127.0.0.1:8788", "http://127.0.0.1:8787"):
        host_port = urllib.parse.urlparse(base)
        if port_open(host_port.hostname or "127.0.0.1", host_port.port or 80):
            return base
    return "http://127.0.0.1:8788"


def check_item(name: str, ok: bool, detail: str = "", level: str = "required") -> dict:
    return {"name": name, "ok": bool(ok), "level": level, "detail": detail}


def build_doctor() -> dict:
    dirs = detect_dirs()
    checks = []
    panel = dirs["panel"]
    engine = dirs["engine"]
    paycore = dirs["paycore"]
    refund = dirs["support_refund"]

    checks.append(check_item("panel_source", bool(panel) and (Path(panel) / "webui" / "app.py").is_file(), panel or "未找到 /opt/outlook-register"))
    checks.append(check_item("gpt_engine_source", bool(panel) and (Path(panel) / "webui" / "grt_engine.py").is_file(), ""))
    checks.append(check_item("register_engine_source", bool(engine) and (Path(engine) / "sms_tool").is_dir(), engine or "未找到 register-engine-main"))
    checks.append(check_item("register_engine_protocol", bool(engine) and (Path(engine) / "sms_tool" / "registration" / "orchestrator.py").is_file(), "包含最新 GPT protocol/passwordless 注册引擎"))
    checks.append(check_item("paycore_source", bool(paycore) and (Path(paycore) / "app" / "server.py").is_file(), paycore or "未找到 paycore"))
    checks.append(check_item("refund_source", bool(refund) and (Path(refund) / "refund_agent.py").is_file(), refund or "未找到 support_refund"))
    checks.append(check_item("python>=3.12" if IS_WINDOWS else "python>=3.11", sys.version_info >= ((3, 12) if IS_WINDOWS else (3, 11)), platform.python_version()))

    svc = {
        "outlook-register": service_state("outlook-register"),
        "paycore-console": service_state("paycore-console") if shutil.which("systemctl") and service_state("paycore-console") != "inactive" else service_state("gptpay-console"),
        "nginx": service_state("nginx"),
    }
    ports = {"8765": port_open("127.0.0.1", 8765), "8787": port_open("127.0.0.1", 8787), "8891": port_open("127.0.0.1", 8891), "8788": port_open("127.0.0.1", 8788)}

    panel_base = pick_panel_base()
    health = http_request("GET", panel_base + "/api/health", timeout=3)
    stats = http_request("GET", panel_base + "/api/stats", timeout=3)
    checks.append(check_item("panel_http", bool(health.get("ok")), "%s -> HTTP %s" % (panel_base, health.get("status"))))
    checks.append(check_item("panel_stats", bool(stats.get("ok")), json.dumps(stats.get("body", {}), ensure_ascii=False)[:400]))

    missing = [c["name"] for c in checks if c["level"] == "required" and not c["ok"]]
    return {
        "ok": not missing,
        "tool": "gptctl",
        "version": VERSION,
        "project": "gpt全流程注册机",
        "platform": {"system": platform.system(), "release": platform.release(), "machine": platform.machine(), "python": platform.python_version()},
        "paths": dirs,
        "services": svc,
        "ports": ports,
        "checks": checks,
        "missing": missing,
        "next": "运行 deploy checklist 查看部署材料清单；如已部署，运行 status 查看业务摘要。",
    }


def build_status() -> dict:
    base = pick_panel_base()
    out = {"ok": True, "tool": "gptctl", "version": VERSION, "panel_base": base, "services": {}, "paycore": {}}
    out["services"] = {s: service_state(s) for s in ("outlook-register", "nginx")}
    pc_state = service_state("paycore-console")
    if shutil.which("systemctl") and pc_state in ("inactive", "unknown"):
        alt = service_state("gptpay-console")
        if alt != "unknown":
            pc_state = alt
    out["services"]["paycore-console"] = pc_state
    h = http_request("GET", base + "/api/health", timeout=4)
    out["panel"] = {"ok": bool(h.get("ok")), "status": h.get("status"), "body": h.get("body")}
    s = http_request("GET", base + "/api/stats", timeout=4)
    out["stats"] = s.get("body") if s.get("ok") else {"error": s.get("error") or s.get("body")}
    a = http_request("GET", base + "/api/auto/status", timeout=4)
    if a.get("ok"):
        body = a.get("body") or {}
        out["auto"] = {k: body.get(k) for k in ("state", "running", "paused", "concurrency", "requested_concurrency", "effective_concurrency", "target_count", "registered_ok", "registered_fail") if k in body}
    ps = _api_call("GET", "/api/paycore/settings", base=base, timeout=4)
    if ps.get("ok"):
        cfg = (ps.get("body") or {}).get("config") or {}
        out["paycore"]["panel_settings"] = {k: cfg.get(k) for k in ("configured", "api_key_masked", "base_url") if k in cfg}
    pc_base = pick_paycore_base()
    p = http_request("GET", pc_base + "/", timeout=3)
    out["paycore"]["console"] = {"base": pc_base, "reachable": bool(p.get("ok")), "status": p.get("status")}
    out["paycore"]["ports"] = {"8787": port_open("127.0.0.1", 8787), "8788": port_open("127.0.0.1", 8788)}
    return out


def _deploy_checklist_base() -> dict:
    return {
        "ok": True,
        "project": "gpt全流程注册机",
        "core_scope": [
            "最新 GPT 协议注册：register-engine-main/sms_tool，protocol + passwordless + 邮箱 OTP，无需 SMS 接码",
            "账号编排：邮箱池/账号池、单次注册、全自动循环、代理池、注册结果、运行日志",
            "GPT 协议支付 / 退款 / 卡台对接：paycore + support_refund + cardplatform 适配层",
            "多地区充值：paycore modules upgrade / business / redeem / shared / codex",
        ],
        "prerequisites": [
            {"id": "server", "title": "Linux x86_64 服务器", "detail": "建议 Ubuntu 22.04/24.04 或同等级发行版，root 或可 sudo；建议 >=2 vCPU / 4GB RAM / 20GB 可用磁盘"},
            {"id": "python", "title": "Python >= 3.11 + venv/ensurepip", "detail": "deploy.sh 使用 python3 创建 /opt/grt-venv、/opt/outlook-register/.venv、/opt/paycore/venv；可用 PYTHON_BIN 指定；Ubuntu/Debian 最小系统需 python3-venv（deploy.sh 会尝试自动 apt 安装）"},
            {"id": "network", "title": "公网端口", "detail": "面板默认 8891 -> 127.0.0.1:8765；支付控制台 8788 -> 127.0.0.1:8787（按需要放行）；如需域名 TLS 自备域名/证书"},
            {"id": "os_packages", "title": "基础工具", "detail": "bash、curl、tar、git（可选）；nginx（反向代理 8891/8788，可选但建议）"},
        ],
        "required_for_all": [
            {"id": "server_ssh", "title": "服务器 SSH 凭据", "fields": ["DEPLOY_HOST", "DEPLOY_PORT(默认22)", "DEPLOY_USER(默认root)", "DEPLOY_PASSWORD 或 DEPLOY_KEY_PATH"], "secret": True, "why": "AI 通过 SSH 登录服务器执行部署；如果 AI 已在目标服务器上执行，可不需要"},
            {"id": "repo", "title": "本仓库源码", "fields": ["gpt-automation 仓库或压缩包"], "secret": False, "why": "包含面板源码、最新 GPT 协议注册引擎、paycore、support_refund、部署脚本"},
        ],
        "required_for_registration": [
            {"id": "mailboxes", "title": "GPT 注册邮箱池", "fields": ["GPTCONTROL_MAILBOX_FILE", "文本文件一行一个邮箱：email----password----client_id----refresh_token 或 email----https://有效取件链接（以当前最新协议引擎支持的邮箱来源为准）"], "secret": True, "why": "GPT 协议注册 passwordless 流程用邮箱接收验证码，不需要 SMS 接码"},
            {"id": "registration_proxies", "title": "注册代理池", "fields": ["GPTCONTROL_PROXY_FILE", "每行一个代理：http://user:pass@host:port 或 socks5://user:pass@host:port"], "secret": True, "why": "协议注册必须走代理池；未配置时代理/注册接口会拒绝启动"},
        ],
        "required_for_payment": [
            {"id": "paycore_api_key", "title": "PayCore API Key", "fields": ["PAYCORE_API_KEY"], "secret": True, "why": "面板 PayCore 通道调用本机协议支付后端使用；部署后在 paycore 控制台生成/查看并填入面板"},
            {"id": "cardplatform_adapter", "title": "卡台适配实现与凭据（公开仓库不含具体卡台实现）", "fields": ["客户卡台接口文档（或已有的 CardPlatformClient 实现文件）", "CARDPLATFORM_BASE_URL", "CARDPLATFORM_APP_KEY", "CARDPLATFORM_APP_SECRET（字段名按实际卡台适配器约定）"], "secret": True, "why": "paycore/app/cardplatform.py 只是通用占位层；要实际开卡/支付/退款，必须由客户提供卡台文档与凭据，按接口实现 CardPlatformClient 或提供现成适配器"},
            {"id": "payment_regions", "title": "多地区充值配置", "fields": ["默认地区/币种/支付方式（可选）"], "secret": False, "why": "多地区充值/升级链路在 paycore/modules/upgrade、business、redeem、shared、codex 中；按目标地区配置"},
        ],
        "required_for_refund": [
            {"id": "refund_ai_key", "title": "自动退款 AI API Key", "fields": ["AI_API_KEY"], "secret": True, "why": "写入 /opt/support_refund/.env，供退款对话回复；未提供则退回内置规则回复"},
            {"id": "refund_proxy", "title": "自动退款住宅代理", "fields": ["REFUND_PROXY_TEMPLATE 或 REFUND_PROXY_URL"], "secret": True, "why": "help.openai.com OAuth / ChatKit 对话使用；机房 IP 直连会被 Cloudflare 403"},
        ],
        "optional": [
            {"id": "domain_tls", "title": "域名 / TLS 证书", "why": "可选，用于正式 HTTPS 入口；部署脚本默认 nginx 8891/8788 明文反代"},
            {"id": "backup", "title": "旧数据备份", "why": "升级已有部署时建议先备份 /opt/outlook-register/webui/*.db、/opt/paycore/data/gptpay.db、/opt/register-engine-main/runtime"},
        ],
        "inputs_template": "skills/gpt-automation/templates/deploy-inputs.example.env",
        "secret_policy": "真实凭据只放本地输入文件/目标服务器 .env/环境变量，绝不提交 GitHub、绝不在回复中回显；validate 只返回缺失项与掩码。",
    }


def deploy_checklist() -> dict:
    data = _deploy_checklist_base()
    if IS_WINDOWS:
        data["mode"] = "windows-local"
        data["prerequisites"] = [
            {"id": "windows", "title": "Windows 10/11 x64 或 Windows Server 2019+", "detail": "本地进程模式，不需要 root/systemd/nginx；建议 >=4GB RAM、>=10GB 可用磁盘"},
            {"id": "python", "title": "Python 3.12 x64 + venv", "detail": "deploy_windows.ps1 会用 Python 创建 grt-venv、outlook-register\\.venv、paycore\\venv；可用 -PythonExe 指定 python.exe"},
            {"id": "ports", "title": "本地端口", "detail": "面板默认 127.0.0.1:8765（本机直接访问）；PayCore 默认 127.0.0.1:8787；让 AI/客户机访问可在 Windows 防火墙放行或加 Nginx/反向代理"},
            {"id": "network", "title": "可访问外网", "detail": "安装依赖、访问 OpenAI/Outlook/PayCore 上游需要联网；真实业务另需可用代理池"},
        ]
        data["required_for_all"] = [
            {"id": "repo", "title": "本仓库源码（含 Windows 部署脚本）", "fields": ["gpt-automation 仓库或解压目录，如 D:\\注册机\\九思 gpt注册机"], "secret": False, "why": "deploy_windows.ps1 直接在当前仓库目录创建 venv 并以本机进程启动服务，不需要 SSH"},
        ]
        data["inputs_template"] = "skills/gpt-automation/templates/deploy-inputs-windows.example.env"
        data["secret_policy"] = "真实凭据只放本地 deploy-inputs.local.env 或目标服务器 .env；绝不提交 GitHub、绝不在回复中回显；validate 只返回缺失项与掩码。"
    else:
        data["mode"] = "linux-server"
    return data


def validate_inputs(path: str) -> dict:
    data = parse_inputs(path)
    missing = []
    warnings = []
    present = {}

    def val(key):
        return str(data.get(key, "") or "").strip()

    def is_placeholder(v):
        low = v.lower()
        return (not v) or any(x in low for x in ("replace_with", "your_", "example", "changeme", "placeholder", "***")) or low in ("none", "null", "todo")

    if not IS_WINDOWS:
        required = ["DEPLOY_HOST", "DEPLOY_USER"]
        for k in required:
            v = val(k)
            if not v:
                missing.append({"key": k, "group": "deploy", "reason": "必填"})
            else:
                present[k] = v if k != "DEPLOY_HOST" else mask_host(v)
        has_cred = bool(val("DEPLOY_PASSWORD") or val("DEPLOY_KEY_PATH"))
        if not has_cred:
            missing.append({"key": "DEPLOY_PASSWORD|DEPLOY_KEY_PATH", "group": "deploy", "reason": "至少提供一个 SSH 密码或私钥路径"})
        elif val("DEPLOY_KEY_PATH") and not Path(val("DEPLOY_KEY_PATH")).is_file():
            warnings.append({"key": "DEPLOY_KEY_PATH", "reason": "路径不存在（如果验证在另一台机器上执行可忽略）"})
        for k in ("DEPLOY_PASSWORD", "DEPLOY_KEY_PATH"):
            if val(k):
                present[k] = mask(val(k))
    else:
        for k in ("DEPLOY_HOST", "DEPLOY_USER", "DEPLOY_PASSWORD", "DEPLOY_KEY_PATH"):
            if val(k):
                present[k] = mask_host(val(k)) if k == "DEPLOY_HOST" else mask(val(k))

    # registration materials
    for key, group in (("GPTCONTROL_MAILBOX_FILE", "registration"), ("GPTCONTROL_PROXY_FILE", "registration")):
        v = val(key)
        if not v:
            missing.append({"key": key, "group": group, "reason": "注册业务需要提供文件路径"})
        else:
            p = Path(v)
            present[key] = {"path": v, "exists": p.is_file(), "bytes": p.stat().st_size if p.is_file() else 0}
            if not p.is_file() or p.stat().st_size == 0:
                missing.append({"key": key, "group": group, "reason": "文件不存在或为空"})

    # payment materials
    pk = val("PAYCORE_API_KEY")
    if is_placeholder(pk):
        missing.append({"key": "PAYCORE_API_KEY", "group": "payment", "reason": "支付业务需要；部署后可在 paycore 控制台生成并填入"})
    else:
        present["PAYCORE_API_KEY"] = mask(pk)
    adapter_ready = str(data.get("CARDPLATFORM_IMPLEMENTED", "") or "").strip().lower() in ("1", "true", "yes", "on")
    adapter_path = val("CARDPLATFORM_ADAPTER_PATH")
    if not adapter_ready and not (adapter_path and Path(adapter_path).is_file()):
        missing.append({"key": "CARDPLATFORM_IMPLEMENTED|CARDPLATFORM_ADAPTER_PATH", "group": "payment", "reason": "公开仓库 cardplatform.py 为占位层；支付/开卡前必须由客户提供卡台文档与凭据并实现适配器，或提供现成适配器文件"})
    for k in ("CARDPLATFORM_BASE_URL", "CARDPLATFORM_APP_KEY", "CARDPLATFORM_APP_SECRET"):
        if val(k):
            present[k] = val(k) if k.endswith("BASE_URL") else mask(val(k))

    # refund materials (optional for overall deploy but report)
    ak = val("AI_API_KEY")
    if is_placeholder(ak):
        warnings.append({"key": "AI_API_KEY", "group": "refund", "reason": "未配置自动退款 AI Key；退款对话会退回内置规则回复"})
    else:
        present["AI_API_KEY"] = mask(ak)
    if not (val("REFUND_PROXY_TEMPLATE") or val("REFUND_PROXY_URL")):
        warnings.append({"key": "REFUND_PROXY_TEMPLATE|REFUND_PROXY_URL", "group": "refund", "reason": "未配置退款住宅代理；自动退款 help 登录可能被 Cloudflare 拦截"})
    for k in ("REFUND_PROXY_TEMPLATE", "REFUND_PROXY_URL"):
        if val(k):
            present[k] = mask(val(k))

    core_missing = [x for x in missing if x["group"] in ("deploy", "registration")]
    return {
        "ok": not core_missing,
        "inputs_file": str(Path(path).resolve()),
        "core_ready": not core_missing,
        "ready_for": {
            "deploy": not any(x["group"] == "deploy" for x in missing),
            "registration": not any(x["group"] == "registration" for x in missing),
            "payment": not any(x["group"] == "payment" for x in missing),
            "refund": not any(x.get("group") == "refund" for x in warnings),
        },
        "present_masked": present,
        "missing": missing,
        "warnings": warnings,
        "next": "core_ready=true 后可运行 deploy plan；payment/refund 项可部署后补齐再验证。",
    }


def mask_host(value: str) -> str:
    v = str(value or "")
    if len(v) <= 7:
        return "***" if v else ""
    parts = v.split(".")
    if len(parts) == 4 and all(p.isdigit() for p in parts):
        return "%s.***.***.%s" % (parts[0], parts[-1])
    return v[:3] + "***"


def deploy_plan(repo_root: str = "") -> dict:
    root = Path(repo_root).resolve() if repo_root else REPO_ROOT
    doctor = build_doctor()
    if IS_WINDOWS:
        return {
            "ok": True,
            "mode": "windows-local",
            "repo_root": str(root),
            "current_state": {"doctor_ok": doctor.get("ok"), "missing": doctor.get("missing"), "paths": doctor.get("paths")},
            "steps": [
                {"id": "1_preflight", "title": "Windows / Python 3.12 / 磁盘 / 端口体检", "command": "python skills/gpt-automation/scripts/gptctl.py doctor --json", "mutating": False},
                {"id": "2_materials", "title": "收集业务材料并校验", "command": "python skills/gpt-automation/scripts/gptctl.py deploy validate --inputs deploy-inputs.local.env --json", "mutating": False, "note": "Windows 本地模式不需要 SSH 材料；需要 Outlook 邮箱池、注册代理池，支付另需 PayCore API Key + 客户自己的卡台适配器"},
                {"id": "3_install", "title": "创建 Windows 虚拟环境并安装依赖", "command": "powershell -NoProfile -ExecutionPolicy Bypass -File deploy_windows.ps1 -InstallRoot . -ConfirmDeploy", "mutating": True, "note": "在当前仓库目录创建 grt-venv、outlook-register\\.venv、paycore\\venv；不写系统目录、不需要管理员"},
                {"id": "4_start", "title": "启动 PayCore 与注册面板本机进程", "detail": "PayCore 127.0.0.1:8787；面板 127.0.0.1:8765；PID/日志存于仓库 data\\run 与 logs 目录", "mutating": True},
                {"id": "5_configure", "title": "配置业务材料", "detail": "编辑 support_refund\\.env；在面板导入 Outlook 邮箱池、代理池；生成 PayCore API Key 后填入面板；按客户卡台文档实现 paycore\\app\\cardplatform.py", "mutating": True},
                {"id": "6_verify", "title": "验收", "command": "python skills/gpt-automation/scripts/gptctl.py deploy verify --json", "mutating": False},
            ],
            "rollback": "Windows 本地模式不覆盖系统目录；停止进程（stop_windows.ps1）后删除三个 venv 即可重装，业务数据/配置在仓库各目录的可备份文件中。",
            "confirm_required": "确认后执行：gptctl deploy apply --repo-root <repo> --confirm DEPLOY（Windows 自动调用 deploy_windows.ps1）",
        }
    return {
        "ok": True,
        "repo_root": str(root),
        "current_state": {"doctor_ok": doctor.get("ok"), "missing": doctor.get("missing"), "paths": doctor.get("paths")},
        "steps": [
            {"id": "1_preflight", "title": "系统、Python、磁盘、端口体检", "command": "python3 skills/gpt-automation/scripts/gptctl.py doctor --json", "mutating": False},
            {"id": "2_materials", "title": "收集部署材料并校验", "command": "python3 skills/gpt-automation/scripts/gptctl.py deploy validate --inputs deploy-inputs.local.env --json", "mutating": False, "note": "缺少材料时先向客户索要；真实密钥只写本地/服务器，不提交仓库"},
            {"id": "3_backup", "title": "备份旧部署（若存在）", "detail": "备份 /opt/outlook-register、/opt/register-engine-main、/opt/paycore、/opt/support_refund、/opt/grt-venv 及数据库；deploy.sh 自身也会把已有目录改名为 *.bak-<timestamp>", "mutating": True},
            {"id": "4_install", "title": "执行一键部署", "command": "sudo bash deploy.sh", "mutating": True, "note": "安装 /opt 下源码、Python venv、systemd 服务、nginx 8891 反代"},
            {"id": "5_paycore_config", "title": "配置支付后端", "detail": "启动 paycore-console（127.0.0.1:8787），生成/取得 PayCore API Key，在面板 PayCore 通道填入；客户提供卡台文档/凭据后实现 paycore/app/cardplatform.py 的 CardPlatformClient", "mutating": True},
            {"id": "6_refund_config", "title": "配置自动退款（可选）", "detail": "编辑 /opt/support_refund/.env（chmod 600）：AI_API_KEY、REFUND_PROXY_TEMPLATE 或 REFUND_PROXY_URL", "mutating": True},
            {"id": "7_import_business", "title": "导入业务材料", "detail": "通过面板导入邮箱池 / 代理池；或由 AI 使用 gptctl api 命令调用对应接口", "mutating": True},
            {"id": "8_verify", "title": "部署后验收", "command": "python3 skills/gpt-automation/scripts/gptctl.py deploy verify --json", "mutating": False},
        ],
        "rollback": "deploy.sh 会将旧 /opt/<dir> 改名为 .bak-<timestamp>；失败时停止服务并恢复备份目录，数据库优先从备份恢复。",
        "confirm_required": "执行部署需由客户明确确认后使用：gptctl deploy apply --repo-root <repo> --confirm DEPLOY",
    }


def deploy_apply(repo_root: str, confirm: str) -> dict:
    if confirm != "DEPLOY":
        return {"ok": False, "error": "缺少明确确认；请先运行 deploy plan 并向客户确认，再执行 --confirm DEPLOY", "mutating": False}
    root = Path(repo_root).resolve() if repo_root else REPO_ROOT
    if IS_WINDOWS:
        ps = root / "deploy_windows.ps1"
        if not ps.is_file():
            return {"ok": False, "error": "未找到 deploy_windows.ps1: %s" % ps}
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps), "-InstallRoot", str(root), "-ConfirmDeploy"]
        py_exe = env("GPTCONTROL_PYTHON")
        if py_exe:
            cmd += ["-PythonExe", py_exe]
        try:
            r = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, timeout=1800)
            tail = ((r.stdout or "") + "\n" + (r.stderr or ""))[-4000:]
            return {"ok": r.returncode == 0, "exit_code": r.returncode, "output_tail": tail, "next": "运行 gptctl deploy verify --json；按 checklist 补齐 PayCore API Key / cardplatform / support_refund .env / 邮箱池与代理"}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    script = root / "deploy.sh"
    if not script.is_file():
        return {"ok": False, "error": "未找到 deploy.sh: %s" % script}
    try:
        r = subprocess.run(["bash", str(script)], cwd=str(root), capture_output=True, text=True, timeout=1800)
        tail = ((r.stdout or "") + "\n" + (r.stderr or ""))[-4000:]
        return {"ok": r.returncode == 0, "exit_code": r.returncode, "output_tail": tail, "next": "运行 gptctl deploy verify --json；并按 checklist 补齐 paycore API Key / cardplatform / support_refund .env"}
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}


def cmd_doctor(args):
    result = build_doctor()
    emit(result, 0 if result.get("ok") else 1)


def cmd_status(args):
    st = build_status()
    emit(st, 0 if st.get("ok") else 1)


def cmd_checklist(args):
    emit(deploy_checklist(), 0)


def cmd_validate(args):
    res = validate_inputs(args.inputs)
    emit(res, 0 if res.get("ok") else 1)


def cmd_plan(args):
    emit(deploy_plan(args.repo_root or ""), 0)


def cmd_apply(args):
    res = deploy_apply(args.repo_root or "", args.confirm or "")
    emit(res, 0 if res.get("ok") else 2)


def cmd_verify(args):
    doctor = build_doctor()
    status = build_status()
    ok = bool(doctor.get("ok")) and bool(status.get("panel", {}).get("ok")) and bool(status.get("stats", {}).get("ok"))
    emit({"ok": ok, "doctor": doctor, "status": status}, 0 if ok else 1)


def _api_base(args) -> str:
    if getattr(args, "base", ""):
        return args.base.rstrip("/")
    return pick_panel_base()


def _api_call(method: str, path: str, payload=None, base: str = "", timeout: float = 15.0) -> dict:
    if not path.startswith("/"):
        path = "/" + path
    url = (base or pick_panel_base()).rstrip("/") + path
    res = http_request(method.upper(), url, payload=payload, timeout=timeout)
    # Live deployments that still use the legacy real module names expose
    # /api/gptpay/* instead of the sanitized public /api/paycore/* prefix.
    if not res.get("ok") and res.get("status") == 404 and path.startswith("/api/paycore"):
        alt_path = path.replace("/api/paycore", "/api/gptpay", 1)
        alt_url = (base or pick_panel_base()).rstrip("/") + alt_path
        res = http_request(method.upper(), alt_url, payload=payload, timeout=timeout)
    return res


def cmd_api(args):
    if not args.path.startswith("/api/"):
        fail("api 命令只允许 /api/ 路径", 2)
    method = args.method.upper()
    payload = None
    if args.data_file:
        payload = read_json_file(args.data_file)
    elif args.data:
        try:
            payload = json.loads(args.data)
        except Exception as exc:
            fail("--data 不是合法 JSON: %s" % exc, 2)
    if method != "GET" and args.confirm != "API":
        emit({"ok": False, "error": "非 GET API 调用需要显式确认：--confirm API", "method": method, "path": args.path, "payload_keys": sorted((payload or {}).keys()), "mutating": False}, 2)
    res = _api_call(method, args.path, payload=payload, base=_api_base(args), timeout=args.timeout)
    emit({"ok": bool(res.get("ok")), "status": res.get("status"), "method": method, "path": args.path, "response": res.get("body", res.get("error"))}, 0 if res.get("ok") else 1)


def cmd_runs_list(args):
    res = _api_call("GET", "/api/runs", base=_api_base(args))
    body = res.get("body")
    if isinstance(body, dict) and isinstance(body.get("items"), list) and args.limit:
        body = dict(body); body["items"] = body["items"][: args.limit]
    emit({"ok": bool(res.get("ok")), "status": res.get("status"), "response": body}, 0 if res.get("ok") else 1)


def cmd_register_one(args):
    payload = {"driver": "protocol"}
    if args.email:
        payload["email"] = args.email
    if args.proxy:
        payload["proxy"] = args.proxy
    if args.proxy_pool_file:
        payload["proxy_pool"] = Path(args.proxy_pool_file).read_text(encoding="utf-8")
    if args.fixed_asn_file:
        payload["fixed_asn_config"] = read_json_file(args.fixed_asn_file)
    if args.otp_timeout:
        payload["otp_timeout"] = args.otp_timeout
    if args.confirm != "REGISTER":
        emit({"ok": False, "error": "启动注册会消耗邮箱/代理额度，需要客户明确确认后执行 --confirm REGISTER", "method": "POST", "path": "/api/register", "payload_keys": sorted(payload.keys()), "mutating": False}, 2)
    res = _api_call("POST", "/api/register", payload=payload, base=_api_base(args))
    emit({"ok": bool(res.get("ok")), "status": res.get("status"), "response": res.get("body", res.get("error"))}, 0 if res.get("ok") else 1)


def cmd_auto(args):
    base = _api_base(args)
    if args.action == "status":
        res = _api_call("GET", "/api/auto/status", base=base)
    elif args.action == "start":
        payload = read_json_file(args.options_file) if args.options_file else {}
        payload.setdefault("driver", "protocol")
        if args.confirm != "START":
            emit({"ok": False, "error": "启动自动注册循环会消耗邮箱/代理，需要客户明确确认后执行 --confirm START", "payload_keys": sorted(payload.keys()), "mutating": False}, 2)
        res = _api_call("POST", "/api/auto/start", payload=payload, base=base)
    else:
        if args.confirm != "AUTO":
            emit({"ok": False, "error": "控制自动注册循环需要明确确认：--confirm AUTO", "action": args.action, "mutating": False}, 2)
        res = _api_call("POST", "/api/auto/" + args.action, payload={}, base=base)
    emit({"ok": bool(res.get("ok")), "status": res.get("status"), "action": args.action, "response": res.get("body", res.get("error"))}, 0 if res.get("ok") else 1)


def cmd_paycore(args):
    base = _api_base(args)
    paths = {"settings": "/api/paycore/settings", "plans": "/api/paycore/plans", "balance": "/api/paycore/balance", "accounts": "/api/paycore/accounts", "proxies": "/api/paycore/proxies", "catalog": "/api/paycore/catalog", "orders": "/api/paycore/orders", "keys": "/api/paycore/keys"}
    path = paths.get(args.action)
    if not path:
        fail("未知 paycore 只读动作: %s" % args.action, 2)
    res = _api_call("GET", path, base=base)
    emit({"ok": bool(res.get("ok")), "status": res.get("status"), "action": args.action, "response": res.get("body", res.get("error"))}, 0 if res.get("ok") else 1)


def cmd_refund(args):
    base = _api_base(args)
    if args.action == "accounts":
        res = _api_call("GET", "/api/refund/accounts", base=base)
    elif args.action == "jobs":
        res = _api_call("GET", "/api/refund/jobs", base=base)
    elif args.action == "start":
        if not args.data_file:
            fail("refund start 需要 --data-file <json>", 2)
        payload = read_json_file(args.data_file)
        if args.confirm != "REFUND":
            emit({"ok": False, "error": "启动退款涉及资金/账号操作，必须客户明确确认后执行 --confirm REFUND", "payload_keys": sorted(payload.keys()), "mutating": False}, 2)
        res = _api_call("POST", "/api/refund/start", payload=payload, base=base)
    else:
        fail("未知 refund 动作: %s" % args.action, 2)
    emit({"ok": bool(res.get("ok")), "status": res.get("status"), "action": args.action, "response": res.get("body", res.get("error"))}, 0 if res.get("ok") else 1)


def cmd_qualification(args):
    base = _api_base(args)
    paths = {"presets": "/api/qualification/presets", "asn-policy": "/api/qualification/asn-policy", "accounts": "/api/qualification/accounts", "proxies": "/api/qualification/proxies", "batch": "/api/qualification/batch"}
    path = paths.get(args.action)
    if not path:
        fail("未知 qualification 只读动作: %s" % args.action, 2)
    res = _api_call("GET", path, base=base)
    emit({"ok": bool(res.get("ok")), "status": res.get("status"), "action": args.action, "response": res.get("body", res.get("error"))}, 0 if res.get("ok") else 1)


def cmd_capabilities(args):
    p = SKILL_DIR / "capabilities.json"
    if not p.is_file():
        fail("capabilities.json 不存在", 1)
    emit({"ok": True, "capabilities": read_json_file(str(p))}, 0)


def build_parser():
    ap = argparse.ArgumentParser(prog="gptctl", description="gpt全流程注册机 AI 控制面 CLI（stdout 全部 JSON）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor").set_defaults(func=cmd_doctor)
    sub.add_parser("status").set_defaults(func=cmd_status)
    sub.add_parser("capabilities").set_defaults(func=cmd_capabilities)

    p = sub.add_parser("deploy")
    ds = p.add_subparsers(dest="action", required=True)
    ds.add_parser("checklist").set_defaults(func=cmd_checklist)
    v = ds.add_parser("validate"); v.add_argument("--inputs", required=True); v.set_defaults(func=cmd_validate)
    pl = ds.add_parser("plan"); pl.add_argument("--repo-root", default=""); pl.set_defaults(func=cmd_plan)
    aply = ds.add_parser("apply"); aply.add_argument("--repo-root", default=""); aply.add_argument("--confirm", default=""); aply.set_defaults(func=cmd_apply)
    ver = ds.add_parser("verify"); ver.set_defaults(func=cmd_verify)

    a = sub.add_parser("api"); a.add_argument("method", choices=["GET", "POST", "PUT", "PATCH", "DELETE", "get", "post", "put", "patch", "delete"]); a.add_argument("path"); a.add_argument("--data", default=""); a.add_argument("--data-file", default=""); a.add_argument("--base", default=""); a.add_argument("--timeout", type=float, default=15.0); a.add_argument("--confirm", default=""); a.set_defaults(func=cmd_api)

    r = sub.add_parser("runs"); rs = r.add_subparsers(dest="action", required=True); rl = rs.add_parser("list"); rl.add_argument("--limit", type=int, default=50); rl.add_argument("--base", default=""); rl.set_defaults(func=cmd_runs_list)

    reg = sub.add_parser("register"); rgs = reg.add_subparsers(dest="action", required=True); r1 = rgs.add_parser("one"); r1.add_argument("--email", default=""); r1.add_argument("--proxy", default=""); r1.add_argument("--proxy-pool-file", default=""); r1.add_argument("--fixed-asn-file", default=""); r1.add_argument("--otp-timeout", type=int, default=0); r1.add_argument("--base", default=""); r1.add_argument("--confirm", default=""); r1.set_defaults(func=cmd_register_one)

    au = sub.add_parser("auto"); aus = au.add_subparsers(dest="action", required=True)
    for act in ("status", "pause", "resume", "stop"):
        x = aus.add_parser(act); x.add_argument("--base", default=""); x.add_argument("--confirm", default=""); x.add_argument("--options-file", default=""); x.set_defaults(func=cmd_auto)
    x = aus.add_parser("start"); x.add_argument("--options-file", default=""); x.add_argument("--base", default=""); x.add_argument("--confirm", default=""); x.set_defaults(func=cmd_auto)

    pc = sub.add_parser("paycore"); pcs = pc.add_subparsers(dest="action", required=True)
    for act in ("settings", "plans", "balance", "accounts", "proxies", "catalog", "orders", "keys"):
        x = pcs.add_parser(act); x.add_argument("--base", default=""); x.set_defaults(func=cmd_paycore)

    rf = sub.add_parser("refund"); rfs = rf.add_subparsers(dest="action", required=True)
    for act in ("accounts", "jobs"):
        x = rfs.add_parser(act); x.add_argument("--base", default=""); x.add_argument("--data-file", default=""); x.set_defaults(func=cmd_refund)
    x = rfs.add_parser("start"); x.add_argument("--data-file", required=True); x.add_argument("--base", default=""); x.add_argument("--confirm", default=""); x.set_defaults(func=cmd_refund)

    q = sub.add_parser("qualification"); qs = q.add_subparsers(dest="action", required=True)
    for act in ("presets", "asn-policy", "accounts", "proxies", "batch"):
        x = qs.add_parser(act); x.add_argument("--base", default=""); x.set_defaults(func=cmd_qualification)
    return ap


def main():
    # Accept --json anywhere (output is always JSON).
    argv = [a for a in sys.argv[1:] if a != "--json"]
    ap = build_parser()
    args = ap.parse_args(argv)
    try:
        args.func(args)
    except SystemExit:
        raise
    except Exception as exc:
        fail("%s: %s" % (type(exc).__name__, exc), 1)


if __name__ == "__main__":
    main()
