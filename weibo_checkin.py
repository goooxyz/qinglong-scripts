#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
new Env('微博超话签到')
cron: 0 8 * * *
"""
# 微博超话批量签到脚本（青龙面板用）
#
# 版本：1.0.6
# 更新日期：2026-12-18
# 仓库地址：https://github.com/goooxyz/qinglong-scripts
# 依赖：无，不用安装任何东西，青龙自带 Python3 就能跑。
#
# 这个脚本是干嘛的：
#   每天自动把你关注的所有超话签到一遍，已经签过的自动跳过，
#   不用你每天手动一个一个点。只签到，不发帖、不关注、不取关。
#
# 青龙里这样配：
#   定时任务：新建任务，名称 微博超话签到，命令 task weibo_checkin.py，
#   定时规则 0 8 * * *（每天 08:00 跑一次）。
#
#   环境变量：
#
#   WEIBO_GSID（必填）
#     填什么：微博 App 抓包请求里带 gsid 的整条链接，原样复制粘贴
#     在哪找：手机抓包工具打开，打开微博 App 随便刷一下，
#     搜 gsid，复制带 gsid 的整条请求链接，整段粘贴进变量值。
#     gsid 能用半年以上，比网页 Cookie 长命。
#
#   多账号：
#     青龙面板 → 环境变量 → 新建变量，名称都填 WEIBO_GSID，
#     一个账号建一条。其他变量只建一条，所有账号共用。
#
#   WEIBO_NOTIFY_ON_NOOP（可选）
#     设为 1 时，每天全部已签过也推送一条；默认不推。
#
#   什么时候会收到推送：
#     有超话签到失败、gsid 失效、拉不到超话列表、凭据没配或格式不对。
#     平时全部成功默认不打扰。
#
# 注意：
# - gsid 只填在青龙环境变量里，绝不要写进脚本，也不要发给别人。
# - 每天跑一次就够，签到之间脚本会自动停 5 到 10 秒。

import gzip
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

API = "https://api.weibo.cn"
APP_UA = "Xiaomi-Xiaomi 15__weibo__16.11.2__android__android17"

# 从抓包链接里保留的公共参数，其余用默认值补
KEEP = ["gsid", "s", "from", "c", "wm", "aid", "ua", "android_id",
        "wb_version", "v_f", "v_p", "lang", "dlang", "sflag", "ft",
        "preinstall_wm", "oldwm", "oem_os", "launchid", "skin"]


def parse_account(raw):
    """整条链接或纯 gsid 值，解析成公共参数 dict。"""
    raw = raw.strip()
    params = {}
    if "gsid=" in raw:
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw).query)
        for k in KEEP:
            if k in qs:
                params[k] = qs[k][0]
    elif re.fullmatch(r"[A-Za-z0-9_\-]{20,}", raw):
        params["gsid"] = raw
    if not params.get("gsid"):
        raise ValueError("WEIBO_GSID 格式不对，请粘贴带 gsid 的整条抓包链接")
    params.setdefault("c", "android")
    params.setdefault("from", "10GB295010")
    params.setdefault("wm", "20005_0002")
    params.setdefault("ua", APP_UA)
    params.setdefault("lang", "zh_CN")
    params.setdefault("dlang", "zh-CN")
    return params


def load_accounts():
    raw = os.environ.get("WEIBO_GSID", "")
    if not raw.strip():
        raise ValueError("缺少环境变量 WEIBO_GSID，请在青龙环境变量里配置")
    # 多账号：青龙同名变量用 & 拼接整条链接，按 https:// 出现位置拆
    parts = re.split(r"&(?=https?://)", raw)
    accounts = []
    for part in parts:
        for token in part.replace("\r", "\n").split("\n"):
            token = token.strip()
            if token:
                accounts.append(parse_account(token))
    if not accounts:
        raise ValueError("WEIBO_GSID 为空，请在青龙环境变量里配置")
    return accounts


def _get(path, params, extra=None, timeout=20):
    q = dict(params)
    if extra:
        q.update(extra)
    q["ul_ctime"] = str(int(time.time() * 1000))
    url = API + path + "?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"User-Agent": APP_UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            return resp.status, json.loads(raw.decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return e.code, {}
    except Exception:
        return 0, {}


def _post(path, params, timeout=20):
    q = dict(params)
    q["ul_ctime"] = str(int(time.time() * 1000))
    url = API + path + "?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, data=b"", method="POST",
                                 headers={"User-Agent": APP_UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            return resp.status, json.loads(raw.decode("utf-8", "replace")) or {}
    except urllib.error.HTTPError as e:
        return e.code, {}
    except Exception:
        return 0, {}


def parse_topics(result):
    """从 /2/profile/me 返回里挑待签超话（daiqian 角标），推荐的不签。"""
    topics = []
    for item in result.get("items") or []:
        for sub in item.get("items") or []:
            badge = ((sub.get("bottomRightBadge") or {}).get("iconUrl") or "")
            if "daiqian.png" not in badge:
                continue
            m = re.search(r"100808[0-9a-f]{32}",
                          json.dumps(sub.get("click") or {}, ensure_ascii=False))
            title = sub.get("title")
            name = title.get("content") if isinstance(title, dict) else title
            if m and name:
                topics.append({"name": name, "page_id": m.group(0)})
    seen, out = set(), []
    for t in topics:
        if t["page_id"] not in seen:
            seen.add(t["page_id"])
            out.append(t)
    return out


def fetch_topics(params):
    """返回 (状态, 待签列表)。状态 ok=登录正常，fail=gsid 失效或接口异常。
    待签为空不等于签完：先确认登录态和超话区都在，再判空。"""
    status, result = _post("/2/profile/me", params)
    if status != 200 or not result:
        return "fail", []
    mine = result.get("mineinfo") or {}
    if not mine.get("uid"):
        return "fail", []
    has_chaohua = any(
        re.search(r"100808[0-9a-f]{32}",
                  json.dumps(sub.get("click") or {}, ensure_ascii=False))
        for item in result.get("items") or []
        for sub in item.get("items") or []
    )
    if not has_chaohua:
        return "fail", []
    return "ok", parse_topics(result)


def sign_one(params, page_id):
    request_url = (
        "http://i.chaohua.weibo.com/mobile/shproxy/active_fcheckin"
        f"?container_id={page_id}&pageid={page_id}"
        "&scene_id=bottom_mine_checkin&scheme_type=1"
    )
    status, result = _get("/2/page/button", params,
                          {"request_url": request_url})
    if status != 200:
        return False, f"请求失败（HTTP {status}）"
    if not result:
        # 已签过的超话重放返回 null；新签是否也返回 null 待实测，
        # 实测确认前按未确认处理，避免虚报成功。
        return None, "返回为空，未确认是否签上"
    msg = result.get("msg") or ""
    if result.get("result") == 1 or "已签" in msg or "成功" in msg:
        return True, msg or "签到成功"
    if result.get("errno") or result.get("errmsg"):
        return False, result.get("errmsg") or "签到失败"
    return False, msg or "签到失败"


def notify(title, body):
    if ql_send is None:
        print("ℹ️ 未找到 notify.py，跳过推送")
        return
    try:
        ql_send(title, body)
        print(f"📣 推送成功：{title}")
    except Exception as e:
        print(f"⚠️ 推送失败：{e}")


def main():
    try:
        accounts = load_accounts()
    except ValueError as e:
        print(f"❌ {e}")
        notify("微博超话签到失败：凭据配置错误", str(e))
        return 1

    notify_on_noop = os.environ.get("WEIBO_NOTIFY_ON_NOOP", "0").strip() == "1"
    multi = len(accounts) > 1
    signed, failed_list, problems = [], [], []
    failed = 0

    for idx, params in enumerate(accounts, 1):
        tag = f"账号{idx} " if multi else ""
        print(f"── {tag}开始签到 ──")
        state, topics = fetch_topics(params)
        if state != "ok":
            print(f"❌ {tag}拉不到超话列表，gsid 可能失效")
            problems.append(f"{tag}拉不到超话列表，gsid 可能失效，请重新抓一份更新 WEIBO_GSID")
            failed += 1
            continue
        if not topics:
            print(f"✅ {tag}登录正常，今天超话已全部签完")
            continue
        print(f"🔍 {tag}待签 {len(topics)} 个超话")
        for i, topic in enumerate(topics):
            ok, msg = sign_one(params, topic["page_id"])
            if ok is None:
                print(f"⚠️ {tag}{topic['name']}：{msg}")
                failed += 1
                failed_list.append(f"{tag}{topic['name']}（{msg}）")
            elif ok:
                print(f"✅ {tag}{topic['name']}：{msg}")
                signed.append(f"{tag}{topic['name']}")
            else:
                print(f"❌ {tag}{topic['name']}：签到失败（{msg}）")
                failed += 1
                failed_list.append(f"{tag}{topic['name']}（{msg}）")
            if i < len(topics) - 1:
                time.sleep(random.uniform(5, 10))

    if failed_list or problems:
        body = ""
        if signed:
            body += f"签到成功（{len(signed)} 个）\n\n"
        if failed_list:
            body += "签到失败：\n" + "\n".join(failed_list) + "\n\n"
        if problems:
            body += "账号问题：\n" + "\n".join(problems)
        notify("微博超话签到失败 ❌", body.rstrip())
    elif notify_on_noop:
        notify("微博超话签到完成", f"全部 {len(signed)} 个超话签到完成。")

    print(f"🎉 完成：成功 {len(signed)} 个，失败 {failed} 个" if not failed
          else f"⚠️ 有 {failed} 个失败")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
