#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
new Env('雷神加速器时长暂停')
cron: 0 3 * * *
版本：1.0.2
更新日期：2026-12-18
仓库地址：https://github.com/goooxyz/qinglong-scripts

脚本是干嘛的：
  每天凌晨 3 点检查一次雷神加速器是不是还在计时，如果还在计时就帮你暂停，
  防止忘记关加速器白白烧掉时长。已经暂停了就不动，不打扰你。

依赖：
  无，Python 标准库就能跑。

环境变量：
  LEIGOD_TOKEN（必填）：雷神账号的登录凭证 account_token。
    获取方法：电脑浏览器打开 https://www.leigod.com 登录账号，按 F12 打开开发者
    工具，点“网络”，刷新页面后找到 login 那个请求，在它的响应里找到
    account_token，复制下来填进来。
    一个账号填一条，多个账号就建多个同名变量。
    注意：这个凭证大约 7 天过期，到期脚本会推送提醒你，到时重新取一次填进来。
  LEIGOD_COOKIE（选填）：不想翻响应找凭证时，可以直接把浏览器登录后的 Cookie
    整串复制进来填这里，脚本会从里面取出 account_token 来用。一个账号一条，
    多个账号建多个同名变量。如果 Cookie 里没有这个凭证，脚本会告诉你，改用
    上面的 LEIGOD_TOKEN。
  LEIGOD_AUTH（选填）：如果不想用凭证，也可以填手机号和密码，格式是 手机号&密码，
    一个账号一条，多个账号建多个同名变量。账号密码登录现在经常要过验证，
    过不了脚本会推送提醒你改用上面的 LEIGOD_TOKEN。
  LEIGOD_NOTIFY_ON_NOOP（选填）：填 1 时即使已经暂停了也推送一次，默认已经暂停就不推送。

什么时候会收到推送：
  成功帮你暂停了会推送一次；
  凭证过期、登录失败、暂停失败也会推送一次告诉你原因。
