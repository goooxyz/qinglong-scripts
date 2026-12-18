# new Env('小米运动步数')
# cron: 30 6 * * *
# 小米运动步数
# 每天自动往小米运动上传当天的步数，步数在设定范围内随机生成。
# 仓库地址：https://github.com/goooxyz/qinglong-scripts
# 依赖：无（只用 Python 自带的标准库）
# 环境变量：
#   MI_AUTH（必填）：小米运动账号，格式：手机号&密码，例如 13800000000&你的密码
#     账号就是小米运动 App 登录用的手机号，密码就是 App 的登录密码
#     多个账号就建多个同名变量，一个账号一条，其他变量只配一次、所有账号共用
#   MI_STEP_RANGE（可选）：每天步数范围，格式：最小步数-最大步数，例如 18000-20000
#     不配这个变量就用脚本预设的 18000-20000，在这个范围内随机生成步数
#   MI_GOAL（可选）：步数目标，默认 8000
#   MI_NOTIFY_ON_SUCCESS（可选）：填 1 成功也推送，默认成功不推送
# 什么时候会收到推送：
#   账号或密码不对、取不到登录凭证、上传失败时推送一次；
#   每天成功默认不推送。
# 要注意什么：
#   上传的步数是随机生成的，小米运动 App 里显示的就是这个数；
#   小米运动的密码改了，要同步改这里的变量；
#   如果小米运动改了登录方式导致脚本跑不通，会推送提醒。
# 版本：1.0.4
# 更新日期：2026-12-18

import hashlib
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

try:
    from notify import send as _notify_send
except Exception:
    _notify_send = None

UA_LOGIN = "MiFit/5.5.1 (iPad; iOS 15.1; Scale/2.00)"
UA_APP_TOKEN = "Dalvik/2.1.0 (Linux; U; Android 9; MI 6 MIUI/20.6.18)"

