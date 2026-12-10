#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
new Env('DNSHE域名自动续期')
cron: 0 9 * * *
"""
# DNSHE 免费域名自动续期脚本（青龙面板用）
#
# 版本：1.0.3
# 更新日期：2026-12-11
# 版本记录：1.0.0 初版；1.0.1 支持多账号；1.0.2 头部加仓库地址/依赖说明、加依赖检查；1.0.3 加版本号和更新日期
#
# 仓库地址：https://github.com/goooxyz/qinglong-scripts
# 依赖：无第三方依赖，只用 Python 标准库（json / os / sys / urllib / datetime），
#       青龙自带 Python3 就能跑，不用在依赖管理里装任何东西。
# 环境变量：见下面“青龙里这样配”一节；必填只有 DNSHE_API_AUTH，
#       在 my.dnshe.com → 免费域名管理 → API管理 里创建 API 密钥。
#
# 逻辑：
#   1. 调 API 列出名下所有免费域名
#      GET  https://api005.dnshe.com/index.php?m=domain_hub&endpoint=subdomains&action=list
#   2. 跳过永久有效的域名（never_expires != 0）
#   3. 只对 30 天内到期的域名调用续期
#      POST https://api005.dnshe.com/index.php?m=domain_hub&endpoint=subdomains&action=renew
#      Body: {"subdomain_id": <id>}
#      免费续期 charged_amount 应为 0；若返回扣费 > 0，日志里会明确标出
#   4. 422 renewal_not_yet_available（还没到续期窗口）不算失败，只跳过
#
# 青龙里这样配：
#   1. 青龙面板 → 定时任务 → 新建任务
#      名称：DNSHE域名自动续期
#      命令：task /ql/data/scripts/dnshe_renew_ql.py
#        （或直接把本文件内容粘贴为新建脚本，命令填 task dnshe_renew_ql.py）
#      定时规则：0 9 * * *   （每天 09:00 跑一次；只检查，到期 30 天内才真续）
#   2. 青龙面板 → 环境变量 → 新建变量（共 3 个变量，1 个必填、2 个可选）
#
#      ── 必填 ─────────────────────────────────────────────
#      变量名：DNSHE_API_AUTH
#      变量值：API Key 和 API Secret 合并成一个，中间用英文分号 ; 分隔
#              格式：<API Key>;<API Secret>
#              例子：cfsd_xxxxxxxxxxxxxxxx;yyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy
#              （例子是假值，别直接用；填你自己的）
#      在哪找：在 my.dnshe.com 登录 → 免费域名管理 → 左侧 API管理 → 创建API密钥
#              Key 创建后可见，Secret 只在创建那一刻显示一次，丢了只能重新生成。
#              复制时 Key 在前、Secret 在后，中间一个 ; ，前后不要留空格。
#      青龙里填：直接把整串粘贴进变量值，不用加引号。
#                如果是在 shell 里 export，要加单引号：
#                export DNSHE_API_AUTH='你的Key;你的Secret'
#
#      ── 多账号 ───────────────────────────────────────────
#      不用在变量名后加序号（不用 DNSHE_API_AUTH_1、_2）。
#      青龙面板 → 环境变量 → 新建变量，名称都填 DNSHE_API_AUTH，
#      一个账号建一条，值各填一组 Key;Secret，备注写账号 1 / 账号 2
#      区分开就行，脚本会把同名变量按换行拆开，逐个账号跑。
#      其他变量（DNSHE_RENEW_DAYS、DNSHE_DOMAIN_FILTER 等）只建一条，
#      所有账号共用。注意 DNSHE_DOMAIN_FILTER 是所有账号共用的过滤条件。
#      本地命令行想一次跑多账号，也可以在一个变量值里用换行或 | 分隔：
#        export DNSHE_API_AUTH='Key1;Secret1
#        Key2;Secret2'
#      或 export DNSHE_API_AUTH='Key1;Secret1|Key2;Secret2'
#      不要用 & 分隔账号：& 在本脚本里是 Key 和 Secret 之间的分隔符。
#
#      ── 可选 ─────────────────────────────────────────────
#      变量名：DNSHE_RENEW_DAYS
#      变量值：提前多少天续期，纯数字，默认 30
#              例子：30
#              说明：域名剩余天数 ≤ 这个值时才调续期接口，否则只检查不续。
#                    DNSHE 免费续期窗口是到期前 180 天，设 30 天足够稳妥。
#
#      变量名：DNSHE_DOMAIN_FILTER
#      变量值：只续这一个域名，填完整域名；不填 = 名下所有域名都检查
#              例子：goxyz.cc.cd
#              说明：有多个域名又只想续某一个时填这个；只填一个域名就别填错。
#
#      ── 推送：只调 notify.py，不走面板 QLAPI ────────────
#      推送触发条件（只在这些情况推送，平时每天只检查不续期时不打扰）：
#        ✅ 续期成功 → 推送
#        ❌ 续期失败 → 推送
#        ❌ API Key/Secret 失效（401/403）→ 推送
#        ❌ 查不到账号状态 / 拉不到域名列表（网络错误、接口报错等）→ 推送
#        ❌ 凭据没配 / 格式不对 → 推送
#      想每天都收到一条检查结果（即使无需续期），再加一个变量：
#        DNSHE_NOTIFY_ON_NOOP=1
#
#      怎么推：照 smzdm 脚本那套写法，只调 notify.py，不走 QLAPI。
#      smzdm（JS）是：
#        const notify = require('./sendNotify');
#        await notify.sendNotify(标题, 内容);
#      本脚本（Python）对应的是：
#        from notify import send
#        send(标题, 内容);
#      notify.py 就是青龙脚本目录自带的 /ql/scripts/notify.py，
#      sendNotify.js 是同一套东西的 JS 版，Python 调不了 JS 版，
#      所以只调 notify.py。notify.py 不读面板「系统设置 → 通知设置」，
#      它读的是 config.sh / 环境变量里的渠道凭据，比如
#      TG_BOT_TOKEN + TG_USER_ID、PUSH_KEY、BARK_PUSH、DD_BOT_TOKEN 等，
#      配在青龙环境变量里，所有脚本共用。
#      面板通知设置是给青龙系统级事件（登录、任务增删、异常等）用的，
#      本脚本不走它，也不调 QLAPI。
#      如果没有 notify.py（比如在本地命令行直接跑），就只打印日志、
#      跳过推送，续期逻辑不受影响。
#
# 注意：
# - Key/Secret 只从环境变量读，绝不要写进脚本里，也不要发给别人。
# - 脚本只续期，不注册、不删除域名。
# - 若域名已升级为永久有效，会自动跳过。
# - 每天跑一次就够了，不用高频跑；API 限速约 30-60 次/分钟，本脚本每次只调 1-2 次接口。

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

# 推送写法照 smzdm 脚本那套：JS 版是
#   const notify = require('./sendNotify');
#   await notify.sendNotify(标题, 内容);
# Python 版对应的是青龙脚本目录自带的 notify.py，写法是
#   from notify import send
#   send(标题, 内容)
# 签名一样，都是 send(title, content)。青龙里 notify.py 就在脚本根目录，
# import 直接能找到；本地没有这个文件时会 ImportError，ql_send 为 None。
try:
    from notify import send as ql_send
except ImportError:
    ql_send = None

API_BASE = "https://api005.dnshe.com/index.php?m=domain_hub&endpoint=subdomains"

# 凭据只从环境变量 DNSHE_API_AUTH 里读，格式：<API Key>;<API Secret>
# 多账号：青龙里建多个同名 DNSHE_API_AUTH 变量（一个账号一条），
# 青龙传给脚本时是换行拼在一起的；本地也可以在一个值里用换行或 | 分隔。
# 账号之间不要用 & 分隔：& 在本脚本里是 Key 和 Secret 之间的分隔符。
# 也兼容旧的两个分开变量 DNSHE_API_KEY / DNSHE_API_SECRET（单账号）。
def _parse_one_auth(token, where):
    """解析一组 'Key;Secret'（兼容 'Key&Secret'），返回 (key, secret)。"""
    sep = ";" if ";" in token else ("&" if "&" in token else None)
    if sep is None:
        raise ValueError(f"{where} 格式不对，应为：API Key;API Secret")
    key, secret = (p.strip() for p in token.split(sep, 1))
    if not key or not secret:
        raise ValueError(f"{where} 里 Key 或 Secret 为空，应为：API Key;API Secret")
    return key, secret


def load_auths():
    """返回 [(key, secret), ...]，至少一组；没配或格式不对时抛 ValueError。"""
    combined = os.environ.get("DNSHE_API_AUTH", "")
    if combined.strip():
        auths = []
        for line in combined.replace("\r", "\n").split("\n"):
            for token in line.split("|"):
                token = token.strip()
                if token:
                    auths.append(_parse_one_auth(token, "DNSHE_API_AUTH"))
        if not auths:
            raise ValueError("DNSHE_API_AUTH 为空，应为：API Key;API Secret")
        return auths
    # 兼容旧版：两个分开的变量（单账号）
    key = os.environ.get("DNSHE_API_KEY", "").strip()
    secret = os.environ.get("DNSHE_API_SECRET", "").strip()
    if not key or not secret:
        raise ValueError("缺少环境变量 DNSHE_API_AUTH（格式：API Key;API Secret）")
    return [(key, secret)]


def api(method, action, key, secret, payload=None):
    url = f"{API_BASE}&action={action}"
    headers = {
        "Content-Type": "application/json",
        # 关键：不加浏览器 UA 会被 Cloudflare 以 1010 拦截（实测 urllib 默认 UA 返回 403）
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
    except Exception as e:  # 网络错误等
        return 0, {"success": False, "error": str(e)}


def parse_expires(value):
    """expires_at 形如 '2027-12-10 20:39:50'，按 UTC 解析；解析失败返回 None。"""
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


# ---------------- 推送：只调 notify.py，不走 QLAPI ----------------
def notify(title, body):
    """只调 notify.py 的 send(title, content)，和 smzdm 脚本的
    notify.sendNotify(标题, 内容) 是同一套写法，只是语言不同。

    notify.py 不读面板「系统设置 → 通知设置」，它读的是 config.sh /
    环境变量里的渠道凭据（如 TG_BOT_TOKEN、PUSH_KEY、BARK_PUSH 等）。
    JS 脚本的 sendNotify.js 是同一套东西的 JS 版，Python 脚本调不了它。
    本脚本不调 QLAPI，不走面板通知设置。
    没有 notify.py（比如在本地命令行直接跑），就只打印日志、跳过推送，
    推送失败绝不让续期主流程崩掉。
    """
    if ql_send is None:
        print("ℹ️ 未找到 notify.py，跳过推送；请确认 /ql/scripts/notify.py 存在，"
              "且已在青龙环境变量/config.sh 里配好渠道凭据"
              "（如 TG_BOT_TOKEN、PUSH_KEY、BARK_PUSH）")
        return False
    try:
        ql_send(title, body)
        print(f"📣 推送成功（notify.py）：{title}")
        return True
    except Exception as e:
        print(f"⚠️ notify.py 推送失败：{e}")
        return False


# 第三方依赖放这里，如 ["requests"]；标准库不用写。
# 本脚本没有第三方依赖，这个列表是空的，检查直接通过。
# 以后有新脚本用到第三方库时，照这个写法：缺了哪个就在日志里写出来，
# 再用 notify.py 推送给用户处理，不要静默失败。
REQUIRED_MODULES = []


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
    notify("DNSHE续期失败：缺少依赖", msg)
    return False


def main():
    if not check_dependencies():
        return 1
    try:
        auths = load_auths()
    except ValueError as e:
        print(f"❌ {e}，请在青龙环境变量里配置")
        notify("DNSHE续期失败：凭据配置错误", f"{e}\n请检查青龙环境变量 DNSHE_API_AUTH，格式：API Key;API Secret")
        return 1

    # 其他变量只配一次，所有账号共用
    threshold_days = int(os.environ.get("DNSHE_RENEW_DAYS", "30"))
    domain_filter = os.environ.get("DNSHE_DOMAIN_FILTER", "").strip()
    now = datetime.now(timezone.utc)
    multi = len(auths) > 1

    renewed = []      # 续期成功的域名（带账号前缀，多账号时才加）
    failed_list = []  # 续期失败的域名
    problems = []     # 账号级问题：Key 失效 / 拉不到列表（一个账号出问题不影响其他账号）
    failed = 0

    for idx, (key, secret) in enumerate(auths, 1):
        tag = f"账号{idx} " if multi else ""
        print(f"── {tag}开始检查 ──")

        status, result = api("GET", "list&page=1&per_page=200", key, secret)
        if status != 200 or not result.get("success"):
            detail = str(result)[:500]
            print(f"❌ {tag}拉取域名列表失败 HTTP {status}: {result}")
            if status in (401, 403):
                problems.append(f"{tag}API Key/Secret 失效（HTTP {status}）"
                                "，请去 my.dnshe.com → API管理 重新生成，更新青龙变量 DNSHE_API_AUTH")
            else:
                problems.append(f"{tag}查不到账号状态（HTTP {status}）"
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

            # 真续期：只传 subdomain_id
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
                failed_list.append(f"{tag}{full}（HTTP {status2}：{str(r2)[:200]}）")

    # ---- 推送：像 smzdm 那样攒一条再发一次；平时无需续期默认不推送 ----
    if renewed or failed_list or problems:
        body = ""
        if renewed:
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
