# 取舍记录

跨模块、有明确代价的结构性取舍记在这里。单条决策被翻案、且需要论证备选方案时，才升级成 `docs/adr/NNNN-*.md`（花园站的两条架构决策与评论方案已是 ADR）。

← 返回 [README](../README.zh-CN.md)，英文版见 [README.md](../README.md)

- **DNS 走子域委派而不是 DNSHE 直连 A 记录**：`de5.net` 整域在 DNSHE，但 DNS 希望在 Cloudflare 统一管（与旧 `lexigraph` 一致）。代价：多一层 NS 委派 + 多一个 CF zone 维护。收益：以后加记录/换目标都在 CF 一个界面。
- **灰云（DNS only）不是可选项而是硬要求**：橙云时 Pages 的 Let's Encrypt 校验会失败，且 CF 边缘在国内实测半通。
- **主题 vendored 而非 submodule**：本机到 `github.com:443` 实测持续不通（git clone 134s 超时），但 `codeload.github.com` 可下载打包；vendored 后 CI 不需要 `submodules: true`，也不受上游 retag 影响。代价：约 12MB 主题进仓库，升级走脚本。
- **评论走 giscus、浏览量继续不做**：第三方运行时资源的唯一例外只有评论脚本一条，取舍、代价与范围见 [ADR 0003](adr/0003-comments-via-giscus.md)；原「关掉 Firebase views/likes」的理由（不为首屏挂外部请求）依然成立。
- **代码与内容分许可**：`content/` 走 CC BY-NC-SA 4.0（允许转载/翻译，禁商用，要求同许可回馈），其余走 MIT；vendored 主题保留上游 MIT 并单列 `NOTICE`。代价：GitHub 仓库页头只显示 "View license" 而非单一标识，且新增文件时要判断落在哪个范围。收益：正文不被当成代码授权，主题归属不留模糊地带。
- **首页站点统计：只有「已运行」现算，其余三项构建期冻结**：文章数、总字数、最后发文只由发文事件驱动，构建期求值天然正确；运行时长随时间自走，冻住等于在首屏放一个必然过期的数字，而「N 天前」这类构建期相对时间更是下次发文前一直错。代价：多一段第一方内联脚本（全站唯一纯展示用客户端计算）与一条锚点参数，且跨时区一致性要靠 UTC 计日。退路：删掉脚本保留构建期值，数字在两次构建之间滞后，其余不变。指标口径见 [CONTEXT.md](../CONTEXT.md) 的「站点统计 / 运行时长」词条。

- **顶栏固定用主题自带变体，不自己写定位**：`[header] layout = "fixed-fill"` 一行切换，另配三处站点级修正——占位块按断点压到条高（<1024px 65px / ≥1024px 57px，均为条体 + 1px 分界线）、跳过链接落点从主题的 `-125px` 改为条高、目录宽屏偏移从 140px 收到 72px，打印时隐藏固定条。代价：站点覆盖了主题的 `layouts/partials/header/fixed-fill.html`（只为把 148px 死白的占位块换成类钩子）与四十余行原生 CSS（`border-b`、`backdrop-blur` 不在主题 Tailwind 产物里），主题升级时要复核这份 override；自写 `position: sticky` 已被实测否决（`body` 的 `h-screen` 让它只粘一屏）。收益：深浅色与 EN/中 切换在任意滚动位置都可点。回退是一行配置 + 删掉对应 CSS 与三条产物断言。

- **界面双语走客户端语言层，不走 Hugo 原生多语言**：原生方案会给每篇中文正文生成 `/en/` 副本，而 `head.html` 的 `hreflang` 会对搜索引擎声明「两种语言版本」，正文却完全一样 → 重复内容与假语言信号。改为单 URL + `data-ui-lang` 客户端替换界面文案（`docs/ui-language.md`）。代价：字典是主题 i18n 表的生成物，主题升级后必须重跑 `scripts/gen-ui-dict.py`，否则漏译；`<html lang>` 不随之变化（已知 a11y 取舍）。收益：URL 稳定、无重复内容、正文零改动。

花园站分工与内容来源的架构决策见 [`adr/`](adr/)。
