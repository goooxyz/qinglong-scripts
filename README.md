# 青龙脚本

自己用的青龙面板脚本合集，脚本全放根目录，以后加新脚本直接往根目录扔一个文件就行。

## 拉取

青龙面板 → 订阅管理 → 新建订阅：

```bash
ql repo https://github.com/goooxyz/qinglong-scripts.git "" "" "notify|sendNotify" "" "py|js"
```

> `notify.py` / `sendNotify.js` 是青龙自带的，不放在这个仓库里，脚本里直接调就行。

## 脚本列表

### DNSHE 域名自动续期（`dnshe_renew.py`）

每天检查一次名下 DNSHE 免费域名，只对 30 天内到期的调续期接口，永久有效的自动跳过。

- 定时规则：`0 9 * * *`（每天 09:00）
- 命令：`task dnshe_renew.py`

| 环境变量 | 必填 | 说明 |
| --- | --- | --- |
| `DNSHE_API_AUTH` | 是 | 格式：`API Key;API Secret`（`&` 也行）。在 my.dnshe.com → 免费域名管理 → API管理 里创建，Secret 只显示一次 |
| `DNSHE_RENEW_DAYS` | 否 | 提前多少天续，默认 `30` |
| `DNSHE_DOMAIN_FILTER` | 否 | 只续某一个域名，填完整域名，如 `goxyz.cc.cd`；不填就是名下全部 |
| `DNSHE_NOTIFY_ON_NOOP` | 否 | 设为 `1` 时每天都推送一条检查结果；默认不推 |

推送走青龙自带的 `notify.py`：

```python
from notify import send
send(标题, 内容)
```

`notify.py` 不读面板的通知设置，它读 config.sh / 环境变量里的渠道凭据（如 `TG_BOT_TOKEN`、`PUSH_KEY`、`BARK_PUSH` 等），配一次所有脚本共用。推送触发：续期成功、续期失败、Key 失效（401/403）、查不到账号状态、凭据没配。

## 加新脚本

1. 把脚本放根目录，文件名就是任务名
2. 文件头写好青龙元信息：
   ```python
   # new Env('脚本名')
   # cron: 0 9 * * *
   ```
   JS 脚本同理，用 `/* cron: ... */` 注释
3. 在上面「脚本列表」里加一段：干嘛的、定时、命令、环境变量表
4. 密钥、`.env`、`config.sh` 不要进仓库
