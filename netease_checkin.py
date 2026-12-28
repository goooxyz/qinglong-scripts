# new Env('网易云音乐签到')
# cron: 30 9 * * *
# 网易云音乐签到
# 每天自动签到（手机端、网页端）和云贝签到，攒经验和云贝。
# 网页端有些账号会被网易云拦下，拦下也不影响另外两项，不算失败。
# 仓库地址：https://github.com/goooxyz/qinglong-scripts
# 依赖：无（只用 Python 自带的标准库）
# 环境变量：
#   MUSIC_COOKIE（必填）：网易云音乐登录 Cookie，整串复制进来
#     （网页端签到需要整串，只填 MUSIC_U 的值只能签手机端和云贝）
#     获取方法：浏览器登录 music.163.com，按 F12 打开开发者工具，
#     切到“网络”页刷新一下，点任意一个请求，在请求头里复制 Cookie 整串
#     多个账号就建多个同名变量，一个账号一条（脚本能自动拆开），其他变量只配一次、所有账号共用
#   MUSIC_NOTIFY_ON_SUCCESS（可选）：填 1 成功也推送，默认成功不推送
# 什么时候会收到推送：
#   Cookie 过期、签到失败时推送一次；每天成功默认不推送。
# 要注意什么：
#   脚本会自动保存服务器轮换的新 Cookie 续期；仍失效时重新按上面的方法复制一份更新变量。
# 版本：1.0.6
# 更新日期：2026-12-28

import base64
import hashlib
import json
import os
import random
import re
import string
import sys
import urllib.error
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

