# 参与维护琉璃波播放规则

[返回首页](README.md) · [字段与兼容性](RULE_CONTRACT.md) · [发布维护手册](RENEWAL.md)

第一次写规则，可以从[图文教程和两个模板](examples/README.md)开始。修复已有来源时，直接在[来源列表](README.md#来源列表)点名称打开文件。也可以在 [catalog.json](catalog.json) 中查找 ID，按 `file` 指向的路径打开规则。文件名区分大小写，例如 `native:dm84` 对应 [rules/DM84.json](rules/DM84.json)。

## 先确定哪一步出了问题

| 现象 | 先核对 | 如何缩小范围 |
| --- | --- | --- |
| 搜不到作品 | `search.path`、`method`、`parameters` | 用同一关键词核对站点正常搜索的请求方式和参数名 |
| 有搜索结果，但片名或链接不对 | `search.items`、`title`、`reference` | 在一条结果里检查标题和详情页链接是否来自同一部作品 |
| 能进详情，少了一条线路或几集 | `catalog.roads`、`episodes` | 对照同一作品各线路的名字、顺序和首末集，注意特别篇 |
| 点了第 2 集却打开第 1 集 | `catalog.reference`、`subject`、`template` | 对照两集的播放页地址，检查作品、线路和集号是否正确 |
| 播放页正确，视频仍无法加载 | `resolver`、站点响应和访问条件 | 分开记录页面能否打开、是否出现验证、播放器是否出画 |

先查看[已有反馈](https://github.com/Tenkukion/RuriWaveRules/issues)。如果还没有人报告同一问题，可以[填写中文反馈表](https://github.com/Tenkukion/RuriWaveRules/issues/new?template=source.yml)。在已有讨论中补充情况时，可以复制下面这几行。只保留复现所需的信息，截图先遮住账号和个人记录。请勿粘贴 Cookie、令牌、完整请求头或带签名的播放链接。

```text
来源名称或 ID     [填写来源]
客户端平台与版本   [填写平台和版本]
作品和线路        [填写作品名、线路与集数]
复现步骤          [从哪里进入，依次做了什么]
预期结果          [应该看到什么]
实际结果          [实际看到了什么]
```

## 修复一条规则

以 [moonci](rules/moonci.json) 为例。假设站点把搜索框的参数名从 `wd` 改成了 `keyword`，其余页面结构不变。核实后只需改动搜索参数，并递增这条规则的版本。下面是教学示例，实际参数请以站点为准。

```diff
-  "version": "1",
+  "version": "2",
```

```diff
-      "wd": "{query}"
+      "keyword": "{query}"
```

`{query}` 必须占据整个参数值。把唯一的 `{query}` 改成固定片名或 `"动画{query}"` 都无法通过校验。保留原来的 `id` 和 `name`，让已有安装、历史记录与下载仍能找到同一个来源。

## 新增或撤下来源

- **新增**　在 [rules/](rules/) 中找一份结构相近的文件作参考，填写独立的 ID 和名称，只列出实际需要的站点。把新文件登记到 [catalog.json](catalog.json) 的 `rules` 数组，核对位置、默认开关、规则格式和引擎范围。下方是已有条目，勿重复添加。
- **撤下**　移除目录条目和对应的规则文件，把 ID 放入 `retired`。已发布的旧批次保持原样，用户已安装的副本仍由用户管理。
- **恢复**　从 `retired` 取回原 ID，恢复文件及目录条目，核对历史版本和已有安装的升级结果。

```json
{
  "id": "native:moonci",
  "file": "rules/moonci.json",
  "defaultEnabled": true,
  "ruleSchema": 1,
  "minimumEngine": 1,
  "maximumEngine": 1
}
```

目录顺序决定发布顺序。仅修复一条规则时，保留其他条目的顺序和默认开关。规则只描述数据，不能携带可执行脚本或扩大客户端权限。

## 本地验证

在仓库根目录运行。推荐使用 Python 3.10 或更新版本，完整测试还会用到 Node.js。若系统的 Python 命令是 `python3`，请将下面的 `python` 换成 `python3`。

**检查单条规则**　将最后一个参数换成自己的文件路径。草稿可以放在仓库外，无需登记到发布目录。工具只读本地文件，按发布工具的字段约束检查，不访问站点。

```sh
python -B tools/check_rule.py examples/html.json
python -B tools/check_rule.py examples/json.json
```

**检查整个目录**　规则进入 `rules/` 并登记到 `catalog.json` 后，再检查文件引用、重复名称、ID 和版本匹配。

```sh
python -B tools/build_release.py validate
```

成功时会打印 `VALID_RULES` 和目录中的规则数。失败时先检查报错中的文件与字段。例如 `search.parameters` 指向搜索参数，`Rule schema mismatch` 表示规则的 `schema` 与目录的 `ruleSchema` 不一致。

提交前运行与[自动校验](.github/workflows/validate.yml)相同的两组测试。

```sh
python -B -m unittest discover -s tests -v
node --test tests/renewal.test.cjs
```

这些检查可在本地完成，无需客户端源码或签名凭据。若能运行客户端，请再使用同一部作品复测搜索、打开目录和切集。未实测的步骤在提交说明中标明即可。

## 提交修改

从 `main` 建立分支，修改后向本仓库提交 Pull Request。写明受影响的来源、原有现象、改动依据和验证结果。新增来源或引用上游配置时，附上出处、可核对的版本和许可说明。

只提交规则、目录及确有必要的文档或测试。不要提交站点内容、用户数据、凭据、构建目录或签名产物。合并后由维护者核对客户端兼容性并另行发布。

### 同步首页列表

规则或目录改动提交后，在具有完整历史的 Git 仓库中运行以下命令。它按目录生成来源名、文件链接、版本和最后提交日期，只更新首页的表格区域。将 README 的差异一并提交，无需手工抄写第二份名单。

```sh
python -B tools/update_readme.py
python -B tools/update_readme.py --check
```

## 配置出处

本仓库自有部分适用 [MIT 许可](LICENSE)。以下记录便于核对配置来源及特殊行为，完整的在用名单以 [catalog.json](catalog.json) 为准。

- [moonci](rules/moonci.json)、[DM84](rules/DM84.json)、[sorani](rules/sorani.json) 保留 KazumiRules 配置输入的 [MIT 版权声明](notices/LICENSE.KazumiRules)。转换格式不改变这些配置的来源。
- [girigiri 愛動漫](rules/giri.json) 的接口与播放页配置参考 [KazumiRules 固定版本](https://github.com/Predidit/KazumiRules/blob/64ea35976c383a3a760eb23d744fcada076317ee/giriGiriLove.json)，适用同一份上游声明。当前取目录的第二条线路，取样时对应简体中文（`chs`）。缺少该位置时没有分集结果。
- [MXdm](rules/mxdm.json) 根据[站点](https://www.dcc3.com/)公开搜索表单、结果链接及分集列表编写。取样时，[短列表](https://www.dcc3.com/detail/20336/)和[长列表](https://www.dcc3.com/detail/2742/)使用相同的线路容器。
- [黑猫动漫](rules/heimao.json) 根据[站点](https://www.bmddm.com/)公开搜索表单、标题和分集链接编写，选择标有「播放Ⅱ」的链接。历史域名 `bmmdmm.com` 指向同一站点。
- [555电影](rules/k91.json) 根据[站点](https://555k91.com/)公开搜索表单、卡片播放链接和当前分集面板编写。默认线路由站点按作品选择，曾观察到「极速蓝光-b」和「极速蓝光-R」。
- 其他自有规则根据公开页面或接口行为编写，未复制其他客户端的实现。樱花（`native:yinhuadm`）曾因播放广告反馈撤下，旧签名批次保留当时的 MIT 规则。仍装有该来源的用户可在「来源管理」停用。
