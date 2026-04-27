# 用药守护 部署指南

## 架构

```
susuyao.site / www.susuyao.site  →  Vercel（静态前端 prototype/）
api.susuyao.site                 →  腾讯云 43.128.54.244 → Nginx → :8001 (FastAPI)
```

## 文件清单

| 文件 | 用途 |
|---|---|
| `medguard.service` | systemd 服务单元，开机自启 + 崩溃自恢复 |
| `nginx-medguard.conf` | Nginx 反向代理配置（api.susuyao.site → :8001） |

## 部署步骤（首次）

参考 `~/Library/Mobile Documents/iCloud~md~obsidian/Documents/第二大脑/susu/流水线/任务/首次部署/`，已针对多项目共存做调整：

| 关键差异 | 读书会 | 用药守护 |
|---|---|---|
| 目录 | /home/bookclub | **/home/medguard** |
| 端口 | 8000 | **8001** |
| Python | 全局 pip | **venv（隔离）** |
| 启动 | nohup | **systemd（medguard.service）** |
| 域名 | IP 直连 | **api.susuyao.site（nginx + SSL）** |

详细命令清单见对话或 `susu/流水线/任务/首次部署/`。

## 日常更新

服务器上：
```bash
cd /home/medguard
git pull
sudo systemctl restart medguard
sudo systemctl status medguard --no-pager
tail -50 /var/log/medguard.log
```

## 故障排查

| 现象 | 排查 |
|---|---|
| 502 Bad Gateway | `sudo systemctl status medguard` 看后端是否在跑 |
| 404 | `curl http://127.0.0.1:8001/api/health` 验本地 |
| CORS 错误 | 检查 nginx 配置里的 `Access-Control-Allow-Origin` |
| LLM 超时 | 看 `tail -f /var/log/medguard.log`，火山方舟 bot 联网搜索可能 30-60s |
