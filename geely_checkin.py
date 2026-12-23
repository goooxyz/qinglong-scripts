#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
new Env('吉利汽车签到')
cron: 47 8 * * *

吉利汽车 App 每日签到 + 成长值任务：社区点赞后签到，再用 AI 生成评论、转发分享，每天多拿 2 点成长值。
仓库：https://github.com/goooxyz/qinglong-scripts
依赖：requests（青龙自带，一般不用装）
版本：1.1.2
更新日期：2026-12-23

环境变量 GEELY_AUTH，格式：token&deviceSN
多账号：建多条同名变量，一条一个账号。

token 和 deviceSN 怎么拿：
1. 手机装 ProxyPin，打开抓包，进吉利汽车 App 随便点几下；
2. 在抓包列表里搜 getSignMsg，点开这条请求；
3. 请求头里 token 的值、deviceSN 的值，两个原样复制，用 & 连起来填进变量。

环境变量 GEELY_AI_KEY（可选，AI 评论要用）：AI 接口的 Key。
默认走自建 Agent2API（https://agent.114111.xyz/v1，模型 glm-5.3-flash），
可用 GEELY_AI_URL、GEELY_AI_MODEL 换成其他 OpenAI 兼容接口。
不配这个变量就只做签到、点赞和转发，不评论。
环境变量 GEELY_ENABLE_COMMENT（可选）：填 false 关闭评论，只做签到、点赞和转发。

