# SwiftTV 精简直播订阅

固定订阅链接（在 SwiftTV 添加 M3U URL）：

`https://raw.githubusercontent.com/miiioz/swifttv/main/playlist.m3u`

- `playlist.m3u`：初始为四个曾经云端解码成功的国际新闻频道，后续按检查结果自动更新；不代表新西兰实际可播。
- `SwiftTV_云端解码通过.m3u`：原始文件的历史快照，不随定时检查变更。
- `candidates.json`：10 个广播机构域名的候选频道（包括此前未通过的主流中文频道）；播放及地域许可需自行确认。
- `health.json`：最近一次检查状态，成功解码≠在新西兰 SwiftTV 实测通过。

## 自动检查
GitHub Actions 每日 UTC 16:23（新西兰约 04:23/05:23）运行，也可在 Actions → Refresh SwiftTV playlist → Run workflow 手动触发。检查 HLS 清单及直播媒体片段，并用 FFmpeg 实际解码至少十帧视频。仅将成功解码的候选写入固定订阅链接，去掉重复频道。若全部未通过，保留上一版非空列表，具体失败原因记录在 health.json。

不使用未知转发、账号、密钥、收费频道、VPN 或绕过地域限制/DRM 的方式。节目版权及可用性因地区而异；GitHub 的测试网络不同于家庭网络。播放器是否自动刷新、刷新频率取决于 SwiftTV 的设置。

定时任务仅检测并筛选已维护候选，不会自动搜集未知新直播地址。新增官方公开频道或更换地址需要更新 candidates.json。
