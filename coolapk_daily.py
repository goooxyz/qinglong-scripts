# new Env('酷安每日登录')
# cron: 10 8 * * *
# 酷安每日登录
# 每天自动登录一次酷安，算每日活跃/签到。
# 仓库地址：https://github.com/goooxyz/qinglong-scripts
# 依赖：无（只用 Python 自带的标准库）
# 环境变量：
#   COOLAPK_AUTH（必填）：酷安 App 的登录信息（一串 JSON）
#     获取方法：手机用 Reqable 抓包，冷启动酷安进一遍“我的”页面，
#     导出 HAR 文件后从里面提取；多个账号就建多个同名变量，一个账号一条
#   COOLAPK_NOTIFY_ON_SUCCESS（可选）：填 1 成功也推送，默认成功不推送
# 什么时候会收到推送：
#   登录信息过期、登录失败时推送一次；每天成功默认不推送。
# 要注意什么：
#   登录信息会过期，失效了重新抓一份更新变量。
# 版本：1.0.0
# 更新日期：2026-12-14

import json
import os
import sys
import urllib.error
import urllib.request

BASE = "https://api.coolapk.com"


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
    accounts = []
    raw = os.environ.get("COOLAPK_AUTH", "")
    for line in raw.splitlines():
        if line.strip():
            accounts.append(line.strip())
    if not accounts:
        print("❌ 缺少环境变量 COOLAPK_AUTH")
        return 1
    notify = load_notify()
    lines, failed = [], 0
    for i, raw in enumerate(accounts, 1):
        tag = ("账号%d " % i) if len(accounts) > 1 else ""
        try:
            auth = json.loads(raw)
        except Exception:
            print("❌ %sCOOLAPK_AUTH 不是有效 JSON" % tag)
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
