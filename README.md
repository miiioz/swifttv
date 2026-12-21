# SwiftTV 精简直播订阅

固定订阅链接（在 SwiftTV 添加 M3U URL）：

`https://raw.githubusercontent.com/miiioz/swifttv/main/playlist.m3u`

- `playlist.m3u`：初始为四个曾经云端解码成功的国际新闻频道，后续按检查结果自动更新；不代表新西兰实际可播。
- `SwiftTV_云端解码通过.m3u`：原始文件的历史快照，不随定时检查变更。
- `candidates.json`：33 条广播机构、公开合作 CDN 或可追溯免费频道目录的候选地址（包括此前未通过的主流中文频道）；播放及地域许可需自行确认。
- `health.json`：最近一次检查状态，成功解码≠在新西兰 SwiftTV 实测通过。

## 自动检查
GitHub Actions 每日 UTC 16:23（新西兰约 04:23/05:23）运行，也可在 Actions → Refresh SwiftTV playlist → Run workflow 手动触发。检查 HLS 清单及直播媒体片段，并用 FFmpeg 实际解码至少十帧视频。新候选仅在成功解码后写入固定订阅链接，去掉重复频道。已发布频道遇到单次或两次连续失败时暂时保留，连续三次失败才从正常生成的列表下架；恢复解码后自动重新加入。若正常生成结果为空，保留上一版非空列表，具体失败原因记录在 health.json。

不使用未知转发、账号、密钥、收费频道、VPN 或绕过地域限制/DRM 的方式。节目版权及可用性因地区而异；GitHub 的测试网络不同于家庭网络。播放器是否自动刷新、刷新频率取决于 SwiftTV 的设置。

定时任务仅检测并筛选已维护候选，不会自动搜集未知新直播地址。新增官方公开频道或更换地址需要更新 candidates.json。

## 电视端分类与台标
采用与原 Guovin RAW 相似的 Emoji 分类风格（卫视频道、港澳台、国际新闻等），M3U 含 tvg-id、tvg-name、tvg-logo、group-title，按固定分类排序，从未通过的频道和空分类不会出现在列表。台标链接引用 fanmingming/live、iptv-org 频道目录及 Wikimedia Commons 的公开图像资源，仅作频道识别；实际显示依赖播放器、网络和第三方资源的可用性。尚未加入 EPG：需核对公开节目单和频道 ID 匹配后再配置。

## 原 RAW 源精选迁移
从 Guovin/iptv-api 的 gd/output/result.m3u 选入 7 个新的广播机构直连候选（河北卫视、内蒙古卫视、浙江经济生活、浙江教科影视、浙江新闻、浙江少儿、之江纪录）。只复制原始公开无凭据的地址，未修改签名或破解加密、不接受不明 IP/转发。浙江新闻的原 RAW 名称为浙江公共新闻。仅自动检测成功后进入 playlist.m3u；之前十个频道保留在候选池。山东等存在明确外链限制的来源不迁入，央视仍在寻找合适公开源，港澳台待可在新西兰使用的来源。

## 体育频道
新增四个公开免费体育候选：TVS Boxing、TVS Classic Sports、TVS Women Sports 与 Red Bull TV。TVS 主要为体育节目或经典赛事回放；不是最新付费正赛的转播承诺。合作 CDN 与频道资料见 candidates.json，新西兰的播放与地域权限需确认。网球与更多格斗、足球等正赛的官方入口见 [sports.md](sports.md)，不把网页链接伪装成 M3U 播放地址。

## 第三轮：央视、综合体育与地方频道
增加央视 CCTV-1、CCTV-4（两条候选）；Sky Open、TVNZ 1、TVNZ DUKE、Cricket Gold、Trace Sport Stars；以及浙江钱江都市、浙江民生休闲、广州综合、云南卫视。候选仅在云端实际解码通过后才发布；其中地区限制的 NZ 频道可能在非 NZ 云端被排除。解码检查不证明频道内容身份及地域许可，须以电视端实测情况为准。央视全套、NBA 和橄榄球正赛尚未找到适合 NZ 的稳定公开 M3U 地址。
