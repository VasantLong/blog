# 02: 顶栏固定，深浅色与语言开关常驻可见

**What to build:** 文章往下滚时顶栏（含深浅色切换、中文/EN 切换）仍然可见，读者随时能改外观和语言，不必滚回顶部。

**Blocked by:** None (can start immediately)

**Status:** needs-triage

## 已定方向（2026-12-13，实测后由用户拍板 A2）

用主题自带的固定顶栏变体，不写 sticky：`config/_default/params.toml` 的 `[header] layout = "fixed-fill"`。
理由：`position: fixed` 天然不受 `body` 上 `h-screen`（`themes/blowfish/layouts/_default/baseof.html:11`）的限制；站点级 `layouts/partials/header/basic.html` 覆盖仍被复用（EN/中 切换器在）；TOC 偏移随 layout 名自动切到 `lg:top-[140px]`（`themes/blowfish/layouts/_default/single.html:44`）；深色背景主题已给（`bg-neutral dark:bg-neutral-800`）。

## 实测基线（hugo server + 无头 Firefox 162 / WebDriver BiDi，本地，未改仓库）

- 视口 682px，`notes-garden` 滚高 4306px；裸 `position: sticky`（不动 body）：scrollY 700 时顶栏 top 已是 -74，1500 → -874 —— 只粘一屏。
- 补 `body{height:auto;min-height:100vh}` 后 sticky 在 700/1500/2500/3500 全部 top 0（这是 A1 路线，已弃）。
- `fixed-fill` 实测：滚动 2000/3500 顶栏仍在 top 0，高度桌面 56px / 390 宽 64px，无横向溢出；`<main>` 顶部留白 148px（主题占位块 `min-h-[148px]`），即比顶栏多出 92px 死白，首页也被推下去 148px。
- 锚点跳转实测：`#二-一次次否定后形成的adr` 落地时标题 `top = 0`，被 56px 顶栏整条遮住；加 `html{scroll-padding-top:64px}` 后标题 `top = 64`（留 8px 呼吸）。
- skip link `#the-top` 无 z-index，固定条是 `z-100`，聚焦滑下会被压住（headless 里 `:focus` 不匹配，无法实测，留手工验收）。

## 待定（grilling 要问的）

- [ ] 占位块压到多少：`body > header > div:first-child` 改成 56px（窄屏 64px），还是保留部分留白？
- [ ] `scroll-padding-top` 取顶栏高度 + 呼吸量（64px？）还是按窄屏另设
- [ ] skip link 的 z-index 取值（`#the-top` 高于 100）
- [ ] 深浅色与评论区 iframe 层叠上下文目视验收（归手工）
- [ ] 移动端 64px 常驻是否可接受（可视高度 844 → 780）

## 实现约束（不变）

- [ ] 实现走站点级 override 或 `extend-head.html` 的**原生 CSS**，不改 `themes/`；新写的 utility 类不会进 Tailwind 产物
- [ ] `scripts/security-check.sh` 需要新增断言：产物里有固定条、有 scroll-padding、skip link z-index 在位
