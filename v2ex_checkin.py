#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
new Env('V2EX每日签到')
cron: 23 8 * * *
版本：1.0.1
更新日期：2026-12-19
仓库地址：https://github.com/goooxyz/qinglong-scripts

用途：每天自动完成 V2EX 每日签到，领取铜币奖励。默认每天 08:23 运行。
依赖：无第三方依赖，只用 Python 标准库，青龙里不用另外装包。
环境变量：V2EX_COOKIE
获取方法（照做即可，不用自己拼任何格式）：
  1. 浏览器打开 v2ex.com，登录你的账号；
  2. 按 F12 打开开发者工具，切到「网络 / Network」，刷新页面，
     点任意一条 v2ex.com 的请求，在「请求标头 / Request Headers」里
     找到 Cookie 那一行，复制冒号后面的整段内容；
     或者装一个 Cookie 插件（例如 EditThisCookie），在 v2ex.com 页面
     点插件图标，复制整段 Cookie；
  3. 青龙面板「环境变量」里新建变量，名称填 V2EX_COOKIE，
     值把刚复制的整段 Cookie 原样粘贴进去，保存即可。
多账号：在青龙里同名变量 V2EX_COOKIE 建多条，一条放一个账号的整段 Cookie。
可选变量：V2EX_PROXY。如果你的服务器直连打不开 V2EX（例如国内服务器），
  填一个能打开 V2EX 的 HTTP 代理地址，例如 http://100.100.1.4:18080，
  脚本会经这个代理访问；能直连就不用填。
推送：签到成功、或今天已经签到时不推送；只有某个账号签到失败
  （例如 Cookie 失效）时才推送一条，说明哪个账号出了什么问题。
注意事项：Cookie 相当于登录凭证，不要发给别人；如果推送提示
  Cookie 失效，重新登录 V2EX 后按上面的方法复制新的整段 Cookie，
  替换环境变量里的旧值即可。
