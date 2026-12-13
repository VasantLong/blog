# 01: 给读者一条非 GitHub 的联系渠道

**What to build:** 站点上出现一个作者真正会看的联系方式，让没有 GitHub 账号、也不想注册的读者有话能说。当前整站除了评论区没有任何联系入口，这是 ADR 0003 里记下的已知缺口。

**Blocked by:** None (can start immediately)

**Status:** needs-triage

- [ ] 选定一个对外地址（不是私人常用邮箱）：Cloudflare Email Routing 可在现有 `vasantlong.de5.net` zone 上免费开通，把 `hello@` 之类转发到真实信箱，不必新开邮件服务
- [ ] 决定是否同时挂社交平台账号，以及挂哪几个（挂了就等于公开承诺响应，不要挂自己不看的）
- [ ] 位置：关于页正文或页脚；若放在页脚，注意站点自有排版要写进 `layouts/partials/extend-head.html` 的原生 CSS（站点级 utility 类不进 Tailwind 产物）
- [ ] 反爬/防垃圾：至少做拼装或图片化，不要裸 `mailto:` 明文（公开仓会被收割）
- [ ] 补齐后回来改 ADR 0003 的「站内没有非 GitHub 联系渠道」这条 Consequences，并在评论区（若恢复说明）指向它
