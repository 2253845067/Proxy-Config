# Proxy-Config

个人代理客户端配置模板仓库。

五份配置共用同一套规则集（Repcz/Tool `X` 分支）和基本一致的策略组命名。DNS 与 QUIC 按各客户端能力分别配置，差异列在下面的[五端差异](#五端差异)表里。

本文件只放**跨端通用**的内容：目录、节点接入、端口、镜像、规则源与分流逻辑。各客户端的导入步骤、DNS / QUIC / 插件 / 分流细节见对应目录的 README。

## 目录结构

| 目录 | 说明 | 文档 |
| --- | --- | --- |
| `mihomo/` | Mihomo 配置模板（Sub-Store 远程模板，文件里不含节点） | [mihomo/README.md](mihomo/README.md) |
| `mihomo/mihomo.yaml` | 主配置（含 6 个常用地区组 + 4 个场景应用组） | ↑ |
| `mihomo/mihomo-lite.yaml` | 精简版配置（仅保留 `Proxy` / `Auto` / `CN`） | ↑ |
| `loon/` | Loon 配置文件（完整配置，可直接一键导入） | [loon/README.md](loon/README.md) |
| `loon/loon.lcf` | 主配置（含 6 地区组 + 4 场景应用组 + 透明代理 Wi-Fi 全直连） | ↑ |
| `loon/loon-lite.lcf` | 精简版配置（仅保留 `Proxy` / `Auto` / `CN` / `场景分流`） | ↑ |
| `surge/` | Surge 配置文件（本地入口按段引用远程核心） | [surge/README.md](surge/README.md) |
| `surge/surge.conf` | 主配置（含 6 地区组 + 4 场景应用组 + 隐藏 `场景-*` 全直连 + Tailscale） | ↑ |
| `surge/surge-lite.conf` | 精简版配置（仅保留 `Proxy` / `Auto` / `CN` / `场景分流` + Tailscale） | ↑ |
| `surge/local.conf` / `local-lite.conf` | Surge 本地入口模板（分别引用 `surge.conf` / `surge-lite.conf`，仅本机保存订阅与证书） | ↑ |
| `surge/install.html` | Surge 配置导入、本地入口复制与 47 个模块一键安装页 | ↑ |
| `egern/` | Egern 配置文件（完整配置，可直接一键导入） | [egern/README.md](egern/README.md) |
| `egern/egern.yaml` | 主配置（含 6 地区组 + 4 场景应用组 + 隐藏 `场景-*` 全直连） | ↑ |
| `egern/egern-lite.yaml` | 精简版配置（仅保留 `场景` / `Proxy` / `Auto` / `CN`） | ↑ |
| `singbox/` | sing-box 配置模板（完整配置，仅 reF1nd 分支核心可用） | [singbox/README.md](singbox/README.md) |
| `singbox/config.json` | 主配置（含 6 个常用地区组 + 4 个场景应用组） | ↑ |
| `singbox/config-lite.json` | 精简版配置（仅保留 `Proxy` / `Auto` / `CN`） | ↑ |
| `scripts/check.py` | 五端语法、规则清单、正则、策略闭环与防泄密一致性自检脚本 | — |
| `.github/workflows/check.yml` | GitHub Actions 自动校验工作流（每次推送 / PR 自动运行 `scripts/check.py`） | — |
| `.gitignore` | 忽略 `.DS_Store` 与本地 `.workbuddy/` 工作区数据 | — |
| `.gitattributes` | 统一按文本处理，提交时做 LF 归一化，避免 Windows 换行符把配置改成 CRLF | — |

## 通用说明

### 节点从哪里来

| 客户端 | 节点接入方式 | 你需要改的地方 |
| --- | --- | --- |
| Mihomo | 节点由 Sub-Store 输出时注入，模板本身不写 `proxies` / `proxy-providers` | 在 Sub-Store 里配订阅与脚本操作（见 [mihomo/README.md](mihomo/README.md)） |
| Loon | `AllNodes` 来自 Loon 内添加的订阅 | Loon 内添加机场订阅 |
| Egern | `机场订阅` 组的 `urls` | 把占位串换成真实订阅 URL（只需改这一处，`Proxy` 用 YAML 锚点复用） |
| Surge | `local.conf` 的 `policy-path` | 本地入口保存真实订阅 URL（只需改这一处，`Proxy` / `Auto` 用 `include-other-group` 复用） |
| sing-box | `providers[0].url` | 把占位串换成真实订阅 URL |

Egern、Surge 与 sing-box 仓库文件里写的是占位串（`这里填入你的机场订阅 URL` / `https://example.com/your-subscription`），**不替换就会一直加载失败**，这不是配置残缺。

### 端口与监听

| 客户端 | 监听 | 说明 |
| --- | --- | --- |
| Mihomo | `7890`（mixed）、`0.0.0.0:1053`（DNS） | `allow-lan: true` + `bind-address: "*"`，局域网内其他设备可用这两个端口，且没有认证 |
| sing-box | `0.0.0.0:7890`（mixed）、`127.0.0.1:9090`（面板）、TUN `172.19.0.1/30` | mixed 代理开放给局域网且无认证；与 Mihomo 抢同一个 7890，**同一台机器不要同时启用** |
| Egern | `3080`（http）、`3090`（socks） | 只监听本机，`allow_external_connections: false` |
| Loon | 无固定端口 | 走 Network Extension 隧道 |
| Surge | 无固定端口 | 走 Network Extension / Enhanced Mode 隧道；`allow-wifi-access = false`，不向局域网共享代理 |

### 下载镜像

五端引用的规则集、图标、面板都经第三方 GitHub 镜像：

- mihomo / Loon / Egern / Surge：`https://gh-proxy.com/https://raw.githubusercontent.com/...`
- sing-box：`https://ghfast.top/https://github.com/Repcz/Tool/raw/X/sing-box/Rules/*.srs`

镜像失效时整体替换即可（两种镜像的前缀形式相同，可以直接互换）：

```bash
grep -rl 'gh-proxy.com' mihomo loon egern surge | xargs sed -i 's#gh-proxy.com#ghfast.top#g'
```

Sub-Store 拉取模板这一步例外：优先用 GitHub 原始地址，`gh-proxy.com` 对某些路径会返回 403（备用写法见 [mihomo/README.md](mihomo/README.md)）。

### 公开仓库提醒

配置里不含任何节点、订阅链接或证书内容。`ca-p12` / `ca-passphrase` / `secret` 一律留空，由客户端自己管理，**不要把证书或订阅写进这个仓库**。

## 规则源与分流逻辑（五端通用）

> **规则来源**：规则集全部取自 [Repcz/Tool](https://github.com/Repcz/Tool)（分支 `X`）对应的 `mihomo/Rules`、`Loon/Rules`、`Egern/Rules`、`Surge/Rules`、`sing-box/Rules` 目录，经镜像中转引用，上游每天自动重建，本仓库只引用不镜像内容。mihomo / Loon / Egern / Surge 各 46 个，sing-box 45 个（上游没有 `ChinaASN.srs`，官方 sing-box 也不支持 ASN 匹配）。原先的 ACL4SSR 大列表（`BanEasyList` 4.1 万条 + `BanEasyPrivacy` 4 万条 + 其余三项，合计约 8.7 万条）已整体下线，换成 `Reject`（6200 条精选）+ `Ads_AWAvenue`（国内 App 净化），内存占用与启动解析量大幅下降。
>
> 规则集**同源**，但本地补充规则**不完全相同**，看分流结果时不要只看规则集：Loon 额外强制两条业务域名直连（`report-online.sh.wxgateway.com`、`diancan.xibeilangsaoma.com`），天气域名方面，`weather.apple.com → CN` 已在 `[Rule]` 里写死，与其他四端一致；只有 `weather-analytics-events.apple.com` **有意不写** CN——它交给 WeatherKit 插件做 REJECT-DROP，本地补 `DOMAIN-SUFFIX,CN` 会盖掉插件处理，不要补。Surge 的天气域名补丁与 mihomo / Egern / sing-box 对齐。
>
> **IP 检测站纠正**：上游 `ChinaDomain` 把 `ipify.org`（以及 `whatismyip.com`、`ipip.net`）判成了国内，导致 `api.ipify.org` 命中 `ChinaDomain → CN → DIRECT` 后连接被拒（OpenClash 日志里上百条 `dial CN (match RuleSet/ChinaDomain) --> api.ipify.org:443 ... connection refused`）。五端均在 `ChinaDomain` **之前**加了一条 `DOMAIN-SUFFIX,ipify.org` 改判到海外策略（mihomo `Proxy`、Surge / Loon `场景分流`、Egern `场景`、sing-box `Proxy`），mihomo / Egern / sing-box 的 DNS 分流也同步把它改回境外 DoH。上游哪天修正了这条误判，这几行删掉即可。
>
> **国内判定**：五端统一采用「**域名规则前置、CN IP 规则后置**」顺序，避免海外域名在命中代理域名规则前被提前触发 DNS 解析或误走国内。mihomo / Egern / Surge 为四层——`ChinaDomain`（1.3 万条域名）→ 全部海外域名规则之后再以 `ChinaASN`（5076 条运营商 ASN）→ `ChinaIP`（CIDR 列表）→ `GEOIP,CN` 兜底（前置的 `Lan` 均带 `no-resolve` / `no_resolve: true`，只有域名表全未命中的流量才在末尾解析一次做 IP 兜底）；Surge 的 `IP-ASN` 用客户端自带的 GeoLite2 ASN 库（随 App 更新，配置里无法更换）。Loon 为三层（`ChinaDomain` → `[Remote Rule]` 末尾的 `ChinaASN` → `ChinaIP`），故意不在本地 `[Rule]` 写 `GEOIP,CN`，以免本地规则优先级高于 `[Remote Rule]` 导致纯 IP 流量绕过远程广告拦截。sing-box 为三层（`ChinaDomain` → `resolve` → `ChinaIP` → 末条 `final: Proxy`），没有 ASN 和 GEOIP 兜底。
>
> **规则格式**：mihomo 用文本 `classical` 列表（`behavior: classical` + `format: text`），不依赖 mrs 格式，旧内核也能跑；Loon / Surge 是文本 list；Egern 是 yaml 规则集；sing-box 是编译后的 `.srs` 二进制。

### 五端差异

| 项目 | Mihomo | Loon | Egern | Surge | sing-box |
| --- | --- | --- | --- | --- | --- |
| 策略组 | `Proxy` / `Auto` / `CN` + 6 地区组 + 4 场景应用组 | 同 + `场景分流` & 4 个 `场景-*`（透明代理 Wi-Fi 全直连） | 同 + `场景` & 4 个隐藏 `场景-*`（+ 隐藏 `机场订阅`） | 同 + `场景分流` & 4 个隐藏 `场景-*`（+ `local.conf` `机场订阅`） | `Proxy` / `Auto` / `CN` + 6 地区组 + 4 场景应用组 |
| 广告拦截 | `REJECT-DROP` | `REJECT` | `REJECT-DROP` | `REJECT` + `pre-matching`（DNS / SYN 阶段即拒，命中风暴时自动升级 `REJECT-DROP`） | `action: reject` |
| QUIC 拦截 | 规则 `AND,((NETWORK,udp),(DST-PORT,443))` | 规则 `AND,((PROTOCOL,UDP),(DEST-PORT,443))` | `block_quic: true` 开关（不是规则） | `block-quic = all` 开关（不是规则；拦截所有 UDP/443） | 规则 `{"network":"udp","port":443}` |
| 国内判定 | 四层（IP 兜底后置） | 三层（远程末尾 `ChinaASN` / `ChinaIP`） | 四层（IP 兜底后置） | 四层（IP 兜底后置；ASN 库随 App 更新） | 三层（无 ASN） |
| `CN` 组可选项 | `DIRECT` / `Proxy` / `REJECT` | 同 | 同 | 同 | `direct` / `Proxy` |
| 规则格式 | classical text | text | yaml | text | srs |

各端的实现细节（DNS 方案、求值顺序、插件、场景分流等）见对应目录的 README。

## 各端文档索引

| 客户端 | 文档 | 一句话定位 |
| --- | --- | --- |
| Mihomo | [mihomo/README.md](mihomo/README.md) | Sub-Store 模板，`fake-ip` + 分流 DNS，最灵活 |
| Loon | [loon/README.md](loon/README.md) | 完整配置 + 46 个插件，APNs / 天气 / 去广告重点 |
| Surge | [surge/README.md](surge/README.md) | 完整配置，`pre-matching` 拦截，iOS / Mac 共用 |
| Egern | [egern/README.md](egern/README.md) | 完整配置 + 16 个模块，场景（SSID）分流 |
| sing-box | [singbox/README.md](singbox/README.md) | reF1nd 核心专属，Provider + 并发 DNS |

## 改动后自检

改完配置先跑一遍仓库自带的一致性与语法校验脚本（零第三方依赖；每次 push / PR 也会由 GitHub Actions `.github/workflows/check.yml` 自动执行）：

```bash
python3 scripts/check.py
```

也可以单独运行内核级校验：

```text
mihomo -t -f mihomo/mihomo.yaml
sing-box check -c singbox/config.json
```

Loon / Egern / Surge 没有本地官方校验器，`scripts/check.py` 会核对规则集数量（46 / 46 / 46 / 46 / 45）、节点过滤正则一致性、策略引用闭环、透明代理 Wi-Fi（`YUQI` / `Softbank Air6 CPE_5G`）直连与 DNS 覆盖以及防泄密检查；导入客户端后仍在 [配置] 页确认无红色报错即可。

相关参考：

- [sing-box_reF1nd 核心仓库](https://github.com/reF1nd/sing-box)
- [resolve.route_only 特性说明与配置示例](https://gist.github.com/CHIZI-0618/35f59df7b17bf66ea988d775aaf76152)
- [Repcz/Tool 规则集仓库](https://github.com/Repcz/Tool)
