# 02: 顶栏固定，深浅色与语言开关常驻可见

**What to build:** 文章往下滚时顶栏（含深浅色切换、中文/EN 切换）仍然可见，读者随时能改外观和语言，不必滚回顶部。

**Blocked by:** None (can start immediately)

**Status:** needs-triage

- [ ] 决定固定形态：整条顶栏 sticky，还是只固定右侧按钮组（后者遮挡更少）
- [ ] 决定滚动行为：始终可见 / 向下滚隐藏、向上滚出现
- [ ] 移动端要单独确认：窄屏顶栏已占一行，固定后是否挤压正文可视高度
- [ ] 实现走站点级 override 或 `extend-head.html` 的**原生 CSS**（`position: sticky` + 安全区），不改 `themes/`；新写的 utility 类不会进 Tailwind 产物
- [ ] 无障碍：固定层不得盖住跳转链接（skip link）与锚点定位
- [ ] 深浅色下都要目视，且不与评论区 iframe 的层叠上下文打架
