# 写出第一条播放规则

[返回首页](../README.md) · [网页模板](html.json) · [接口模板](json.json) · [完整字段说明](../RULE_CONTRACT.md)

假设我们要搜索《星灯》，从搜索列表进入作品页，再选第一条线路的第 2 集。下面用两份虚构的响应演示同一个过程。两个模板都使用保留域名 `example.invalid`，可以离线检查格式，不会提供真实视频。

```mermaid
flowchart LR
    A["输入 星灯"] --> B["搜索结果"]
    B -->|"选中作品"| C["作品 42"]
    C --> D["线路 1"]
    C --> E["线路 2"]
    D --> F["第 1 集"]
    D --> G["第 2 集"]
    G --> H["播放页 /play/42/2"]
```

## 1. 选一个起点

先看站点返回的数据。搜索结果写在 HTML 标签中时，复制 [html.json](html.json)。若接口直接返回结构化的 JSON，复制 [json.json](json.json)。同一站点的搜索和目录可以各用一种格式。

在仓库根目录用 Python 3.10 或更新版本运行下面两条命令，先确认原始模板都能通过。把准备修改的那份另存为 `draft.json` 放在仓库根目录，练习期间不用修改 `catalog.json`。

```sh
python -B tools/check_rule.py examples/html.json
python -B tools/check_rule.py examples/json.json
```

## 2. 把搜索词送到正确的位置

两个模板都将关键词填入 `search.parameters` 的 `q`。搜索「星灯」时，请求的路径可读作 `/search?q=星灯`。若站点用 `wd` 接收关键词，只把参数名 `q` 改成 `wd`，保留完整的 `"{query}"`。

换成实际站点时，同时核对 `baseUrl` 和 `allowedOrigins`。例如搜索接口使用不同的子域名，需要单独声明这个源。不要把个人 Cookie 或登录信息写进规则。

## 3. 从每条搜索结果取出片名和链接

**网页返回的内容**

```html
<main>
  <a class="show" href="/show/42">星灯</a>
</main>
```

**接口返回的内容**

```json
{"items": [{"title": "星灯", "url": "/show/42"}]}
```

| 想取到什么 | 网页模板 | 接口模板 |
| --- | --- | --- |
| 搜索范围 `root` | `main` | `$` 表示整个文档 |
| 每部作品 `items` | `a.show` | `$.items[*]` |
| 片名 `title` | 读取当前链接的文字 | 读取 `$.title` |
| 详情页 `reference` | 读取当前链接的 `href` 属性 | 读取 `$.url` |

网页模板的 `selector` 为空字符串时，直接从当前选中的元素取值。两份规则在这里都应得到「星灯」和 `/show/42`。

## 4. 先选线路，再找分集

打开 `/show/42` 后，假设第 1 条线路有两集，第 2 条线路只有一集。

```html
<main>
  <div class="line">
    <a class="episode" href="/play/42/1">第 1 集</a>
    <a class="episode" href="/play/42/2">第 2 集</a>
  </div>
  <div class="line">
    <a class="episode" href="/backup/42/1">第 1 集</a>
  </div>
</main>
```

```json
{
  "lines": [
    {"episodes": [
      {"title": "第 1 集", "url": "/play/42/1"},
      {"title": "第 2 集", "url": "/play/42/2"}
    ]},
    {"episodes": [
      {"title": "第 1 集", "url": "/backup/42/1"}
    ]}
  ]
}
```

网页模板用 `.line` 找出每条线路，再在各自的范围内查找 `a.episode`。接口模板依次使用 `$.lines[*]` 和 `$.episodes[*]`。若提取结果只有一组、里面却有两个「第 1 集」，先检查 `catalog.roads` 有没有把两个线路容器合在一起。

选择第 1 条线路的第 2 集，预期得到 `/play/42/2`。这是单集播放页的路径。能否解析出媒体并实际播放，仍需使用客户端验证。

## 5. 亲手修一次报错

在 `draft.json` 的 `search.parameters` 中将 `"{query}"` 临时替换为 `"星灯"`，然后运行下面的命令。

```sh
python -B tools/check_rule.py draft.json
```

工具会指出 `search.parameters` 缺少完整的 `{query}`。改回后再检查一次，预期看到「格式通过」。工具检查的是文件结构和允许的字段组合，不会发起网络请求，也不会实际执行选择器。

准备提交真实来源时，先使用独立的 ID 与名称，核实站点允许的使用方式并记录配置出处。再按[贡献指南](../CONTRIBUTING.md#新增或撤下来源)登记到目录。示例文件和本地草稿不随规则包发布。
