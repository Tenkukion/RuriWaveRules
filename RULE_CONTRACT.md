# 播放规则字段与兼容性

[返回首页](README.md) · [贡献指南](CONTRIBUTING.md) · [发布维护手册](RENEWAL.md)

本页说明琉璃波播放规则库接受的 `NativeRule` 格式。第一次写规则，可以从[图文教程](examples/README.md)开始。实际配置见 [moonci 的 HTML 示例](rules/moonci.json)和 [sorani 的 JSON 示例](rules/sorani.json)。

## 先分清四种版本

| 要表达的变化 | 在哪里填写 | 例子 |
| --- | --- | --- |
| 同一来源的内容改了 | 规则文件的 `version`，用字符串 | `"1"` → `"2"` |
| 规则需要另一套字段 | 文件的 `schema` 与目录条目的 `ruleSchema`，用相同的整数 | 新增 `mediaReferer` 时两处都填 `2` |
| 哪些引擎可以读取 | 条目的 `minimumEngine` 和 `maximumEngine`，含两端 | 当前两代规则均使用引擎 `1` |
| 整批规则有一次新发布 | 签名清单的 `sequence` 和 `version` | 每次发布都增加序号，续期不改变单条规则版本 |

目录和发布清单本身的 `schema` 仍为 `1`。同一批次可混合两代规则。仅支持第一代的客户端会跳过第二代条目，即使引擎编号相同。旧版曾经能用的规则，也要验证升级后是否仍可用。

## 目录与身份

[catalog.json](catalog.json) 中的 `rules` 是发布名单，最多 256 条。每条记录用 `file` 指向 `rules/` 下的 JSON 文件，`defaultEnabled` 为布尔值。新增文件必须登记，撤下的 ID 记入 `retired`，不得同时在两处出现。

- `id` 在规则和目录中必须一致。以 `native:` 开头，后接 1 至 96 个小写英文字母、数字、点或短横线，首字符为字母或数字。
- `name` 是来源名称，忽略大小写后仍须唯一。更新已有来源时保留 ID 和名称。
- `version` 由 1 至 6 段十进制数组成，每段最多 9 位，用点分隔。比较时末尾补零，所以 `"1.0"` 和 `"1"` 相同。规则内容改变时要严格递增。发布构建传入前一份清单后才会比对历史版本和撤下记录。

## 从搜索到播放

### 请求范围

`baseUrl` 是解析相对地址的起点。`allowedOrigins` 列出 1 至 16 个不同的 HTTP 或 HTTPS 源，每个只写协议、主机和必要端口。基础地址、解析后的搜索地址及显式 `Referer` 必须在范围内。地址不得含凭据或片段标识。

`headers` 仅接受 `User-Agent`、`Accept`、`Accept-Language`、`Referer`。名称不区分大小写，不能重复。不要把个人会话信息写进规则。

### 搜索与目录

`search` 和 `catalog` 各自指定 `format` 和 `acquisition`。缺省时通过 HTTP 读取 HTML。两步可以使用不同格式，例如 [E-ACG](rules/eacg.json) 先读取 JSON 搜索结果，再处理 HTML 目录。

| 字段 | 用途 |
| --- | --- |
| `search.path`、`method` | 指定搜索地址及 `GET` 或表单 `POST`。使用浏览器获取时只支持 HTML，搜索必须用 `GET` |
| `search.parameters` | 最多 32 个参数。至少一个值完整等于 `{query}`，固定值不能带花括号 |
| `search.root`、`items` | 定位搜索结果所在区域，再逐条提取作品 |
| `catalog.root`、`roads`、`episodes` | 定位目录、每条线路和线路内的分集 |
| `title`、`reference` | 提取当前条目的标题和下一步要打开的地址 |
| `catalog.subject` | 提取作品标识，供播放页地址模板使用 |
| `resolver` | 选择播放页解析方式，支持 `browser`（默认）和 `embedded` |

HTML 用 CSS 选择器定位元素。`kind` 可用 `text`（包含子元素的文字）、`ownText`（当前元素自己的文字）或 `attribute`（还需指定属性名）。JSON 使用 `kind: "json"`，路径支持根节点 `$`、简单属性、数字下标和数组通配符，例如 `$.episodes[*]`。

使用 `template` 时必须包含 `{value}`。仅 `catalog.reference` 可以同时使用 `{subject}`，且需提供 `catalog.subject`。其他占位符或未配对的花括号会被拒绝。

### 特殊目录