DATA_HR = "//////9L////////////Vv///////////0v///////////9e/////0n/a///S////////////0b//////////1FK////////////R/////////////////9PTFFpaf9L////////////R////////////0j///////////9K////////////Ov///////////zf///86/zr/Ov88/zf/Pf///0v/S/8/////////////Sf///////////z3//////0r/Ov//////S/9L/zb/Sf9K/0v/Rf9H/zj/Sf9K/0//N////0D/Sf83/zr/Pf9M/0v/Ov9e////////////S////////////zv//z7/O/83/zv/N/83/zr/N/86/z//Nv83/zn/Xv84/zr/PP84/zj/N/9e/zr/N/89/03/P/89/z3/Q/9N/0v/Tv9C/0H/Of9D/zz/Of88/z//PP9A/zr/N/86/zz/Nv87/0D/Ov84/0v/O/84/zf/MP83/zH/Nv83/zf/N/84/zf/Of82/zf/OP83/zb/Mv81/zX/R/9L/0v/O/9I/0T/S/9A/zn/Pf89/zn/Nf9K/07/N/83/zn/Nv83/zv/O/9A/0H/Of8//zj/PP83/zj/S/87/zj/Nv84/zf/Of83/zf/Of83/zb/Nv9L/zj/Nv82/zb/N/85/zf/N/9J/zf/Nv83/zj/Nv84/0r/Sv83/zf/MP///zb/Mv82/zb/Of85/z7/Nv8//0r/S/85/0H/QP9B/0D/Nf89/zj/Ov83/zv/Nv8//0f/Sv9O/0ZeXv///////////1X///////////9B////////////TP///1b//////0////////////9N/////////v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+"
DATA_VALUE = "UA8AUBQAUAwAUBoAUAEAYCcAUBkAUB4AUBgAUCAAUAEAUBkAUAwAYAsAYB8AYB0AYBgAYCoAYBgAYB4AUCcAUBsAUB8AUBwAUBIAYBkAYB8AUBoAUBMAUCEAUCIAYBYAUBwAUCAAUBgAUCAAUBcAYBsAYCUAATIPYD0KECQAYDMAYB0AYAsAYCAAYDwAYCIAYB0AYBcAYCQAYB0AYBAAYCMAYAoAYCIAYCEAYCYAYBsAYBUAYAYAYCIAYCMAUB0AUCAAUBYAUCoAUBEAUC8AUB0AUBYAUDMAUDoAUBkAUC0AUBQAUBwAUA0AUBsAUAoAUCEAUBYAUAwAUB4AUAwAUCcAUCYAUCwKYDUAAUUlEC8IYEMAYEgAYDoAYBAAUAMAUBkAWgAAWgAAWgAAWgAAWgAAUAgAWgAAUBAAUAQAUA4AUA8AUAkAUAIAUAYAUAcAUAIAWgAAUAQAUAkAUAEAUBkAUCUAWgAAUAYAUBEAWgAAUBYAWgAAUAYAWgAAWgAAWgAAWgAAUBcAUAcAWgAAUBUAUAoAUAIAWgAAUAQAUAYAUCgAWgAAUAgAWgAAWgAAUAwAWwAAXCMAUBQAWwAAUAIAWgAAWgAAWgAAWgAAWgAAWgAAWgAAWgAAWREAWQIAUAMAWSEAUDoAUDIAUB8AUCEAUC4AXB4AUA4AWgAAUBIAUA8AUBAAUCUAUCIAUAMAUAEAUAsAUAMAUCwAUBYAWgAAWgAAWgAAWgAAWgAAWgAAUAYAWgAAWgAAWgAAUAYAWwAAWgAAUAYAXAQAUAMAUBsAUBcAUCAAWwAAWgAAWgAAWgAAWgAAUBgAUB4AWgAAUAcAUAwAWQIAWQkAUAEAUAIAWgAAUAoAWgAAUAYAUB0AWgAAWgAAUAkAWgAAWSwAUBIAWgAAUC4AWSYAWgAAUAYAUAoAUAkAUAIAUAcAWgAAUAEAUBEAUBgAUBcAWRYAUA0AWSgAUB4AUDQAUBoAXA4AUA8AUBwAUA8AUA4AUA4AWgAAUAIAUCMAWgAAUCwAUBgAUAYAUAAAUAAAUAAAUAAAUAAAUAAAUAAAUAAAUAAAWwAAUAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAeSEAeQ8AcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcBcAcAAAcAAAcCYOcBUAUAAAUAAAUAAAUAAAUAUAUAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcCgAeQAAcAAAcAAAcAAAcAAAcAAAcAYAcAAAcBgAeQAAcAAAcAAAegAAegAAcAAAcAcAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcCkAeQAAcAcAcAAAcAAAcAwAcAAAcAAAcAIAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcCIAeQAAcAAAcAAAcAAAcAAAcAAAeRwAeQAAWgAAUAAAUAAAUAAAUAAAUAAAcAAAcAAAcBoAeScAeQAAegAAcBkAeQAAUAAAUAAAUAAAUAAAUAAAUAAAcAAAcAAAcAAAcAAAcAAAcAAAegAAegAAcAAAcAAAcBgAeQAAcAAAcAAAcAAAcAAAcAAAcAkAegAAegAAcAcAcAAAcAcAcAAAcAAAcAAAcAAAcA8AeQAAcAAAcAAAeRQAcAwAUAAAUAAAUAAAUAAAUAAAUAAAcAAAcBEAcA0AcAAAWQsAUAAAUAAAUAAAUAAAUAAAcAAAcAoAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAYAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcBYAegAAcAAAcAAAegAAcAcAcAAAcAAAcAAAcAAAcAAAeRkAegAAegAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAEAcAAAcAAAcAAAcAUAcAQAcAAAcBIAeQAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcBsAcAAAcAAAcBcAeQAAUAAAUAAAUAAAUAAAUAAAUBQAcBYAUAAAUAAAUAoAWRYAWTQAWQAAUAAAUAAAUAAAcAAAcAAAcAAAcAAAcAAAcAMAcAAAcAQAcAAAcAAAcAAAcDMAeSIAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcBQAeQwAcAAAcAAAcAAAcAMAcAAAeSoAcA8AcDMAcAYAeQoAcAwAcFQAcEMAeVIAaTYAbBcNYAsAYBIAYAIAYAIAYBUAYCwAYBMAYDYAYCkAYDcAUCoAUCcAUAUAUBAAWgAAYBoAYBcAYCgAUAMAUAYAUBYAUA4AUBgAUAgAUAgAUAsAUAsAUA4AUAMAUAYAUAQAUBIAASsSUDAAUDAAUBAAYAYAUBAAUAUAUCAAUBoAUCAAUBAAUAoAYAIAUAQAUAgAUCcAUAsAUCIAUCUAUAoAUA4AUB8AUBkAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAA"
STAGES = [{"start":327,"stop":341,"mode":1,"dis":481,"cal":13,"step":680},{"start":342,"stop":367,"mode":3,"dis":2295,"cal":95,"step":2874},{"start":368,"stop":377,"mode":4,"dis":1592,"cal":88,"step":1664},{"start":378,"stop":386,"mode":3,"dis":1072,"cal":51,"step":1245},{"start":387,"stop":393,"mode":4,"dis":1036,"cal":57,"step":1124},{"start":394,"stop":398,"mode":3,"dis":488,"cal":19,"step":607},{"start":399,"stop":414,"mode":4,"dis":2220,"cal":120,"step":2371},{"start":415,"stop":427,"mode":3,"dis":1268,"cal":59,"step":1489},{"start":428,"stop":433,"mode":1,"dis":152,"cal":4,"step":238},{"start":434,"stop":444,"mode":3,"dis":2295,"cal":95,"step":2874},{"start":445,"stop":455,"mode":4,"dis":1592,"cal":88,"step":1664},{"start":456,"stop":466,"mode":3,"dis":1072,"cal":51,"step":1245},{"start":467,"stop":477,"mode":4,"dis":1036,"cal":57,"step":1124},{"start":478,"stop":488,"mode":3,"dis":488,"cal":19,"step":607},{"start":489,"stop":499,"mode":4,"dis":2220,"cal":120,"step":2371},{"start":500,"stop":511,"mode":3,"dis":1268,"cal":59,"step":1489},{"start":512,"stop":522,"mode":1,"dis":152,"cal":4,"step":238}]
SLP = {"st":1628296479,"ed":1628296479,"dp":0,"lt":0,"wk":0,"usrSt":-1440,"usrEd":-1440,"wc":0,"is":0,"lb":0,"to":0,"dt":0,"rhr":0,"ss":0}
LAST_SYNC_DATA_TIME = 1628256960