"""

import html
import os
import re
import sys
import time
import urllib.error
import urllib.request

try:
    from notify import send
    NOTIFY_ERROR = ""
except Exception as exc:  # 青龙通知文件缺失或其依赖缺失
    send = None
    NOTIFY_ERROR = f"{type(exc).__name__}: {exc}"

BASE = "https://www.v2ex.com"
DAILY_URL = BASE + "/mission/daily"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def log(message):
    print(message, flush=True)


def parse_accounts(raw):
    """把环境变量里的整串 Cookie 拆成多个账号。

    青龙会把多条同名变量用 & 拼成一个值。每个账号的 Cookie 里
    字段名不会重复，所以按顺序逐个读字段时，某个字段名（例如
    A2、PB3_SESSION 这类标志字段）再次出现，就说明下一个账号
    开始了。这样无论账号之间是 &、换行还是直接相连，都能拆开。
    """
    raw = (raw or "").strip().strip('"').strip("'")
    if raw.lower().startswith("cookie:"):
        raw = raw.split(":", 1)[1].strip()
    accounts, current = [], {}
    for part in re.split(r"[;&\r\n]+", raw):
        part = part.strip()
        if not part or "=" not in part:
            continue
        name, value = part.split("=", 1)
        name, value = name.strip(), value.strip()
        if not name:
            continue
        if name in current:  # 标志字段重复出现，下一个账号开始
            accounts.append(current)
            current = {}
        current[name] = value
    if current:
        accounts.append(current)
    return accounts


def fetch(cookie_header, url):
    """带 Cookie 访问页面，返回 (状态码, 最终地址, 页面文本)。"""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": DAILY_URL,
            "Cookie": cookie_header,
        },
    )
    proxy = os.environ.get("V2EX_PROXY", "").strip()
    if proxy:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy})
        )
    else:
        opener = urllib.request.build_opener()
    last_error = None
    for attempt in range(2):
        try:
            with opener.open(request, timeout=20) as response:
                body = response.read().decode("utf-8", errors="ignore")
                return response.status, response.geturl(), body
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            return exc.code, exc.geturl() or url, body
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt == 0:
                time.sleep(2)
    raise RuntimeError(f"网络请求失败：{last_error}")


def account_label(index, page):
    match = re.search(r'href="/member/([A-Za-z0-9_-]+)" class="top"', page)
    return match.group(1) if match else f"账号{index}"


def checkin_one(index, cookie):
    """给一个账号签到，返回 (是否成功, 结果说明)。"""
    cookie_header = "; ".join(f"{k}={v}" for k, v in cookie.items())
    status, final_url, page = fetch(cookie_header, DAILY_URL)
    label = account_label(index, page)
    if status == 403:
        return False, f"{label}：访问被拒绝（403），Cookie 可能已失效或触发了验证，请重新复制 Cookie"
    if status != 200:
        return False, f"{label}：签到页打开失败（状态码 {status}）"
    if "/signin" in final_url or "需要先登录" in page:
        return False, f"{label}：Cookie 已失效（被跳转到登录页），请重新登录 V2EX 后复制新的 Cookie"
    if "每日登录奖励已领取" in page:
        return True, f"{label}：今日已签到，无需重复领取"

    match = re.search(
        r"/mission/daily/redeem\?once=([A-Za-z0-9]+)", html.unescape(page)
    )
    if not match:
        if "A2" not in cookie:
            return False, f"{label}：Cookie 里缺少登录字段 A2，请确认复制的是登录后的整段 Cookie"
        return False, f"{label}：签到页里没找到领取入口，可能 Cookie 已失效或页面有变化"

    status, final_url, page = fetch(
        cookie_header, f"{BASE}/mission/daily/redeem?once={match.group(1)}"
    )
    if "/signin" in final_url:
        return False, f"{label}：Cookie 已失效（领取时被跳转到登录页），请重新复制 Cookie"
    if "已成功领取每日登录奖励" in page or "每日登录奖励已领取" in page:
        return True, f"{label}：签到成功，铜币已领取"

    # 领取后回签到页确认一次，避免误判
    status, final_url, page = fetch(cookie_header, DAILY_URL)
    if "每日登录奖励已领取" in page:
        return True, f"{label}：签到成功，铜币已领取"
    return False, f"{label}：已尝试领取但未能确认成功（状态码 {status}），请登录 V2EX 手动确认"


def push_failures(failures):
    """有失败才推送，全部失败攒成一条只发一次。"""
    if not failures:
        return
    content = "\n".join(f"❌ {item}" for item in failures)
    if send is None:
        log(f"⚠️ 通知文件 notify 不可用（{NOTIFY_ERROR}），无法推送失败通知，"
            "请检查青龙通知文件及其依赖。")
        return
    try:
        send("V2EX每日签到失败 ❌", content)
        log("已推送失败通知。")
    except Exception as exc:
        log(f"⚠️ 推送失败通知时出错：{type(exc).__name__}: {exc}")


def main():
    log("=== V2EX每日签到开始 ===")
    if send is None:
        log(f"⚠️ 未能加载青龙通知文件 notify（{NOTIFY_ERROR}），"
            "本次如有失败将无法推送，请检查青龙通知文件及其依赖。")
    raw = os.environ.get("V2EX_COOKIE", "")
    if not raw.strip():
        message = "未设置环境变量 V2EX_COOKIE，请按脚本头注释的方法复制整段 Cookie 后填入。"
        log(f"❌ {message}")
        push_failures([message])
        return 1
    accounts = parse_accounts(raw)
    if not accounts:
        message = "环境变量 V2EX_COOKIE 里没解析出任何 Cookie，请确认粘贴的是整段 Cookie。"
        log(f"❌ {message}")
        push_failures([message])
        return 1

    log(f"共 {len(accounts)} 个账号，开始逐个签到。")
    failures = []
    for index, cookie in enumerate(accounts, start=1):
        try:
            ok, message = checkin_one(index, cookie)
        except Exception as exc:  # 一个账号失败不影响其他账号
            ok = False
            message = f"账号{index}：签到出错：{type(exc).__name__}: {exc}"
        log(("✅ " if ok else "❌ ") + message)
        if not ok:
            failures.append(message)
        if index < len(accounts):
            time.sleep(1)

    if failures:
        log(f"=== 完成：{len(accounts) - len(failures)} 个成功，{len(failures)} 个失败 ===")
        push_failures(failures)
        return 1
    log("=== 完成：全部账号签到成功或今日已签到 ===")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # 兜底：未知错误也要留日志并推送，不静默失败
        message = f"脚本运行出错：{type(exc).__name__}: {exc}"
        log(f"❌ {message}")
        push_failures([message])
        sys.exit(1)
