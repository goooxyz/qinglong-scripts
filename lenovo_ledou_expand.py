# new Env('联想乐豆膨胀机')
# cron: 0 9 1 * *
# 仓库：https://github.com/goooxyz/qinglong-scripts
# 版本：1.0.2
# 更新日期：2026-12-18
#
# 脚本用途：自动参加联想乐豆膨胀机活动。活动通常每月一期、每期每人限
#           参与 1 次，投入 100 乐豆，最低膨胀 5 倍（500 乐豆）、最高
#           300 倍。脚本会先投币、再抽奖，结果推送通知；本期已经参加
#           过的账号会自动跳过，不会重复扣乐豆。
# 依赖：无（Python 标准库）
# 环境变量：
#   LENOVO_AUTH（必填，多账号同名变量）：手机号&密码，和联想延保签到脚本共用
#   LENOVO_BASEINFO（必填）：和联想延保签到脚本共用
# 说明：默认每月 1 号 09:00 运行。活动规则以联想页面为准，如当期活动
#       尚未开始或已结束，脚本会提示并跳过。

import base64
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

try:
    from notify import send as ql_send
except Exception:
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
    # 青龙同名变量多条用 & 拼接：手机号1&密码1&手机号2&密码2，按手机号拆
    if len(auths) == 1 and auths[0].count("&") >= 3:
        parts = auths[0].split("&"); rebuilt = []; i = 0
        while i < len(parts):
            if re.fullmatch(r"1\d{10}", parts[i].strip()) and i + 1 < len(parts):
                rebuilt.append(parts[i].strip() + "&" + parts[i + 1]); i += 2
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
        raise ValueError("缺少环境变量 LENOVO_BASEINFO，获取办法见脚本头注释")
    while len(baseinfos) < len(accounts):  # 一条时多账号共用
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



def notify(title, body):
    print(title)
    print(body)
    if ql_send is not None:
        try:
            ql_send(title, body)
        except Exception as e:
            print(f"推送失败：{e}")




PAGE_URL = "https://mactivity.lenovo.com.cn/sales/ledou.html?fromapp=true"
DRAW_BASE = "https://papi.lenovo.com.cn/draw/activity"


def _jsonp(text):
    text = text.strip()
    if "(" in text and text.endswith(")"):
        text = text[text.find("(") + 1:-1]
    return _parse_json(text)


def run_account(account, password, baseinfo):
    info = _decode_baseinfo(baseinfo)
    if info is None:
        return False, "LENOVO_BASEINFO 格式不对"
    deviceid = info.get("imei", "")
    ticket, err = _login(account, password, info)
    if not ticket:
        return False, f"登录失败：{err}"
    session, err = _get_session(ticket, baseinfo, deviceid)
    if not session:
        return False, f"取会话失败：{err}"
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
        req = urllib.request.Request(
            url, headers={"User-Agent": ua, "Referer": PAGE_URL})
        try:
            with opener.open(req, timeout=20) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception as e:
            return f"ERR {e}"

    call("https://mclub.lenovo.com.cn/")
    html = call(PAGE_URL)
    m = re.search(r'data-drawid="([^"]+)"', html)
    if not m:
        return False, "没找到当期活动，可能活动还没开始"
    draw_id = m.group(1)
    btn = _jsonp(call(f"{DRAW_BASE}/getButton?drawId={draw_id}&callback=cb"))
    status = str(btn.get("status"))
    if status == "201":
        return True, "本期已经参加过了，跳过"
    if status == "200":
        coin = _jsonp(call(
            f"{DRAW_BASE}/coin?drawId={draw_id}&terminal=2"
            f"&deviceId=&deviceToken=&callback=cb"))
        cstatus = str(coin.get("status"))
        print(f"🪙 投币结果：{cstatus} {coin.get('msg', '')}")
        if cstatus == "205":
            return False, "乐豆数量不足，投币失败"
        if cstatus not in ("200", "203", "204"):
            return False, f"投币失败：{coin.get('msg') or cstatus}"
        time.sleep(2)
    draw = _jsonp(call(
        f"{DRAW_BASE}/lotterydrawaddress?drawId={draw_id}&terminal=2"
        f"&pageUrl={urllib.parse.quote(PAGE_URL, safe='')}"
        f"&pageName=&deviceToken=&callback=cb"))
    dstatus = str(draw.get("status"))
    data = draw.get("data") or {}
    msg = re.sub(r"<[^>]+>", "", str(data.get("msg") or draw.get("msg") or ""))
    print(f"🎰 膨胀结果：{dstatus} {msg}")
    if dstatus == "200":
        return True, f"膨胀完成：{msg}" if msg else "膨胀完成"
    if dstatus == "201":
        return True, "本期已经参加过了，跳过"
    return False, f"膨胀失败：{msg or dstatus}"


def main():
    print("── 乐豆膨胀机 ──")
    accounts = load_accounts()
    if not accounts:
        print("❌ 未配置 LENOVO_AUTH / LENOVO_BASEINFO")
        notify("联想乐豆膨胀机失败 ❌", "❌ 未配置 LENOVO_AUTH / LENOVO_BASEINFO")
        return 1
    lines = []
    failed = 0
    for i, (account, password, baseinfo) in enumerate(accounts, 1):
        try:
            ok, text = run_account(account, password, baseinfo)
        except Exception as e:
            ok, text = False, f"出错：{e}"
        print(("✅ " if ok else "❌ ") + f"账号{i}：{text}")
        lines.append(("✅ " if ok else "❌ ") + f"账号{i}：{text}")
        if not ok:
            failed += 1
    notify("联想乐豆膨胀机" + ("失败 ❌" if failed else "完成"), "\n".join(lines))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