def _http(method, url, headers=None, data=None, timeout=30):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")
        except Exception:
            body = ""
        return e.code, body
    except Exception as e:
        return 0, str(e)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _http_no_redirect(method, url, headers=None, data=None, timeout=30):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace"), resp.headers.get("Location")
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")
        except Exception:
            body = ""
        return e.code, body, e.headers.get("Location") if e.headers else None
    except Exception as e:
        return 0, str(e), None


def _mask_phone(phone):
    if len(phone) >= 7:
        return phone[:3] + "****" + phone[-4:]
    return phone[:2] + "****" if len(phone) > 2 else "****"


def _device_id(phone):
    return str(uuid.uuid5(uuid.NAMESPACE_OID, "mi-" + phone)).upper()


def _device_hex(phone):
    return hashlib.md5(("mi-" + phone).encode("utf-8")).hexdigest()[:16].upper()


def _get_access(phone, password):
    url = "https://api-user.huami.com/registrations/+86%s/tokens" % urllib.parse.quote(phone)
    body = urllib.parse.urlencode({
        "client_id": "HuaMi",
        "password": password,
        "redirect_uri": "https://s3-us-west-2.amazonaws.com/hm-registration/successsignin.html",
        "token": "access",
    }).encode("utf-8")
    headers = {
        "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:124.0) Gecko/20100101 Firefox/124.0",
        "Origin": "https://user.zepp.com",
        "Referer": "https://user.zepp.com/",
        "app_name": "com.huami.webapp",
    }
    status, text, location = _http_no_redirect("POST", url, headers=headers, data=body)
    if location:
        m = re.search(r"access=([^&]+)", location)
        if m:
            return urllib.parse.unquote(m.group(1))
    if status == 200 and '"ok":true' in text:
        m = re.search(r'"access":"(.+?)"', text)
        if m:
            return m.group(1)
    if status == 429:
        raise RuntimeError("请求太频繁，稍后再试")
    if status == 401:
        raise RuntimeError("账号或密码不对")
    raise RuntimeError("取登录凭证失败")


