# 青龙脚本

自己用的青龙面板脚本合集，脚本全放根目录。

## 拉取

```bash
ql repo https://github.com/goooxyz/qinglong-scripts.git "" "" "notify|sendNotify" "" "py|js"
```

## 脚本列表

| 脚本 | 用途 | 定时 | 环境变量 |
| --- | --- | --- | --- |
| [dnshe_renew.py](dnshe_renew.py) | DNSHE 免费域名自动续期 | `0 9 * * *` | `DNSHE_API_AUTH`（必填，多账号就建多个同名变量，其他变量共用） |

详细说明（环境变量格式、推送方式）都在脚本开头的注释里，点开脚本就能看，不用再翻 README。

## 加新脚本

1. 脚本放根目录，文件名就是任务名
2. 文件头写好 `new Env` 和 `cron`
3. 在上面表格里加一行
4. 密钥、`.env`、`config.sh` 不要进仓库
