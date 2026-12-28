# new Env('B站每日任务')
# cron: 15 9 * * *
# B站每日任务
# 每天自动做 B站每日任务：登录、观看视频、分享视频、投币，
# 顺带直播签到、漫画签到、银瓜子换硬币，攒经验升级。
# 仓库地址：https://github.com/goooxyz/qinglong-scripts
# 依赖：无（只用 Python 自带的标准库）
# 环境变量：
#   BILI_COOKIE（必填）：B站登录 Cookie，整串复制进来
#     获取方法：浏览器登录 bilibili.com，按 F12 打开开发者工具，
#     切到“网络”页刷新一下，点任意一个请求，在请求头里复制 Cookie 整串
#     多个账号就建多个同名变量，一个账号一条（脚本能自动拆开），其他变量只配一次、所有账号共用
#   BILI_COIN_NUM（可选）：每天投几个币，默认 5，填 0 表示不投币
#     投币每天最多给 50 经验（5 个币），硬币不够时有多少投多少
#   BILI_NOTIFY_ON_SUCCESS（可选）：填 1 成功也推送，默认成功不推送
#   BILI_ENABLE_SHARE（可选）：填 false 关闭分享视频（分享接口报 -403 账号异常时用），默认开启
#   BILI_PROXY（可选）：服务器 IP 被风控、分享报 -403 时填代理地址，如 http://127.0.0.1:7890，不填直连
# 什么时候会收到推送：
#   Cookie 过期、任务没做完时推送一次；每天成功默认不推送。
# 要注意什么：
#   Cookie 一般能用很久，失效了重新按上面的方法复制一份更新变量；
#   投币是真花硬币的，不想投就把 BILI_COIN_NUM 填 0。
# 版本：1.0.10
# 更新日期：2026-12-28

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

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
    33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40,
    61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11,
    36, 20, 34, 44, 52,
]


def load_notify():
    try:
        from notify import send
        return send
    except Exception:
        return None


