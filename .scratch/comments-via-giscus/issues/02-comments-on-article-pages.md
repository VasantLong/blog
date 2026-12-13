# 02: 文章页长出评论区

**What to build:** 打开任何一篇已发布的文章，底部有一条能真正发帖的评论区，深浅色与界面语言都跟着页面走；打开首页、文章列表、关于页、标签页，看不到评论区。构建产物里外部脚本恰好一条，出现第二条时检查脚本必须报错。

**Blocked by:** 01（没有真实仓库 ID / 类别 ID 时构建必然失败）

**Status:** done

- [x] 不变量断言先写、先见红（产物里还没有评论区时检查脚本非零退出），再实现到绿
- [x] 文章页产物含且仅含一条指向 giscus 的外部脚本；首页、文章列表、关于、标签页为 0 条
- [x] 评论区带齐必需属性：仓库、仓库 ID、类别、类别 ID、映射方式为 pathname、严格匹配、懒加载
- [x] 产物里的仓库/类别参数与站点参数一致，模板里不存在第二份来源
- [x] 负向验证一次：往产物副本里插一条别站脚本，检查脚本以非零码退出并打印被允许的那一条
- [x] 正向验证一次：清空仓库 ID 后构建失败，报错信息指向该参数
- [x] ~~没有 GitHub 账号的读者能看到一行中英双语说明与替代联系方式~~ **作者于上线后推翻**（2026-12-13）：评论前那段说明已删除，当前评论区上方无任何文字，联系渠道缺口仍记在 ADR 0003
- [x] 安全基线文档写明这是唯一例外及其范围；取舍记录里原 Firebase 那条改为指向新 ADR 的指针
- [x] 规格评审前已写好的 ADR 与术语表词条经核对与最终实现一致（若实现偏离，改文档而不是留着旧说法）
- [x] 站点统计未被顺手带进本票

## Comments

2026-12-13 实现落地（分支 `feat/comments-giscus`）：

- 接缝：`scripts/security-check.sh` 第 5 段（把原「零第三方」断言换成 giscus 等值放行 + 属性/作用域断言），CI 沿用同一个入口，未改 workflow。
- 实现：`layouts/partials/comments.html`（只读参数、空 ID 用 `errorf` 让构建失败）、`[params.giscus]`、`content/posts/_index.md` 的 cascade。主题零改动。
- 语言与深浅色：内联脚本在 defer 的 `client.js` 执行前按 `data-ui-lang` 写 `data-lang`，并把根元素 dark 状态写成 `data-theme`；后续切换由 MutationObserver + postMessage 同步（详见 ADR 0003 的「控件语言在加载时确定」一条）。
- 红→绿证据：先加断言跑出 `文章页应有且仅有 1 条 giscus 脚本，实际 0 条`；实现后同一入口输出 `外部脚本只放行 1 条 giscus 客户端脚本（2 个文章页），其余页面 0 条`。
- 负向：往 `public/posts/hello-world/index.html` 注入 `<script src="https://evil.example/tracker.js">` → 退出码 1，输出 `未放行的第三方运行时资源 https://evil.example/tracker.js` 与 `唯一放行的第三方脚本: https://giscus.app/client.js`（验证后重建产物）。
- 正向：`repoId = ""` → `hugo` 退出码 1，报错 `params.giscus.repoId 为空：giscus 会渲染空白 iframe，构建必须失败（config/_default/params.toml）`。
- 文档：`docs/security.md` 改写为「唯一例外 + 范围 + 等值放行」，`docs/decisions.md` 的 Firebase 条目改为指向 ADR 0003，`AGENTS.md` 里「无第三方运行时资源」的旧说法一并纠正。
- 政策断言：把 `mapping` 临时改成 `title` → 检查脚本判红 `data-mapping 必须是 pathname（决策写死），产物为 'title'`，改回后全绿（参数一致性与决策正确性分两条断言，互不替代）。
- 文案修正：Telegram 按钮是「分享到读者自己的会话」，不是联系作者的通道，所以说明改成如实指路（转发按钮 + 关于页）。站内目前**没有非 GitHub 的直接联系渠道**，已在 ADR 0003 记为已知缺口；补邮箱或 IM 用户名属于账号侧待办。
- 语言参数：中文沿用 `[params.giscus].lang`，只有界面语言为 en 时才由内联脚本覆盖为 en；giscus 无运行时改语言接口，切换后需刷新页面。
- 未自动测：深浅色跟随、界面语言跟随、真实发帖——留给上线后目视与 §B 验收。
