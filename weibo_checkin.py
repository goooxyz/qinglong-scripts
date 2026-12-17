#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
new Env('微博超话签到')
cron: 0 8 * * *
"""
# 微博超话批量签到脚本（青龙面板用）
#
# 版本：1.0.4
# 更新日期：2026-12-17
# 仓库地址：https://github.com/goooxyz/qinglong-scripts
# 依赖：无，不用安装任何东西，青龙自带 Python3 就能跑。
#
# 这个脚本是干嘛的：
#   每天自动把你关注的所有超话签到一遍，已经签过的自动跳过，
#   不用你每天手动一个一个点。只签到，不发帖、不关注、不取关。
#
# 青龙里这样配：
#   定时任务：新建任务，名称 微博超话签到，命令 task weibo_checkin.py，
#   定时规则 0 8 * * *（每天 08:00 跑一次）。
#
#   环境变量（共 2 个，1 个必填、1 个可选）：
#
#   WEIBO_COOKIE（必填）
#     填什么：登录微博后浏览器里的 Cookie，完整一串
#     在哪找：电脑浏览器打开 weibo.com 登录你的微博账号，
#     按 F12 打开开发者工具 → 应用（Application）→ Cookie → weibo.com，
#     把 SUB、SUBP、SCF、ALF、WBPSESS、XSRF-TOKEN 这些项拼成一串，
#     格式是：名字=值; 名字=值; 名字=值……
#     青龙里填：直接把整串粘贴进变量值，不用加引号。
#
#   多账号：
#     不用在变量名后加序号。青龙面板 → 环境变量 → 新建变量，
#     名称都填 WEIBO_COOKIE，一个账号建一条，值各填一组 Cookie，
#     备注写账号 1 / 账号 2 区分开就行。
#     其他变量只建一条，所有账号共用。
#
#   WEIBO_NOTIFY_ON_NOOP（可选）
#     设为 1 时，每天签到全都完成后也推送一条结果；默认不推，
#     只有下面这些情况才推送。
#
#   什么时候会收到推送：
#     有超话签到失败、Cookie 失效、拉不到超话列表、凭据没配或格式不对、
#     缺少依赖。平时每天全部签到成功、或全部已经签过时默认不打扰。
#     推送走青龙自带的通知渠道，在青龙里配好通知渠道就能收到。
#
# 注意：
# - Cookie 只填在青龙环境变量里，绝不要写进脚本里，也不要发给别人。
# - 微博的 Cookie 大约 7 天就会失效，失效后脚本会推送提醒你，
#   到时按上面的方法重新登录、复制一份新的 Cookie，
#   把青龙里旧的那条 WEIBO_COOKIE 换掉就行。
# - 每天跑一次就够了，签到之间脚本会自动停 5 到 10 秒，别一天跑好几次。

import json
import os
import re
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    from notify import send as ql_send
except ImportError:
    ql_send = None

REQUIRED_MODULES = []

BASE = "https://m.weibo.cn"
MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148"
)

LIST_IDS = ["100803_-_followsuper", "100803_-_page_my_follow_super"]


def _headers(cookie):
    return {
        "User-Agent": MOBILE_UA,
        "Referer": "https://m.weibo.cn/",
        "Accept": "application/json, text/plain, */*",
        "X-Requested-With": "XMLHttpRequest",
        "MWeibo-Pwa": "1",
        "Cookie": cookie,
    }


def _get(url, cookie, timeout=20):
    req = urllib.request.Request(url, headers=_headers(cookie))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")
            return e.code, json.loads(body)
        except Exception:
            return e.code, {}
    except Exception:
        return 0, {}


def _split_cookie_accounts(values):
    """青龙同名变量多条用 & 拼接整串 Cookie，按 SUB= 出现位置拆回多账号。"""
    out = []
    for v in values:
        if v.count("SUB=") < 2:
            out.append(v); continue
        pieces, start = [], 0
        for m in re.finditer(r"&", v):
            head, tail = v[start:m.start()], v[m.start()+1:]
            if "SUB=" in head:
                nxt = tail
                # 新 Cookie 第一个字段在 ; 前，若标志字段在第一个 ; 段内或紧随其后字段，视为拼接点
                first_seg = nxt.split(";")[0]
                if "SUB=" in first_seg or re.match(r"[^&;]+=.*SUB=", nxt.split("&")[0]):
                    pieces.append(v[start:m.start()].strip(" &"))
                    start = m.start() + 1
        pieces.append(v[start:].strip(" &"))
        out += [x for x in pieces if x]
    return out


def load_cookies():
    raw = os.environ.get("WEIBO_COOKIE", "")
    if not raw.strip():
        raise ValueError("缺少环境变量 WEIBO_COOKIE，请在青龙环境变量里配置")
    cookies = []
    for line in raw.replace("\r", "\n").split("\n"):
        for token in line.split("|"):
            token = token.strip()
            if token:
                cookies.append(token)
    cookies = _split_cookie_accounts(cookies)
    if not cookies:
        raise ValueError("WEIBO_COOKIE 为空，请在青龙环境变量里配置")
    for c in cookies:
        if "SUB=" not in c:
            raise ValueError("WEIBO_COOKIE 格式不对，应为登录微博后浏览器里的完整 Cookie")
    return cookies


def fetch_login(cookie):
    status, result = _get(BASE + "/api/config", cookie)
    if status != 200:
        return False, ""
    data = result.get("data") or {}
    return bool(data.get("login")), data.get("st") or ""


def fetch_topics(cookie):
    for container_id in LIST_IDS:
        topics = []
        since_id = ""
        for _ in range(10):
            url = BASE + "/api/container/getIndex?containerid=" + container_id
            if since_id:
                url += "&since_id=" + urllib.parse.quote(since_id)
            status, result = _get(url, cookie)
            if status != 200 or result.get("ok") != 1:
                break
            data = result.get("data") or {}
            for card in data.get("cards") or []:
                group = card.get("card_group") or [card]
                for item in group:
                    if str(item.get("card_type")) != "8" or not item.get("buttons"):
                        continue
                    name = item.get("title_sub") or ""
                    if not name:
                        continue
                    button = item["buttons"][0]
                    btn_name = button.get("name") or ""
                    btn_scheme = button.get("scheme") or ""
                    done = btn_name in ("已签", "已签到") or not btn_scheme
                    topics.append({
                        "name": name,
                        "scheme": btn_scheme if not done else "",
                        "done": done,
                    })
            since_id = (data.get("cardlistInfo") or {}).get("since_id") or ""
            if not since_id:
                break
            time.sleep(random.uniform(5, 10))
        if topics:
            return topics
    return []


def sign_one(cookie, scheme, st):
    url = scheme if scheme.startswith("http") else BASE + scheme
    sep = "&" if "?" in url else "?"
    url = url + sep + "st=" + urllib.parse.quote(st)
    status, result = _get(url, cookie)
    if status != 200:
        return False, f"请求失败（HTTP {status}）"
    if result.get("errno") == "100015" or "验签" in str(result) or "验证" in str(result):
        return None, "需要重新确认登录状态"
    msg = result.get("msg") or ""
    ok = result.get("ok") == 1 or "成功" in msg or "已签到" in msg
    return ok, msg or ("签到成功" if ok else "签到失败，请看青龙日志")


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
    notify("微博超话签到失败：缺少依赖", msg)
    return False


def main():
    if not check_dependencies():
        return 1
    try:
        cookies = load_cookies()
    except ValueError as e:
        print(f"❌ {e}")
        notify("微博超话签到失败：凭据配置错误",
               f"{e}\n请检查青龙环境变量 WEIBO_COOKIE，填登录微博后浏览器里的完整 Cookie")
        return 1

    notify_on_noop = os.environ.get("WEIBO_NOTIFY_ON_NOOP", "0").strip() == "1"
    multi = len(cookies) > 1

    done_list = []
    signed_list = []
    failed_list = []
    problems = []
    failed = 0

    for idx, cookie in enumerate(cookies, 1):
        tag = f"账号{idx} " if multi else ""
        print(f"── {tag}开始签到 ──")

        login, st = fetch_login(cookie)
        if not login:
            print(f"❌ {tag}Cookie 已失效，请重新登录微博、复制新的 Cookie 更新青龙变量 WEIBO_COOKIE")
            problems.append(f"{tag}Cookie 已失效，请重新登录微博、复制新的 Cookie，"
                            "更新青龙环境变量 WEIBO_COOKIE 后再跑一次")
            failed += 1
            continue

        topics = fetch_topics(cookie)
        if not topics:
            print(f"❌ {tag}拉不到超话列表，可能是网络问题，请看青龙日志，次日会自动重试")
            problems.append(f"{tag}拉不到超话列表，可能是网络问题，请看青龙日志")
            failed += 1
            continue

        print(f"🔍 {tag}共关注 {len(topics)} 个超话")
        for i, topic in enumerate(topics):
            name = topic["name"]
            if topic["done"]:
                print(f"⏭️ {tag}{name}：今日已签到，跳过")
                done_list.append(f"{tag}{name}")
                continue
            ok, msg = sign_one(cookie, topic["scheme"], st)
            if ok is None:
                login, st = fetch_login(cookie)
                if login:
                    ok, msg = sign_one(cookie, topic["scheme"], st)
            if ok:
                print(f"✅ {tag}{name}：签到成功")
                signed_list.append(f"{tag}{name}")
            else:
                print(f"❌ {tag}{name}：签到失败（{msg}）")
                failed += 1
                failed_list.append(f"{tag}{name}（{msg}）")
            if i < len(topics) - 1:
                time.sleep(random.uniform(5, 10))

    if signed_list or failed_list or problems:
        body = ""
        if signed_list:
            body += f"签到成功（{len(signed_list)} 个）：\n" + "\n".join(signed_list) + "\n\n"
        if done_list:
            body += f"今日已签过（{len(done_list)} 个），跳过。\n\n"
        if failed_list:
            body += "签到失败：\n" + "\n".join(failed_list) + "\n\n"
        if problems:
            body += "账号问题：\n" + "\n".join(problems) + "\n\n"
        body += "请看青龙日志，失败项次日会自动重试。"
        notify("微博超话签到成功 ✅" if not failed_list and not problems else "微博超话签到失败 ❌",
               body.rstrip())
    elif notify_on_noop:
        notify("微博超话签到完成", f"全部 {len(done_list)} 个超话今日已签过，无需再签。")

    if failed == 0:
        print(f"🎉 全部签到完成：新签 {len(signed_list)} 个，已签过 {len(done_list)} 个")
    else:
        print(f"⚠️ 有 {failed} 个失败，请看上面日志")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
