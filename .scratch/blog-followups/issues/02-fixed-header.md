# 02: 固定顶栏（含文档收尾）

**What to build:** 读者往下读文章时，顶栏（含深浅色切换、中文/EN 切换）常驻在视口顶部，任何位置都能改外观与语言。顺手修好三处跟固定顶栏绑定的既有问题：主题占位块比真实条高高出 84–92px 的死白、键盘「跳到正文」链接被压住且落点过头 125px、目录顶部偏移按老式高顶栏算。打印时固定条自动隐藏。落地后在构建产物自检脚本里留下三条断言，并把这段决定写进决策记录与术语表。

**Blocked by:** None (can start immediately)

**Status:** done

规格：`.scratch/blog-followups/spec-fixed-header.md`（含 24 条用户故事、实现决定、测试决定与范围外清单）。

## 验收标准

- [x] `params.toml` 顶栏布局切到主题的固定变体（`fixed-fill`），滚动时顶栏恒在视口顶部，深浅色与 EN/中 两个切换器都仍可用（站点级 `layouts/partials/header/basic.html` 覆盖被复用）
- [x] 占位块按断点覆盖成条体 + 1px 分界线（≥1024px 57px / <1024px 65px），首页头像与正文不再被 148px 死白推下
- [x] 跳过链接两处修正在位：`#the-top` 层级 110、`#main-content` 落点改为顶栏高度（覆盖主题的 -125px）
- [x] 目录宽屏偏移收到 72px（`@media (min-width:1024px)`，`html .toc` 提特异性、不用 `!important`）
- [x] 顶栏与正文之间有 1px 分界线（浅 neutral-300 / 深 neutral-600），不用阴影
- [x] `@media print` 隐藏固定条（主题只给 footer/toc 写了 `print:hidden`）
- [x] 移动端条高维持 64px，不压缩触控目标
- [x] `scripts/security-check.sh` 新增三条产物断言：①固定条特征（定位 + 层级 100 + 同色背景）在位 ②两个断点的占位高度覆盖在位 ③跳过链接两处修正在位
- [x] `hugo --minify --gc --cleanDestinationDir` 与 `scripts/security-check.sh` 全绿
- [x] `docs/decisions.md` 加一条「为什么用主题固定变体而不自写定位 + 三处配套修正 + 回退是一行配置」，不立 ADR
- [x] `CONTEXT.md`「界面」段的「固定顶栏」词条按最终实现校正（占位块、锚点落点属实现细节，不入词表）
- [x] 手工视觉验收（下文清单）通过，四张截图与一组数字留给票尾

## 手工视觉验收清单

1. 长文滚到中段，顶栏常驻，深浅色与语言切换立即生效
2. 深浅两套配色下分界线可辨、顶栏与正文同色无突兀色带
3. 360 / 390 / 768 / 1280 宽均无横向滚动条
4. 从目录点标题跳转，标题文字完整可见（应落在约 118px 处，60 余像素呼吸）
5. 键盘 Tab 触发「跳到正文」：链接浮现不被固定条压住，落地后正文第一行贴着条底
6. 宽屏目录停靠在顶栏下方约 72px，不悬空过高
7. 移动端目录折叠条不被固定条压住，可展开
8. 文章页评论区（giscus iframe）不被固定条覆盖，「回到顶部」按钮与条不重叠
9. 打印预览：固定条不出现，第一页标题不被盖住

## 实测基线（无头 Firefox 162 / WebDriver BiDi，本地构建产物）

- `fixed-fill`：滚动 2000/3500 顶栏恒在 top 0；**条高 ≥1024px 56px、<1024px 64px**（360/390/768 均 64）；各宽度无横向溢出；`<main>` 顶部恒留白 148px（主题占位块 `min-h-[148px]`）。
- 裸 `position: sticky` 只粘一屏（视口 682 时 scrollY 700 → 条 top -74）——已弃路线，不要回头试。
- **锚点不需要 `scroll-padding-top`**：标题结构是 `<h2 class="relative group">文字<div id=... class="anchor"></div>`，`.anchor{position:relative;top:-150px;height:0;visibility:hidden}`（`themes/blowfish/assets/css/main.css:373-378`），实测跳转后标题文字落 118px。
- 跳过链接：`href="#main-content"`（`themes/blowfish/layouts/_default/baseof.html:17`），主题给 `#main-content{scroll-margin-top:-125px}`（`themes/blowfish/assets/css/main.css:379-381`）。`#the-top` 是 `absolute` 且无层级（`baseof.html:14-21`），固定条约 `z-100`。
- 主题给 footer / `.toc` 都写了 `print:hidden`，唯独固定条没有。