def http(method, url, cookie, data=None, referer="https://www.bilibili.com/"):
    kv = parse_cookie(cookie)
    headers = {
        "User-Agent": UA, "Cookie": cookie, "Referer": referer,
        "Origin": "https://www.bilibili.com",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "sec-ch-ua": '"Chromium";v="126", "Google Chrome";v="126", "Not-A.Brand";v="99"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "Sec-Fetch-Dest": "empty", "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-site",
    }
    if kv.get("buvid3"):
        headers["x-bili-device-req-json"] = json.dumps(
            {"platform": "web", "device": "pc", "spmid": "333.788"})
        headers["x-bili-aurora-eid"] = kv["buvid3"]
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    proxy = os.environ.get("BILI_PROXY", "").strip()
    opener = (urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
        if proxy else urllib.request.build_opener())
    try:
        with opener.open(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            return {"code": e.code, "message": "HTTP %s" % e.code}
    except Exception as e:
        return {"code": -999, "message": str(e)}


def parse_cookie(cookie):
    out = {}
    for part in cookie.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def get_mixin_key(img_key, sub_key):
    raw = img_key + sub_key
    return "".join(raw[i] for i in MIXIN_KEY_ENC_TAB)[:32]


def wbi_sign(params, mixin_key):
    params = dict(params)
    params["wts"] = int(time.time())
    items = sorted(params.items())
    query = urllib.parse.urlencode(
        {k: "".join(c for c in str(v) if c not in "!'()*") for k, v in items})
    params["w_rid"] = hashlib.md5((query + mixin_key).encode()).hexdigest()
    return params


class Bili:
    def __init__(self, cookie):
        self.cookie = cookie.strip()
        kv = parse_cookie(self.cookie)
        self.csrf = kv.get("bili_jct", "")
        self.mixin_key = ""

    def get(self, url, referer="https://www.bilibili.com/"):
        return http("GET", url, self.cookie, referer=referer)

    def post(self, url, data, referer="https://www.bilibili.com/"):
        return http("POST", url, self.cookie, data=data, referer=referer)

    def nav(self):
        r = self.get("https://api.bilibili.com/x/web-interface/nav")
        data = r.get("data") or {}
        wbi = data.get("wbi_img") or {}
        img = re.search(r"/([0-9a-f]+)\.png", wbi.get("img_url", ""))
        sub = re.search(r"/([0-9a-f]+)\.png", wbi.get("sub_url", ""))
        if img and sub:
            self.mixin_key = get_mixin_key(img.group(1), sub.group(1))
        return r

    def reward_status(self):
        r = self.get("https://api.bilibili.com/x/member/web/exp/reward")
        return r.get("data") or {}

    def popular_videos(self):
        params = {"ps": 20, "pn": 1}
        if self.mixin_key:
            params = wbi_sign(params, self.mixin_key)
        url = "https://api.bilibili.com/x/web-interface/popular?" + urllib.parse.urlencode(params)
        r = self.get(url)
        lst = ((r.get("data") or {}).get("list")) or []
        return [v for v in lst if v.get("aid") and v.get("cid")]

    def watch(self, video):
        r = self.post("https://api.bilibili.com/x/click-interface/web/heartbeat", {
            "aid": video["aid"], "cid": video["cid"],
            "played_time": random.randint(30, 90),
            "realtime": random.randint(30, 90),
            "start_ts": int(time.time()), "type": 3,
            "dt": 2, "play_type": 1, "csrf": self.csrf,
        }, referer="https://www.bilibili.com/video/%s" % video.get("bvid", ""))
        return r.get("code") == 0

    def enroll_fingerprint(self):
        # 分享接口对没注册过设备指纹的 buvid 报 -403 账号异常，
        # 分享前先调 finger/spi 拿新 buvid3/buvid4 换进 Cookie（BiliBiliToolPro 同款修法）
        r = self.get("https://api.bilibili.com/x/frontend/finger/spi")
        data = r.get("data") or {}
        b3, b4 = data.get("b_3"), data.get("b_4")
        if not b3:
            return False
        kv = parse_cookie(self.cookie)
        kv["buvid3"] = b3
        if b4:
            kv["buvid4"] = b4
        self.cookie = "; ".join("%s=%s" % (k, v) for k, v in kv.items())
        return True

    def share(self, video):
        return self.post("https://api.bilibili.com/x/web-interface/share/add", {
            "aid": video["aid"], "csrf": self.csrf,
        }, referer="https://www.bilibili.com/video/%s" % video.get("bvid", ""))

    def coined(self, aid):
        r = self.get("https://api.bilibili.com/x/web-interface/archive/coins?aid=%s" % aid)
        return ((r.get("data") or {}).get("multiply") or 0) > 0

    def coin(self, video):
        r = self.post("https://api.bilibili.com/x/web-interface/coin/add", {
            "aid": video["aid"], "multiply": 1, "select_like": 1,
            "cross_domain": "true", "csrf": self.csrf,
        }, referer="https://www.bilibili.com/video/%s" % video.get("bvid", ""))
        return r

    def live_sign(self):
        r = self.get("https://api.live.bilibili.com/xlive/web-ucenter/v1/sign/DoSign",
                     referer="https://live.bilibili.com/")
        if r.get("code") == 0:
            return "直播签到成功"
        msg = r.get("message") or ""
        if "已签到" in msg or r.get("code") == 1011040:
            return "直播今天已签到"
        return "直播签到未成功%s" % (("：" + msg) if msg else "")

    def manga_sign(self):
        r = self.post("https://manga.bilibili.com/twirp/activity.v1.Activity/ClockIn",
                      {"platform": "android"}, referer="https://manga.bilibili.com/")
        if r.get("code") == 0:
            return "漫画签到成功"
        msg = r.get("msg") or r.get("message") or ""
        if "已签到" in msg or r.get("code") == 1000006:
            return "漫画今天已签到"
        return "漫画签到未成功%s" % (("：" + msg) if msg else "")

    def silver2coin(self):
        r = self.post("https://api.live.bilibili.com/xlive/revenue/v1/wallet/silver2coin",
                      {"csrf_token": self.csrf, "csrf": self.csrf},
                      referer="https://live.bilibili.com/")
        if r.get("code") == 0:
            return "银瓜子换硬币成功"
        msg = r.get("message") or r.get("msg") or ""
        return "银瓜子换硬币未成功%s" % (("：" + msg) if msg else "（可能银瓜子不够）")


def run_account(idx, cookie, coin_num, enable_share=True):
    logs = []
    bili = Bili(cookie)
    if not bili.csrf:
        return False, ["❌ 账号%d：Cookie 里缺 bili_jct，复制不完整，请重新复制整串 Cookie" % idx]
    nav = bili.nav()
    data = nav.get("data") or {}
    if nav.get("code") != 0 or not data.get("isLogin"):
        return False, ["❌ 账号%d：Cookie 已过期或未登录，请重新登录 bilibili.com 复制 Cookie 更新变量" % idx]
    uname = data.get("uname") or "账号%d" % idx
    level = (data.get("level_info") or {}).get("current_level", "?")
    balance = data.get("money", 0)
    logs.append("%s（Lv%s，硬币 %s）" % (uname, level, balance))

    status = bili.reward_status()
    need_watch = not status.get("watch")
    need_share = enable_share and not status.get("share")
    coined_today = status.get("coins") or 0
    need_coin = max(0, min(coin_num, 5) - coined_today)
    logs.append("今日任务：登录%s，观看%s，分享%s，已投币 %d 个"
                % ("已完成" if status.get("login") else "未完成",
                   "已完成" if not need_watch else "待做",
                   ("已关闭" if not enable_share else "已完成" if not need_share else "待做"), coined_today))

    videos = []
    if need_watch or need_share or need_coin:
        videos = bili.popular_videos()
        if not videos:
            logs.append("❌ 取不到热门视频列表，观看/分享/投币跳过")
    random.shuffle(videos)

    ok = True
    if need_watch and videos:
        if bili.watch(videos[0]):
            logs.append("观看视频完成")
        else:
            logs.append("❌ 观看视频失败")
            ok = False
    if need_share and videos:
        # 换几个视频各试一次，成功与否以任务状态复查为准，
        # 失败把接口 code 和 message 写进日志，方便判断是风控还是接口变了
        bili.enroll_fingerprint()
        candidates = videos[1:4] if len(videos) > 1 else videos[:1]
        share_done = False
        last = {}
        tried = 0
        for i, v in enumerate(candidates):
            if i:
                time.sleep(random.uniform(2, 4))
            tried += 1
            last = bili.share(v)
            if last.get("code") == 0:
                # 分享成功后任务状态更新有延迟，等几秒复查，别误判失败
                for _ in range(3):
                    time.sleep(3)
                    if bili.reward_status().get("share"):
                        share_done = True
                        break
                if share_done:
                    break
            elif last.get("code") == -403:
                # 风控时重新注册设备指纹，换下一个视频再试
                bili.enroll_fingerprint()
        if share_done:
            logs.append("分享视频完成")
        else:
            logs.append("❌ 分享视频失败（试了 %d 个视频，接口 code=%s %s）"
                        % (tried, last.get("code"),
                           last.get("message") or last.get("msg") or ""))
            ok = False
    if need_coin and videos:
        if balance <= 0:
            logs.append("硬币不足，投币跳过")
        else:
            done = 0
            for v in videos:
                if done >= need_coin or done >= balance:
                    break
                if bili.coined(v["aid"]):
                    continue
                r = bili.coin(v)
                if r.get("code") == 0:
                    done += 1
                    time.sleep(random.uniform(2, 4))
                else:
                    logs.append("❌ 投币失败：%s" % (r.get("message") or r.get("code")))
                    break
            logs.append("投币完成 %d 个" % done)
            if done < need_coin and balance >= need_coin:
                ok = False

    for name, fn in (("直播签到", bili.live_sign), ("漫画签到", bili.manga_sign),
                     ("银瓜子换硬币", bili.silver2coin)):
        try:
            msg = fn()
        except Exception:
            msg = name + "未成功（网络异常）"
        if msg:
            logs.append(msg)
    return ok, logs


def _split_cookie_accounts(values):
    """青龙同名变量多条用 & 拼接整串 Cookie，按 SESSDATA= 出现位置拆回多账号。"""
    out = []
    for v in values:
        if v.count("SESSDATA=") < 2:
            out.append(v); continue
        pieces, start = [], 0
        for m in re.finditer(r"&", v):
            head, tail = v[start:m.start()], v[m.start()+1:]
            if "SESSDATA=" in head:
                nxt = tail
                # 新 Cookie 第一个字段在 ; 前，若标志字段在第一个 ; 段内或紧随其后字段，视为拼接点
                first_seg = nxt.split(";")[0]
                if "SESSDATA=" in first_seg or re.match(r"[^&;]+=.*SESSDATA=", nxt.split("&")[0]):
                    pieces.append(v[start:m.start()].strip(" &"))
                    start = m.start() + 1
        pieces.append(v[start:].strip(" &"))
        out += [x for x in pieces if x]
    return out


def main():
    cookies = []
    # 整串 Cookie 的字段值本身可能带 |，不能按 | 拆账号；
    # 多账号靠同名变量多条（青龙用 & 拼接，_split_cookie_accounts 拆回）
    for line in os.environ.get("BILI_COOKIE", "").replace("\r", "\n").split("\n"):
        if line.strip():
            cookies.append(line.strip())
    cookies = _split_cookie_accounts(cookies)
    try:
        coin_num = int(os.environ.get("BILI_COIN_NUM", "5"))
    except ValueError:
        coin_num = 5
    notify_on_success = os.environ.get("BILI_NOTIFY_ON_SUCCESS") == "1"
    enable_share = os.environ.get("BILI_ENABLE_SHARE", "").strip().lower() not in ("false", "0", "no")
    send = load_notify()

    if not cookies:
        msg = "没有配置 BILI_COOKIE，请按脚本头说明添加环境变量"
        print(msg)
        if send:
            send("B站每日任务失败 ❌", "❌ " + msg)
        return 1

    all_ok = True
    report = []
    fail_report = []
    for i, cookie in enumerate(cookies, 1):
        try:
            ok, logs = run_account(i, cookie, coin_num, enable_share)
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
        send("B站每日任务" + ("完成" if all_ok else "失败 ❌"), body)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
