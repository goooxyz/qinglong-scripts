#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
new Env('联想延保签到')
cron: 30 8 * * *
"""
# 联想延保每日签到脚本（青龙面板用）
#
# 版本：1.0.25
# 更新日期：2026-12-22
# 仓库地址：https://github.com/goooxyz/qinglong-scripts
# 依赖：无，不用安装任何东西，青龙自带 Python3 就能跑。
#
# 这个脚本是干嘛的：
#   每天自动帮你去联想俱乐部签到一次，领延保天数、乐豆和积分，
#   已经签过的自动跳过。签到页的日常浏览任务（浏览几秒得乐豆）
#   和会员中心“天天赚乐豆”的浏览任务也会顺带做掉，
#   联想乐享AI的每日签到（每天 +10 乐豆，连签还有额外奖励）
#   也会一起签掉，已经签过的自动跳过；乐享AI的每日互动任务
#   每天能领 3 次、每次 +10 乐豆，脚本会发三句话把 3 次领满；
#   进社区的「每日登陆社区」积分（每天 +5 分）也会顺带领掉，
#   已经领过的自动跳过。商城的 0 元抽奖也会每天看一遍，
#   有进行中还没参加的免费抽奖就自动参加，参加过的自动跳过，
#   只参加 0 元的，不花钱、不下单。
#   签完还会查一下当前累计的延保券天数、
#   积分和乐豆总数，一起写进日志和推送里。
#   只签到和查询，不发帖、不买东西。
#
# 青龙里这样配：
#   定时任务：新建任务，名称 联想延保签到，命令 task lenovo_checkin.py，
#   定时规则 30 8 * * *（每天 08:30 跑一次）。
#
#   环境变量（共 2 个，2 个都要填）：
#
#   LENOVO_AUTH（必填）
#     填什么：登录联想智选 App 的手机号和密码，写在一个变量里，
#     中间用一个 & 隔开，格式是：手机号&密码
#     比如：13000000000&你的密码
#     注意：手机号在前、密码在后，& 前后不要加空格，
#     青龙里填的时候整串粘贴，不用加引号。
#
#   LENOVO_BASEINFO（必填）
#     填什么：登录联想智选 App 时请求头里的 baseinfo，一长串字母数字
#     在哪找，有两个办法：
#     办法一（最省事）：如果你以前用过签到盒，打开青龙面板
#       Wenmoux_checkbox_master 目录下的 config.yml，
#       把 lenovo 那一项里 baseinfo 的值整串复制过来。
#     办法二：手机上装一个抓包工具，打开联想智选 App 重新登录一次，
#       在登录请求里找到请求头 baseinfo，把它的值整串复制下来。
#     注意：baseinfo 里是你那台手机的信息，别人的不能用，
#       换手机之后要重新抓一份再更新。
#
#   多账号：
#     不用在变量名后加序号。青龙面板 → 环境变量 → 新建变量，
#     LENOVO_AUTH、LENOVO_BASEINFO 两个变量名各建多条，
#     一个账号建一条，两个变量按顺序一一对应
#     （账号 1 对 baseinfo 1），备注写账号 1 / 账号 2 区分开就行。
#
#   什么时候会收到推送：
#     每次运行完都会推送全部结果：延保签到、日常浏览任务、
#     天天赚乐豆、乐享AI签到/互动各自完成了多少、
#     本次运行获得了什么，以及累计的延保券、积分和乐豆总数。
#     签到失败、账号或密码不对、登录状态失效、
#     环境变量没配或格式不对、缺少依赖时也会推送说明。
#     推送走青龙自带的通知渠道，在青龙里配好通知渠道就能收到。
#
# 注意：
# - 账号、密码、baseinfo 只填在青龙环境变量里，
#   绝不要写进脚本里，也不要发给别人。
# - 每天跑一次就够了，别一天跑好几次。
# - 联想账号密码改了之后，记得同步更新青龙里的环境变量。

import base64
import json
import os
import random
import re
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

AES_KEY = b"nihao_liu#zh*9@7"
AES_IV = b"A*8@Stii_jin)*%6"

LOGIN_URL = "https://uss.lenovomm.com/authen/1.2/tgt/user/get"
ST_URL = "https://uss.lenovomm.com/authen/1.2/st/get"
SESSION_URL = "https://api.club.lenovo.cn/users/getSessionID"
SIGN_URL = "https://api.club.lenovo.cn/signin/v2/add"

CLUB_UA = "LenovoClub/4.1.2 (iPad; iOS 13.6; Scale/2.00)"
SIGN_UA = "Apache-HttpClient/UNAVAILABLE (java 1.5)"

# --- 纯 Python 实现的 AES-128 加密（只加密，不用解密） ---

_SBOX = [
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b,
    0xfe, 0xd7, 0xab, 0x76, 0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0,
    0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0, 0xb7, 0xfd, 0x93, 0x26,
    0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2,
    0xeb, 0x27, 0xb2, 0x75, 0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0,
    0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84, 0x53, 0xd1, 0x00, 0xed,
    0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f,
    0x50, 0x3c, 0x9f, 0xa8, 0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5,
    0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2, 0xcd, 0x0c, 0x13, 0xec,
    0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14,
    0xde, 0x5e, 0x0b, 0xdb, 0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c,
    0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79, 0xe7, 0xc8, 0x37, 0x6d,
    0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f,
    0x4b, 0xbd, 0x8b, 0x8a, 0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e,
    0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e, 0xe1, 0xf8, 0x98, 0x11,
    0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f,
    0xb0, 0x54, 0xbb, 0x16,
]
_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36]


def _xtime(a):
    a <<= 1
    if a & 0x100:
        a ^= 0x11b
    return a & 0xff


def _mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xtime(a)
        b >>= 1
    return r


def _expand_key(key):
    w = [list(key[i * 4:(i + 1) * 4]) for i in range(4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = t[1:] + t[:1]
            t = [_SBOX[b] for b in t]
            t[0] ^= _RCON[i // 4 - 1]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    return [bytes(sum(w[4 * r:4 * r + 4], [])) for r in range(11)]


def _aes128_encrypt_block(key, block):
    rk = _expand_key(key)
    state = bytes(s ^ k for s, k in zip(block, rk[0]))
    for rnd in range(1, 10):
        state = bytes(_SBOX[b] for b in state)
        s = bytearray(16)
        for row in range(4):
            for col in range(4):
                s[col * 4 + row] = state[((col + row) % 4) * 4 + row]
        state = bytes(s)
        s = bytearray(16)
        for col in range(4):
            a = state[col * 4:(col + 1) * 4]
            s[col * 4 + 0] = _mul(a[0], 2) ^ _mul(a[1], 3) ^ a[2] ^ a[3]
            s[col * 4 + 1] = a[0] ^ _mul(a[1], 2) ^ _mul(a[2], 3) ^ a[3]
            s[col * 4 + 2] = a[0] ^ a[1] ^ _mul(a[2], 2) ^ _mul(a[3], 3)
            s[col * 4 + 3] = _mul(a[0], 3) ^ a[1] ^ a[2] ^ _mul(a[3], 2)
        state = bytes(s)
        state = bytes(x ^ k for x, k in zip(state, rk[rnd]))
    state = bytes(_SBOX[b] for b in state)
    s = bytearray(16)
    for row in range(4):
        for col in range(4):
            s[col * 4 + row] = state[((col + row) % 4) * 4 + row]
    state = bytes(s)
    return bytes(x ^ k for x, k in zip(state, rk[10]))


def _aes_cbc_encrypt_hex(text):
    data = text.encode("utf-8")
    pad = 16 - (len(data) % 16)
    data = data + bytes([pad]) * pad
    out = b""
    prev = AES_IV
    for i in range(0, len(data), 16):
        block = bytes(a ^ b for a, b in zip(data[i:i + 16], prev))
        prev = _aes128_encrypt_block(AES_KEY, block)
        out += prev
    return out.hex()


def _http(method, url, headers=None, body=None, timeout=20):
    data = body.encode("utf-8") if isinstance(body, str) else body
    req = urllib.request.Request(url, data=data, method=method,
                                 headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            return e.code, e.read().decode("utf-8", "replace")
        except Exception:
            return e.code, ""
    except Exception:
        return 0, ""


def _parse_json(text):
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _split_env(name):
    raw = os.environ.get(name, "")
    values = []
    for line in raw.replace("\r", "\n").split("\n"):
        for token in line.split("|"):
            token = token.strip()
            if token:
                values.append(token)
    return values


def load_accounts():
    auths = _split_env("LENOVO_AUTH")
    # 青龙同名变量多条时用 & 拼成一个值：
    # 手机号1&密码1&手机号2&密码2。按 11 位手机号拆回多账号。
    if len(auths) == 1 and auths[0].count("&") >= 3:
        parts = auths[0].split("&")
        rebuilt = []
        i = 0
        while i < len(parts):
            if re.fullmatch(r"1\d{10}", parts[i].strip()) and i + 1 < len(parts):
                rebuilt.append(parts[i].strip() + "&" + parts[i + 1])
                i += 2
            else:
                i += 1
        if len(rebuilt) >= 2:
            auths = rebuilt
    accounts = []
    passwords = []
    if auths:
        for item in auths:
            sep = "&" if "&" in item else ";"
            parts = item.split(sep, 1)
            if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
                raise ValueError("LENOVO_AUTH 格式不对，应为：手机号&密码，"
                                 "手机号在前、密码在后，中间一个 &")
            accounts.append(parts[0].strip())
            passwords.append(parts[1].strip())
    else:
        accounts = _split_env("LENOVO_ACCOUNT")
        passwords = _split_env("LENOVO_PASSWORD")
    baseinfos = _split_env("LENOVO_BASEINFO")
    if not accounts:
        raise ValueError("缺少环境变量 LENOVO_AUTH，请在青龙环境变量里配置联想账号，"
                         "格式是：手机号&密码")
    if len(passwords) < len(accounts):
        raise ValueError("密码条数比账号少，"
                         "请按顺序给每个账号都配一条密码")
    if not baseinfos:
        raise ValueError("缺少环境变量 LENOVO_BASEINFO，"
                         "获取办法写在脚本开头的注释里")
    # baseinfo 是设备信息，一条时多账号共用；多条时按顺序对应。
    while len(baseinfos) < len(accounts):
        baseinfos.append(baseinfos[0])
    result = []
    for i, account in enumerate(accounts):
        result.append((account, passwords[i], baseinfos[i]))
    return result


def _decode_baseinfo(baseinfo):
    try:
        text = base64.b64decode(baseinfo).decode("utf-8")
        info = json.loads(text)
        if not isinstance(info, dict) or not info.get("imei"):
            return None
        return info
    except Exception:
        return None


def _login(account, password, info):
    params = {
        "lang": "zh-CN-#Hans",
        "source": "android:com.lenovo.club.app-V4.2.5",
        "deviceidtype": "mac",
        "deviceid": info.get("imei", ""),
        "devicecategory": "unknown",
        "devicevendor": info.get("phoneManufacturer", ""),
        "devicefamily": "unknown",
        "devicemodel": info.get("phoneModel", ""),
        "osversion": info.get("systemVersion", ""),
        "osname": "Android",
        "password": password,
    }
    body = urllib.parse.urlencode(params)
    url = LOGIN_URL + "?msisdn=" + urllib.parse.quote(account)
    status, text = _http("POST", url, {
        "Content-Type": "application/x-www-form-urlencoded",
        "User-Agent": CLUB_UA,
    }, body)
    if status != 200:
        import re as _re
        code = _re.search(r"<Code>(.+?)</Code>", text)
        if code and code.group(1) == "USS-0101":
            return None, "账号或密码不对，请检查青龙环境变量 LENOVO_AUTH"
        return None, f"登录请求失败（HTTP {status}），请稍后重试"
    import re
    m = re.search(r"<Value>(.+?)</Value>", text)
    if not m:
        return None, "账号或密码不对，请检查青龙环境变量 LENOVO_AUTH"
    ticket = m.group(1)
    params = {
        "lpsutgt": ticket,
        "source": "ios:Lenovo:club:4.1.0",
        "lang": "zh-CN",
        "realm": "club.lenovo.com.cn",
    }
    status, text = _http("GET", ST_URL + "?" + urllib.parse.urlencode(params), {
        "User-Agent": CLUB_UA,
    })
    if status != 200:
        return None, f"登录换票失败（HTTP {status}）"
    m = re.search(r"<Value>(.+?)</Value>", text)
    if not m:
        return None, "登录换票失败，请稍后重试"
    return m.group(1), ""


def _get_session(ticket, baseinfo, deviceid):
    headers = {
        "baseinfo": baseinfo,
        "unique": deviceid,
        "User-Agent": CLUB_UA,
        "token": "",
        "Authorization": "Lenovosso " + ticket,
        "itemid": "1",
        "sversion": "0",
        "X-Lenovo-APPID": "1",
        "versionCode": "1000082",
    }
    payload = json.dumps(
        {"sessionid": "Lenovosso " + ticket,
         "time": str(int(time.time() * 1000))},
        separators=(",", ":"))
    url = SESSION_URL + "?s=" + _aes_cbc_encrypt_hex(payload)
    status, text = _http("GET", url, headers)
    if status != 200:
        return None, f"获取登录状态失败（HTTP {status}）"
    data = _parse_json(text)
    res = data.get("res") or {}
    if not res.get("sessionid"):
        msg = res.get("error_CN") or data.get("msg") or "获取登录状态失败"
        return None, str(msg)
    return {
        "lenovoid": res.get("lenovoid"),
        "sessionid": res.get("sessionid"),
        "token": res.get("token"),
        "cookiekey": res.get("cookiekey") or "cerp-passport",
        "cookieval": res.get("cookieval") or "",
    }, ""


def _sign(session, baseinfo, deviceid):
    headers = {
        "baseinfo": baseinfo,
        "unique": deviceid,
        "User-Agent": SIGN_UA,
        "token": session.get("token") or "",
        "Authorization": "Lenovo " + str(session.get("sessionid") or ""),
        "itemid": "1",
        "sversion": "0",
        "X-Lenovo-APPID": "1",
        "versionCode": "1000082",
        "Content-Type": "text/json",
    }
    payload = json.dumps(
        {"uid": str(session.get("lenovoid") or ""),
         "imei": deviceid,
         "source": "0",
         "sessionid": "Lenovo " + str(session.get("sessionid") or ""),
         "time": str(int(time.time() * 1000))},
        separators=(",", ":"))
    status, text = _http("POST", SIGN_URL, headers,
                         _aes_cbc_encrypt_hex(payload))
    data = _parse_json(text)
    res = data.get("res") or {}
    if "已签到" in text or res.get("error_code") == 20813:
        return "done", "", "", res.get("continueCount") or 0
    if status != 200:
        snippet = (text or "").strip().replace("\n", " ")[:200]
        return "fail", f"签到请求失败（HTTP {status}）{snippet}", "", 0
    if data.get("status") != 0:
        msg = res.get("error_CN") or data.get("msg") or "签到失败"
        return "fail", urllib.parse.unquote(str(msg)), "", 0
    res = data.get("res") or {}
    reward = (res.get("rewardTips") or "").replace("\n", "、")
    days = res.get("continueCount") or 0
    if res.get("success"):
        return "ok", "", reward, days
    return "done", "", reward, days



def _daily_login_points(session):
    """领「每日登陆社区」积分，返回 (本次到账分, 今日此前已领分)。

    2026-12-21 抓包确认的链路：带登录 cookie 打开社区首页后，
    首页的 circle.php 请求会把论坛登录态建好，再进个人中心
    （center / home.html?mod=space）服务端就发每日登陆积分。
    只请求首页不进个人中心不发分。是否到账以积分记录页
    前后对比为准，不凭请求成功就报领到。
    """
    if not session.get("cookieval"):
        return 0, 0
    import http.cookiejar
    ua = ("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
    jar = http.cookiejar.CookieJar()
    jar.set_cookie(http.cookiejar.Cookie(
        0, session.get("cookiekey", "cerp-passport"),
        session.get("cookieval") or "", None, False, ".lenovo.com.cn",
        True, True, "/", True, True, None, False, None, None, {}))
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(jar))

    def call(url):
        req = urllib.request.Request(url, headers={
            "User-Agent": ua, "Referer": "https://mclub.lenovo.com.cn/",
            "X-Requested-With": "XMLHttpRequest"})
        try:
            with opener.open(req, timeout=20) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception:
            return ""

    def today_points():
        text = call("https://mall-club.lenovo.com.cn/coinsdetail")
        plain = re.sub(r"<[^>]+>", "\n", text)
        today = time.strftime("%Y-%m-%d")
        total = 0
        for date, amount in re.findall(
                r"每日登陆社区\s*\n\s*(\d{4}-\d{2}-\d{2})[^\n]*\n\s*(\d+)",
                plain):
            if date == today:
                total += int(amount)
        return total

    before = today_points()
    call("https://mclub.lenovo.com.cn/?pmf_medium=club")
    call("https://mclub.lenovo.com.cn/circle.php"
         "?action=banner&do=list&mod=index")
    call("https://mclub.lenovo.com.cn/circle.php"
         "?action=fid&do=list&mod=index")
    call("https://mclub.lenovo.com.cn/center")
    call("https://mclub.lenovo.com.cn/home.html?mod=space")
    time.sleep(2)
    after = today_points()
    return max(0, after - before), before


def _totals(session):
    """签到后查累计延保天数、积分、乐豆总数，查不到就返回空串，不影响签到结果。"""
    if not session.get("cookieval"):
        return ""
    import http.cookiejar
    ua = ("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
    jar = http.cookiejar.CookieJar()
    jar.set_cookie(http.cookiejar.Cookie(
        0, session.get("cookiekey", "cerp-passport"),
        session.get("cookieval") or "", None, False, ".lenovo.com.cn",
        True, True, "/", True, True, None, False, None, None, {}))
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(jar))

    def call(url, data=None):
        req = urllib.request.Request(url, data=data, headers={
            "User-Agent": ua, "Referer": "https://mclub.lenovo.com.cn/",
            "Content-Type": "application/x-www-form-urlencoded"})
        try:
            with opener.open(req, timeout=20) as resp:
                return resp.status, resp.read().decode("utf-8", "replace")
        except Exception:
            return 0, ""

    parts = []
    call("https://mclub.lenovo.com.cn/")
    status, text = call("https://mclub.lenovo.com.cn/signuserinfo")
    data = _parse_json(text)
    if isinstance(data, dict) and data.get("serviceAmount") is not None:
        parts.append(f"{data['serviceAmount']}天延保券")
    status, text = call("https://mall-club.lenovo.com.cn/coinsdetail")
    m = re.search(r"积分余额[^0-9-]{0,60}?(-?\d+)", text)
    if status == 200 and m:
        parts.append(f"积分共 {m.group(1)}")
    elif isinstance(data, dict) and data.get("userCoins") is not None:
        parts.append(f"积分共 {data['userCoins']}")
    status, text = call(
        "https://i.lenovo.com.cn/info/uledou.jhtml",
        b"sts=b044d754-bda2-4f56-9fea-dcf3aecfe782")
    text = text.strip()
    if status == 200 and text.isdigit():
        parts.append(f"乐豆共 {text} 个")
    elif isinstance(data, dict) and data.get("ledou") is not None:
        parts.append(f"乐豆共 {data['ledou']} 个")
    status, text = call(
        "https://i.lenovo.com.cn/ledouInfo/exprie/list.jhtml"
        "?sts=b044d754-bda2-4f56-9fea-dcf3aecfe782")
    exp = _parse_json(text)
    rows = ((exp.get("data") or {}).get("data") or []) if isinstance(exp, dict) else []
    rows = [r for r in rows if r.get("ledouNum") and r.get("expireTime")]
    if rows:
        rows.sort(key=lambda r: r["expireTime"])
        first = rows[0]
        parts.append(f"其中 {first['ledouNum']} 个乐豆将于 {first['expireTime']} 过期")
    return "，".join(parts)


def _daily_tasks(session, deviceid):
    """做签到页日常浏览任务，返回 (完成个数, 乐豆合计)；失败返回 (0, 0)，不影响签到。"""
    if not session.get("cookieval") or not session.get("lenovoid"):
        return 0, 0
    import http.cookiejar
    ua = ("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
    jar = http.cookiejar.CookieJar()
    jar.set_cookie(http.cookiejar.Cookie(
        0, session.get("cookiekey", "cerp-passport"),
        session.get("cookieval") or "", None, False, ".lenovo.com.cn",
        True, True, "/", True, True, None, False, None, None, {}))
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(jar))

    def call(url):
        req = urllib.request.Request(url, headers={
            "User-Agent": ua, "Referer": "https://mclub.lenovo.com.cn/sign"})
        try:
            with opener.open(req, timeout=20) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception:
            return ""

    def jsonp(text):
        text = text.strip()
        if text.startswith("cb(") and text.endswith(")"):
            text = text[3:-1]
        return _parse_json(text)

    sts = "e40e7004-4c8a-4963-8564-31271a8337d8"
    list_q = urllib.parse.urlencode({
        "sts": sts, "source": "11", "status": "0", "orderBy": "1",
        "pageNum": "1", "pageSize": "999", "lenovoId": session["lenovoid"],
        "bu": "2", "continueSignDays": "", "deviceId": deviceid,
        "appType": "31", "Devicetoken": "", "callback": "cb"})
    def fetch_rows():
        data = jsonp(call(
            "https://i.lenovo.com.cn/taskCenter/getAllTask.jhtml?"
            + list_q))
        if isinstance(data, dict):
            return ((data.get("data") or {}).get("rows") or [])
        return []

    def todo_rows(rows):
        out = []
        for r in rows:
            if str(r.get("type")) != "9" or not r.get("code"):
                continue
            prog = re.search(r"\((\d+)/(\d+)\)", r.get("name") or "")
            if prog and int(prog.group(1)) < int(prog.group(2)):
                out.append(r)
            elif (str(r.get("finished")) == "0"
                    and str((r.get("viewTaskInfo") or {})
                            .get("viewStatus")) != "2"):
                out.append(r)
        return out

    todo = todo_rows(fetch_rows())
    done_count = 0
    ledou = 0
    if todo:
        print(f"🧩 签到页日常任务：待做 {len(todo)} 个")
    # 签到页日常任务正常只有个位数。一下冒出几十上百个，
    # 说明拿到的不是自己账号的任务列表（登录状态多半已失效），
    # 这时逐个去开始只会白打一堆失败请求，还可能招风控，
    # 直接跳过这一组，延保签到不受影响。
    if len(todo) > 20:
        print(f"⚠️ 日常任务待做个数异常（{len(todo)} 个），"
              "疑似登录状态失效，本次跳过日常浏览任务（不影响签到）")
        return 0, 0
    # 有的任务要浏览多次才算完成（App 里显示 0/3、1/3 这种进度，
    # 每浏览一次给一次乐豆）。所以一轮做完回查一遍：变已完成的
    # 计数；还没完成但进度涨了的，下一轮接着做；进度一点没变的
    # 说明没做成，不再重试，免得白打请求招风控。最多做 5 轮。
    active = todo
    # 做不成/开始失败的任务本趟不再重试，免得它一直留在待做列表里
    # 把循环拖住；每个任务最多尝试 5 次，整体最多 5 轮，双重防死循环。
    excluded = set()
    attempts = {}
    for round_no in range(1, 6):
        if not active:
            break
        # 逐个做：开始一个、等够时间、完成它，再做下一个。
        # 不能把这一轮任务一起开始——服务端只记最后开始的那个，
        # 先开始的会被后面的顶掉，完成接口调了也不计数
        # （2026-12-17 日志：6 个开始成功，只有最后开始的完成）。
        started = []
        start_failures = 0
        for r in active:
            q = urllib.parse.urlencode({
                "opt": "1", "taskCode": r["code"],
                "lenovoId": session["lenovoid"], "sts": sts,
                "Devicetoken": "", "callback": "cb"})
            raw = call(
                "https://i.lenovo.com.cn/taskCenter/viewTask/opt.jhtml?"
                + q)
            res = jsonp(raw)
            if isinstance(res, dict) and res.get("data") is True:
                info = r.get("viewTaskInfo") or {}
                wait = int(info.get("viewTaskRequireTime")
                           or r.get("taskRequireSecond") or 8) + 1
                time.sleep(wait)
                fq = urllib.parse.urlencode({
                    "sts": sts, "taskCode": r["code"], "plat": "1",
                    "webSiteId": "10000001", "deviceId": deviceid,
                    "source": "11", "Devicetoken": "",
                    "lenovoId": session["lenovoid"], "callback": "cb"})
                call("https://i.lenovo.com.cn/growth/"
                     "finishSignInTask.jhtml?" + fq)
                started.append((0, r))
                attempts[str(r["code"])] = attempts.get(str(r["code"]), 0) + 1
                time.sleep(2)
            else:
                start_failures += 1
                excluded.add(str(r["code"]))
                print(f"⚠️ 日常任务开始失败：{r.get('name')}"
                      f"，接口返回：{raw[:200]}（不影响签到）")
                if not started and start_failures >= 3:
                    print("⚠️ 日常任务连着开始失败，疑似登录状态失效，"
                          "剩下的本次跳过（不影响签到）")
                    break
        # 没轮到开始的（上面提前跳出时）本趟也不再碰。
        started_codes = {str(r["code"]) for _, r in started}
        for r in active:
            if str(r["code"]) not in started_codes:
                excluded.add(str(r["code"]))
        # 完成接口的返回不可靠，重新查一遍任务状态确认。
        # 进度写在任务名里（比如 (1/3) 变 (2/3)），名字变了
        # 就说明这次浏览算数、乐豆已给。
        after_rows = fetch_rows()
        after = {str(r.get("code")): r for r in after_rows}
        still = []
        round_done = 0
        for _, r in started:
            now = after.get(str(r["code"])) or {}
            info = now.get("viewTaskInfo") or {}
            # 任务名带 (x/y) 进度且 x<y 的还能再做，
            # finished 字段这时也可能不是 0，不能只看它。
            prog = re.search(r"\((\d+)/(\d+)\)", now.get("name") or "")
            before = re.search(r"\((\d+)/(\d+)\)", r.get("name") or "")
            # 进度数字没涨说明这次没算数，再做也是白做，跳出防死循环。
            progressed = (not prog or not before
                          or int(prog.group(1)) > int(before.group(1)))
            can_more = (bool(prog) and progressed
                        and int(prog.group(1)) < int(prog.group(2)))
            if prog and not progressed:
                excluded.add(str(r["code"]))
                print(f"⚠️ 日常任务进度没涨：{now.get('name')}，不再重试")
            elif can_more:
                ledou += int(r.get("ledouValue") or 0)
                round_done += 1
                print(f"🧩 日常任务进度：{now.get('name')}，"
                      f"+{r.get('ledouValue') or 0} 乐豆，接着做")
                still.append(now)
            elif (str(now.get("finished")) != "0"
                    or str(info.get("viewStatus")) == "2"):
                done_count += 1
                round_done += 1
                ledou += int(r.get("ledouValue") or 0)
                print(f"🧩 日常任务完成：{r.get('name')}，"
                      f"+{r.get('ledouValue') or 0} 乐豆")
            elif (str(now.get("finished")) == "0" and now.get("code")
                    and now.get("name") != r.get("name")):
                # 还没完成且名字变了（进度涨了）才继续下一轮，
                # 名字没变说明没算数，停做防死循环。
                ledou += int(r.get("ledouValue") or 0)
                round_done += 1
                print(f"🧩 日常任务进度：{now.get('name')}，"
                      f"+{r.get('ledouValue') or 0} 乐豆，接着做")
                still.append(now)
            else:
                excluded.add(str(r["code"]))
                print(f"⚠️ 日常任务没做成：{r.get('name')}"
                      "（状态没变，不影响签到）")
        # 有的任务要做多次（App 里显示 1/3、2/3），但接口返回的
        # 任务名里没有进度，做完一轮后服务端会再刷出一对新任务
        # （新编号、新名字，2026-12-17 两账号日志实测：第一轮
        # 8 个做完，下一趟又冒出 2 个，做完再冒出 2 个才清零）。
        # 所以每轮做完把整个待做列表重新扫一遍，新刷出来的
        # 接着做；本趟做不成的已排除，不会反复重试。
        def fresh_todo(rows):
            seen = {str(r.get("code")) for r in still}
            return [r for r in todo_rows(rows)
                    if str(r.get("code")) not in excluded
                    and str(r.get("code")) not in seen
                    and attempts.get(str(r.get("code")), 0) < 5]
        fresh = fresh_todo(after_rows)
        if not still and not fresh and round_done and round_no < 5:
            # 新任务可能慢几秒才刷出来，等一下再查一次。
            time.sleep(5)
            fresh = fresh_todo(fetch_rows())
        if fresh:
            print(f"🧩 日常任务又刷出 {len(fresh)} 个，接着做")
        active = still + fresh
    return done_count, ledou


def _sign_key():
    """会员中心接口需要的签名（随机数 RSA 加密），失败返回空串。"""
    import base64
    import random
    parts = ["MFwwDQYJKoZIhvcNAQEBBQADSwAwSAJB", "L7qpP6mG6ZHdDKEIdTqQDo/WQ",
             "6NaWftXwOTHnnbnwUEX2/2jI4qALxRWMliYI80cszh6", "ySbap0KIljDCN",
             "w0CAwEAAQ=="]
    key = ""
    for i, part in enumerate(parts):
        key += part + ["A", "b", "C", "D", ""][i]
    der = base64.b64decode(key)

    def read_len(d, i):
        length = d[i]
        i += 1
        if length & 0x80:
            k = length & 0x7F
            length = int.from_bytes(d[i:i + k], "big")
            i += k
        return length, i

    def read_tlv(d, i):
        i += 1
        length, i = read_len(d, i)
        return d[i:i + length], i + length

    spki, _ = read_tlv(der, 0)
    _, nxt = read_tlv(spki, 0)
    bitstr, _ = read_tlv(spki, nxt)
    rsaseq, _ = read_tlv(bitstr[1:], 0)
    nbytes, nxt = read_tlv(rsaseq, 0)
    ebytes, _ = read_tlv(rsaseq, nxt)
    n = int.from_bytes(nbytes, "big")
    e = int.from_bytes(ebytes, "big")
    digits = str(random.randint(0, 99999999))
    mp = ["cD", "BT", "Uzn", "Po", "Luu", "Yhc", "Cj", "FP", "al", "Tq"]
    plain = (digits + ":" + "".join(mp[int(c)] for c in digits)).encode()
    k = (n.bit_length() + 7) // 8
    ps = bytes(random.randint(1, 255) for _ in range(k - len(plain) - 3))
    em = b"\x00\x02" + ps + b"\x00" + plain
    cipher = pow(int.from_bytes(em, "big"), e, n)
    return base64.b64encode(cipher.to_bytes(k, "big")).decode()


def _member_tasks(session):
    """做会员中心“天天赚乐豆”浏览任务，返回 (完成个数, 乐豆合计, 经验合计)；失败返回 (0, 0, 0)。"""
    if not session.get("cookieval") or not session.get("lenovoid"):
        return 0, 0, 0
    import http.cookiejar
    ua = ("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
    jar = http.cookiejar.CookieJar()
    jar.set_cookie(http.cookiejar.Cookie(
        0, session.get("cookiekey", "cerp-passport"),
        session.get("cookieval") or "", None, False, ".lenovo.com.cn",
        True, True, "/", True, True, None, False, None, None, {}))
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(jar))
    base = "https://mmembership.lenovo.com.cn"
    headers = {"User-Agent": ua, "tenantId": "25",
               "lenovoId": session["lenovoid"],
               "accessToken": session.get("cookieval") or "",
               "serviceToken": "", "clientId": "2",
               "Content-Type": "application/json",
               "Referer": base + "/app"}

    def call(url, hdrs):
        req = urllib.request.Request(url, data=b"{}", headers=hdrs)
        try:
            with opener.open(req, timeout=20) as resp:
                return _parse_json(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:200]
            return {"_error": f"HTTP {e.code} {body}"}
        except Exception as e:
            return {"_error": str(e)}

    # 先打开会员中心页面让登录状态生效
    try:
        req = urllib.request.Request(base + "/app",
                                     headers={"User-Agent": ua})
        opener.open(req, timeout=20).read()
    except Exception:
        pass
    hdrs = dict(headers)
    hdrs["signKey"] = _sign_key()
    data = call(base + "/member-center-api/v2/access/ssoCheck"
                f"?lenovoId={session['lenovoid']}&unionId=&clientId=2", hdrs)
    token = (data.get("data") or {}).get("serviceToken")
    if not token:
        print("⚠️ 天天赚乐豆：没拿到会员中心登录状态，本次跳过（不影响签到）")
        return 0, 0, 0
    headers["serviceToken"] = token
    profile = call(base + "/member-hp-webapi/v1/user/getUserProfileInformation"
                   f"?lenovoId={session['lenovoid']}", headers)
    membership = ((profile.get("data") or {}).get("levelMembershipVo")
                  or {}).get("membershipId")
    headers["memberIds"] = str(membership or "")
    headers["channelId"] = "1"
    data = call(base + "/member-hp-task-center/v1/task/getUserTaskList",
                headers)
    rows = data.get("data") or []
    todo_count = sum(1 for t in rows
                     if t.get("taskState") == 0 and t.get("type") != 13)
    print(f"🧩 天天赚乐豆：待做 {todo_count} 个")
    done_count = 0
    ledou = 0
    exp = 0
    for task in rows:
        if task.get("taskState") != 0 or task.get("type") == 13:
            continue
        task_id = task.get("taskId")
        if not task_id:
            continue
        sel = call(base + "/member-hp-task-center/v1/checkin/selectTaskPrize"
                   f"?taskId={task_id}&channelId=1", headers)
        if str(sel.get("code")) != "0":
            print(f"⚠️ 天天赚乐豆领取失败：{task.get('name')}"
                  f"（code={sel.get('code')} {sel.get('msg') or sel.get('message') or sel.get('_error') or ''}）")
            continue
        time.sleep(8)  # 浏览停留，太快提交会被判重复提交
        fin = call(base + "/member-hp-task-center/v1/Task/userFinishTask"
                   f"?taskId={task_id}&channelId=1&state=1", headers)
        if str(fin.get("code")) == "0":
            gain = 0
            gain_exp = 0
            gifts = (task.get("taskGiftTypeResVos") or {}).get(
                "conventionalGiftTypes") or []
            for gift in gifts:
                if gift.get("giftFormat") == 6:
                    gain += int(gift.get("goodsCount") or 0)
                elif gift.get("giftFormat") == 8:
                    gain_exp += int(gift.get("goodsCount") or 0)
            done_count += 1
            ledou += gain
            exp += gain_exp
            reward_parts = []
            if gain:
                reward_parts.append(f"+{gain} 乐豆")
            if gain_exp:
                reward_parts.append(f"+{gain_exp} 经验")
            print(f"🧩 天天赚乐豆完成：{task.get('name')}"
                  + ("，" + "、".join(reward_parts) if reward_parts else ""))
        else:
            print(f"⚠️ 天天赚乐豆完成失败：{task.get('name')}"
                  f"（code={fin.get('code')} {fin.get('msg') or fin.get('message') or fin.get('_error') or ''}）")
        time.sleep(random.uniform(5, 8))
    return done_count, ledou, exp


def _leai_sign_and_chat(session, tag=""):
    """联想乐享AI每日签到 + 每日互动，返回 (乐豆合计, 一行结果说明)。

    签到后顺带发一句话做互动任务；已经签过的也照样发一句做互动。
    乐豆用互动前后的总数差来算，差为 0 就只写已互动。
    失败返回 (0, 说明)，不影响俱乐部签到。
    """
    line_head = f"🎁 {tag}乐享AI签到/互动："
    if not session.get("cookieval"):
        return 0, line_head + "本次没成（不影响延保签到）"
    import http.cookiejar
    ua = ("Mozilla/5.0 (Linux; Android 13; 2211133C) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
    jar = http.cookiejar.CookieJar()
    jar.set_cookie(http.cookiejar.Cookie(
        0, session.get("cookiekey", "cerp-passport"),
        session.get("cookieval") or "", None, False, ".lenovo.com.cn",
        True, True, "/", True, True, None, False, None, None, {}))
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(jar))
    sts = "e40e7004-4c8a-4963-8564-31271a8337d8"

    def form(url):
        req = urllib.request.Request(
            url, data=urllib.parse.urlencode({"sts": sts}).encode(),
            headers={"User-Agent": ua, "Referer": "https://leai.lenovo.com.cn/",
                     "Content-Type": "application/x-www-form-urlencoded"})
        try:
            with opener.open(req, timeout=20) as resp:
                return _parse_json(resp.read().decode("utf-8", "replace"))
        except Exception:
            return {}

    def signed_today():
        data = (form("https://i.lenovo.com.cn/leai/dailysign/sign/status")
                .get("data") or {})
        return data.get("signedToday")

    def ledou_num():
        # 用商城的乐豆总数接口，到账更新快；乐享自己的 allLedou
        # 延迟大，互动奖励到账了它还显示旧数，会少报。
        req = urllib.request.Request(
            "https://i.lenovo.com.cn/info/uledou.jhtml",
            data=b"sts=b044d754-bda2-4f56-9fea-dcf3aecfe782",
            headers={"User-Agent": ua, "Referer": "https://mclub.lenovo.com.cn/",
                     "Content-Type": "application/x-www-form-urlencoded"})
        try:
            with opener.open(req, timeout=20) as resp:
                text = resp.read().decode("utf-8", "replace").strip()
            return int(text) if text.isdigit() else None
        except Exception:
            return None

    def chat(text):
        """在乐享AI里发一句话，等回复完。成功返回 True。"""
        # 乐享AI没有直接的签到按钮接口，签到和互动都是在AI聊天里
        # 发一句话完成的，所以这里模拟发一句，等它回复完再复查。
        query = urllib.parse.urlencode(
            {"device": 2, "riskDeviceId": "", "riskDeviceToken": ""})
        req = urllib.request.Request(
            f"https://aigc.lenovo.com.cn/v3/api/user/auth?"
            f"{int(time.time() * 1000)}&{query}",
            headers={"User-Agent": ua, "Referer": "https://leai.lenovo.com.cn/"})
        try:
            with opener.open(req, timeout=20) as resp:
                auth = (_parse_json(resp.read().decode("utf-8", "replace"))
                        .get("data") or {})
        except Exception as e:
            print(f"⚠️ 乐享AI没成（不影响延保签到）：登录状态获取失败 {e}")
            return False
        if auth.get("guest") or not auth.get("token") or not auth.get("sessionId"):
            print("⚠️ 乐享AI没成（不影响延保签到）：没有拿到登录状态")
            return False
        body = json.dumps(
            {"input": text, "sessionId": auth["sessionId"],
             "entrySource": auth.get("entrySource") or "",
             "timestamp": int(time.time() * 1000)},
            ensure_ascii=False).encode()
        req = urllib.request.Request(
            "https://aigc.lenovo.com.cn/v3/api/chat/qa", data=body,
            headers={"User-Agent": ua, "Referer": "https://leai.lenovo.com.cn/",
                     "Accept": "text/event-stream",
                     "Content-Type": "application/json",
                     "Authorization": "Bearer " + auth["token"]})
        try:
            with opener.open(req, timeout=90) as resp:
                total = 0
                while True:
                    chunk = resp.readline()
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > 500000:
                        break
        except Exception as e:
            print(f"⚠️ 乐享AI没成（不影响延保签到）：{e}")
            return False
        return True

    def gain_between(before, after):
        if isinstance(before, int) and isinstance(after, int) and after > before:
            return after - before
        return 0

    before = ledou_num()
    if signed_today() == 1:
        sign_text = "今天已签过"
        print("⏭️ 乐享AI今天已经签到过啦")
    else:
        if not chat("签到"):
            return 0, line_head + "本次没成（不影响延保签到）"
        time.sleep(2)
        if signed_today() == 1:
            sign_text = "签到成功"
            print("✅ 乐享AI签到成功")
        else:
            sign_text = "签到没确认成功，明天会自动重试"
            print("⚠️ 乐享AI签到没确认成功（不影响延保签到），明天会自动重试")
    # 每日互动任务每天能领 3 次、每次 +10 乐豆，每发一句话领一次。
    # 上面发「签到」那句已经算一次，所以签到成功时再发两句；
    # 今天已签过（没发签到句）就发三句，把 3 次领满。
    chats = 2 if sign_text == "签到成功" else 3
    done_chats = 0
    for text in ("你好", "今天天气怎么样", "讲个笑话")[:chats]:
        if chat(text):
            done_chats += 1
        time.sleep(2)
    # 乐豆到账有延迟，查余额前等一会儿，没涨就再等再查
    # 签到成功预期 +40（签到10+互动30），已签过预期 +30；
    # 查到预期数就停，没查满多等几轮（手动领过一部分时查不满）
    expected = 40 if sign_text == "签到成功" else 30
    gain = 0
    for _ in range(4):
        time.sleep(3)
        gain = gain_between(before, ledou_num())
        if gain >= expected:
            break
    gain_text = f"，+{gain} 乐豆" if gain else ""
    if done_chats:
        line = f"{line_head}{sign_text}，已互动{gain_text}"
    else:
        line = f"{line_head}{sign_text}，互动没成{gain_text}"
    return gain, line


def _zero_lottery(session, tag=""):
    """查商城 0 元抽奖，有进行中还没参加的就参加。

    返回一行结果说明；没有抽奖或都参加过了返回空字符串，
    不进推送，只在日志里留一句。只参加 0 元抽奖，不花钱。
    """
    if not session.get("cookieval"):
        return ""
    import http.cookiejar
    ua = ("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
    jar = http.cookiejar.CookieJar()
    jar.set_cookie(http.cookiejar.Cookie(
        0, session.get("cookiekey", "cerp-passport"),
        session.get("cookieval") or "", None, False, ".lenovo.com.cn",
        True, True, "/", True, True, None, False, None, None, {}))
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(jar))

    def call(path, params):
        query = urllib.parse.urlencode({**params, "callback": "cb"})
        req = urllib.request.Request(
            "https://papi.lenovo.com.cn/zerodraw/activityzero/"
            + path + "?" + query,
            headers={"User-Agent": ua,
                     "Referer": "https://mactivity.lenovo.com.cn/lottery/zero.html"})
        try:
            with opener.open(req, timeout=25) as resp:
                text = resp.read().decode("utf-8", "replace").strip()
        except Exception:
            return {}
        if text.startswith("cb(") and text.endswith(")"):
            text = text[3:-1]
        return _parse_json(text)

    data = call("getZeroDrawList", {"status": 1}).get("data") or []
    if not data:
        print(f"ℹ️ {tag}0元抽奖：暂无进行中的")
        return ""
    joined, failed = [], []
    for item in data:
        name = item.get("name") or "0元抽奖"
        if item.get("isJoin") != 1:
            print(f"⏭️ {tag}0元抽奖「{name}」已参加过")
            continue
        res = call("joinDraw", {"drawZeroId": item.get("id"),
                                "terminal": "32", "deviceToken": ""})
        codes = call("getLotteryCode",
                     {"drawID": item.get("id")}).get("data") or []
        if res.get("status") == 200 and codes:
            joined.append(f"「{name}」抽奖码 {len(codes)} 张")
            print(f"✅ {tag}0元抽奖「{name}」参加成功，抽奖码 {len(codes)} 张")
        else:
            failed.append(name)
            print(f"⚠️ {tag}0元抽奖「{name}」参加没成：{res.get('msg')}")
    if joined:
        return f"🎁 {tag}0元抽奖：已参加" + "、".join(joined)
    if failed:
        return f"🎁 {tag}0元抽奖：参加没成（{'、'.join(failed)}，不影响签到）"
    return ""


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
    notify("联想延保签到失败：缺少依赖 ❌", "❌ " + msg)
    return False


def main():
    if not check_dependencies():
        return 1
    try:
        accounts = load_accounts()
    except ValueError as e:
        print(f"❌ {e}")
        notify("联想延保签到失败：凭据配置错误 ❌", "❌ " + str(e))
        return 1

    multi = len(accounts) > 1

    signed = []
    done = []
    failed = []
    problems = []
    failed_count = 0

    for idx, (account, password, baseinfo) in enumerate(accounts, 1):
        tag = f"账号{idx} " if multi else ""
        print(f"── {tag}开始签到 ──")
        info = _decode_baseinfo(baseinfo)
        if not info:
            print(f"❌ {tag}baseinfo 格式不对，请按脚本开头的注释重新获取自己的 baseinfo")
            problems.append(f"❌ {tag}baseinfo 格式不对，请按脚本开头的注释重新获取自己的 baseinfo")
            failed_count += 1
            continue
        deviceid = info.get("imei", "")

        # 8:30 定时跑时签到接口连续两天 HTTP 500，稍后手动跑就成功：
        # 5xx 时等一会儿重新登录再签，最多重试 3 次（等 60/120/180 秒）。
        session = None
        state, err, reward, days = "fail", "", "", 0
        for attempt in range(4):
            ticket, err = _login(account, password, info)
            if not ticket:
                print(f"❌ {tag}登录失败：{err}")
                problems.append(f"❌ {tag}登录失败：{err}")
                failed_count += 1
                break
            session, err = _get_session(ticket, baseinfo, deviceid)
            if not session:
                print(f"❌ {tag}获取登录状态失败：{err}")
                problems.append(f"❌ {tag}获取登录状态失败：{err}")
                failed_count += 1
                break
            state, err, reward, days = _sign(session, baseinfo, deviceid)
            if state != "fail" or "HTTP 5" not in err or attempt == 3:
                break
            wait = 60 * (attempt + 1)
            print(f"⚠️ {tag}签到接口 5xx（{err}），{wait} 秒后第 {attempt + 1} 次重试")
            time.sleep(wait)
        if not session:
            continue
        gain = {"延保": 0, "乐豆": 0, "积分": 0, "经验": 0}
        lines = []
        if state == "ok":
            reward_text = reward[2:] if (reward or "").startswith("获得") else reward
            line = f"🎁 {tag}延保签到：签到成功，连续签到 {days} 天；获得{reward_text}"
            print(line); lines.append(line)
            for num, unit in re.findall(r"(\d+)\s*(天延保|乐豆|积分|成长值)", reward or ""):
                key = {"天延保": "延保", "乐豆": "乐豆", "积分": "积分", "成长值": "经验"}[unit]
                gain[key] += int(num)
        elif state == "done":
            days_text = f"，连续签到 {days} 天" if days else ""
            line = f"🎁 {tag}延保签到：今天已经签到过啦{days_text}"
            print(line); lines.append(line)
        if state in ("ok", "done"):
            try:
                task_count, task_ledou = _daily_tasks(session, deviceid)
            except Exception as e:
                print(f"⚠️ 日常任务出错（不影响签到）：{e}")
                task_count, task_ledou = 0, 0
            line = f"🎁 {tag}日常浏览任务：完成 {task_count} 个"
            if task_ledou:
                line += f"，+{task_ledou} 乐豆"
            print(line); lines.append(line)
            gain["乐豆"] += task_ledou
            try:
                member_count, member_ledou, member_exp = _member_tasks(session)
            except Exception as e:
                print(f"⚠️ 天天赚乐豆出错（不影响签到）：{e}")
                member_count, member_ledou, member_exp = 0, 0, 0
            line = f"🎁 {tag}天天赚乐豆任务：完成 {member_count} 个"
            if member_ledou:
                line += f"，+{member_ledou} 乐豆"
            if member_exp:
                line += f"，+{member_exp} 经验"
            print(line); lines.append(line)
            gain["乐豆"] += member_ledou
            gain["经验"] += member_exp
            try:
                leai_ledou, leai_line = _leai_sign_and_chat(session, tag)
            except Exception as e:
                print(f"⚠️ 乐享AI签到/互动出错（不影响签到）：{e}")
                leai_ledou = 0
                leai_line = f"🎁 {tag}乐享AI签到/互动：本次没成（不影响延保签到）"
            print(leai_line); lines.append(leai_line)
            gain["乐豆"] += leai_ledou
            try:
                login_points, login_before = _daily_login_points(session)
            except Exception as e:
                print(f"⚠️ 每日登陆社区出错（不影响签到）：{e}")
                login_points, login_before = 0, 0
            if login_points:
                line = f"🎁 {tag}每日登陆社区：+{login_points} 积分"
            elif login_before:
                line = f"🎁 {tag}每日登陆社区：今日已领过（+{login_before} 积分）"
            else:
                line = f"🎁 {tag}每日登陆社区：本次没领到（不影响签到）"
            print(line); lines.append(line)
            gain["积分"] += login_points
            try:
                lottery_line = _zero_lottery(session, tag)
            except Exception as e:
                print(f"⚠️ 0元抽奖出错（不影响签到）：{e}")
                lottery_line = ""
            if lottery_line:
                print(lottery_line); lines.append(lottery_line)
        totals = _totals(session) if state in ("ok", "done") else ""
        parts = []
        if gain["延保"]:
            parts.append(f"+{gain['延保']}天延保")
        if gain["乐豆"]:
            parts.append(f"+{gain['乐豆']}乐豆")
        if gain["积分"]:
            parts.append(f"+{gain['积分']}积分")
        if gain["经验"]:
            parts.append(f"+{gain['经验']}经验")
        summary = f"📊 {tag}本次运行获得：" + ("；".join(parts) if parts else "无新增奖励")
        summary += f"\n累计：{totals}" if totals else "\n累计：本次没查到"
        if state == "ok":
            print(summary)
            signed.append("\n".join(lines + [summary]))
        elif state == "done":
            print(summary)
            done.append("\n".join(lines + [summary]))
        else:
            print(f"❌ {tag}签到失败：{err}")
            failed.append(f"❌ {tag}签到失败：{err}")
            failed_count += 1

    body_parts = signed + done
    if failed:
        body_parts += ["签到失败："] + failed
    if problems:
        body_parts += ["账号问题："] + problems
    if body_parts:
        notify("联想延保签到成功 ✅" if not failed and not problems
               else "联想延保签到失败 ❌", "\n\n".join(body_parts))

    if failed_count == 0:
        print(f"🎉 全部完成：新签 {len(signed)} 个，已签过 {len(done)} 个")
    else:
        print(f"⚠️ 有 {failed_count} 个失败，请看上面日志")
    return 1 if failed_count else 0


if __name__ == "__main__":
    sys.exit(main())
