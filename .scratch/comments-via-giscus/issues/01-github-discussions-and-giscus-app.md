# 01: GitHub 侧准备并交付仓库 ID / 类别 ID

**What to build:** 让本仓具备承载评论的条件，并把接入 giscus 必需的两个标识（仓库 ID、讨论类别 ID）交到实现方手里。做完这张票，讨论区在仓库里可见、giscus 应用已被授权、且有一个只能由应用开新帖的类别。

**Blocked by:** None (can start immediately)

**Status:** done

- [x] 仓库 Settings 的 Features 里 Discussions 已开启，页面上能看到 Discussions 标签
- [x] giscus GitHub App 已安装并授权本仓（仅本仓，不是全部仓库）
- [x] 存在一个 `Comments` 类别，类型为 Announcements（作者确认；普通账号不能在其中自开新讨论）
- [x] 仓库 ID 与类别 ID 已取得并交给实现方（用已授权的命令行拉取，无人工转抄）
- [x] Issues 保持关闭，不因本票重新开启

## Comments

2026-12-13 交付物（均为公开标识，非密钥，最终会出现在页面 HTML 里）：

- 仓库 ID：`R_kgDOVPhaOA`
- 类别 ID：`DIC_kwDOVPhaOM4DNVlW`（类别 `Comments`）

验证证据：

- `hasDiscussionsEnabled: true`（GraphQL 读回）
- `GET https://giscus.app/api/discussions/categories?repo=VasantLong%2Fblog` 返回 200，响应里带 `repositoryId: R_kgDOVPhaOA` 与完整类别列表——该端点需要 giscus App 的安装授权才能读，因此同时证明 **App 已装到本仓且能访问仓库**

类别的**类型**在 GitHub GraphQL 里不可见（`DiscussionCategory` 没有 type 字段），只能由作者确认：2026-12-13 作者确认为 `Announcements`。