# ---- 纯 Python AES-128-CBC 加密（只加密，网易云 weapi 参数需要）----
_SBOX = [
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16,
]
_RCON = [0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36]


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
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = [_SBOX[t[1]] ^ _RCON[i // 4 - 1], _SBOX[t[2]], _SBOX[t[3]], _SBOX[t[0]]]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    return w


def _encrypt_block(block, w):
    s = [[block[r + 4 * c] for c in range(4)] for r in range(4)]

    def add_round(rnd):
        for c in range(4):
            for r in range(4):
                s[r][c] ^= w[rnd * 4 + c][r]

    add_round(0)
    for rnd in range(1, 11):
        for r in range(4):
            for c in range(4):
                s[r][c] = _SBOX[s[r][c]]
        for r in range(1, 4):
            s[r] = s[r][r:] + s[r][:r]
        if rnd < 10:
            for c in range(4):
                a = [s[r][c] for r in range(4)]
                s[0][c] = _mul(a[0], 2) ^ _mul(a[1], 3) ^ a[2] ^ a[3]
                s[1][c] = a[0] ^ _mul(a[1], 2) ^ _mul(a[2], 3) ^ a[3]
                s[2][c] = a[0] ^ a[1] ^ _mul(a[2], 2) ^ _mul(a[3], 3)
                s[3][c] = _mul(a[0], 3) ^ a[1] ^ a[2] ^ _mul(a[3], 2)
        add_round(rnd)
    return bytes(s[r][c] for c in range(4) for r in range(4))


def aes_cbc_encrypt(data, key, iv):
    w = _expand_key(key)
    pad = 16 - len(data) % 16
    data = data + bytes([pad]) * pad
    out = b""
    prev = iv
    for i in range(0, len(data), 16):
        block = bytes(a ^ b for a, b in zip(data[i:i + 16], prev))
        prev = _encrypt_block(block, w)
        out += prev
    return out


# ---- 网易云 weapi 参数加密 ----
_PRESET_KEY = b"0CoJUm6Qyw8W8jud"
_IV = b"0102030405060708"
_RSA_E = 0x10001
_RSA_N = int(
    "00e0b509f6259df8642dbc35662901477df22677ec152b5ff68ace615bb7b725152b3ab17a876aea8a5aa76d2e417629ec4ee341f56135fccf695280104e0312ecbda92557c93870114af6c9d05c4f7f0c3685b7a46bee255932575cce10b424d813cfe4875d3e82047b97ddef52741d546b8e289dc6935b3ece0462db0a22b8e7",
    16)


def weapi_params(payload):
    text = json.dumps(payload).encode()
    secret = "".join(random.choice(string.ascii_letters + string.digits) for _ in range(16))
    enc = aes_cbc_encrypt(text, _PRESET_KEY, _IV)
    enc = aes_cbc_encrypt(base64.b64encode(enc), secret.encode(), _IV)
    params = base64.b64encode(enc).decode()
    m = int.from_bytes(secret[::-1].encode(), "big")
    enc_sec_key = format(pow(m, _RSA_E, _RSA_N), "0256x")
    return {"params": params, "encSecKey": enc_sec_key}


def load_notify():
    try:
        from notify import send
        return send
    except Exception:
        return None


def extract_music_u(value):
    value = value.strip()
    # 粘贴时带进来的前缀清掉：如 "Cookie: " 或字段名前误带的一串数字
    value = re.sub(r"(?i)^cookie:\s*", "", value)
    value = re.sub(r"^\d+(?=[A-Za-z_][A-Za-z0-9_]*=)", "", value)
    m = re.search(r"MUSIC_U=([^;\s]+)", value)
    music_u = m.group(1) if m else value
    m = re.search(r"__csrf=([^;\s]+)", value)
    csrf = m.group(1) if m else ""
    full_cookie = value if ";" in value else ""
    return music_u, csrf, full_cookie



_STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           ".netease_cookie_state.json")


def _cookie_dict(cookie):
    out = {}
    for part in cookie.split(";"):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def _load_state():
    try:
        with open(_STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_state(state):
    try:
        tmp = _STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f)
        os.chmod(tmp, 0o600)
        os.replace(tmp, _STATE_FILE)
    except Exception:
        pass


class Netease:
    def __init__(self, music_u, csrf="", full_cookie=""):
        if full_cookie:
            self.cookie = full_cookie
        else:
            self.cookie = "MUSIC_U=%s; os=pc; appver=2.9.7" % music_u
            if csrf:
                self.cookie += "; __csrf=%s" % csrf
        self.csrf = csrf
        self.cookie_rotated = False

    def _merge_set_cookie(self, set_cookies):
        if not set_cookies:
            return
        kv = _cookie_dict(self.cookie)
        changed = False
        for sc in set_cookies:
            first = sc.split(";")[0].strip()
            if "=" not in first:
                continue
            k, v = first.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or v in ("", "deleted"):
                continue
            if kv.get(k) != v:
                kv[k] = v
                changed = True
                if k == "__csrf":
                    self.csrf = v
        if changed:
            self.cookie = "; ".join("%s=%s" % (k, v) for k, v in kv.items())
            self.cookie_rotated = True

    def refresh_token(self):
        return self.weapi("/weapi/login/token/refresh", {})

    def weapi(self, path, payload):
        if self.csrf:
            path += "?csrf_token=" + urllib.parse.quote(self.csrf)
        data = urllib.parse.urlencode(weapi_params(payload)).encode()
        req = urllib.request.Request(
            "https://music.163.com" + path, data=data, method="POST",
            headers={"User-Agent": UA, "Cookie": self.cookie,
                     "Referer": "https://music.163.com/",
                     "Content-Type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                self._merge_set_cookie(resp.headers.get_all("Set-Cookie") or [])
                return json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            self._merge_set_cookie(e.headers.get_all("Set-Cookie") or [])
            try:
                return json.loads(e.read().decode("utf-8", "replace"))
            except Exception:
                return {"code": e.code}
        except Exception as e:
            return {"code": -999, "message": str(e)}

    def account(self):
        return self.weapi("/weapi/nuser/account/get", {})

    def daily_sign(self, sign_type):
        return self.weapi("/weapi/point/dailyTask", {"type": sign_type})

    def yunbei_sign(self):
        return self.weapi("/weapi/pointmall/user/sign", {})


def sign_result(resp):
    code = resp.get("code")
    if code == 200 and resp.get("msg") == "功能暂不支持":
        return True, "今天已签到或暂不支持"
    if code == 200:
        point = resp.get("point")
        return True, "签到成功" + ("，+%s 经验" % point if point else "")
    if code == -2:
        return True, "今天已签到"
    return False, resp.get("message") or resp.get("msg") or ("错误码 %s" % code)


def run_account(idx, value):
    music_u, csrf, full_cookie = extract_music_u(value)
    if not music_u:
        return False, ["❌ 账号%d：MUSIC_COOKIE 是空的" % idx]
    state = _load_state()
    base_hash = hashlib.sha256(music_u.encode()).hexdigest()
    stored = state.get(str(idx)) or {}
    if stored.get("base") == base_hash and stored.get("cookie"):
        # 上次自动续期保存的 Cookie 优先（环境变量还是旧的那份时）
        full_cookie = stored["cookie"]
        music_u, csrf, _ = extract_music_u(full_cookie)
    ne = Netease(music_u, csrf, full_cookie)
    acc = ne.account()
    profile = acc.get("profile") or {}
    used_fallback = False
    if (acc.get("code") != 200 or not profile) and full_cookie:
        # 整串 Cookie 没被认时，再只用 MUSIC_U+__csrf 试一次，
        # 排除整串里其他字段把登录态搅掉的情况
        minimal = "MUSIC_U=%s" % music_u
        if csrf:
            minimal += "; __csrf=%s" % csrf
        ne2 = Netease(music_u, csrf, minimal)
        acc2 = ne2.account()
        profile2 = acc2.get("profile") or {}
        if acc2.get("code") == 200 and profile2:
            ne, acc, profile, used_fallback = ne2, acc2, profile2, True
    if acc.get("code") != 200 or not profile:
        return False, ["❌ 账号%d：Cookie 已过期或未登录（接口 code=%s，整串和 MUSIC_U 都试过），请重新登录 music.163.com 复制 Cookie 更新变量"
                       % (idx, acc.get("code"))]
    ne.refresh_token()
    if ne.cookie_rotated:
        state[str(idx)] = {"base": base_hash, "cookie": ne.cookie}
        _save_state(state)
    logs = ["%s" % (profile.get("nickname") or "账号%d" % idx)]
    if ne.cookie_rotated:
        logs.append("Cookie 已自动续期保存")
    if used_fallback:
        logs.append("整串 Cookie 未被认，改用 MUSIC_U 登录成功")
    ok = True
    good, msg = sign_result(ne.daily_sign(0))
    logs.append("手机端：%s" % msg)
    ok = ok and good
    resp = ne.daily_sign(1)
    good, msg = sign_result(resp)
    if not good and resp.get("code") == 403:
        logs.append("❌ 网页端：被网易云拦下了，不影响另外两项")
    else:
        logs.append("网页端：%s" % msg)
        ok = ok and good
    resp = ne.yunbei_sign()
    if resp.get("code") == 200:
        data = resp.get("data") or {}
        if data.get("sign"):
            num = data.get("yunbeiNum")
            logs.append("云贝：签到成功" + ("，+%s 云贝" % num if num else ""))
        else:
            logs.append("云贝：今天已签到")
    else:
        logs.append("❌ 云贝：%s" % (resp.get("message") or resp.get("msg") or ("错误码 %s" % resp.get("code"))))
        ok = False
    if ne.cookie_rotated:
        state[str(idx)] = {"base": base_hash, "cookie": ne.cookie}
        _save_state(state)
    return ok, logs


def _split_cookie_accounts(values):
    """青龙同名变量多条用 & 拼接整串 Cookie，按 MUSIC_U= 出现位置拆回多账号。"""
    out = []
    for v in values:
        if v.count("MUSIC_U=") < 2:
            out.append(v); continue
        pieces, start = [], 0
        for m in re.finditer(r"&", v):
            head, tail = v[start:m.start()], v[m.start()+1:]
            if "MUSIC_U=" in head:
                nxt = tail
                # 新 Cookie 第一个字段在 ; 前，若标志字段在第一个 ; 段内或紧随其后字段，视为拼接点
                first_seg = nxt.split(";")[0]
                if "MUSIC_U=" in first_seg or re.match(r"[^&;]+=.*MUSIC_U=", nxt.split("&")[0]):
                    pieces.append(v[start:m.start()].strip(" &"))
                    start = m.start() + 1
        pieces.append(v[start:].strip(" &"))
        out += [x for x in pieces if x]
    return out


def main():
    values = []
    # 整串 Cookie 的 P_INFO 等字段本身带 |，不能按 | 拆账号；
    # 多账号靠同名变量多条（青龙用 & 拼接，_split_cookie_accounts 拆回）
    for line in os.environ.get("MUSIC_COOKIE", "").replace("\r", "\n").split("\n"):
        if line.strip():
            values.append(line.strip())
    values = _split_cookie_accounts(values)
    notify_on_success = os.environ.get("MUSIC_NOTIFY_ON_SUCCESS") == "1"
    send = load_notify()

    if not values:
        msg = "没有配置 MUSIC_COOKIE，请按脚本头说明添加环境变量"
        print(msg)
        if send:
            send("网易云音乐签到失败 ❌", "❌ " + msg)
        return 1

    all_ok = True
    report = []
    fail_report = []
    for i, value in enumerate(values, 1):
        try:
            ok, logs = run_account(i, value)
        except Exception as e:
            ok, logs = False, ["❌ 账号%d：运行出错 %s" % (i, e)]
        all_ok = all_ok and ok
        for line in logs:
            print(line)
        report.extend(logs)
        if not ok:
            fail_report.extend(logs)

    if send and (not all_ok or notify_on_success):
        body = "\n".join(report if all_ok else fail_report)
        send("网易云音乐签到" + ("完成" if all_ok else "失败 ❌"), body)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
