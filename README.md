# 琉璃波 · 播放规则库

RuriWaveRules 是琉璃波（RuriWave）的播放规则库。每份 JSON 描述一个站点的搜索入口、分集目录和播放页。客户端读取这些描述，找到你选择的那一集。

仓库只分发规则数据，不托管视频。可以直接[浏览规则文件](rules/)，也可以按[来源目录](catalog.json)查看发布顺序和默认开关。

| 我想做什么 | 从这里开始 |
| --- | --- |
| 在手机或电脑上使用规则 | [导入、更新和恢复来源](#在琉璃波里使用) |
| 找到某个站点的规则 | [来源列表](#来源列表) |
| 搜不到、少集或打不开 | [排查问题](CONTRIBUTING.md#先确定哪一步出了问题) · [反馈来源问题](https://github.com/Tenkukion/RuriWaveRules/issues/new?template=source.yml) |
| 第一次写规则 | [图文教程](examples/README.md) · [网页模板](examples/html.json) · [接口模板](examples/json.json) |
| 修改或新增来源 | [贡献指南](CONTRIBUTING.md) · [字段与兼容性](RULE_CONTRACT.md) |
| 维护签名发布和定期续期 | [发布维护手册](RENEWAL.md) |

## 在琉璃波里使用

- **首次使用**　同意导入后，客户端会按发布顺序安装并启用随应用提供的兼容来源。这个过程可离线完成。
- **更新来源**　在「来源管理」中确认更新已安装来源。更新会保留你的排序、分组、开关和本地修改。支持自动补充的版本会在后续启动时把新来源追加到列表末尾，已删除的来源不会自动加回来。
- **恢复误删的来源**　打开「来源管理」→「＋」→「导入来源库」。这会重新导入所有兼容来源，包括你之前删除的其他来源。旧版本也可以从这里手动补充来源。

「添加规则仓库」用于接入其他作者的仓库。使用本库时，无需把本页网址填进去。

正在播放时，切集沿用本次播放开始时的规则。要试用刚更新的规则，请退出本次播放后重新打开作品。检查更新失败或清单过期时，已安装的规则仍可使用。

## 来源列表

点击名称查看对应的 JSON 文件。表格按 [catalog.json](catalog.json) 的顺序生成。日期取自规则文件的 Git 提交记录，与应用收到更新的日期可能不同，也不代表站点当天经过实测。

<!-- sources:start -->
| 来源 | 规则版本 | 文件更新日期 |
| --- | --- | --- |
| [moonci · Ruri](rules/moonci.json) | 1 | 2026-10-21 |
| [girigiri 愛動漫 · Ruri](rules/giri.json) | 2 | 2026-12-31 |
| [sorani · Ruri](rules/sorani.json) | 1 | 2026-10-21 |
| [稀饭 Next · Ruri](rules/xifan-next.json) | 1 | 2026-10-21 |
| [MGN 橘子动漫 · Ruri](rules/mgnacg.json) | 1 | 2026-10-21 |
| [LIBVIO · Ruri](rules/libvio.json) | 1 | 2026-10-21 |
| [MXdm · Ruri](rules/mxdm.json) | 1 | 2026-11-25 |
| [E-ACG · Ruri](rules/eacg.json) | 1 | 2026-10-21 |
| [黑猫动漫 · Ruri](rules/heimao.json) | 1 | 2026-11-26 |
| [555电影 · Ruri](rules/k91.json) | 1 | 2026-11-26 |
| [DM84 · Ruri](rules/DM84.json) | 1 | 2026-10-21 |
| [森之屋动漫 · Ruri](rules/senfun.json) | 1 | 2026-10-21 |
| [嘀嗒影视 · Ruri](rules/didahd.json) | 1 | 2026-10-21 |
| [VDM · Ruri](rules/vdm.json) | 1 | 2026-10-21 |
| [叽哔动漫 · Ruri](rules/jibi.json) | 1 | 2026-10-21 |
| [2k动漫 · Ruri](rules/2kdm.json) | 1 | 2026-10-21 |
<!-- sources:end -->

## 看懂一条规则

以 [moonci](rules/moonci.json) 为例，假设搜索词是「示例动画」。

1. **搜索**　`search.parameters` 里的 `wd` 接收搜索词。`search.items` 找到每一条结果，`title` 取片名，`reference` 取详情页链接。
2. **选集**　`catalog.roads` 找到各条播放线路，`episodes` 在每条线路中找分集。这里的 `reference` 取的是单集播放页链接。
3. **播放**　`resolver` 指定客户端用哪种方式解析播放页。规则能列出集数，仍需实际播放才能确认视频可用。

遇到不同的页面结构，可以对照以下完整文件。

| 页面结构 | 参考规则 | 重点看哪里 |
| --- | --- | --- |
| HTML 搜索结果和分集列表 | [moonci](rules/moonci.json) | CSS 选择器和链接的 `href` 属性 |
| JSON 接口返回作品和分集 | [sorani](rules/sorani.json) | 用作品编号和集号拼出播放页路径 |
| 接口把多条线路拼在字符串里 | [girigiri 愛動漫](rules/giri.json) | `catalog.delimited` 拆分线路和分集 |
| 网页内嵌分集数据 | [稀饭 Next](rules/xifan-next.json) | `catalog.nextDataKeys` 和分集路径 |

这些例子展示规则写法。站点可能改版，文件通过校验也不能保证站点一直可用。

在仓库根目录运行下面的命令，就能用 Python 3 离线检查一份规则。将文件名替换成你自己的草稿即可，无需安装客户端。

```sh
python -B tools/check_rule.py examples/html.json
```

要检查整个来源目录，见[本地验证](CONTRIBUTING.md#本地验证)。

## 常见问题

**其他播放器能直接使用这里的规则吗？**

本库使用琉璃波的 `NativeRule` 格式。其他项目需要实现相同的字段含义和处理步骤，或先做转换。Animeko、Kazumi 等项目也使用 JSON，但各自约定的字段与执行方式不同。琉璃波能转换部分外部规则，不代表这些项目能反向读取本库。

**为什么 GitHub 上已经修了，应用里还没变化？**

主分支存放待发布的规则。普通提交只触发校验。客户端下载的是[最新签名清单](https://tenkukion.github.io/RuriWaveRules/latest.json)所指向的批次，还会检查签名、有效期与版本兼容性。这个链接供程序读取，无需手动导入。

## 许可与来源

本仓库自有规则和工具采用 [MIT 许可](LICENSE)。部分配置参考了 KazumiRules，保留[上游版权声明](notices/LICENSE.KazumiRules)。各条规则的来源与历史说明见[配置出处](CONTRIBUTING.md#配置出处)。

规则许可仅涵盖相应文件，不授予第三方网站、媒体内容或商标的使用权。
