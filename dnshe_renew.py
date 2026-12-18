#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
new Env('DNSHE域名自动续期')
cron: 0 9 * * *
"""
# DNSHE 免费域名自动续期脚本（青龙面板用）
#
# 版本：1.0.7
# 更新日期：2026-12-18
# 仓库地址：https://github.com/goooxyz/qinglong-scripts
# 依赖：无，不用安装任何东西，青龙自带 Python3 就能跑。
#
# 这个脚本是干嘛的：
#   每天检查一次你名下的 DNSHE 免费域名，快到期（默认 30 天内）的自动续期，
#   永久有效的自动跳过。只续期，不注册、不删除域名。
#
# 青龙里这样配：
#   定时任务：新建任务，名称 DNSHE域名自动续期，命令 task dnshe_renew.py，
#   定时规则 0 9 * * *（每天 09:00 跑一次）。
#
#   环境变量（共 4 个，1 个必填、3 个可选）：
#
#   DNSHE_API_AUTH（必填）
#     填什么：API Key 和 API Secret 合并成一个，中间用 & 分隔
#     格式：<API Key>&<API Secret>
#     例子：cfsd_xxxxxxxxxxxxxxxx&yyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy
#     （例子是假值，别直接用；填你自己的）
#     在哪找：在 my.dnshe.com 登录 → 免费域名管理 → API管理 → 创建API密钥
#     注意：Secret 只在创建那一刻显示一次，丢了只能重新生成。
#     青龙里填：直接把整串粘贴进变量值，不用加引号。
#
#   多账号：
#     不用在变量名后加序号。青龙面板 → 环境变量 → 新建变量，
#     名称都填 DNSHE_API_AUTH，一个账号建一条，值各填一组 Key&Secret，
#     备注写账号 1 / 账号 2 区分开就行。
#     其他变量只建一条，所有账号共用。
#
#   DNSHE_RENEW_DAYS（可选，默认 30）
#     提前多少天续期，填纯数字。域名剩余天数 ≤ 这个值时才续期，否则只检查不续。
#
#   DNSHE_DOMAIN_FILTER（可选）
#     只续某一个域名，填完整域名，如 goxyz.cc.cd；不填就是名下全部域名都检查。
#
#   DNSHE_NOTIFY_ON_NOOP（可选）
#     设为 1 时，每天都推送一条检查结果；默认不推，只有下面这些情况才推送。
#
#   什么时候会收到推送：
#     续期成功、续期失败、Key/Secret 失效、查不到账号状态、凭据没配或格式不对、
#     缺少依赖。平时每天只检查、无需续期时默认不打扰。
#     推送走青龙自带的通知渠道，在青龙里配好通知渠道就能收到。
#
# 注意：
# - Key/Secret 只填在青龙环境变量里，绝不要写进脚本里，也不要发给别人。
# - 每天跑一次就够了。

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

try:
    from notify import send as ql_send
except ImportError:
    ql_send = None

API_BASE = "https://api005.dnshe.com/index.php?m=domain_hub&endpoint=subdomains"

REQUIRED_MODULES = []


def _parse_one_auth(token, where):
    sep = "&" if "&" in token else (";" if ";" in token else None)
    if sep is None:
        raise ValueError(f"{where} 格式不对，应为：API Key&API Secret")
    key, secret = (p.strip() for p in token.split(sep, 1))
    if not key or not secret:
        raise ValueError(f"{where} 里 Key 或 Secret 为空，应为：API Key&API Secret")
    return key, secret



def _split_pairs(values):
    """青龙同名变量多条用 & 拼接：Key1&Secret1&Key2&Secret2，按成对拆回。"""
    out=[]
    for v in values:
        parts=[x.strip() for x in v.split("&")]
        if len(parts)>=4 and len(parts)%2==0:
            out += [parts[i]+"&"+parts[i+1] for i in range(0,len(parts),2)]
        else:
            out.append(v)
    return out

def load_auths():
    combined = os.environ.get("DNSHE_API_AUTH", "")
    if combined.strip():
        auths = []
        for line in combined.replace("\r", "\n").split("\n"):
            for token in _split_pairs(line.split("|")):
                token = token.strip()
                if token:
                    auths.append(_parse_one_auth(token, "DNSHE_API_AUTH"))
        if not auths:
            raise ValueError("DNSHE_API_AUTH 为空，应为：API Key;API Secret")
        return auths
    key = os.environ.get("DNSHE_API_KEY", "").strip()
    secret = os.environ.get("DNSHE_API_SECRET", "").strip()
    if not key or not secret:
        raise ValueError("缺少环境变量 DNSHE_API_AUTH（格式：API Key;API Secret）")
    return [(key, secret)]


def api(method, action, key, secret, payload=None):
    url = f"{API_BASE}&action={action}"
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
        "X-API-Key": key,
        "X-API-Secret": secret,
    }
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(body)
        except json.JSONDecodeError:
            return e.code, {"success": False, "raw": body}
    except Exception as e:
        return 0, {"success": False, "error": str(e)}


def parse_expires(value):
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def notify(title, body):
    if ql_send is None:
        print("ℹ️ 未找到 notify.py，跳过推送；请确认青龙里已配好通知渠道")
        return False
    try:
        ql_send(title, body)
        print(f"📣 推送成功：{title}")
        return True
    except Exception as e:
        print(f"⚠️ 推送失败：{e}")
        return False


def check_dependencies():
    missing = []
    for mod in REQUIRED_MODULES:
        try:
            __import__(mod)
        except ImportError:
            missing.append(mod)
    if not missing:
        return True
    msg = f"缺少依赖：{', '.join(missing)}，请在青龙「依赖管理」里安装后再运行本脚本"
    print(f"❌ {msg}")
    notify("DNSHE续期失败：缺少依赖 ❌", "❌ " + msg)
    return False


def main():
    if not check_dependencies():
        return 1
    try:
        auths = load_auths()
    except ValueError as e:
        print(f"❌ {e}，请在青龙环境变量里配置")
        notify("DNSHE续期失败：凭据配置错误 ❌", f"❌ {e}\n请检查青龙环境变量 DNSHE_API_AUTH，格式：API Key;API Secret")
        return 1

    threshold_days = int(os.environ.get("DNSHE_RENEW_DAYS", "30"))
    domain_filter = os.environ.get("DNSHE_DOMAIN_FILTER", "").strip()
    now = datetime.now(timezone.utc)
    multi = len(auths) > 1

    renewed = []
    failed_list = []
    problems = []
    failed = 0

    for idx, (key, secret) in enumerate(auths, 1):
        tag = f"账号{idx} " if multi else ""
        print(f"── {tag}开始检查 ──")

        status, result = api("GET", "list&page=1&per_page=200", key, secret)
        if status != 200 or not result.get("success"):
            print(f"❌ {tag}拉取域名列表失败 HTTP {status}: {result}")
            if status in (401, 403):
                problems.append(f"❌ {tag}API Key/Secret 失效（HTTP {status}）"
                                "，请去 my.dnshe.com → API管理 重新生成，更新青龙变量 DNSHE_API_AUTH")
            else:
                problems.append(f"❌ {tag}查不到账号状态（HTTP {status}）"
                                "，可能是网络问题或 DNSHE 接口异常，请看青龙日志")
            failed += 1
            continue

        domains = result.get("subdomains") or result.get("data") or []
        if not domains:
            print(f"ℹ️ {tag}名下暂无域名")
            continue

        for d in domains:
            full = d.get("full_domain") or d.get("domain") or ""
            if domain_filter and full != domain_filter:
                continue
            if str(d.get("never_expires", 0)) not in ("0", "", "None"):
                print(f"⏭️ {tag}{full}: 永久有效，跳过")
                continue
            expires = parse_expires(d.get("expires_at"))
            if expires is None:
                print(f"⚠️ {tag}{full}: 无法解析到期时间 {d.get('expires_at')}，跳过")
                continue
            days_left = (expires - now).days
            print(f"🔍 {tag}{full}: 到期 {d.get('expires_at')}，剩余约 {days_left} 天")
            if days_left > threshold_days:
                print(f"   未到续期阈值（{threshold_days} 天），跳过")
                continue

            sid = d.get("id")
            status2, r2 = api("POST", "renew", key, secret, {"subdomain_id": sid})
            if status2 == 200 and r2.get("success"):
                charged = r2.get("charged_amount", 0)
                warn = " ⚠️ 本次扣费非 0，请检查账单！" if charged not in (0, "0", None) else ""
                print(f"✅ {tag}{full}: 续期成功，新到期 {r2.get('new_expires_at')}，扣费 {charged}{warn}")
                renewed.append(f"{tag}{full} → 新到期 {r2.get('new_expires_at')}（扣费 {charged}）")
            elif status2 == 422 or r2.get("error_code") == "renewal_not_yet_available":
                print(f"⏭️ {tag}{full}: 还没到续期窗口，跳过（{r2}）")
            else:
                print(f"❌ {tag}{full}: 续期失败 HTTP {status2}: {r2}")
                failed += 1
                failed_list.append(f"❌ {tag}{full}（HTTP {status2}：{str(r2)[:200]}）")

    if renewed or failed_list or problems:
        body = ""
        if renewed and not failed_list and not problems:
            body += "续期成功：\n" + "\n".join(renewed) + "\n\n"
        if failed_list:
            body += "续期失败：\n" + "\n".join(failed_list) + "\n\n"
        if problems:
            body += "账号问题：\n" + "\n".join(problems) + "\n\n"
        body += "请看青龙日志，失败项次日会自动重试。"
        notify("DNSHE域名续期成功 ✅" if not failed_list and not problems else "DNSHE域名续期失败 ❌",
               body.rstrip())
    elif os.environ.get("DNSHE_NOTIFY_ON_NOOP", "0").strip() == "1":
        notify("DNSHE域名检查完成", "名下域名均无需续期（未到 30 天阈值或已是永久有效）。")

    print("🎉 全部检查完成" if failed == 0 else f"⚠️ 有 {failed} 个失败，请看上面日志")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
