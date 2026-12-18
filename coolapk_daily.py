# new Env('酷安每日登录')
# cron: 10 8 * * *
# 酷安每日登录
# 每天自动登录一次酷安，算每日活跃/签到。
# 仓库地址：https://github.com/goooxyz/qinglong-scripts
# 依赖：bcrypt（青龙依赖管理里装 Python 依赖 bcrypt）
# 环境变量：
#   COOLAPK_AUTH（必填）：一整段 cURL 文本，不用自己拼、不用改，原样粘贴
#     获取方法（手机上操作，约 1 分钟）：
#       1. 打开 Reqable，点开始抓包
#       2. 打开酷安，进一遍“我的”页面
#       3. 回 Reqable 停抓包，在搜索框搜 profile
#       4. 找到 api.coolapk.com/v6/user/profile 这条，长按它（或点开后点右上角菜单）
#       5. 选“复制 cURL”（也可能叫导出 cURL），把复制到的整段文字
#          原样粘贴到青龙环境变量 COOLAPK_AUTH 的值里，保存即可
#     多个账号就建多个同名变量，一个账号一条（脚本能自动拆开）
#   COOLAPK_NOTIFY_ON_SUCCESS（可选）：填 1 成功也推送，默认成功不推送
# 什么时候会收到推送：
#   登录信息过期、登录失败时推送一次；每天成功默认不推送。
# 要注意什么：
#   复制到的文字里有你的登录信息，只填进自己的青龙，不要发给别人。
#   登录信息会过期，失效了按上面步骤重新复制一份更新变量。
# 版本：1.0.5
# 更新日期：2026-12-18

import base64
import hashlib
import json
import os
import re
import shlex
import sys
import time
import urllib.error
import urllib.request

BASE = "https://api.coolapk.com"
DROP_HEADERS = {"host", "connection", "accept-encoding", "content-length"}


AUTH_BLOB = "TTBUOFQsQ0ElLUMkWDEjQSEsUyEmLDNAUy1DPFYuIy0iMUM5IzBUJFctMykhMUQ1JS1DOSUxMzhQLVMwV00sIyhSMTQsWTFDRFEwQ0RVMSQkUS0jKSMtJDhYLVQkUjEzKSQsM0BVLTQwUi00NSMsM2BXLVMlJC1DNFlNLCQ0WTEzLSQxQ0EhLEMlIjEzKFcwMz0lLiNEVzEjPSYuNDkkLFMwVixTKFktQzhXLFMsWC4jLSYtU2BTTTA0LFEuMzhTLjMhIjFDMFMsI0BVLCQkUCwzJSIsIzBSMEM8UCxELSItI2BQLUQoUy0jLFMsIyUkMFQwVk0tRCxYMTMlJC40NSEwU0RQLFMhIi0kNSMwU2BQLjNgUywjOFEsNCxTLEMwWCxULSEtIyRTLDNBIy00JFZNMUMsUDBEJFgtNC0kLDQkWC1DMFMxRCkjLVM0VixTMFgxIy0mLVMxJS0zJFQxM2BQLSQ4WTBDMFMuI0UhTSwzPFgtRDBRMDNEUS0jOFYuJDklMSQ0UzAzNSMwRDkkMTMkVSxUMFQtRCxYMTNFIyxELFYsIzUhLiQ0V00xNCxVLCM0Vy4zJFUxNCxTLFQ4Vy4jYFYxJDUjLUMwUzFDPFIsM0ElLDMsVDA0OSMuNCkmLEQkVixEMSJNLTMoUiwzLFctU0RQLiQwVTFDJSUwUykjMUMhIy0zISUsI0EjMTMwUS1UNFcxRDElLUQtJS4kNFIsIzhZTTBTYFEwQyRYLSMlIS40LFgsVDRZLUQoWTBDQFYtRCxWLjNEVDBDMFktNDUlLFQ4VS1UJFgwMzRWLDQ4UU0wQy0mLUQ4WS1TMSMsUyUiMUNAUSxULFYuI0RULiMsWDFELFMxI2BQLVM0WS4kOFcwM0RXLVMoWC0jKFExLCM0VixTNFAtRDRWLUQlJC1TJFAwNCxgYA"
STD_B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
BCRYPT_B64 = "./ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"


def _md5(s):
    return hashlib.md5(s.encode()).hexdigest()


def _b64_raw(s):
    return base64.b64encode(s.encode()).decode().replace("=", "")


