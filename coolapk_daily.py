# new Env('酷安每日登录')
# cron: 10 8 * * *
# 酷安每日登录
# 每天自动登录一次酷安，算每日活跃/签到。
# 仓库地址：https://github.com/goooxyz/qinglong-scripts
# 依赖：无（只用 Python 自带的标准库）
# 环境变量：
#   COOLAPK_AUTH（必填）：一整段 cURL 文本，不用自己拼、不用改，原样粘贴
#     获取方法（手机上操作，约 1 分钟）：
#       1. 打开 Reqable，点开始抓包
#       2. 打开酷安，进一遍“我的”页面
#       3. 回 Reqable 停抓包，在搜索框搜 profile
#       4. 找到 api.coolapk.com/v6/user/profile 这条，长按它（或点开后点右上角菜单）
#       5. 选“复制 cURL”（也可能叫导出 cURL），把复制到的整段文字
#          原样粘贴到青龙环境变量 COOLAPK_AUTH 的值里，保存即可
#     多个账号就建多个同名变量，一个账号一条
#   COOLAPK_NOTIFY_ON_SUCCESS（可选）：填 1 成功也推送，默认成功不推送
# 什么时候会收到推送：
#   登录信息过期、登录失败时推送一次；每天成功默认不推送。
# 要注意什么：
#   复制到的文字里有你的登录信息，只填进自己的青龙，不要发给别人。
#   登录信息会过期，失效了按上面步骤重新复制一份更新变量。
# 版本：1.0.2
# 更新日期：2026-12-14

import json
import os
import re
import shlex
import sys
import urllib.error
import urllib.request

BASE = "https://api.coolapk.com"
DROP_HEADERS = {"host", "connection", "accept-encoding", "content-length"}


def load_notify():
    try:
        from notify import send
        return send
    except Exception:
        return None


def http(path, headers):
    url = path if path.startswith("http") else BASE + path
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            return e.code, {}
    except Exception as e:
        return 0, {"message": str(e)}


def parse_curl(text):
    """把 Reqable 复制的 cURL 文本解析成 {headers, urls}。"""
    text = text.replace("\\\r\n", " ").replace("\\\n", " ")
    parts = shlex.split(text)
    headers, url = {}, ""
    i = 0
    while i < len(parts):
        p = parts[i]
        if p in ("-H", "--header") and i + 1 < len(parts):
            name, _, value = parts[i + 1].partition(":")
            if name.strip().lower() not in DROP_HEADERS:
                headers[name.strip()] = value.strip()
            i += 2
        elif p in ("-b", "--cookie") and i + 1 < len(parts):
            headers["Cookie"] = parts[i + 1]
            i += 2
        elif p.startswith("http://") or p.startswith("https://"):
            url = p
            i += 1
        else:
            i += 1
    if not headers:
        raise ValueError("cURL 里没找到请求头")
    urls = {}
    if "/v6/user/profile" in url:
        urls["profile"] = url
    elif url:
        urls["profile"] = url
    return {"headers": headers, "urls": urls}


def parse_auth(raw):
    raw = raw.strip()
    if raw.startswith("curl"):
        return parse_curl(raw)
    return json.loads(raw)  # 兼容旧版 JSON 写法


def split_accounts(raw):
    raw = raw.strip()
    if not raw:
        return []
    if raw.startswith("curl"):
        chunks = re.split(r"(?m)^(?=curl\s)", raw)
        return [c.strip() for c in chunks if c.strip()]
    return [line.strip() for line in raw.splitlines() if line.strip()]


def run_account(auth, tag):
    headers = auth["headers"] if isinstance(auth, dict) and "headers" in auth else auth
    urls = auth.get("urls", {}) if isinstance(auth, dict) else {}
    status, cfg = http(urls.get("loadConfig", "/v6/account/loadConfig"), headers)
    status2, prof = http(urls.get("profile", "/v6/user/profile"), headers)
    data = prof.get("data") or {}
    if status2 == 200 and data:
        name = data.get("username") or ""
        print("✅ %s酷安登录成功 %s" % (tag, name))
        return True, "%s酷安登录成功 %s" % (tag, name)
    msg = prof.get("message") or cfg.get("message") or ("HTTP %s" % status2)
    print("❌ %s酷安登录失败：%s" % (tag, msg))
    return False, "%s酷安登录失败：%s（登录信息可能过期，重新抓一份）" % (tag, msg)


def main():
    accounts = split_accounts(os.environ.get("COOLAPK_AUTH", ""))
    if not accounts:
        print("❌ 缺少环境变量 COOLAPK_AUTH")
        return 1
    notify = load_notify()
    lines, failed = [], 0
    for i, raw in enumerate(accounts, 1):
        tag = ("账号%d " % i) if len(accounts) > 1 else ""
        try:
            auth = parse_auth(raw)
        except Exception:
            print("❌ %sCOOLAPK_AUTH 看不懂：请按脚本头说明复制整段 cURL 原样粘贴" % tag)
            failed += 1
            continue
        ok, msg = run_account(auth, tag)
        lines.append(msg)
        if not ok:
            failed += 1
    if notify and (failed or os.environ.get("COOLAPK_NOTIFY_ON_SUCCESS") == "1"):
        notify("酷安每日登录" + ("失败 ❌" if failed else "成功 ✅"), "\n".join(lines))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
