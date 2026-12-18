# new Env('百度贴吧签到')
# cron: 30 7 * * *
# 百度贴吧签到
# 每天自动把关注的贴吧全部签到一遍，攒经验升级。
# 仓库地址：https://github.com/goooxyz/qinglong-scripts
# 依赖：无（只用 Python 自带的标准库）
# 环境变量：
#   TIEBA_BDUSS（必填）：百度账号的 BDUSS，填值本身或整串 Cookie 都可以
#     获取方法：浏览器登录 tieba.baidu.com，按 F12 打开开发者工具，
#     切到“应用”页 → 左边 Cookie → tieba.baidu.com，找到 BDUSS 那一行复制它的值
#     多个账号就建多个同名变量，一个账号一条（脚本能自动拆开），其他变量只配一次、所有账号共用
#   TIEBA_NOTIFY_ON_SUCCESS（可选）：填 1 成功也推送，默认成功不推送
# 什么时候会收到推送：
#   BDUSS 过期、有贴吧签不上时推送一次；每天成功默认不推送。
# 要注意什么：
#   BDUSS 一般能用很久，失效了重新按上面的方法复制一份更新变量；
#   关注的贴吧越多跑得越久，脚本会一个个慢慢签，不用管它。
# 版本：1.0.2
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

UA = ("Mozilla/5.0 (Linux; Android 13; MI 5 Build/TQ2A.230505.002; wv) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/120.0.0.0 Mobile Safari/537.36")


def load_notify():
    try:
        from notify import send
        return send
    except Exception:
        return None


def http(method, url, cookie, data=None):
    headers = {"User-Agent": UA, "Cookie": cookie,
               "Referer": "https://tieba.baidu.com/"}
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            return {"error_code": str(e.code), "error_msg": "HTTP %s" % e.code}
    except Exception as e:
        return {"error_code": "-999", "error_msg": str(e)}


def extract_bduss(value):
    value = value.strip()
    m = re.search(r"BDUSS=([^;\s]+)", value)
    if m:
        return m.group(1)
    return value


def app_sign(params):
    raw = "".join("%s=%s" % (k, params[k]) for k in sorted(params))
    return hashlib.md5((raw + "tiebaclient!!!").encode()).hexdigest().upper()


class Tieba:
    def __init__(self, bduss):
        self.bduss = bduss
        self.cookie = "BDUSS=%s" % bduss

    def tbs(self):
        r = http("GET", "https://tieba.baidu.com/dc/common/tbs", self.cookie)
        if r.get("is_login") == 1 and r.get("tbs"):
            return r["tbs"]
        return None

    def followed_forums(self):
        r = http("GET", "https://tieba.baidu.com/mo/q/newmoindex", self.cookie)
        data = r.get("data") or {}
        forums = data.get("like_forum") or []
        return [f for f in forums if f.get("forum_id") and f.get("forum_name")]

    def sign(self, forum, tbs):
        params = {
            "_client_id": "wappc_1534235498291_488",
            "_client_type": "2",
            "_client_version": "9.7.8.0",
            "_phone_imei": "000000000000000",
            "BDUSS": self.bduss,
            "fid": str(forum["forum_id"]),
            "kw": forum["forum_name"],
            "model": "MI+5",
            "net_type": "1",
            "tbs": tbs,
        }
        params["sign"] = app_sign(params)
        return http("POST", "https://tieba.baidu.com/c/c/forum/sign", self.cookie, data=params)


def run_account(idx, value):
    bduss = extract_bduss(value)
    if not bduss:
        return False, ["❌ 账号%d：TIEBA_BDUSS 是空的" % idx]
    tb = Tieba(bduss)
    tbs = tb.tbs()
    if not tbs:
        return False, ["❌ 账号%d：BDUSS 已过期或未登录，请重新登录贴吧复制 BDUSS 更新变量" % idx]
    forums = tb.followed_forums()
    if not forums:
        return False, ["❌ 账号%d：没取到关注的贴吧列表，可能是 BDUSS 有问题或账号没关注任何贴吧" % idx]

    todo = [f for f in forums if not f.get("is_sign")]
    already = len(forums) - len(todo)
    signed, failed = 0, []
    for f in todo:
        r = tb.sign(f, tbs)
        code = str(r.get("error_code", ""))
        if code == "0":
            signed += 1
        elif code == "160002":
            already += 1
        else:
            failed.append("%s（%s）" % (f["forum_name"], r.get("error_msg") or code))
        time.sleep(random.uniform(1, 2))

    logs = [("❌ " if failed else "") + "账号%d：关注 %d 个吧，新签 %d 个，已签过 %d 个，失败 %d 个"
            % (idx, len(forums), signed, already, len(failed))]
    if failed:
        logs.append("❌ 签不上的：" + "、".join(failed[:10]) + (" 等" if len(failed) > 10 else ""))
    return not failed, logs


def _split_cookie_accounts(values):
    """青龙同名变量多条用 & 拼接整串 Cookie，按 BDUSS= 出现位置拆回多账号。"""
    out = []
    for v in values:
        if v.count("BDUSS=") < 2:
            out.append(v); continue
        pieces, start = [], 0
        for m in re.finditer(r"&", v):
            head, tail = v[start:m.start()], v[m.start()+1:]
            if "BDUSS=" in head:
                nxt = tail
                # 新 Cookie 第一个字段在 ; 前，若标志字段在第一个 ; 段内或紧随其后字段，视为拼接点
                first_seg = nxt.split(";")[0]
                if "BDUSS=" in first_seg or re.match(r"[^&;]+=.*BDUSS=", nxt.split("&")[0]):
                    pieces.append(v[start:m.start()].strip(" &"))
                    start = m.start() + 1
        pieces.append(v[start:].strip(" &"))
        out += [x for x in pieces if x]
    return out


def main():
    values = []
    for line in os.environ.get("TIEBA_BDUSS", "").replace("\r", "\n").split("\n"):
        for token in line.split("|"):
            if token.strip():
                values.append(token.strip())
    # 只填 BDUSS 值时多条会被 & 拼接，值本身不含 &，可直接拆；
    # 整串 Cookie 按 BDUSS= 位置拆
    expanded = []
    for v in values:
        if "BDUSS=" in v:
            expanded += _split_cookie_accounts([v])
        else:
            expanded += [x.strip() for x in v.split("&") if x.strip()]
    values = expanded
    notify_on_success = os.environ.get("TIEBA_NOTIFY_ON_SUCCESS") == "1"
    send = load_notify()

    if not values:
        msg = "没有配置 TIEBA_BDUSS，请按脚本头说明添加环境变量"
        print(msg)
        if send:
            send("百度贴吧签到失败 ❌", "❌ " + msg)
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
        send("百度贴吧签到" + ("完成" if all_ok else "失败 ❌"), body)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
