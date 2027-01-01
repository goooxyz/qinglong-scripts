#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
new Env('QQ音乐乐迷抽抽乐');
cron: 15 0,6,12,18,23 * * *

QQ音乐乐迷勋章【宠粉节】抽抽乐：每天逐枚勋章先点掉「点一下就完成」的浏览/跳转任务，再查抽奖球，有球就抽完，奖品是乐迷值；皮肤盲盒有抽奖券也顺手抽完（券次日清零），每月宝箱的免费等级礼包顺手领掉。
建议排在 QQ音乐签到（00:05/12:05）之后跑，任务完成赠的抽奖球才到账。

仓库：https://github.com/goooxyz/qinglong-scripts
依赖：Python 3 标准库，无第三方依赖。
环境变量：
  QQMUSIC_CK  选填。每行一个账号，格式 uin#qm_keyst（与 QQ音乐签到脚本共用同一变量）。
              不填时自动读青龙持久目录 /ql/data/qqmusic/ck.txt（签到脚本扫码登录存的凭证）。
通知：抽到乐迷值或出错时推送一条汇总；没球可抽不推送。
版本：1.0.9
更新日期：2027-01-01
"""
import json
import os
import re
import sys
import time
import urllib.request
import urllib.error
import urllib.parse
from base64 import b64encode
from hashlib import sha1
from pathlib import Path

API = "https://u6.y.qq.com/cgi-bin/musics.fcg"
API_FALLBACK = "https://u.y.qq.com/cgi-bin/musics.fcg"
UA = "QQMusic 20090008(android 15)"
MOD_LOTTERY = "music.medalLotteryMachine.MedalLotteryMachineSrv"
MOD_HOME = "music.medalHall.MedalHallHomepageSrv"
MOD_TASK = "music.medalHall.MedalTaskSrv"
MOD_BB_INFO = "music.medalSkin.MedalSkinBlindBoxInfoSrv"
MOD_BB_WRITE = "music.medalSkin.MedalSkinBlindBoxWriteSrv"
MOD_BOX = "music.medalHall.MedalTreasureBoxSrv"
MOD_REDPACK = "music.medalHall.MedalHallRedPackSrv"
CK_FILE = Path("/ql/data/qqmusic/ck.txt")
KEY_CACHE_DIR = Path("/ql/data/qqmusic")


def time33(s):
    h = 5381
    for ch in s:
        h += (h << 5) + ord(ch)
        h &= 0xFFFFFFFF
    return h & 0x7FFFFFFF


def zzc(payload):
    digest = sha1(payload.encode()).hexdigest().upper()
    p1 = "".join(digest[i] for i in (23, 14, 6, 36, 16, 7, 19))
    p2 = "".join(digest[i] for i in (16, 1, 32, 12, 19, 27, 8, 5))
    p3 = bytes(v ^ int(digest[i * 2:i * 2 + 2], 16) for i, v in enumerate((
        89, 39, 179, 150, 218, 82, 58, 252, 177, 52,
        186, 123, 120, 64, 242, 133, 143, 161, 121, 179,
    )))
    return "zzc{}{}{}".format(p1, re.sub(rb"[\\/+=]", b"", b64encode(p3)).decode(), p2).lower()


class Client:
    def __init__(self, uin, key):
        self.uin = str(uin)
        self.key = key
        # 优先用签到脚本续期后的缓存 key
        cache = KEY_CACHE_DIR / f"qmkey_{self.uin}.txt"
        try:
            cached = cache.read_text(encoding="utf-8").splitlines()[0].strip()
            if cached:
                self.key = cached
        except (OSError, IndexError):
            pass

    def signed(self, module, method, param, cgi_key=""):
        comm = {"g_tk": time33(self.key), "uin": int(self.uin), "format": "json",
                "inCharset": "utf-8", "outCharset": "utf-8", "notice": 0,
                "platform": "h5", "needNewCode": 1, "ct": 23, "cv": 0}
        body = json.dumps({"comm": comm,
                           "req_0": {"module": module, "method": method, "param": param}},
                          separators=(",", ":"))
        tail = f"?_webcgikey={cgi_key}&_={int(time.time()*1000)}&sign={zzc(body)}" if cgi_key \
            else f"?_={int(time.time()*1000)}&sign={zzc(body)}"
        headers = {"Content-Type": "application/x-www-form-urlencoded",
                   "Cookie": f"qm_keyst={self.key}; qqmusic_key={self.key}; p_lskey={self.key}; uin=o{self.uin}",
                   "Referer": "https://y.qq.com/", "Origin": "https://y.qq.com",
                   "User-Agent": UA}
        last = None
        for base in (API, API_FALLBACK):
            try:
                req = urllib.request.Request(base + tail, data=body.encode(), headers=headers)
                with urllib.request.urlopen(req, timeout=20) as resp:
                    payload = json.loads(resp.read().decode("utf-8", "replace"))
                break
            except Exception as e:
                last = e
        else:
            raise RuntimeError(f"{method} 请求失败：{last}")
        node = payload.get("req_0") or {}
        outer, inner = payload.get("code"), node.get("code")
        if outer == 2000 or inner == 2000:
            raise RuntimeError("登录态失效（code 2000），需重新扫码登录 QQ音乐签到")
        if outer not in (0, None) or inner not in (0, None):
            raise RuntimeError(f"{method} 失败 outer={outer} inner={inner}")
        return node.get("data") or {}

    def medals(self):
        header = self.signed(MOD_HOME, "GetHomepageHeader",
                             {"EncUin": "", "IsQueryTabDetail": True, "TabID": 2,
                              "SupportCardStyle": True})
        modules = (header.get("TabInfo") or {}).get("ModuleList") or []
        medals = {}
        for module in modules:
            page, cursor_info, visited = module, module.get("Style") or {}, set()
            while True:
                for medal in page.get("MedalList") or []:
                    mid = medal.get("MedalID")
                    if mid and str(medal.get("SubType")) == "201":
                        medals[str(mid)] = medal.get("Name") or str(mid)
                if not cursor_info.get("HasNext"):
                    break
                cursor = cursor_info.get("LastPos")
                if not cursor or cursor in visited:
                    break
                visited.add(cursor)
                page = self.signed(MOD_HOME, "GetModuleDetail",
                                   {"EncUin": header.get("EncUin", ""),
                                    "ModuleID": module["ModuleID"], "PageSize": 20,
                                    "LastPos": cursor, "SupportCardStyle": True})
                cursor_info = page
        return medals

    def click_tasks(self, mid):
        """点掉 NeedReportCondition 的浏览/跳转类任务，返回 (完成条数, 盲盒集合)。"""
        data = self.signed(MOD_TASK, "GetTaskList", {"From": 1, "MedalID": mid},
                           cgi_key="GetTaskList")
        done, blind_boxes = 0, set()
        for module in data.get("Detail") or []:
            for task in module.get("TaskList") or []:
                jump = task.get("BtnJumpURL") or ""
                bb = re.search(r"blindbox_id=(\d+)", jump)
                if bb:
                    bm = re.search(r"medal_id=([^&]+)", jump)
                    blind_boxes.add((bb.group(1), mid if not bm or bm.group(1) == "{medalID}" else bm.group(1)))
                reportable = task.get("NeedReportCondition") or \
                    task.get("TaskType", "").startswith("jump_external_app") or \
                    task.get("TaskType") in ("share_song", "share_medal")
                if not reportable or task.get("Status") == 2:
                    continue
                try:
                    self.signed(MOD_TASK, "CgiReportCondition",
                                {"TaskType": task["TaskType"], "MedalID": mid,
                                 "ExtInfoStr": task.get("ExtInfoStr") or "{}"},
                                cgi_key="CgiReportCondition")
                except Exception as e:
                    print(f"  点任务失败跳过：{task.get('Title', '')[:30]}（{e}）")
                    continue
                done += 1
                time.sleep(1)
        return done, blind_boxes

    def draw_blind_boxes(self, blind_boxes):
        """皮肤盲盒抽奖券次日清零，有券就抽完。返回抽的次数。"""
        draws = 0
        for bb_id, mid in sorted(blind_boxes):
            try:
                info = self.signed(MOD_BB_INFO, "GetTicketInfo",
                                   {"BlindBoxID": bb_id, "MedalID": mid},
                                   cgi_key="GetTicketInfo")
                left = int(info.get("LeftTicketNum") or 0)
                while left > 0:
                    count = 10 if left >= 10 else 1
                    bill = self.signed(MOD_BB_WRITE, "GenerateBillNo",
                                       {"BlindBoxID": bb_id, "MedalID": mid},
                                       cgi_key="GenerateBillNo").get("BillNo")
                    result = self.signed(MOD_BB_WRITE, "DrawBlindBox",
                                         {"BlindBoxID": bb_id, "MedalID": mid,
                                          "BillNo": bill, "DrawCount": count},
                                         cgi_key="DrawBlindBox")
                    draws += count
                    left = int(result.get("LeftTicketNum", left - count))
                    items = [i.get("Name") for i in result.get("ItemList") or []]
                    print(f"盲盒 {bb_id}（勋章 {mid}）抽 {count} 次：{items}")
                    time.sleep(1)
            except Exception as e:
                print(f"盲盒 {bb_id}（勋章 {mid}）抽奖失败跳过：{e}")
        return draws


    def claim_monthly_box(self, mid):
        """每月宝箱：领免费等级礼包（Status=1 可领，2 已领；豪华宝箱付费不碰）。"""
        data = self.signed(MOD_BOX, "GetBoxHomePage",
                           {"MedalID": mid, "BoxID": "", "From": "medal_homepage"},
                           cgi_key="GetBoxHomePage")
        ids, value = [], 0
        for lv in data.get("LevelItems") or []:
            for r in lv.get("NormalRewards") or []:
                if r.get("Status") == 1:
                    ids.append(r["ID"])
                    if r.get("CategID") == "fan_value":
                        value += r.get("Num") or 0
        if not ids:
            return 0, 0
        res = self.signed(MOD_BOX, "ClaimBoxRewards", {"RewardIDs": ids},
                          cgi_key="ClaimBoxRewards")
        ok = sum(1 for v in (res.get("MapResult") or {}).values() if v == 0)
        return ok, value if ok == len(ids) else 0

    def grab_redpacks(self, mid):
        """勋章红包：有人发就抢（每天可抢次数有限，LeftGrabCnt 用完停）。返回 (抢到个数, 乐迷值)。"""
        entry = self.signed(MOD_REDPACK, "GetRedPackEntryStatus", {"MedalID": mid},
                            cgi_key="GetRedPackEntryStatus")
        if not entry.get("PackNum"):
            return 0, 0
        data = self.signed(MOD_REDPACK, "GetRedPackList",
                           {"MedalID": mid, "PageSize": 6, "Direction": 2,
                            "IsFirst": True, "LastPos": ""},
                           cgi_key="GetRedPackList")
        left = int(data.get("LeftGrabCnt") or 0)
        packs = (data.get("RedPackList") or []) + (data.get("SingerPackList") or [])
        grabbed, value = 0, 0
        for pack in packs:
            if left <= 0:
                break
            if pack.get("Status") != 2:  # 2=可抢
                continue
            for retry in range(3):
                res = self.signed(MOD_REDPACK, "GrabRedPack",
                                  {"MedalID": mid, "RedPackID": pack.get("ID"),
                                   "RetryCnt": retry},
                                  cgi_key="GrabRedPack")
                if not res.get("needRetry"):
                    break
                time.sleep(1)
            if res.get("Result") == 2:  # 2=抢到
                grabbed += 1
                value += int(res.get("FanValue") or 0)
                left = int(res.get("LeftGrabCnt", left - 1))
            time.sleep(1)
        return grabbed, value

    def draw_medal(self, mid, name):
        """返回 (抽奖次数, 乐迷值合计, 明细列表)

        超会奖池的球在普通球抽完后才出现，第一轮查不到，
        所以抽完一轮再查一遍，直到查不到球为止（最多 3 轮防死循环）。
        """
        total_draws, total_value, details = 0, 0, []
        for _round in range(3):
            data = self.signed(MOD_LOTTERY, "GetLotteryTicket", {"MedalID": mid},
                               cgi_key="GetLotteryTicket")
            tickets = []
            for kind in ("NormalTicket", "SuperTicket"):
                t = data.get(kind) or {}
                if t.get("PlayID") and int(t.get("Cnt") or 0) > 0:
                    tickets.append((t["PlayID"], int(t["Cnt"])))
            if not tickets:
                break
            for play_id, cnt in tickets:
                for _ in range(cnt):
                    bill = self.signed(MOD_LOTTERY, "GenerateBillNo", {"MedalID": mid},
                                       cgi_key="GenerateBillNo").get("BillNo")
                    if not bill:
                        raise RuntimeError(f"{name} 生成单号失败")
                    result = self.signed(MOD_LOTTERY, "DrawLottery",
                                         {"MedalID": mid, "PlayID": play_id, "BillNo": bill},
                                         cgi_key="DrawLottery")
                    total_draws += 1
                    for prize in result.get("PrizeList") or []:
                        desc = prize.get("Desc") or ""
                        details.append(desc)
                        m = re.search(r"乐迷值\+(\d+)", desc)
                        if m:
                            total_value += int(m.group(1))
                    time.sleep(1)
        return total_draws, total_value, details


def load_accounts():
    raw = os.environ.get("QQMUSIC_CK") or ""
    if not raw.strip() and CK_FILE.is_file():
        raw = CK_FILE.read_text(encoding="utf-8")
    accounts = []
    for line in re.split(r"[\n&]", raw):
        line = line.strip()
        if not line or "#" not in line:
            continue
        parts = line.split("#")
        uin, key = parts[-2].strip(), parts[-1].strip()
        if uin.isdigit() and key:
            accounts.append((uin, key))
    return accounts


def main():
    accounts = load_accounts()
    if not accounts:
        print("未找到 QQ音乐凭证：请先扫码登录 QQ音乐签到，或配置 QQMUSIC_CK")
        return 1
    lines, failed = [], False
    for uin, key in accounts:
        client = Client(uin, key)
        try:
            medals = client.medals()
            print(f"账号 {uin[:3]}***{uin[-3:]}：共 {len(medals)} 枚乐迷勋章")
            acct_draws = acct_value = 0
            acct_clicked, all_blind_boxes = 0, set()
            acct_box = acct_box_value = 0
            acct_pack = acct_pack_value = 0
            for mid, name in medals.items():
                try:
                    clicked, blind_boxes = client.click_tasks(mid)
                    all_blind_boxes |= blind_boxes
                    if clicked:
                        acct_clicked += clicked
                        print(f"{name}：点完成 {clicked} 条浏览/跳转任务")
                    box_ok, box_value = client.claim_monthly_box(mid)
                    if box_ok:
                        acct_box += box_ok
                        acct_box_value += box_value
                        print(f"{name}：每月宝箱领 {box_ok} 份，乐迷值 +{box_value}")
                    pack_ok, pack_value = client.grab_redpacks(mid)
                    if pack_ok:
                        acct_pack += pack_ok
                        acct_pack_value += pack_value
                        print(f"{name}：抢到红包 {pack_ok} 个，乐迷值 +{pack_value}")
                    draws, value, details = client.draw_medal(mid, name)
                except Exception as e:
                    failed = True
                    lines.append(f"❌ {name}：{e}")
                    print(lines[-1])
                    continue
                if draws:
                    acct_draws += draws
                    acct_value += value
                    line = f"{name}：抽 {draws} 次，获得乐迷值 {value}"
                    lines.append(line)
                    print(line)
                else:
                    print(f"{name}：无抽奖球，跳过")
                time.sleep(1)
            bb_draws = client.draw_blind_boxes(all_blind_boxes)
            if bb_draws:
                lines.append(f"皮肤盲盒抽奖 {bb_draws} 次")
            if acct_box:
                lines.append(f"每月宝箱领 {acct_box} 份，乐迷值 +{acct_box_value}")
            if acct_pack:
                lines.append(f"抢到勋章红包 {acct_pack} 个，乐迷值 +{acct_pack_value}")
            if acct_clicked:
                lines.append(f"点完成浏览/跳转任务 {acct_clicked} 条")
            if acct_draws:
                lines.append(f"合计抽 {acct_draws} 次，乐迷值 +{acct_value}")
        except Exception as e:
            failed = True
            lines.append(f"❌ 账号 {uin[:3]}***{uin[-3:]}：{e}")
            print(lines[-1])
    if lines:
        title = "QQ音乐乐迷抽抽乐" + (" ❌" if failed else "")
        try:
            from notify import send
            send(title, "\n".join(lines))
        except Exception as e:
            print(f"推送失败：{e}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
