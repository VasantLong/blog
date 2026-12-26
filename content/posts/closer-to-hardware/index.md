---
title: "Tinkering My Life Away"
date: 2026-12-21T23:26:37+08:00
draft: false
tags: ["hardware", "agent"]
summary: "设备的重生与测试：vivo Y93当桌面副屏、MOXI C970Z修手写、Legion清灰后烤机。有agent之后，小范围折腾硬件变得更容易。"
showTableOfContents: true
---
在学生时代（特指18岁以前）就听过手机root刷系统之类的硬核操作，对当时的我来说简直是天方夜谭。从一个平板、一个手机，到现在已经在拿两台PC折腾的“富有”时刻，那些闲置下来的老手机和一台阅读屏说不定还能发挥一些余热。

一台放着吃灰的vivo Y93现在当副屏，一台墨水屏阅读器MOXI C970Z未来能做小白板。很难绷的是，这两台设备的约束有点难搞：一台没root（还是国内最严厂商之一），另一台系统被厂商阉割得厉害，改完重启就复原了……

这次“变废为宝”，整体来说失败大于成功，不过这一番折腾，让我感觉——**离硬件越近，离生活越远**。有一回D老师逆向调试一跑就是两三个小时，幸好当时接的是阿里云的代金券，光看时长就感觉token拉满了，改硬件还是太需要耐心了……

之后我要带笔记本电脑外出的时候，又出现电池充电模式被锁住的情况，上某红色搜索引擎后找到了复原大法：关机、拔电、长按电源键30秒再开机，物理复位。神医！之后再清了一次灰，让D老师分析和监测性能数据。这两天有点太充实了。

## vivo Y93：桌面副屏方案

Y93是一台bootloader锁着、没有root的旧手机，系统层面基本改不动。当时讨论出几种用途，一个是现在的桌面副屏，另一个是通知/短信转发到飞书（跟目前的工作流比较契合），后面再尝试：装转发App监听短信/通知，用ADB授权，通过飞书机器人webhook推出来，再给App加电池白名单并保持充电。

目前副屏走无线ADB，让Via打开本地页面，由minihub定时把状态文件推过去，页面自己轮询刷新，非睡眠时间常亮。

整体思路也可以理解成一块自带LCD和各种传感器的树莓派/ESP32板子，一台低功耗常驻设备 + 挂外设 + 跑脚本/页面，只是没有root这个后门。

在数据备份的基础上，顺便把里面的预置应用卸载掉，但是一开始删太狠了，把我的导航手势和设置面板都清了哈哈哈哈，该说是清得太干净了吗，后面再逐个排除恢复。中间做了Via全屏，补上了睡觉时段自动熄屏——半夜屏幕不该亮着。也踩过systemd用户态timer的坑：脚本看着没问题，定时却总不触发，最后才发现开机后用户会话起得比想象中晚。

![副屏面板示例](preview-landscape.png)

具体配置和一些排障事件在这里：

- [vivo Y93设备配置与ADB接入](https://notes.vasantlong.de5.net/kb/vivo-y93-desk/vivo-y93-设备与adb接入)
- [vivo Y93精简内置应用与导航手势排障](https://notes.vasantlong.de5.net/kb/vivo-y93-desk/vivo-y93-精简与导航)
- [vivo Y93副屏睡觉时段熄屏](https://notes.vasantlong.de5.net/kb/vivo-y93-desk/vivo-y93-副屏睡觉时段熄屏)

仓库：[VasantLong/vivo-y93-desk](https://github.com/VasantLong/vivo-y93-desk)

## MOXI C970Z：远古机器的漫长调试

MOXI C970Z是一台2017年的墨水屏阅读器，系统老、芯片弱，原厂系统没有公开的刷机路线，手写功能也有不少毛病。不过屏幕素质还不错，整体也更像一块开发板。

在D老师的carry下，我看到了一丝DIY的希望：临时root、解包原厂APK、改smali、重打包、装回设备再验证。过程真的非常漫长，看日志、抓事件、改一点再装一次，就这么坐着等，前后调试了好几个小时。

我感觉token在我的眼前慢慢地飞走了，就当是测试Flash 1214的长任务能力了。于是开了个并行会话，让它解析session进度，看看是不是在正常干活。

最后手写功能确实修好了：笔迹对了，橡皮正常了，笔记页也能退出来了。但重启之后，修复就没了。在经历vivo Y93之后第二次面对这个情况，我已经释然了，哪有那么轻松就能攻克的东西……

归根到底，也是agent的存在才让我乐意花时间在硬件方面试错。对我来说，它把硬件的理解门槛降低了，让“读不懂的smali、反复试错、构建安装”这些坎变得可以跨过去，同时又能很有针对性地理解我的疑惑和需求。

以下是该设备的情况：

- [MOXI C970Z墨水屏设备](https://notes.vasantlong.de5.net/kb/moxi-c970z/moxi-c970z-墨水屏设备)
- [MOXI C970Z软件兼容与精简](https://notes.vasantlong.de5.net/kb/moxi-c970z/moxi-c970z-软件兼容与精简)
- [MOXI C970Z原厂手写诊断与修复](https://notes.vasantlong.de5.net/kb/moxi-c970z/moxi-c970z-手写诊断与修复)

仓库：[VasantLong/moxi-c970z](https://github.com/VasantLong/moxi-c970z)

## Legion Y9000P：拆完机之后，用测量代替感觉

算上这次，我是第二次独立拆机了。上次就很怕碰这个风扇排线接口，而且手法也非常糙，可能夹了排线好几次。这次细看，风扇排线的接口有点露铜的隐患，还没处理；我总担心自己装回去哪儿没弄好。于是干脆做了一轮烤机检测。

HWiNFO读不到这台机器的风扇转速，最后从联想WMI接口把数据读了出来（接口参考[LenovoLegionToolkit](https://github.com/BartoszCichecki/LenovoLegionToolkit)）。单烤、双烤都跑了，只是中间忘了调模式：第一轮是“野兽模式”，复测双烤时是“超能模式”（平时用这个防CPU缩缸），两轮数据没法当同口径对照。单烤CPU还有温度余量，双烤瓶颈主要在GPU热点。

毕竟风扇转速肉眼是看不出来的……折腾这个脚本还算有点用。

细节和配置都在notes：

- [主力机烤机功耗与散热实测](https://notes.vasantlong.de5.net/kb/legion-82wk-stress-tools/windows-宿主烤机功耗与散热-实测-2026-12-21)
- [主力机双烤复测：超能模式与风扇转速](https://notes.vasantlong.de5.net/kb/legion-82wk-stress-tools/windows-宿主双烤-超能模式与风扇转速-实测-2026-12-21)

仓库：[VasantLong/legion-82wk-stress-tools](https://github.com/VasantLong/legion-82wk-stress-tools)

## 最后

说到底，还是在agent的伟力下实践自己之前想试但不太敢试的东西。老设备太多了，折腾着玩，愿意付出token就能验证，何乐而不为呢。

“离硬件越近，离生活越远”也是句玩笑话，但在电脑面前坐牢确实有点儿累。好在过程都进了notes和仓库，下一次不用从零开始。也许这就是有agent之后最实际的变化：不是替我做完，而是让我愿意自己走一遍。