def _login(access, device_id):
    url = "https://account.huami.com/v2/client/login"
    body = urllib.parse.urlencode({
        "app_name": "com.xiaomi.hm.health",
        "app_version": "5.5.1",
        "code": access,
        "country_code": "CN",
        "device_id": device_id,
        "device_model": "phone",
        "grant_type": "access_token",
        "third_name": "huami_phone",
    }).encode("utf-8")
    headers = {
        "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
        "User-Agent": UA_LOGIN,
    }
    status, text = _http("POST", url, headers=headers, data=body)
    if status != 200:
        raise RuntimeError("登录失败")
    m_token = re.search(r'"login_token":"(.+?)"', text)
    m_user = re.search(r'"user_id":"(.+?)"', text)
    if not m_token or not m_user:
        raise RuntimeError("登录失败")
    return m_token.group(1), m_user.group(1)


def _get_app_token(login_token):
    query = urllib.parse.urlencode({
        "app_name": "com.xiaomi.hm.health",
        "dn": "api-user.huami.com,api-mifit.huami.com,app-analytics.huami.com",
        "login_token": login_token,
    })
    url = "https://account-cn.huami.com/v1/client/app_tokens?" + query
    headers = {"User-Agent": UA_APP_TOKEN}
    status, text = _http("GET", url, headers=headers)
    if status != 200:
        raise RuntimeError("取登录凭证失败")
    m = re.search(r'"app_token":"(.+?)"', text)
    if not m:
        raise RuntimeError("取登录凭证失败")
    return m.group(1)


def _build_data_json(step, goal, date_str):
    summary = {
        "v": 6,
        "slp": SLP,
        "stp": {
            "ttl": step,
            "dis": 10627,
            "cal": 510,
            "wk": 41,
            "rn": 50,
            "runDist": 7654,
            "runCal": 397,
            "stage": STAGES,
        },
        "goal": goal,
        "tz": "28800",
    }
    payload = [{
        "data_hr": DATA_HR,
        "date": date_str,
        "data": [{
            "start": 0,
            "stop": 1439,
            "value": DATA_VALUE,
            "tz": 32,
            "did": "DA932FFFFE8816E7",
            "src": 24,
        }],
        "summary": json.dumps(summary, ensure_ascii=False, separators=(",", ":")),
        "source": 24,
        "type": 0,
    }]
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def _upload(userid, app_token, step, goal, date_str, device_hex):
    ts = str(int(time.time()))
    url = "https://api-mifit-cn.huami.com/v1/data/band_data.json?t=" + urllib.parse.quote(ts)
    body = urllib.parse.urlencode({
        "userid": userid,
        "last_sync_data_time": str(LAST_SYNC_DATA_TIME),
        "device_type": "0",
        "last_deviceid": device_hex,
        "data_json": _build_data_json(step, goal, date_str),
    }).encode("utf-8")
    headers = {
        "apptoken": app_token,
        "Content-Type": "application/x-www-form-urlencoded",
        "User-Agent": UA_LOGIN,
    }
    status, text = _http("POST", url, headers=headers, data=body)
    if status != 200:
        raise RuntimeError("上传步数失败")
    m = re.search(r'"message":"(.+?)"', text)
    return m.group(1) if m else "成功"


