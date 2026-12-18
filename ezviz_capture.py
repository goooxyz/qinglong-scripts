#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
new Env('萤石定时抓拍')
cron: 0 8-20/2 * * *
版本：1.0.2
更新日期：2026-12-18
仓库地址：https://github.com/goooxyz/qinglong-scripts

脚本是干嘛的：
  定时从家里的萤石摄像头抓拍一张当前画面，抓到的照片链接会推送给你。
  默认每 2 小时抓一次（早上 8 点到晚上 8 点），定时规则可以在青龙面板里改。

依赖：
  无，Python 标准库就能跑。

环境变量：
  EZVIZ_AUTH（必填）：萤石开放平台应用的 AppKey 和 Secret，格式是 AppKey&Secret。
    获取方法：登录 https://open.ys7.com ，进“我的应用”，点进应用看“应用信息”里的
    AppKey 和 Secret，拼成 AppKey&Secret 填进来。
    多个账号就建多个同名变量，一个账号一条。
  EZVIZ_DEVICE_SERIAL（选填）：摄像头序列号，不填就自动用账号下第一台在线的摄像头。
    序列号在摄像头机身标签上，也能在萤石云 App 的设备信息里看到。
  EZVIZ_CHANNEL_NO（选填）：通道号，一般不用填，默认 1。
  EZVIZ_NOTIFY_ON_NOOP（选填）：填 1 时抓拍成功也推送，默认成功就推送照片链接，
    失败一定推送。

什么时候会收到推送：
  每次抓拍成功都会推送一次，带照片链接，点开就能看；
  抓拍失败（比如密钥不对、摄像头不在线）也会推送一次告诉你原因。
"""

import json
import os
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

BASE = "https://open.ys7.com"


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


def http_post(url, data, timeout=30):
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "Mozilla/5.0",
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


def get_token(app_key, app_secret):
    """换 AccessToken，返回 (token, area_domain)，失败返回 (None, 原因)。"""
    r = http_post(BASE + "/api/lapp/token/get", {"appKey": app_key, "appSecret": app_secret})
    if str(r.get("code")) != "200":
        return None, "换 Token 失败：" + str(r.get("msg", r))
    data = r.get("data") or {}
    token = data.get("accessToken")
    if not token:
        return None, "换 Token 失败：没拿到 Token"
    return token, data.get("areaDomain") or BASE


def first_online_serial(api_base, token):
    """取账号下第一台在线摄像头的序列号，失败返回 (None, 原因)。"""
    r = http_post(api_base + "/api/lapp/device/list", {"accessToken": token, "pageStart": 0, "pageSize": 10})
    if str(r.get("code")) != "200":
        return None, "查设备列表失败：" + str(r.get("msg", r))
    for dev in r.get("data") or []:
        if str(dev.get("status")) == "1":
            return dev.get("deviceSerial"), None
    return None, "账号下没有在线的摄像头"


def capture(api_base, token, serial, channel_no):
    """抓拍一张，返回 (照片链接, 失败原因)。"""
    r = http_post(
        api_base + "/api/lapp/device/capture",
        {"accessToken": token, "deviceSerial": serial, "channelNo": channel_no},
    )
    if str(r.get("code")) != "200":
        return None, "抓拍失败：" + str(r.get("msg", r))
    pic_url = (r.get("data") or {}).get("picUrl")
    if not pic_url:
        return None, "抓拍失败：没拿到照片链接"
    return pic_url, None



def _split_pairs(values):
    """青龙同名变量多条用 & 拼接：Key1&Secret1&Key2&Secret2，按成对拆回。"""
    out=[]
    for v in values:
        parts=[x.strip() for x in v.split("&")]
        if len(parts)>=4 and len(parts)%2==0:
            out += [parts[i]+"&"+parts[i+1] for i in range(0,len(parts),2)]
        else:
            out.append(v)
    return out

def split_accounts():
    """读账号：EZVIZ_AUTH 多个同名变量（换行或 | 分隔），每条是 AppKey&Secret。"""
    accounts = []
    raw_values = os.environ.get("EZVIZ_AUTH", "")
    parts = []
    for chunk in raw_values.split("\n"):
        for p in chunk.split("|"):
            p = p.strip()
            if p:
                parts.append(p)
    # 兼容分开填的两个变量
    if not parts:
        key = os.environ.get("EZVIZ_APP_KEY", "").strip()
        secret = os.environ.get("EZVIZ_APP_SECRET", "").strip()
        if key and secret:
            parts.append(key + "&" + secret)
    for p in _split_pairs(parts):
        if "&" in p:
            key, secret = p.split("&", 1)
        elif ";" in p:
            key, secret = p.split(";", 1)
        else:
            log("账号配置不对：请填成 AppKey&Secret 的格式")
            continue
        key, secret = key.strip(), secret.strip()
        if key and secret:
            accounts.append((key, secret))
    return accounts


def main():
    accounts = split_accounts()
    if not accounts:
        msg = "❌ 没配账号：请在青龙面板建环境变量 EZVIZ_AUTH，格式是 AppKey&Secret"
        log(msg)
        notify("萤石定时抓拍失败 ❌", msg)
        return 1

    serial_want = os.environ.get("EZVIZ_DEVICE_SERIAL", "").strip()
    channel_no = os.environ.get("EZVIZ_CHANNEL_NO", "1").strip() or "1"
    notify_on_noop = os.environ.get("EZVIZ_NOTIFY_ON_NOOP", "") == "1"

    results = []
    failed = 0
    for idx, (app_key, app_secret) in enumerate(accounts, 1):
        label = "账号%d" % idx
        token, err = get_token(app_key, app_secret)
        if token is None:
            log(label + "失败：" + err)
            results.append("❌ " + label + "失败：" + err)
            failed += 1
            continue
        api_base = err  # get_token 成功时第二个返回值是 areaDomain
        serial = serial_want
        if not serial:
            serial, err2 = first_online_serial(api_base, token)
            if serial is None:
                log(label + "失败：" + err2)
                results.append("❌ " + label + "失败：" + err2)
                failed += 1
                continue
        pic_url, err3 = capture(api_base, token, serial, channel_no)
        if pic_url is None:
            log(label + "失败：" + err3)
            results.append("❌ " + label + "失败：" + err3)
            failed += 1
            continue
        log(label + "抓拍成功，摄像头 " + serial + "，照片：" + pic_url)
        results.append(label + "抓拍成功，摄像头 " + serial + "\n照片链接：" + pic_url)

    if failed:
        notify("萤石定时抓拍失败 ❌", "\n".join(results))
        return 1
    if notify_on_noop or True:
        # 抓拍成功的照片就是要推给你的内容，默认就推送
        notify("萤石定时抓拍", "\n".join(results))
    log("全部完成：成功 %d 个，失败 %d 个" % (len(accounts) - failed, failed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