## 实现约束

- 不碰 `themes/blowfish/`：改动只落在 `config/_default/params.toml`、`layouts/partials/extend-head.html`（原生 CSS）、`scripts/security-check.sh` 与文档。
- 站点 `layouts/` 里新写的 Tailwind utility 类**不会**进产物样式（主题 Tailwind 只扫主题目录）——覆盖样式一律手写原生 CSS。
- 先红后绿：三条产物断言先写、先在当前产物上失败，再改配置与样式让它通过。
- 提交切四笔：①配置切换 ②站点 CSS ③产物断言 ④文档收尾（一个提交一件事）。

## 实现与验收记录（2026-12-13）

落地：`config/_default/params.toml` 切 `fixed-fill`；新增站点覆盖 `layouts/partials/header/fixed-fill.html`（只把主题的 `min-h-[148px]` 占位块换成 `.site-header-spacer` 钩子，其余照抄）；`layouts/partials/extend-head.html` 加原生 CSS；`scripts/security-check.sh` 加三条产物断言。三处配套修正按实测值收口：

| 项目 | 值 | 依据 |
| --- | --- | --- |
| 固定条高度（含 1px 分界线） | <1024px 65px / ≥1024px 57px | 条体 64/56 + 分界线画在条自己的盒子里 |
| 占位块高度 | 与条高同值（65/57） | 正文起点 = 条底（实测 `mainTop == headerBottom`） |
| 跳过链接容器层级 | 110 | 固定条 100 |
| `#main-content` 落点 | 65px / 57px | 覆盖主题的 `-125px` |
| 目录宽屏偏移 | 72px | 条高 56 + 16 呼吸 |

浏览器实测（Chrome for Testing via browser-harness，本地产物 `python3 -m http.server`）：

- 条高：1366/1280/1024 宽 57px，768/390/360 宽 65px；六个宽度 `scrollWidth - innerWidth ≤ 0`（无横向溢出）；滚动 2500px 后条 `top` 恒 0。
- 占位：`mainTop` 与条底完全相等（57/57、65/65），首页头像不再被 148px 死白推下。
- 深浅色：浅色 `bg rgb(255,255,255)` / 分界线 `rgb(212,212,212)`；深色 `bg rgb(30,41,59)` / 分界线 `rgb(82,82,82)`。滚到中段点 `#appearance-switcher` 立即切换，条不位移。
- 语言：滚到中段点 EN，菜单变 Posts / Tags / Notes / About，条不位移。
- 锚点：`#二-一次次否定后形成的adr` 跳转后标题文字落 118px（56px 条下留 62px 呼吸），无需 `scroll-padding-top`。
- 跳过链接：聚焦后链接浮现在条之上（层级 110，命中测试为链接本体）；从滚动 3000px 处触发，落点 `mainTop == 条底`，面包屑 77px、h1 97px 完整可见。
- 目录：≥1024px 宽 `html .toc` 计算值 `72px`，滚动时粘在 `top 72`。
- 移动端目录折叠条在流内，不被条压住，可展开。
- 移动端全屏抽屉：面板在固定条内层（同一堆叠上下文，关闭按钮命中测试为自身），导航首项 top 80 > 条底 65，不被遮挡。
- 评论区：giscus iframe 在流内，「回到顶部」按钮 `fixed bottom-6 end-6 z-50` 与条不重叠。
- 打印：`Emulation.setEmulatedMedia print` 下 `header display: none`。

截图（8 张）在仓库外 `/tmp/bh-fixed-header/`：desktop-light-scrolled、desktop-dark-scrolled、mobile-light-scrolled、mobile-dark-scrolled、skip-link-focused、mobile-menu-open、mobile-toc-open、mobile-comments。

`hugo --minify --gc --cleanDestinationDir` 与 `bash scripts/security-check.sh` 全绿。

## 证据

验收截图与测量数字存仓库外 `/tmp/bh-fixed-header/`（`.scratch/` 纳入版本控制，不放图片），票尾只留结论与数字。