def _split_multi(value):
    parts = []
    for chunk in value.replace("\r", "\n").split("\n"):
        for piece in chunk.split("|"):
            piece = piece.strip()
            if piece:
                parts.append(piece)
    return parts


def _load_accounts():
    accounts = []
    auths = _split_multi(os.environ.get("MI_AUTH", ""))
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
    for raw in auths:
        if "&" in raw:
            phone, password = raw.split("&", 1)
        elif ";" in raw:
            phone, password = raw.split(";", 1)
        else:
            continue
        phone = phone.strip()
        password = password.strip()
        if phone and password:
            accounts.append((phone, password))
    if accounts:
        return accounts
    users = _split_multi(os.environ.get("MI_USERNAME", ""))
    passwords = _split_multi(os.environ.get("MI_PASSWORD", ""))
    for phone, password in zip(users, passwords):
        if phone and password:
            accounts.append((phone, password))
    return accounts


def _int_env(name, default):
    try:
        return int(os.environ.get(name, "").strip() or default)
    except ValueError:
        return default


def _step_range():
    raw = os.environ.get("MI_STEP_RANGE", "").strip() or "18000-20000"
    try:
        lo, hi = raw.split("-", 1)
        lo, hi = int(lo.strip()), int(hi.strip())
        if lo > hi:
            lo, hi = hi, lo
        return lo, hi
    except Exception:
        return 18000, 20000


def _notify(title, content):
    if _notify_send is None:
        print("推送不可用（缺少通知文件），请检查青龙面板的通知文件是否正常")
        return
    try:
        _notify_send(title, content)
    except Exception as e:
        print("推送失败：%s" % e)


def _run_one(phone, password, min_step, max_step, goal, date_str):
    masked = _mask_phone(phone)
    access = _get_access(phone, password)
    login_token, userid = _login(access, _device_id(phone))
    app_token = _get_app_token(login_token)
    step = random.randint(min_step, max_step)
    msg = _upload(userid, app_token, step, goal, date_str, _device_hex(phone))
    return "账号【%s】--- 修改信息【%s】--- 修改步数【%s】" % (masked, msg, step)


def main():
    accounts = _load_accounts()
    if not accounts:
        print("没有配账号：请在青龙面板建环境变量 MI_AUTH，格式：手机号&密码")
        _notify("小米运动步数失败 ❌", "❌ 没有配账号：请在青龙面板建环境变量 MI_AUTH，格式：手机号&密码")
        return 1
    min_step, max_step = _step_range()
    if min_step < 0:
        min_step = 0
    if max_step < min_step:
        max_step = min_step
    goal = _int_env("MI_GOAL", 8000)
    date_str = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
    results = []
    fail_results = []
    failed = 0
    for phone, password in accounts:
        masked = _mask_phone(phone)
        try:
            line = _run_one(phone, password, min_step, max_step, goal, date_str)
            print(line)
            results.append(line)
        except RuntimeError as e:
            failed += 1
            line = "❌ 账号【%s】失败：%s" % (masked, e)
            print(line)
            results.append(line)
            fail_results.append(line)
        except Exception as e:
            failed += 1
            line = "❌ 账号【%s】失败：%s" % (masked, e)
            print(line)
            results.append(line)
            fail_results.append(line)
    ok_count = len(accounts) - failed
    print("全部完成：成功 %s 个，失败 %s 个" % (ok_count, failed))
    if failed or os.environ.get("MI_NOTIFY_ON_SUCCESS", "").strip() == "1":
        title = "小米运动步数%s" % ("完成" if not failed else "失败 ❌")
        _notify(title, "\n".join(fail_results if failed else results))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
