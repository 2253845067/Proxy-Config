# Surge

[← 返回总览](../README.md) · 主配置：`surge.conf`（入口 `local.conf`） · 精简版：`surge-lite.conf`（入口 `local-lite.conf`）

Surge 配置由本地 `local.conf` 作为入口，按段引用本文件中的远程核心。主配置包含 6 个常用地区组与 4 个场景应用组，并通过隐藏的 `场景-*` `subnet` 组保证连上 `YUQI` / `Softbank Air6 CPE_5G` 透明代理路由器时所有海外流量统一直连（交给路由器分流，避免双重代理）；如需精简版，可在安装页展开「精简版入口」直接导入 `surge-lite.conf` 并复制 `local-lite.conf`。本文覆盖配置创建、DNS 限制、APNs、测速、广告拦截、规则求值顺序等 Surge 特有细节。

**安装页：[打开 Surge 安装页](https://2253845067.github.io/Proxy-Config/surge/install.html)**（配置导入、`local.conf` 复制和模块安装都在这里）。

## 使用方法

1. 先通过 URL 导入远程 `surge.conf`。安装页「配置」区提供镜像和 GitHub 直连入口：

```text
https://gh-proxy.com/https://raw.githubusercontent.com/2253845067/Proxy-Config/main/surge/surge.conf
```

镜像不可用时可改用 GitHub Raw：

```text
https://raw.githubusercontent.com/2253845067/Proxy-Config/main/surge/surge.conf
```

2. 在 Surge 中自己创建一个本地配置，然后打开安装页，复制「配置」区展示的 `local.conf` 全文并粘贴进去。`local.conf` 不能通过链接导入，否则会成为远程配置。
3. `local.conf` 通过 `#!include surge.conf` 按段引用刚导入的核心。请让 Surge 配置文件列表中的核心文件名为 `surge.conf`，名称不同时同步修改所有 include 行。`local.conf` 必须作为本地配置创建并粘贴内容，不能通过 URL 导入，否则会变成远程配置。
4. 将本地配置中 `机场订阅` 的占位串替换为真实订阅 URL，再按需在 `[MITM]` 填入本机证书。此后更新 `surge.conf`，本地订阅和证书仍留在本地配置。
5. 更新外部资源，确认 `Proxy` / `Auto` 里能看到节点。若你更习惯在 Surge 里单独添加外部资源 / 订阅，也可以不改 `policy-path`，`include-all-proxies=true` 会把这些手动添加的节点一并收进来。组内没有节点时 Surge 可能将组回落成 `DIRECT`（日志里显示 `SUBSTITUTE`），表现为全部直连。
6. `场景分流` 及 4 个隐藏的 `场景-*` 组（`subnet` 组，分别对应 `🤖 AI` / `🎬 流媒体` / `🎮 游戏下载` / `💰 金融风控`）均已将 `SSID:YUQI` 与 `"SSID:Softbank Air6 CPE_5G"` 设为直连（含空格的 SSID 须用双引号包裹整个 `SSID:...` 表达式），确保连上这两个透明代理 Wi-Fi 时全部交给路由器处理、不会双重代理。若要继续追加其他路由器，同步把这 5 行的 `SSID:WiFi2` 改为实际 SSID（或改用 `ROUTER:` / `BSSID:` 防同名热点误判），并在 `[SSID Setting]` 里取消对应模板行的注释、填入路由器 IP。
7. 开启 Surge（iOS 用 VPN / 增强模式，Mac 用增强模式或接管系统代理），并在 [工具] 里更新一次规则集与 GeoIP 数据库。

## DNS

**防泄漏**：主解析使用 IP 形式的国内 DoH（`223.5.5.5` / `1.12.12.12` / `223.6.6.6`），无需明文 bootstrap；同时显式配置 `dns-server = 223.5.5.5, 119.29.29.29`（按 Surge 手册，配置加密 DNS 后 `dns-server` 仅用于连通性测试与加密 DNS 失败兜底），避免省略该项时隐式回落到系统（运营商）DNS；并用 `hijack-dns = *:53` 把应用自己发起的明文 DNS 查询交给 Surge。

`encrypted-dns-follow-outbound-mode = false`，因为这三条 DoH 国内可直连，不必再经 `Proxy`，也可避免和节点解析形成循环依赖（代价是 `PROTOCOL,DOH` / `DOQ` 这类规则不会生效，加密 DNS 查询根本不进规则系统）。

连上透明代理路由器时例外：`[SSID Setting]` 里 `SSID:YUQI dns-server=192.168.77.1,encrypted-dns-server=off` 与 `"SSID:Softbank Air6 CPE_5G" dns-server=192.168.11.1,encrypted-dns-server=off` 会把对应网络的 DNS 交给各自路由器，路由器的 DNS 分流 / 广告拦截才会生效；全局已配加密 DNS，所以 `encrypted-dns-server=off` 必须显式写，否则切不回传统 DNS。

**DNS 限制**（相对 mihomo）：Surge 没有 `nameserver-policy`，不能把海外域名的 DoH 经 `Proxy` 出境，因此这里采用和 Loon 相同的思路——全程走国内加密 DNS，而不是 mihomo 那套「国内走 223.5.5.5、海外走 1.1.1.1#Proxy」。

真要给个别域名换解析器，Surge 的出口是 `[Host]` 的 `server:` 映射，例如 `example.com = server:https://1.1.1.1/dns-query`（只对写死的域名生效，不是按规则分流）。

另外 Surge 不是 mihomo 那种可精细控制的 fake-ip 模式，只用 `always-real-ip` 保证局域网 / Apple 等域名拿到真实 IP；`read-etc-hosts = false`，本机 hosts 不会改解析结果。

## Tailscale

配置里带了一个 Tailscale 节点（`hostname = Proxy-Tool`）：策略行在 `surge.conf` 的 `[Proxy]`，授权段 `[Tailscale tailscale]` 紧随其后。必须两段式本地声明（Sub-Store 没有 Surge 的 tailscale 解析 / 输出，只有 Loon 的），托管订阅塞不进来。

要求 Surge iOS 5.20.0+ / Mac 6.7.0+；交互式登录与自动 MagicDNS 路由要 iOS 5.21.0+ / Mac 6.8.0+。早于后者时只能用 `auth-key`，且没有自动路由，套用下面的手写规则。

**登录（二选一）**

- 交互登录：Surge → 策略 → 选中 `Tailscale` → 策略编辑器里点登录，浏览器授权后 Surge 会写成 `interactive-login = true`。此时删掉 `auth-key` 那行，两者互斥。登录状态按段名保存，改段名要重新登录。
- `auth-key`：填 `tskey-auth-…`（建议一次性、短期、预授权、带 tag）。**这是密钥，不要提交到仓库**；需要交互批准的 key 走 `auth-key` 注册会失败，只能交互登录。Surge 按 key 的哈希存本机身份，换 key 等于换节点。

**会自动下发什么**：`auto-add-magic-dns-rule = true` 时，MagicDNS 后缀、每个可见 peer 的 100.x 地址、本机自己的 tailnet 地址都会自动路由到该策略，不用写规则。**子网路由、出口节点不会自动下发**，要自己写：

```ini
IP-CIDR,192.168.1.0/24,Tailscale-1,no-resolve    # 已在 [Rule] 第 2 段写好（连上 QWRT_AX6600 / QWRT_AX6600_5G 时本地 DIRECT，其余走 Tailscale）
IP-CIDR,192.168.11.0/24,Tailscale-11,no-resolve  # 已在 [Rule] 第 2 段写好（连上 Softbank Air6 CPE_5G / 192.168.11.1 时本地 DIRECT，其余走 Tailscale）
exit-node = auto                                 # 可选：tailnet 里恰好一个可用出口节点时
```

子网规则**必须排在 `Lan.list`（内含 `IP-CIDR,192.168.0.0/16`）之前**，否则访问 `192.168.1.x` / `192.168.11.x` 时会被私有网络段判成 DIRECT（见下面的「规则求值顺序」）；同时借助两个隐藏 `subnet` 组（`Tailscale-1`、`Tailscale-11`），人就在对应局域网内时自动走本地 `DIRECT`，不经 Tailscale 回环。

**DNS**：`[Host]` 里的 `ts.net = server:100.100.100.100` 只是兜底，让 MagicDNS 名字不会掉进国内 DoH 解析失败；策略自己下发的解析器与 `*.ts.net` 规则优先。子网设备（不在 MagicDNS 里）的局域网名字用 `[Host]` 映射，如 `nas.lan = 192.168.1.10`，解出来的 192.168.1.x 交给上面的 IP 规则。

**注意**：这是应用层出站策略，不接管系统全局路由，也不替代系统 Tailscale 客户端；`underlying-proxy` 一旦指向代理，peer 流量就只走 DERP 中继（延迟更高）；`allow-peer-access` / `advertise-*` 是让别的节点反向连本机，iOS 端要 6.0.0+。

## 本地配置 local.conf

`surge.conf` 通过 URL 导入 Surge 后作为远程核心配置，`local.conf` 是本地主配置。后者用相对路径 `#!include surge.conf` 引用核心，在 `[Proxy Group]` 追加仅本机保存的订阅，并在本地 `[MITM]` 保存证书字段：

| 段 | surge.conf 里的写法 | local.conf 里存什么 |
|---|---|---|
| `[General]`、`[SSID Setting]`、`[Host]`、`[Proxy]`、`[Tailscale tailscale]`、`[Proxy Group]`、`[Rule]` | `#!include surge.conf` | 对应段来自远程核心 |
| `[Proxy Group]` | include 后补充本地组 | `机场订阅` 的真实 URL |
| `[MITM]` | 不需要 include | `ca-p12` / `ca-passphrase` 等本地证书字段 |

这样本地入口始终保留订阅 URL 与证书，更新远程托管的 `surge.conf` 后，本地配置继续读取更新后的核心。远程核心不应再反向 include `local.conf`，否则会形成循环引用。

Tailscale 策略行与 `[Tailscale tailscale]` 段仍来自远程核心；登录状态由 Surge 保存在本机。

注意：

- `#!include surge.conf` 是本地文件引用。若 Surge 中核心配置使用了其他名称，所有 include 行都要同步改名。
- 远程核心不要引用本地文件，确保引用关系只有 `local.conf` → `surge.conf`。
- 更新远程核心后，重新加载 `local.conf` 并检查配置状态和 `Proxy` / `Auto` 节点。
- 不要把真实订阅 URL、auth key、证书提交到仓库。

## 其他关键项

`udp-policy-not-supported-behaviour = reject`（节点不支持 UDP 时直接拒绝，而不是回落到直连）、`allow-wifi-access = false`（不向局域网共享代理）、`ipv6 = true` + `ipv6-vif = auto`（开启 IPv6 并按当前网络环境自动启用 IPv6 虚拟接口；真机验证 2026-12-25：5G 蜂窝下关闭 `ipv6` 或设 `ipv6-vif = disabled` 会导致 Antigravity iOS 原生 App 的跨网 WebRTC 建连一直卡在 `Connecting...`，仅双开后正常）。

局域网流量由 `skip-proxy` 与 `[Rule]` 的私网规则兜住，`skip-proxy` 已包含 IPv6 的 `fc00::/7` / `fe80::/10`，防止开启 IPv6 后局域网 IPv6 设备（NAS、打印机、路由器管理页）被拽进隧道。

`include-all-networks` 与 `include-apns` 默认关闭（原因见下文 APNs 段）；`include-local-networks` 同样保持默认关闭，因此不会额外把发往局域网的请求纳入 Surge VIF。

## APNs 推送

iOS 配置默认 `include-all-networks = false` 与 `include-apns = false`，Surge VIF 不接管 APNs，推送直连 Apple。

原因是真机验证（2026-12-24，iOS 27 / watchOS 27）：`include-all-networks = true` 会掐断 Apple Watch 蓝牙借网，手表天气等系统服务在蜂窝下刷不出数据；官方亦提示它可能影响 AirDrop、Xcode 调试和 USB Dashboard。Mac 会忽略这两个 iOS 选项。

代价是 APNs 不走代理，TG 等 App 的推送在直连 APNs 劣化的网络下可能延迟。若更看重推送，把两项改回 `true`（APNs 接管要求两者同开），并接受手表借网受限。APNs 域名规则走 `场景分流`、优先于 `AppleCN`，默认关闭接管时在 iOS 上基本休眠，Mac 上照常生效，故保留不删；已知 IPv4 / IPv6 网段放在 IP 兜底区，避免过早触发 DNS。

## 测速与通知

`proxy-test-url` 用 `http://cp.cloudflare.com/generate_204`，不用 gstatic——测速 URL 不通会把好节点判成不可用、被 `Auto` 直接跳过，而 Cloudflare 的 204 端点可达性最好（国内也能直连）。

`internet-test-url` 仍用国内 hicloud，因为 DIRECT 策略的测速必须国内可达。

`Auto` 另加了 `no-alert=true`：最优节点变化时不再逐条推送通知，组本身照常自动切换；想恢复通知删掉这一项即可。

## 广告拦截

用 `REJECT` + `pre-matching`，在 DNS 与 TCP SYN 阶段就拒掉，不必等连接建好再拒。`REJECT` 自带频率保护（同一域名 30 秒内被拒 50 次后自动升级为 `REJECT-DROP`），既快速失败又不怕重试风暴。

**不要改成 `REJECT-DROP`**：它在 DNS 阶段会丢弃查询不回包，应用只能等超时，反而更慢；也不要用 `REJECT-NO-DROP` 当"静默丢弃"——它的语义是"照常拒绝、但不自动升级"，与 mihomo 的 `REJECT-DROP` 并不等价。

## QUIC

用 `[General]` 的 `block-quic = all` 拦截所有 UDP/443，让浏览器和应用回落 TCP，与 Mihomo、Loon、Egern、sing-box 的全局拦截保持一致。需要 HTTP/3 时改成 `always-allow`。

## 规则求值顺序

`Reject` / `Ads`（`pre-matching`）→ `IP-CIDR,192.168.1.0/24,Tailscale-1` & `IP-CIDR,192.168.11.0/24,Tailscale-11` → 私有网络（`Lan.list` 带 `no-resolve`）→（`PROTOCOL,STUN,REJECT` 默认注释）→ CN 域名段 → Proxy 域名段 → CN IP 兜底（`ChinaASN` / `ChinaIP` / `GEOIP`，**不带** `no-resolve`）→ `FINAL`。

- **不要**去掉 `Lan.list` 的 `no-resolve`：它内部有 8 条 `IP-CIDR`，去掉后每个域名请求求值到那里都会先做一次真实 DNS 解析。
- **也不要**把 CN IP 三层挪到 Proxy 域名段之前：那等于又变回"每个请求都要解析"，而且会把域名表判定该走代理的流量抢成直连。
- **Tailscale 子网规则必须排在 `Lan.list` 之前**：其中 `IP-CIDR,192.168.0.0/16` 会先把 192.168.1.x 判为 DIRECT；同理不要将子网规则放在 `Direct.list` 或显式私网规则之后。仅使用 `/24` 是为了不影响本地 `192.168.77.x` 路由器网段。MagicDNS 与子网路由是两回事：MagicDNS/peer 地址由策略自动路由，子网路由需显式写规则；出口节点也不会由这条规则配置。
- `PROTOCOL,STUN,REJECT` 默认注释：实测在蜂窝等跨网场景下会拦截 `stun.l.google.com:19302` 及基于 STUN 格式的 TURN 握手，导致 Antigravity Remote Control 等 WebRTC 连接卡在 `Connecting...`。注释后海外 STUN/TURN 随域名 / `FINAL` 走 `场景分流`（配合 `udp-policy-not-supported-behaviour = reject` 不会回落直连暴露真实 IP），国内 STUN 走 `CN` 直连；若需极致防 WebRTC 暴露且不用跨网 WebRTC / 通话，可自行取消注释。

## iOS / Mac 共用一份

`read-etc-hosts` 只在 Mac 生效，`allow-wifi-access` / `all-hybrid` 只在 iOS 生效，另一端会直接忽略、不会报错，所以不要为了"两端通用"删掉它们。`icon-url` 需要 Surge Mac 6.5.0+，旧版本只是不显示图标。

**规则集刷新**：当前 46 个外部规则集使用 Surge 默认 `update-interval`（86400 秒，即 24 小时），与 Repcz/Tool 每日重建节奏一致。Surge 会缓存已下载版本，单次更新失败通常继续使用缓存；首次导入或清空缓存后，应在「工具」确认 46 个规则集均下载成功。

## GeoIP / ASN

`GEOIP,CN` 使用 `geoip-maxmind-url` 指向的 Loyalsoldier 国家库（经 `gh-proxy.com` 中转）。

`ChinaASN`（`IP-ASN`）用的是 Surge **自带**的 GeoLite2 ASN 库，只随 App 更新，配置里没有像 Egern `asn_db_url` 那样的更换入口——这是 Surge 的能力边界，不是漏配。库过旧时部分国内 IP 可能被误走代理，优先升级 Surge。

## 本配置不含模块 / MITM 证书

没有移植 Loon 插件或 Egern 模块，`[Proxy]`、证书相关字段都是空的。需要去广告脚本或 MITM 时，在客户端自行添加模块（对应关系见下面的[模块对照表](#模块对照表loon-插件--surge-模块)），不要把 `ca-p12` / 订阅写回这个仓库。

## 模块对照表（Loon 插件 → Surge 模块）

本配置本身**不含模块**。下面这张表是把 `loon/loon.lcf` 里启用的插件逐个对上 Surge 模块的结果——这些 Loon 插件绝大部分来自 [kelee.one](https://kelee.one)，而 [surge.qingr.moe](https://surge.qingr.moe)（[LoonKissSurge](https://github.com/QingRex/LoonKissSurge) 项目）做的就是把这套 Loon 插件批量转成 Surge 模块，所以 42 个启用插件里有 40 个能一一对应。

有 5 行不是 LoonKissSurge 的转换结果，需要单独说明：**天气**那两条直接引用上游 [NSRingo/WeatherKit](https://github.com/NSRingo/WeatherKit) 的官方模块（LoonKissSurge 里的转换版是半年前的快照，版本旧、参数也少），**YouTube** 那两条换成上游原生 sgmodule 和它衍生出来的 Maasea 原版（转换版功能不全）。这两组各自都是「二选一」，不能全装，详见表格后的[天气模块](#天气模块不走-loonkisssurge用上游官方地址)与 [YouTube 模块](#youtube-模块gholts-与-maasea-二选一)小节。

这张表只作索引：模块名用来对照 Loon 插件，实际安装全部在上面那个页面里。「对应 Loon 插件」列写的是 `loon/loon.lcf` 里的原始文件名，方便逐条核对。

**安装顺序**：先装表格最上面两条标了「前置依赖」的模块，再装其他的。缺了它们，后面那些去广告模块可能整体不生效。

**装模块请用这个页面：[2253845067.github.io/Proxy-Config/surge/install.html](https://2253845067.github.io/Proxy-Config/surge/install.html)**（源码 `surge/install.html`）。它是真 HTML，47 个模块和 `surge.conf` 的镜像 / 直连导入做成了可点卡片，`local.conf` 则直接展示可复制的全文；页面带搜索框、前置依赖标红、备选单独分组，点卡片可唤起 Surge 安装。

之所以不用下面这张表直接点：`surge://` 不是 http(s) 协议，**Markdown 渲染器会按协议白名单把这种链接整个丢掉**（GitHub 实测会把 `[x](surge://…)` 渲染成纯文本 `<p>x</p>`，连 `<a>` 都不生成），微信 / GitHub App 的内嵌浏览器也会拦这类跳转。所以**表格里不再放任何 `surge://` 链接**，只留模块名和 Loon 插件名作索引；要装就去那个页面点。

| 分类 | 模块 | 对应 Loon 插件 | 备注 |
| --- | --- | --- | --- |
| 系统基础 | 拦截HTTPDNS | `Block_HTTPDNS` | 前置依赖 |
| 系统基础 | 广告平台拦截器 | `BlockAdvertisers` | 前置依赖 |
| 系统基础 | DNS防泄露 | `Prevent_DNS_Leaks` | ⚠️ 转换后为**空模块**，装了不生效，见下方说明 |
| 系统基础 | 快捷搜索 | `QuickSearch` |  |
| 系统基础 | BoxJs | `BoxJs` |  |
| 系统基础 | Sub-Store | `Sub-Store` |  |
| 系统基础 | Script Hub | `Script-Hub` |  |
| Apple | iRingo WeatherKit（Rewrite） | `iRingo.WeatherKit.Rewrite` | **当前用这个**；纯 URL 重写，不需要 token |
| Apple | iRingo WeatherKit（脚本版） | `iRingo.WeatherKit` | 备选；可接彩云 / 和风 / WAQI，需要 token |
| 微信 | 微信小程序去广告 | `WexinMiniPrograms_Remove_ads` |  |
| 微信 | 微信公众号去广告 | `Weixin_Official_Accounts_remove_ads` |  |
| 微信 | 微信外部链接解锁 | `Weixin_external_links_unlock` |  |
| 社交 | 小红书去广告 | `RedPaper_remove_ads` |  |
| 社交 | Soul 去广告 | `Soul_remove_ads` |  |
| 社交 | 贴吧去广告 | `Tieba_remove_ads` |  |
| 社交 | 酷安去广告 | `CoolApk_remove_ads` |  |
| 电商生活 | 淘宝去广告 | `Taobao_remove_ads` |  |
| 电商生活 | 拼多多去广告 | `PinDuoDuo_remove_ads` |  |
| 电商生活 | 京东去广告 | `JD_remove_ads` |  |
| 电商生活 | 京东外卖去广告 | `JDWaimai_remove_ads` |  |
| 电商生活 | 京东比价 | `JD_Price` |  |
| 电商生活 | 闲鱼去广告 | `FleaMarket_remove_ads` |  |
| 电商生活 | 什么值得买去广告 | `smzdm_remove_ads` |  |
| 电商生活 | 菜鸟去广告 | `Cainiao_remove_ads` |  |
| 出行 | 高德地图去广告 | `Amap_remove_ads` |  |
| 出行 | 滴滴出行去广告 | `DiDi_remove_ads` |  |
| 出行 | 航旅纵横去广告 | `Umetrip_remove_ads` |  |
| 出行 | 12306 去广告 | `12306_remove_ads` |  |
| 影音 | 网易云音乐去广告 | `NeteaseCloudMusic_remove_ads` |  |
| 影音 | 汽水音乐去广告 | `SodaMusic_remove_ads` |  |
| 影音 | 哔哩哔哩去广告 | `Bilibili_remove_ads` |  |
| 影音 | YouTube Enhance（gholts） | `YouTube_remove_ads` | **当前用这个**；去广告 + 后台/PiP/4x/自动高清，**仅 iOS** |
| 影音 | Youtube (Music) Enhance（Maasea） | `YouTube_remove_ads` | 备选；iOS / Mac 都能跑，开销更轻，与上面二选一 |
| 影音 | YouTube 双字幕 | `YouTubeSubtitlesTranslation` |  |
| 阅读 | 书旗小说去广告 | `ShuQiCenterReader_remove_ads` |  |
| 阅读 | 七猫小说去广告 | `SevenCat_remove_ads` |  |
| 阅读 | 得间小说去广告 | `iReaderDejian_remove_ads` |  |
| 阅读 | 番茄小说去广告 | `fanqie.plugin` | 非同一第三方版本 |
| 网盘浏览器 | 百度网盘去广告 | `BaiduNetDisk_remove_ads` |  |
| 网盘浏览器 | 123 云盘去广告 | `123NetWorkDisk_remove_ads` |  |
| 网盘浏览器 | 中国移动云盘去广告 | `mobileClouds_remove_ads` |  |
| 网盘浏览器 | 夸克去广告 | `QuarkBrowser_remove_ads` |  |
| 网盘浏览器 | 夸克扫描王去广告 | `QuarkScanking_remove_ads` |  |
| 网盘浏览器 | 百度搜索网页去广告 | `BaiduSearchWebpage_remove_ads` |  |
| 补充 | Local Device Loopback | — | 可选；将 `10.7.0.1` 反射回本机，供设备端开发工具使用 |

模块地址前缀是 `https://gh-proxy.com/https://raw.githubusercontent.com/QingRex/LoonKissSurge/main/Surge/`，镜像失效时把前缀去掉、改用 GitHub 原始地址 `https://raw.githubusercontent.com/QingRex/LoonKissSurge/main/Surge/`。

**`DNS防泄露` 是唯一一个转换后为空的模块**：主目录和 `Beta/` 两个版本下载下来都只有 `#!name` / `#!desc` 之类的元数据，没有任何 `[Rule]` / `[URL Rewrite]` / `[Script]` 段，装了等于没装（原插件写的是 Loon 自己那套 DNS 参数，转换器映射不到 Surge）。Surge 这边的防泄漏本来就由 `surge.conf` 自己做——主解析走 IP 形式的国内 DoH、显式指定国内公共 `dns-server` 兜底避免回落运营商 DNS、`hijack-dns = *:53`，见上面的 [DNS](#dns) 节，不需要模块配合。这一条留着只为和 `loon/loon.lcf` 对齐，嫌碍事可以不装。

### 天气模块（不走 LoonKissSurge，用上游官方地址）

表格里 Apple 那两条不是 LoonKissSurge 的转换结果，直接引用上游 [NSRingo/WeatherKit](https://github.com/NSRingo/WeatherKit) 的官方 Surge 模块，和 `loon/loon.lcf` 里那对 iRingo 插件一一对应：

- **Rewrite 版**（当前使用，对应 Loon 里启用的 `iRingo.WeatherKit.Rewrite.lpx`）：
  `https://github.com/NSRingo/WeatherKit/raw/main/modules/iRingo.WeatherKit.Rewrite.sgmodule`
- **脚本版**（备选，对应 Loon 里禁用的 `iRingo.WeatherKit.lpx`）：
  `https://github.com/NSRingo/WeatherKit/releases/latest/download/iRingo.WeatherKit.sgmodule`

两个版本**只能装一个**——都改写 `weatherkit.apple.com`，同时开会互相覆盖。表格里点开的安装链接走 `gh-proxy.com` 镜像，镜像失效时去掉前缀、换用上面两条原始地址（这个 Surge 版 release 走 `gh-proxy` 是通的，不像 Loon 那个 `.lpx` release 会返 520）。

Rewrite 版的可选端点由参数 `endpoint` 控制，默认 `weatherkit.pages.dev`（作者标注首选、可直连、无需代理），另有 `dev.weatherkit.pages.dev` 与 `weather.nanocat.cloud`（Worker 版，需要代理）。代价是天气请求连同坐标一起经过第三方服务。

装完 Rewrite 版后，`surge.conf` 里那行 `DOMAIN-SUFFIX,weather-analytics-events.apple.com,CN` 会被模块的 `DOMAIN,weather-analytics-events.apple.com,REJECT-DROP` 盖掉（模块规则插在规则列表最顶部）——这正是 Loon 配置注释里想要的效果，**配置不用改**，只是要知道那一行届时成了死规则：删掉模块它会重新生效。

### YouTube 模块（gholts 与 Maasea 二选一）

表格里那两条也不是 LoonKissSurge 的转换结果：gholts 的是上游原生 sgmodule，Maasea 那条是 LoonKissSurge 转出来的。两者同源（gholts 标注 *Based on Maasea's code, Apache-2.0*），都改写 `youtubei.googleapis.com/youtubei/v1/(browse|next|player|search|…)`，**同时开启会对同一个响应跑两遍脚本，必须二选一**。

gholts 那版是超集，多做了四件事：拦 `youtubei/v1/player/ad_break`（服务端广告请求，去广告比纯改响应彻底）、处理 `initplayback` 的 UMP 广告、`auto_hd` 自动选最高分辨率、jump ahead / 屏蔽 store / 屏蔽 AI 摘要等。默认参数即可用，想调在模块参数的 arguments 里改。

**两个需要知道的代价：**

- gholts 版带 `#!requirement=SYSTEM = 'iOS'`，**Mac 上不生效**（模块列表里会显示为不适用）。这份配置 iOS / Mac 共用，所以 Mac 端要么装 Maasea 那条，要么就空着；模块开关状态不跨设备同步，各装各的不会打架。
- gholts 版的 `auto_hd` 会在 `*.googlevideo.com/videoplayback` 上跑 `http-request` 脚本（`requires-body=1` + `binary-body-mode=1`），也就是说**视频分片流量要过一遍 Surge 解密和脚本**。iOS 上看 YouTube 如果明显变慢、发热变高，先把 `auto_hd` 改成 `false`——这条脚本本身带 `#!REQUIREMENT "'{{{auto_hd}}}' == 'true'"`，关掉后 `videoplayback` 就不进脚本了。Maasea 那条只在 `initplayback` 上做 `Map Local`，开销小得多。

顺带：Maasea 那条自带 `AND,((DOMAIN-SUFFIX,googlevideo.com),(PROTOCOL,UDP)),REJECT` 拦截 UDP，和本配置的 `block-quic = all` 重复，但无害。

### 没有直接对应的两个

| Loon 插件 | 替代做法 |
| --- | --- |
| `TelegramRedirect` | Telegram 跳转（[son.zhiaon.top](https://son.zhiaon.top)）——把 `t.me` 链接转到指定客户端 |
| `Node_detection_tool` | 面板·节点信息（[yfamilys.com/surge](https://yfamilys.com/surge)）；LoonKissSurge 里的 `Official/节点测速` 是 NetSpeed，功能不同 |

son.zhiaon.top 上还有一批「Telegram 访问增强 / 优化 Pro」模块，**不建议装**：它们靠成段的 `IP-CIDR` / `IP-ASN` 规则实现，而模块的 Rule 会被插到规则列表最顶部（见下节），等于给每个请求强加一次 DNS 解析，正好破坏本配置「域名规则前置、IP 规则后置」的优化。

### 装模块前必须知道的四件事

1. **模块的 Rule 插在规则列表最顶部**，优先于 `surge.conf` 的 `[Rule]` 求值。纯域名 `REJECT` 的去广告模块没影响；带 `IP-CIDR` / `IP-ASN` 且不带 `no-resolve` 的模块会把「遇到第一条 IP 规则才解析一次」变成「每个请求都解析」，装之前先把模块内容看一遍。
2. **模块只能使用配置里已存在的策略，不能新建策略**，也不能修改 `[Proxy]` / `[Proxy Group]` / `[Rule]` 段。写 `DIRECT` / `REJECT` / `REJECT-TINYGIF` 一定可用；写 `场景分流` 这种你配置里有的策略组也能用，但模块作者没法预知你的组名，所以公开的去广告模块基本是硬 `REJECT`——想让用户自选策略的作者会用 `#!arguments=policy:DIRECT` 加 `{{{policy}}}` 占位，在模块参数里改。反过来，**模块里写了你配置里没有的策略名，Surge 会直接报 unknown policy**，这时要么改模块，要么先在配置里加同名策略组。另外模块的 Rule 只能插在规则列表最顶部，没法指定「插在第几条」。
3. **模块会往 `[Mitm]` 追加 `hostname`**。装得越多解密范围越大，首次「更新外部资源」也越慢。某个 App 出现证书错误 / 网络异常时，先关掉它对应的模块再排查。
4. **想吃到最新特性就用 Beta 版**。主目录故意不加 JQ 重写这类「不订阅就用不了」的特性；把地址里的 `Surge/` 换成 `Surge/Beta/`、文件名末尾加 `.beta`（如 `淘宝去广告.beta.sgmodule`）即可。本配置已经在用 `pre-matching`，说明 Surge 版本够新，可以优先考虑 Beta。
