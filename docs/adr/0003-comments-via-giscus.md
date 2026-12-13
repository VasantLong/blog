# 评论走 giscus（GitHub Discussions），浏览量不做

站点的安全基线是「零第三方运行时资源」。现在要给文章加评论，决定只引入 **giscus** 一个第三方脚本，讨论数据存在本仓的 GitHub Discussions 里；浏览量统计继续不做——首页那四个规模数字属于站点统计，不看任何访客数据，其求值时机与代价见 [`docs/decisions.md`](../decisions.md) 的「只有『已运行』现算」一条。

## Status

accepted（2026-12-13）

## Considered Options

- **giscus**（选中）：零后端、零成本、数据在自己仓库。代价是读者必须有 GitHub 账号，且必须破一次「零第三方脚本」基线。
- **utterances**：同类但用 Issues 存储；本仓 Issues 已关闭，且 Discussions 与 Issues 是两套，没有理由选它。
- **Waline / Artalk / Twikoo 自建**：中文读者零门槛、匿名可评、还自带阅读量。代价是站点从此有一个**常驻公网服务**——对外入口（需另开子域）、反垃圾、备份、可用性都由作者负责。官方模板默认的 LeanCloud 国际版 2027-01-12 停服，自建应改 PostgreSQL/SQLite。被否的原因是运维成本与「静态站不承担服务可用性」的定位冲突，不是能力不足。
- **Disqus**：追踪与广告重，与本站攻击面控制的目标正相反。
- **Bluesky / Mastodon 回复嵌入**：零基础设施，但把讨论挪到自己不拥有的平台，且读者同样要账号。

## Consequences

- **读者门槛是硬代价**：没有 GitHub 账号的读者无法评论。评论区给一行中英双语说明指路（Telegram 分享按钮 + 关于页），但**站内没有非 GitHub 的直接联系渠道**——这是已知缺口，补齐它属于账号侧的事（在关于页加邮箱或 IM 用户名），不靠给 giscus 打补丁。若门槛哪天变得不可接受，正确做法是回到自建方案。
- **中英读者共用一个讨论串**：本站是单 URL + 客户端语言层，`data-mapping="pathname"` 下一篇文章只有一个 Discussion，双语读者会在同一串里混排。这是刻意的——按界面语言分串等于把读者劈成两半，也违背「不制造重复内容」的架构决策。
- **控件语言在加载时确定**：giscus 没有运行时改语言的接口，所以 `data-lang` 由 partial 里的内联脚本在 `client.js` 执行前按 `data-ui-lang` 写好（`client.js` 用 `defer` 加载以保证这个顺序）。页面内切换界面语言后，评论框要刷新页面才跟着变。深浅色没有这个限制：主题切换只 toggle 根元素 class，由 MutationObserver 观察后 postMessage 推给 iframe。
- **唯一的第三方运行时例外**：`https://giscus.app/client.js` 在**本站源**里执行（不是沙箱 iframe），这是真实的攻击面扩张；本站无 cookie、无登录态，因此被窃取的目标只有页面内容本身。该例外在 `scripts/security-check.sh` 里以**等值断言**放行（产物里恰好一条且等于该常量，第二条即判红，不用 ≤1、不引清单文件），并在 `docs/security.md` 里写明范围。注意 `client.js` 运行时会自行注入 `giscus.app/default.css` 与 iframe——构建产物检查看不到这两者，别误以为门禁覆盖了运行时。
- **不能把 client.js 下载进仓库**：它把自身 script 标签的 origin 当作 widget 的源（`k = new URL(document.currentScript.src).origin`），自托管脚本就得连 widget 一起自部署并自建 GitHub App。所以只能放行，不能本地化。
- **评论区作用域是 section 级 cascade**：`content/posts/_index.md` 的 `cascade` 给 posts 下所有构建产物页面挂评论区。若博客将来引入「未列出」页面（直链可达、不该开公开讨论），必须同时给 cascade 加排除条件——这条是记账，不是已经实现。
- **无审核后台**：审核与删除都在 GitHub Discussions 界面完成，站点侧不做。垃圾防护依赖「Announcements 类别只有 app 能建新帖」+ GitHub 账号门槛。
