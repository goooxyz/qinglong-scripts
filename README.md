# 青龙脚本

自己用的青龙面板脚本合集，脚本全放根目录。

## 订阅方法

### 1. 单文件订阅（推荐，每个脚本单独订阅）

订阅管理 → 新建订阅，这样填：

| 字段 | 填什么 |
| --- | --- |
| 类型 | 单文件 |
| 订阅地址 | 下面表格里的订阅地址 |
| 定时 | 每天拉一次 |

只跟这一个脚本，仓库以后加别的脚本也不会拉下来。

<details>
<summary>2. 定时任务直接跑在线脚本（如果网络抽风可能拉不到在线脚本）</summary>

定时任务 → 新建任务，这样填：

| 字段 | 填什么 |
| --- | --- |
| 命令 | `ql raw <订阅地址>; task <脚本名>` |
| 定时规则 | 下面表格里的定时规则 |

每次跑的都是最新版，但要联网拉取，GitHub 连不上当天就跑不成。

</details>

<details>
<summary>3. 整个仓库拉取（不推荐，拉取会所有脚本创建自动任务）</summary>

订阅管理 → 新建订阅，这样填：

| 字段 | 填什么 |
| --- | --- |
| 类型 | 公开仓库 |
| 订阅地址 | https://github.com/goooxyz/qinglong-scripts.git |
| 白名单 | 留空 |
| 黑名单 | `notify\|sendNotify` |
| 文件后缀 | `py\|js` |

</details>

<details>
<summary>4. 只拉要的脚本（不推荐，新增脚本就要改一次拉取命令）</summary>

订阅管理 → 新建订阅，和上面一样填，只改白名单：

| 字段 | 填什么 |
| --- | --- |
| 类型 | 公开仓库 |
| 订阅地址 | https://github.com/goooxyz/qinglong-scripts.git |
| 白名单 | 多个脚本用 `\|` 隔开，如 `dnshe_renew\|smzdm`。白名单留空就是全拉。 |
| 黑名单 | `notify\|sendNotify` |
| 文件后缀 | `py\|js` |

</details>

## 脚本列表

详细说明（环境变量格式、推送方式）都在脚本开头的注释里，点开脚本就能看，不用再翻 README。

| 脚本 | 用途 | 定时 | 环境变量 | 订阅地址 |
| --- | --- | --- | --- | --- |
| [dnshe_renew.py](dnshe_renew.py) | DNSHE 免费域名自动续期 | `0 9 * * *` | `DNSHE_API_AUTH`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/dnshe_renew.py |
| [weibo_checkin.py](weibo_checkin.py) | 微博超话批量签到 | `0 8 * * *` | `WEIBO_GSID`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/weibo_checkin.py |
| [lenovo_checkin.py](lenovo_checkin.py) | 联想延保每日签到 | `30 8 * * *` | `LENOVO_AUTH`、`LENOVO_BASEINFO`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/lenovo_checkin.py |
| [lenovo_ledou_expand.py](lenovo_ledou_expand.py) | 联想乐豆膨胀机（每月一期，投 100 乐豆最低膨胀 5 倍） | `0 9 1 * *` | `LENOVO_AUTH`、`LENOVO_BASEINFO`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/lenovo_ledou_expand.py |
| [xiaomi_steps.py](xiaomi_steps.py) | 小米运动步数 | `30 6 * * *` | `MI_AUTH`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/xiaomi_steps.py |
| [bili_daily.py](bili_daily.py) | B站每日任务（观看、分享、投币、签到） | `15 9 * * *` | `BILI_COOKIE`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/bili_daily.py |
| [tieba_checkin.py](tieba_checkin.py) | 百度贴吧签到（关注的吧全签） | `30 7 * * *` | `TIEBA_BDUSS`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/tieba_checkin.py |
| [netease_checkin.py](netease_checkin.py) | 网易云音乐签到（手机端、网页端、云贝） | `30 9 * * *` | `MUSIC_COOKIE`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/netease_checkin.py |
| [coolapk_daily.py](coolapk_daily.py) | 酷安每日登录 | `10 8 * * *` | `COOLAPK_AUTH`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/coolapk_daily.py |
| [ezviz_capture.py](ezviz_capture.py) | 萤石摄像头定时抓拍 | `0 8-20/2 * * *` | `EZVIZ_AUTH`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/ezviz_capture.py |
| [leigod_pause.py](leigod_pause.py) | 雷神加速器时长暂停 | `0 3 * * *` | `LEIGOD_TOKEN`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/leigod_pause.py |
| [v2ex_checkin.py](v2ex_checkin.py) | V2EX 每日签到领铜币 | `23 8 * * *` | `V2EX_COOKIE`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/v2ex_checkin.py |
| [yuanbao_welfare.py](yuanbao_welfare.py) | 腾讯元宝福利中心每日任务 | `50 6 * * *` | `YUANBAO_AUTH`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/yuanbao_welfare.py |
| [geely_checkin.py](geely_checkin.py) | 吉利汽车 App 签到（点赞后签到、转发分享，可选 AI 评论） | `47 8 * * *` | `GEELY_AUTH`（必填，多账号就建多个同名变量，其他变量共用） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/geely_checkin.py |
| [qqmusic_medal_lottery.py](qqmusic_medal_lottery.py) | QQ音乐乐迷勋章抽抽乐（点浏览/跳转任务+逐枚勋章抽乐迷值+皮肤盲盒抽券） | `17 8 * * *` | `QQMUSIC_CK`（选填，不填自动读 /ql/data/qqmusic/ck.txt） | https://raw.githubusercontent.com/goooxyz/qinglong-scripts/main/qqmusic_medal_lottery.py |