说明：
- 今天已经签过会自动跳过签到，成长值任务做完的也跳过；
- 评论是 AI 按文章内容实时生成的，生成失败自动跳过；
- 平时成功不推送，只有失败（比如 token 过期）才推送提醒重新抓包。
"""

import hashlib
import os
import random
import re
import sys
import time
from datetime import datetime

try:
    import requests
except ImportError:
    print("❌ 缺少依赖 requests，请在青龙「依赖管理」里安装 requests 后再运行")
    try:
        from notify import send
        send("吉利汽车签到 ❌", "缺少依赖 requests，请在青龙「依赖管理」里安装后重新运行")
    except Exception:
        pass
    sys.exit(1)

BASE = "https://app.geely.com"
CID = "BLqo2nmmoPgGuJtFDWlUjRI2b1b"
SALT = "0]3K@'9MK+6Jf"
APP_VERSION = "4.0.0"
AI_URL = os.environ.get("GEELY_AI_URL", "https://agent.114111.xyz/v1").rstrip("/")
AI_MODEL = os.environ.get("GEELY_AI_MODEL", "glm-5.3-flash")
AI_KEY = os.environ.get("GEELY_AI_KEY", "").strip()
ENABLE_COMMENT = os.environ.get("GEELY_ENABLE_COMMENT", "true").strip().lower() not in ("false", "0", "no")


def data_sign(params):
    """x-data-sign：参数按 key 排序拼成 k=v&k=v，末尾加盐后 MD5。"""
    parts = []
    for k in sorted(params):
        v = params[k]
        if isinstance(v, bool):
            v = "true" if v else "false"
        parts.append(f"{k}={v}")
    return hashlib.md5(("&".join(parts) + SALT).encode()).hexdigest()



def ai_generate(system, user, max_len=120):
    """调 AI 生成一句话；失败或内容不合格返回 None。"""
    if not AI_KEY:
        return None
    for attempt in range(3):
        try:
            r = requests.post(
                AI_URL + "/chat/completions",
                headers={"Authorization": f"Bearer {AI_KEY}",
                         "Content-Type": "application/json"},
                json={"model": AI_MODEL, "max_tokens": 500,
                      "messages": [{"role": "system", "content": system},
                                   {"role": "user", "content": user}]},
                timeout=90)
            data = r.json()
            text = data["choices"][0]["message"]["content"].strip()
            text = text.strip('"“”').strip()
            text = re.sub(r"\s+", " ", text)
            if 8 <= len(text) <= max_len and "http" not in text:
                return text
            print(f"AI 生成内容不合格（{len(text)}字），重试")
        except Exception as e:
            print(f"AI 调用失败（第{attempt + 1}次）：{e}")
        time.sleep(20)
    return None


class Geely:
    def __init__(self, token, devicesn):
        self.token = token
        self.devicesn = devicesn
        self.session = requests.Session()

    def headers(self, extra=None):
        h = {
            "token": self.token,
            "deviceSN": self.devicesn,
            "appVersion": APP_VERSION,
            "platform": "Android",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Linux; Android 17) AppleWebKit/537.36 "
                          "Mobile Safari/537.36/ios/geelyApp",
        }
        if extra:
            h.update(extra)
        return h

    def post(self, path, body, risk=False):
        extra = None
        if risk:
            extra = {
                "X-Data-Sign": data_sign(body),
                "imei": self.devicesn,
                "os": "17",
                "sweet_security_info": (
                    '{"appVersion":"%s","deviceUUID":"%s","geelyDeviceId":"%s"}'
                    % (APP_VERSION, self.devicesn, self.devicesn)
                ),
            }
        r = self.session.post(BASE + path, json=body,
                              headers=self.headers(extra), timeout=20)
        return r.json()

    def get(self, path):
        r = self.session.get(BASE + path, headers=self.headers(), timeout=20)
        return r.json()

    def sign_msg(self):
        now = datetime.now()
        resp = self.post("/api/v1/userSign/getSignMsg",
                         {"year": str(now.year), "month": str(now.month)})
        if resp.get("code") != "success":
            raise RuntimeError(f"查签到状态失败：{resp.get('message') or resp}")
        return resp["data"]

    def points(self):
        try:
            resp = self.get("/api/v1/point/available")
            if resp.get("code") == "success":
                return resp["data"].get("availablePoint")
        except Exception:
            pass
        return None

    def like_one_post(self):
        resp = self.post("/api/v1/community/squareChannel/hotContent",
                         {"pageNum": 1, "pageSize": 10})
        if resp.get("code") != "success":
            raise RuntimeError(f"取社区文章失败：{resp.get('message') or resp}")
        post_id = None
        for item in resp["data"].get("list", []):
            pid = str(item.get("id", ""))
            # 跳过置顶频道位（短 id）和已经点过赞的
            if len(pid) >= 10 and not item.get("likeFlag"):
                post_id = pid
                break
        if not post_id:
            raise RuntimeError("社区文章列表里没找到可点赞的文章")
        body = {
            "flag": False,
            "sourceId": post_id,
            "sourceType": 2,
            "ts": int(time.time()),
            "cId": CID,
        }
        resp = self.post("/api/v2/like/likeOrDisLike/risk", body, risk=True)
        if resp.get("code") != "success":
            raise RuntimeError(f"点赞失败：{resp.get('message') or resp}")
        return post_id

    def sign(self):
        body = {"ts": str(int(time.time())), "cId": CID}
        resp = self.post("/api/v1/userSign/sign/risk", body, risk=True)
        if resp.get("code") != "success":
            raise RuntimeError(f"签到失败：{resp.get('message') or resp}")
        return resp

    def growth_tasks(self):
        resp = self.post("/api/v1/point/access",
                         {"taskClassifyId": 7, "classify": 2})
        if resp.get("code") != "success":
            raise RuntimeError(f"查成长值任务失败：{resp.get('message') or resp}")
        return {t["taskName"]: t.get("isFinish")
                for t in resp["data"].get("dataList", [])}

    def hot_posts(self):
        resp = self.post("/api/v1/community/squareChannel/hotContent",
                         {"pageNum": 1, "pageSize": 10})
        if resp.get("code") != "success":
            raise RuntimeError(f"取社区文章失败：{resp.get('message') or resp}")
        # 只挑普通车主的帖子，跳过置顶频道位和官方公告
        return [it for it in resp["data"].get("list", [])
                if len(str(it.get("id", ""))) >= 10 and it.get("content")
                and "吉利" not in str(it.get("userName") or "")]

    def comment_post(self, post):
        content = re.sub(r"<[^>]+>", " ", post.get("content") or "")[:500]
        text = ai_generate(
            "你是吉利博越L车主，在车主社区评论别人的帖子。只输出评论本身，"
            "口语化，20-40字，不要表情符号，不要引号，不要提自己是AI。",
            f"帖子内容：{content}")
        if not text:
            raise RuntimeError("AI 生成评论失败")
        body = {"content": text, "parentId": "", "type": "2",
                "id": str(post["id"]), "ts": str(int(time.time())), "cId": CID}
        print(f"AI 评论：{text}")
        resp = self.post("/api/v2/comment/publisherComment/risk", body, risk=True)
        if resp.get("code") != "success":
            raise RuntimeError(f"评论失败：{resp.get('message') or resp}")
        return text

    def share(self):
        resp = self.post("/api/v1/share/awardPoint", {})
        if resp.get("code") != "success":
            raise RuntimeError(f"转发分享失败：{resp.get('message') or resp}")


def parse_accounts(raw):
    """GEELY_AUTH 多条同名变量会被青龙用 & 拼成一个值：token&deviceSN&token&deviceSN。"""
    accounts = []
    for chunk in raw.replace("\n", "|").split("|"):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = [p.strip() for p in chunk.split("&") if p.strip()]
        for i in range(0, len(parts) - 1, 2):
            accounts.append((parts[i], parts[i + 1]))
    return accounts


def run_account(idx, token, devicesn):
    g = Geely(token, devicesn)
    errors = []
    msg = g.sign_msg()
    if msg.get("toDaySign"):
        print(f"账号{idx}：今天已签到，连签 {msg.get('continuousSignDay')} 天，"
              f"吉分 {g.points()}")
    else:
        if not msg.get("likedToday"):
            post_id = g.like_one_post()
            print(f"账号{idx}：已点赞文章 {post_id}")
            time.sleep(2)
            msg = g.sign_msg()
            if not msg.get("likedToday"):
                raise RuntimeError("点赞后状态仍显示未点赞，签到可能不会成功")
        g.sign()
        time.sleep(2)
        msg = g.sign_msg()
        if not msg.get("toDaySign"):
            raise RuntimeError("签到接口返回成功，但状态仍显示未签到")
        print(f"账号{idx}：签到成功，连签 {msg.get('continuousSignDay')} 天，"
              f"吉分 {g.points()}")

    # 成长值任务：评论 +1、转发 +1（发动态要审核，不做）
    tasks = g.growth_tasks()
    if not tasks.get("发布评论"):
        if not ENABLE_COMMENT:
            print(f"账号{idx}：评论已关闭，跳过")
        elif not AI_KEY:
            print(f"账号{idx}：未配 GEELY_AI_KEY，跳过评论")
        else:
            try:
                post = random.choice(g.hot_posts())
                text = g.comment_post(post)
                time.sleep(3)
                if g.growth_tasks().get("发布评论"):
                    print(f"账号{idx}：评论完成「{text}」")
                else:
                    print(f"账号{idx}：评论已发，审核中，成长值待审核通过后到账")
            except Exception as e:
                errors.append(f"评论：{e}")
            time.sleep(random.randint(5, 10))
    if not tasks.get("转发分享"):
        try:
            g.share()
            time.sleep(3)
            if g.growth_tasks().get("转发分享"):
                print(f"账号{idx}：转发分享完成")
            else:
                errors.append("转发已调但成长值任务未显示完成")
        except Exception as e:
            errors.append(f"转发：{e}")
    if errors:
        raise RuntimeError("；".join(errors))

def main():
    raw = os.environ.get("GEELY_AUTH", "").strip()
    if not raw:
        print("❌ 未配置环境变量 GEELY_AUTH（格式 token&deviceSN）")
        return 1
    accounts = parse_accounts(raw)
    if not accounts:
        print("❌ GEELY_AUTH 格式不对，应为 token&deviceSN")
        return 1
    failures = []
    for i, (token, devicesn) in enumerate(accounts, 1):
        try:
            run_account(i, token, devicesn)
        except Exception as e:
            print(f"❌ 账号{i} 失败：{e}")
            failures.append(f"❌ 账号{i}：{e}")
    if failures:
        try:
            from notify import send
            send("吉利汽车签到 ❌",
                 "\n".join(failures) + "\n如是 token 过期，请重新抓包更新 GEELY_AUTH")
        except Exception as e:
            print(f"推送失败：{e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