"""

import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

VERSION = "1.0.0"
UPDATE_DATE = "2026-12-11"

try:
    from notify import send as ql_send
except Exception:
    ql_send = None

BASE = "https://webapi.leigod.com"


def log(msg):
    print(msg, flush=True)


def notify(title, content):
    if ql_send is None:
        log("推送不可用（notify.py 缺失），内容：" + title + " " + content)
        return
    try:
        ql_send(title, content)
    except Exception as e:
        log("推送失败：" + str(e))


def http_post_json(url, data, timeout=30):
    body = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0",
            "Referer": "https://www.leigod.com/",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            return {"code": str(e.code), "msg": "请求失败 HTTP " + str(e.code)}
    except Exception as e:
        return {"code": "net_error", "msg": str(e)}


def md5_hex(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def split_multi(raw, amp=False):
    """同名变量多条：换行或 | 分隔；amp=True 时 & 拼接也拆（单值凭证）。"""
    out = []
    for chunk in (raw or "").split("\n"):
        for p in chunk.split("|"):
            for p in (p.split("&") if amp else [p]):
                p = p.strip()
                if p and p not in out:
                    out.append(p)
    return out


def legacy_login(phone, password):
    """账号密码登录，成功返回 account_token，失败返回 (None, 原因)。"""
    data = {
        "username": phone,
        "password": md5_hex(password),
        "user_type": "0",
        "src_channel": "guanwang",
        "code": "8fAAIgr3HHmcX7JY",
        "country_code": 86,
        "lang": "en",
        "os_type": 5,
    }
    r = http_post_json(BASE + "/wap/login/bind", data)
    if str(r.get("code")) != "0":
        msg = str(r.get("msg") or r)
        if "captcha" in msg.lower() or "验证" in msg:
            return None, "登录要过验证，请改用 LEIGOD_TOKEN"
        return None, "登录失败：" + msg
    token = ((r.get("data") or {}).get("login_info") or {}).get("account_token") or (r.get("data") or {}).get("account_token")
    if not token:
        return None, "登录失败：没拿到凭证"
    return token, None


def get_user_info(token):
    """查账号状态，返回 (data, 失败原因)。"""
    r = http_post_json(BASE + "/api/user/info", {"account_token": token, "lang": "zh_CN"})
    if str(r.get("code")) != "0":
        return None, str(r.get("msg") or r)
    return r.get("data") or {}, None


def pause(token):
    """暂停计时，返回 (成功与否, 服务端消息)。"""
    r = http_post_json(BASE + "/api/user/pause", {"account_token": token, "lang": "zh_CN"})
    msg = str(r.get("msg") or "")
    if str(r.get("code")) == "0" or msg == "OK":
        return True, "OK"
    return False, msg or str(r)


def token_from_cookie(cookie):
    """从 Cookie 串里取 account_token，没有就返回 None。"""
    for name in ("account_token", "token", "auth_token", "leigod_token"):
        m = re.search(r"(?:^|[;\s])" + name + r"=([^;\s]+)", cookie or "")
        if m:
            return urllib.parse.unquote(m.group(1))
    return None


def mask(s):
    s = (s or "").strip()
    if len(s) <= 7:
        return s[:3] + "****" if len(s) > 3 else "****"
    return s[:3] + "****" + s[-4:]


def do_one(label, token):
    """处理一个账号，返回 (结果行, 是否失败)。"""
    info, err = get_user_info(token)
    if info is None:
        msg = "❌ 账号【%s】失败：%s" % (label, err)
        if "过期" in err or "token" in err.lower() or "登录" in err or "失效" in err:
            msg += "（凭证过期了，请重新获取 LEIGOD_TOKEN）"
        log(msg)
        return msg, True
    if str(info.get("pause_status_id")) == "1":
        msg = "账号【%s】已经暂停过了，不用再停" % label
        log(msg)
        return msg, False
    ok, msg2 = pause(token)
    if not ok:
        if "paused" in msg2.lower() or "已经暂停" in msg2:
            msg = "账号【%s】已经暂停过了，不用再停" % label
            log(msg)
            return msg, False
        msg = "❌ 账号【%s】暂停失败：%s" % (label, msg2)
        log(msg)
        return msg, True
    info2, _ = get_user_info(token)
    if info2 is not None and str(info2.get("pause_status_id")) == "1":
        msg = "账号【%s】已暂停，时长不再扣了" % label
    else:
        msg = "账号【%s】暂停接口返回成功，请在客户端里确认一下状态" % label
    log(msg)
    return msg, False


def main():
    notify_on_noop = os.environ.get("LEIGOD_NOTIFY_ON_NOOP", "") == "1"
    results = []
    fail_results = []
    failed = 0
    acted = 0

    tokens = split_multi(os.environ.get("LEIGOD_TOKEN", ""), amp=True)
    for cookie in split_multi(os.environ.get("LEIGOD_COOKIE", "")):
        token = token_from_cookie(cookie)
        if token and token not in tokens:
            tokens.append(token)
        elif not token:
            msg = "❌ Cookie 里没找到凭证 account_token，请改填 LEIGOD_TOKEN"
            log(msg)
            results.append(msg)
            fail_results.append(msg)
            failed += 1
    for idx, token in enumerate(tokens, 1):
        msg, is_fail = do_one("凭证%d %s" % (idx, mask(token)), token)
        results.append(msg)
        if is_fail:
            fail_results.append(msg)
            failed += 1
        elif "已暂停，时长不再扣了" in msg or "请在客户端里确认" in msg:
            acted += 1

    if not tokens:
        auths = split_multi(os.environ.get("LEIGOD_AUTH", ""))
        if len(auths) == 1 and auths[0].count("&") >= 3:
            parts = auths[0].split("&"); rebuilt = []; i = 0
            while i < len(parts):
                if re.fullmatch(r"1\d{10}", parts[i].strip()) and i + 1 < len(parts):
                    rebuilt.append(parts[i].strip() + "&" + parts[i + 1]); i += 2
                else:
                    i += 1
            if len(rebuilt) >= 2:
                auths = rebuilt
        if not auths:
            msg = "❌ 没配账号：请在青龙面板建环境变量 LEIGOD_TOKEN（凭证）、LEIGOD_COOKIE（浏览器 Cookie）或 LEIGOD_AUTH（手机号&密码）"
            log(msg)
            results.append(msg)
            notify("雷神加速器时长暂停失败 ❌", "\n".join(fail_results + [msg]))
            return 1
        for idx, auth in enumerate(auths, 1):
            if "&" in auth:
                phone, password = auth.split("&", 1)
            elif ";" in auth:
                phone, password = auth.split(";", 1)
            else:
                msg = "❌ 账号%d配置不对：请填成 手机号&密码 的格式" % idx
                log(msg)
                results.append(msg)
                fail_results.append(msg)
                failed += 1
                continue
            phone, password = phone.strip(), password.strip()
            token, err = legacy_login(phone, password)
            if token is None:
                msg = "❌ 账号【%s】失败：%s" % (mask(phone), err)
                log(msg)
                results.append(msg)
                fail_results.append(msg)
                failed += 1
                continue
            msg, is_fail = do_one(mask(phone), token)
            results.append(msg)
            if is_fail:
                fail_results.append(msg)
                failed += 1
            elif "已暂停，时长不再扣了" in msg or "请在客户端里确认" in msg:
                acted += 1

    if failed:
        notify("雷神加速器时长暂停失败 ❌", "\n".join(fail_results))
        return 1
    if acted or notify_on_noop:
        notify("雷神加速器时长暂停", "\n".join(results))
    total = len(results)
    log("全部完成：共 %d 个账号，暂停 %d 个，失败 %d 个" % (total, acted, failed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
