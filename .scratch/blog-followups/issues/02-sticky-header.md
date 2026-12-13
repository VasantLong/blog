# 02: 顶栏固定，深浅色与语言开关常驻可见

**What to build:** 文章往下滚时顶栏（含深浅色切换、中文/EN 切换）仍然可见，读者随时能改外观和语言，不必滚回顶部。

**Blocked by:** None (can start immediately)

**Status:** needs-triage

## 已定方向（2026-12-13，实测后由用户拍板 A2）

用主题自带的固定顶栏变体，不写 sticky：`config/_default/params.toml` 的 `[header] layout = "fixed-fill"`。
理由：`position: fixed` 天然不受 `body` 上 `h-screen`（`themes/blowfish/layouts/_default/baseof.html:11`）的限制；站点级 `layouts/partials/header/basic.html` 覆盖仍被复用（EN/中 切换器在）；TOC 偏移随 layout 名自动切到 `lg:top-[140px]`（`themes/blowfish/layouts/_default/single.html:44`）；深色背景主题已给（`bg-neutral dark:bg-neutral-800`）。

## 实测基线（无头 Firefox 162 / WebDriver BiDi，本地 hugo 构建产物，仓库未留改动）

- 裸 `position: sticky`（不动 body）只粘一屏：视口 682px、scrollY 700 时顶栏 top 已是 -74，1500 → -874。补 `body{height:auto;min-height:100vh}` 后可全程 top 0 —— 这条是已弃的 A1 路线。
- `fixed-fill`：滚动 2000/3500 顶栏恒在 top 0；**高度 ≥1024px 宽 56px，<1024px 64px**（360/390/768 均 64，1024 起 56）；各宽度均无横向溢出；`<main>` 顶部恒留白 **148px**（主题占位块 `min-h-[148px]`）→ 比顶栏多出约 84–92px 死白，首页头像也被推下去。
- **锚点落点不需要 scroll-padding**（此前结论已推翻）：主题标题结构是 `<h2 class="relative group">文字<div id=... class="anchor"></div>`，`.anchor{position:relative;top:-150px;height:0;visibility:hidden}`（`themes/blowfish/assets/css/main.css:373-378`）。实测跳 `#二-一次次否定后形成的adr`：anchor div 落在 top 0，**标题文字本身落在 top 118**，56px 顶栏下留 62px 呼吸；脚注另有 `[id^="fn"]{scroll-margin-top:145px}`。先前"被遮住 56px"是量了 anchor div 而非标题，属测量假象。
- 跳过链接落点会错：链接 `href="#main-content"`（`themes/blowfish/layouts/_default/baseof.html:17`），主题给 `#main-content{scroll-margin-top:-125px}`（`themes/blowfish/assets/css/main.css:379-381`，为 in-flow 顶栏打的补丁）。`fixed` 下 main 已被占位块推下，再按 -125px 落点会把正文前 125px 滚出可视区。
- 跳过链接层级：`#the-top` 是 `absolute` 且无 z-index（`baseof.html:14-21`），固定条约 `z-100`，聚焦滑入后会被压住；`:focus` 在 headless 里不匹配，只能手工验收。

## 待定（grilling 要问的）

- [ ] 占位块压到多少：按断点 64px（<1024）/56px（≥1024），还是保留部分留白？
- [ ] 跳过链接修正：`#the-top` 抬 z-index + `#main-content` 的 -125px 落点改成顶栏高度
- [ ] 顶栏与正文的分层：同色背景下加不加一条 1px 下边框
- [ ] TOC 的 `lg:top-[140px]` 是否收紧到"顶栏 + 呼吸"
- [ ] 打印时是否隐藏固定条（主题没写 `print:hidden`）
- [ ] 深浅色与评论区 iframe 层叠上下文目视验收（归手工）
- [ ] 移动端 64px 常驻是否可接受（可视高度 844 → 780）

## 实现约束（不变）

- [ ] 实现走站点级 override 或 `extend-head.html` 的**原生 CSS**，不改 `themes/`；新写的 utility 类不会进 Tailwind 产物
- [ ] `scripts/security-check.sh` 需要新增断言（固定条在位、占位块覆盖在位、跳过链接修正在位）

## 已定（grilling 第 1 轮，2026-12-13）

- **D1 占位块**：按断点覆盖成 `min-height: 64px`（<1024）/ `56px`（≥1024），紧贴实测条高；呼吸量交给正文自身间距，不额外加。
- **D2 跳过链接**：①`#the-top{z-index:110}`（高于固定条 `z-100`）②`#main-content{scroll-margin-top:64px}`（≥1024 时 56px），覆盖主题为 in-flow 顶栏留的 `-125px`。
- **D3 分层线**：加 1px 下边框（浅 `neutral-300` / 深 `neutral-600`），不用阴影；`border-b` 不在 Tailwind 产物里，写原生 CSS 正合适。
- **D4 TOC 偏移**：从主题的 `lg:top-[140px]` 收紧到 72px（顶栏 56 + 16），覆盖写法 `@media (min-width:1024px){ html .toc { top: 72px } }`，靠多一层 `html` 提特异性，不用 `!important`。
- **D5 打印**：`@media print` 隐藏固定条（主题只给 footer/toc 写了 `print:hidden`）。
- **D6 移动端**：条高维持 64px 不动（不压触控目标），占位块跟着 64。
- **D7 守卫**：`scripts/security-check.sh` 加三条断言（固定条 class 在位 / 占位块两个断点值在位 / 跳过链接覆盖在位）；锚点落点、`:focus` 可见性、深浅色分界、窄屏无横向溢出、giscus 不被压住归手工验收。
- **D8 文档**：不立 ADR（一行配置即可回退）；`docs/decisions.md` 加一条，`CONTEXT.md` 只加「固定顶栏」词条，占位块与锚点落点属实现细节不入词表。