| 场景 | 字段及约束 |
| --- | --- |
| HTML 分集列表需要分组 | `episodeGroups` 接受 1 至 32 个互不重复的选择器 |
| 网页里内嵌 JSON | `nextDataKeys` 接受 1 至 8 个不同的键名。每个以英文字母开头，后续可用字母、数字和下划线，总长不超过 64。见[稀饭 Next](rules/xifan-next.json) |
| JSON 里线路和分集各存成一串 | `delimited` 同时提供 `roadNames` 和 `roadEpisodes` 两个路径，不能与 `nextDataKeys` 并用。见 [girigiri 愛動漫](rules/giri.json) |

## 第二代规则

第一代禁止 `mediaReferer` 和 `catalog.roadSelector`。第二代至少声明其中一项。没有使用这两项的规则继续用第一代。

下面是一份可离线校验的完整示例，使用保留域名 `example.invalid`，不会提供实际播放。假设作品编号是 42，分集编号是 7，备用线路的代码是 `B_2`，相应的播放页路径为 `/show/42/play/7?source=B_2`。

```json
{
  "schema": 2,
  "id": "native:example",
  "name": "示例来源",
  "version": "1",
  "baseUrl": "https://example.invalid/",
  "allowedOrigins": ["https://example.invalid"],
  "search": {
    "format": "json",
    "method": "GET",
    "path": "/search",
    "parameters": {"q": "{query}"},
    "root": "$",
    "items": "$.items[*]",
    "title": {"kind": "json", "selector": "$.title"},
    "reference": {"kind": "json", "selector": "$.id", "template": "/show/{value}"}
  },
  "resolver": "browser",
  "mediaReferer": "pageOnly",
  "catalog": {
    "format": "json",
    "root": "$",
    "roads": "$.roads[*]",
    "episodes": "$.episodes[*]",
    "title": {"kind": "json", "selector": "$.title"},
    "subject": {"kind": "json", "selector": "$.id"},
    "reference": {"kind": "json", "selector": "$.id", "template": "/show/{subject}/play/{value}"},
    "roadSelector": {"parameter": "source", "lines": {"Main": "A-1", "Backup": "B_2"}}
  }
}
```

- `pageOnly` 仅为页面请求保留隐式 Referer，不能同时在 `headers` 指定 Referer。例如 [sorani](rules/sorani.json) 已显式设置小写的 `referer`，直接加上这项会触发 `Invalid media Referer policy`。先核对站点实际需要哪种行为，再选择其一。
- `roadSelector` 适用于 HTTPS、`browser` 解析和 JSON 目录，不能与 `delimited` 并用。作品与分集标识都从 JSON 提取。地址模板按示例分为四段，作品与分集标识分别位于第二、第四段。
- `parameter` 只接受 `source` 或 `line`。`lines` 将 1 至 32 个名称映射到各自唯一的代码。代码为 1 至 32 个英文字母、数字、下划线或短横线。客户端先读线路的 `code`，缺少时才按 `name` 匹配。还会检查正整数编号和作品页、目录、分集页是否对应同一作品。

## 兼容性检查

单条规则序列化后最多 64 KiB，整包最多 4 MiB，清单最多 160 KiB，签名封装最多 256 KiB。

部分客户端能理解下表字段，但[本仓库的发布工具](tools/build_release.py)目前会拒绝它们。旧客户端即使引擎编号相同，也可能因未知字段拒绝整批兼容更新。扩展格式前需要先能可靠地区分支持它的客户端。

| 字段 | 需要额外验证的行为 |
| --- | --- |
| `search.minIntervalMs` | 多个别名之间的搜索间隔与取消 |
| `catalog.roadLabels` | HTML 线路标签与各组分集的对应关系 |
| `mediaHeaders` | 页面与媒体请求头的独立作用范围 |
| `resolver=json` 与 `jsonMedia` | 使用媒体地址前的来源与权限检查 |

完成[本地验证](CONTRIBUTING.md#本地验证)后，维护者可在仓库根目录导出跨客户端测试样本。下面的命令会在仓库外新建文件，重复运行时请换一个未使用的文件名。

```sh
python -B tests/test_rule_contract.py --export ../rule-cases.json
```

样本含按目录排序的条目、规则正文、撤下的 ID，以及由单条规则独立改出的正反例。每个样本附有发布端判断、预期拒绝字段和客户端预期结果。用目标客户端的读取器复核 CSS、内容摘要和字段能力，再验证全新安装、从旧库存升级、本地编辑、停用、删除和更新中断后重试。旧客户端若依赖某份规则的精确内容，即使只改版本号也应检查兼容行为。