def _bcrypt_b64_decode(s):
    out, bits, nbits = bytearray(), 0, 0
    for ch in s:
        bits = (bits << 6) | BCRYPT_B64.index(ch)
        nbits += 6
        if nbits >= 8:
            nbits -= 8
            out.append((bits >> nbits) & 0xFF)
    return bytes(out)


def _bcrypt_b64_encode(b):
    out, bits, nbits = [], 0, 0
    for byte in b:
        bits = (bits << 8) | byte
        nbits += 8
        while nbits >= 6:
            nbits -= 6
            out.append(BCRYPT_B64[(bits >> nbits) & 0x3F])
    if nbits:
        out.append(BCRYPT_B64[(bits << (6 - nbits)) & 0x3F])
    return "".join(out)


def refresh_token(headers):
    """抓包里的签名带时间戳，过期就失效；每次运行按当前时间重新生成。"""
    lower = {k.lower(): k for k in headers}
    token_key = lower.get("x-app-token")
    device_key = lower.get("x-app-device")
    code_key = lower.get("x-app-code")
    if not token_key or not device_key or not headers[token_key].startswith("v3"):
        return headers
    try:
        import bcrypt
    except ImportError:
        raise RuntimeError("缺少依赖 bcrypt，请在青龙依赖管理里安装 Python 依赖 bcrypt")
    device = headers[device_key]
    app_code = int(headers[code_key]) if code_key else 2604201
    ts = int(time.time())
    last_err = None
    for offset in range(16):
        t = ts + offset
        try:
            index = ((t + app_code) % 100) * 4 + 0x80
            segment = base64.b64decode(AUTH_BLOB[index:index + 0x80]).decode("utf-8", "replace")
            plain = "com.coolapk.market&%s&%s&%d&%d" % (segment, _md5(device), t, app_code)
            password = _md5(base64.b64encode(plain.encode()).decode())
            salt_src = _b64_raw("%x/%s" % (t, _md5(plain)))
            salt22 = salt_src[:21] + STD_B64[(STD_B64.index(salt_src[21]) - 5) % 64]
            salt = "$2y$04$" + _bcrypt_b64_encode(_bcrypt_b64_decode(salt22))
            hashed = bcrypt.hashpw(password.encode(), salt.encode()).decode()
            headers = dict(headers)
            headers[token_key] = "v3" + _b64_raw("$2y" + hashed[3:])
            return headers
        except Exception as e:
            last_err = e
    raise RuntimeError("签名生成失败：%s" % last_err)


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
    if "curl " in raw:
        # 多条同名变量会被 & 拼接：curl...&curl...，也要拆开
        chunks = re.split(r"(?m)(?:^|&)(?=curl\s)", raw)
        return [c.strip(" &") for c in chunks if c.strip(" &")]
    return [line.strip() for line in raw.splitlines() if line.strip()]


def run_account(auth, tag):
    headers = auth["headers"] if isinstance(auth, dict) and "headers" in auth else auth
    headers = refresh_token(headers)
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
    return False, "❌ %s酷安登录失败：%s（登录信息可能过期，重新抓一份）" % (tag, msg)


def main():
    accounts = split_accounts(os.environ.get("COOLAPK_AUTH", ""))
    notify = load_notify()
    if not accounts:
        print("❌ 缺少环境变量 COOLAPK_AUTH")
        if notify:
            notify("酷安每日登录失败 ❌", "❌ 缺少环境变量 COOLAPK_AUTH")
        return 1
    lines, fail_lines, failed = [], [], 0
    for i, raw in enumerate(accounts, 1):
        tag = ("账号%d " % i) if len(accounts) > 1 else ""
        try:
            auth = parse_auth(raw)
        except Exception:
            print("❌ %sCOOLAPK_AUTH 看不懂：请按脚本头说明复制整段 cURL 原样粘贴" % tag)
            fail_lines.append("❌ %sCOOLAPK_AUTH 看不懂：请按脚本头说明复制整段 cURL 原样粘贴" % tag)
            failed += 1
            continue
        try:
            ok, msg = run_account(auth, tag)
        except RuntimeError as e:
            print("❌ %s%s" % (tag, e))
            fail_lines.append("❌ %s%s" % (tag, e))
            failed += 1
            continue
        lines.append(msg)
        if not ok:
            fail_lines.append(msg)
            failed += 1
    if notify and (failed or os.environ.get("COOLAPK_NOTIFY_ON_SUCCESS") == "1"):
        notify("酷安每日登录" + ("失败 ❌" if failed else "成功 ✅"),
               "\n".join(fail_lines if failed else lines))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
