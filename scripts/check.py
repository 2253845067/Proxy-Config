#!/usr/bin/env python3
"""
Proxy-Config 五端配置一致性与语法自检脚本（零第三方依赖）。

用法：
    python3 scripts/check.py

校验内容：
  1. 公开仓库防泄密检查（证书/密钥字段留空、无泄露 auth-key）
  2. JSON / YAML 语法解析（sing-box / Mihomo / Egern，含主配置与 -lite 精简版）
  3. 五端规则集清单与数量一致性（46 / 46 / 46 / 46 / 45）及 CN IP 兜底后置顺序
  4. 策略组 / 出站引用闭环检查（含 Surge local.conf 的 机场订阅 与 Tailscale 排除校验）
  5. 三个移动端（Surge / Loon / Egern）海外规则 100% 覆盖透明代理路由器 Wi-Fi（YUQI / Softbank Air6 CPE_5G）DIRECT 与 DNS 检查
  6. 节点排除词表一致性 + 6 个地区正则正/反例与 RE2 兼容性检查
  7. 若本机装有 mihomo / sing-box 二进制，自动追加内核级语法校验
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ERRORS: list[str] = []
WARNINGS: list[str] = []

REGION_SAMPLES: dict[str, list[str]] = {
    "🇭🇰 香港": ["🇭🇰 01", "香港 IEPL", "HK01", "Hong Kong 02", "深港专线"],
    "🇺🇸 美国": ["🇺🇸 01", "美国 01", "洛杉矶 02", "US01", "USA-01", "United States"],
    "🇯🇵 日本": ["🇯🇵 01", "日本 01", "东京 02", "JP-01", "Japan Tokyo", "Osaka-01"],
    "🇨🇳 台湾": ["🇹🇼 01", "台湾 01", "臺灣 02", "台北 01", "TW01", "Taiwan"],
    "🇰🇷 韩国": ["🇰🇷 01", "韩国 01", "韓國 02", "首尔 01", "KR01", "Korea Seoul"],
    "🇸🇬 新加坡": ["🇸🇬 01", "新加坡 01", "狮城 02", "SG-01", "Singapore 03"],
}
REGION_NEGATIVES = [
    "AUS 01",
    "RUS 01",
    "PLUS 01",
    "MSG 01",
    "新西兰 01",
    "英国 UK 01",
    "德国 DE 01",
    "乌克兰 UA 01",
]
APP_GROUPS = ["🤖 AI", "🎬 流媒体", "🎮 游戏下载", "💰 金融风控"]
DIRECT_WIFIS: list[tuple[str, str]] = [
    ("YUQI", "192.168.77.1"),
    ("Softbank Air6 CPE_5G", "192.168.11.1"),
]


def fail(msg: str) -> None:
    ERRORS.append(msg)
    print(f"  [FAIL] {msg}")


def warn(msg: str) -> None:
    WARNINGS.append(msg)
    print(f"  [WARN] {msg}")


def ok(msg: str) -> None:
    print(f"  [OK]   {msg}")


def load_yaml(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        return yaml.safe_load(raw)
    except ImportError:
        pass

    # Fallback to system ruby Psych (quote unquoted URLs inside flow sequences)
    norm = re.sub(r"(?<=[\[,\s])(https://[^\],\s]+)", r'"\1"', raw)
    res = subprocess.run(
        [
            "ruby",
            "-ryaml",
            "-rjson",
            "-e",
            "puts JSON.generate(YAML.safe_load(STDIN.read, aliases: true))",
        ],
        input=norm,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise ValueError(f"YAML parse error in {path.relative_to(ROOT)}: {res.stderr.strip()}")
    return json.loads(res.stdout)


def get_ini_section(txt: str, name: str) -> str:
    m = re.search(rf"^\[{re.escape(name)}\][ \t]*\n(.*?)(?=^\[[^\]]+\][ \t]*$|\Z)", txt, re.M | re.S)
    return m.group(1) if m else ""


def check_secrets() -> None:
    print("1. 公开仓库防泄密检查")
    targets = [
        "mihomo/mihomo.yaml",
        "mihomo/mihomo-lite.yaml",
        "singbox/config.json",
        "singbox/config-lite.json",
        "surge/surge.conf",
        "surge/surge-lite.conf",
        "surge/local.conf",
        "surge/local-lite.conf",
        "loon/loon.lcf",
        "loon/loon-lite.lcf",
        "egern/egern.yaml",
        "egern/egern-lite.yaml",
    ]
    for rel in targets:
        p = ROOT / rel
        if not p.exists():
            fail(f"缺少配置文件: {rel}")
            continue
        txt = p.read_text(encoding="utf-8")
        for pat, desc in [
            (r"^[ \t]*ca[-_]p12[ \t]*[:=][ \t]*\S+", "ca-p12 / ca_p12 非空"),
            (r"^[ \t]*ca[-_]passphrase[ \t]*[:=][ \t]*\S+", "ca-passphrase / ca_passphrase 非空"),
            (r'^[ \t]*secret[ \t]*:[ \t]*["\']?[^"\'\s#]+', "Clash API secret 非空"),
            (r"^[ \t]*auth-key[ \t]*=[ \t]*tskey-\S+", "Tailscale auth-key 未注释"),
        ]:
            if re.search(pat, txt, re.M):
                fail(f"{rel}: {desc}")
    if not ERRORS:
        ok(f"全部 {len(targets)} 份配置文件存在且证书/密钥字段均安全留空")


def normalize_rs_name(name: str) -> str:
    return "Proxy" if name == "ProxyAll" else name


def check_mihomo(rel: str, is_lite: bool) -> tuple[set[str], str]:
    p = ROOT / rel
    data = load_yaml(p)
    groups = {g["name"]: g for g in data["proxy-groups"]}
    builtins = {"DIRECT", "REJECT", "REJECT-DROP"}

    for name, g in groups.items():
        for sub in g.get("proxies", []):
            if sub not in groups and sub not in builtins:
                fail(f"{rel}: 策略组 {name} 引用了不存在的子策略 {sub}")

    providers = data["rule-providers"]
    rs_names = {normalize_rs_name(k) for k in providers}
    if len(providers) != 46:
        fail(f"{rel}: rule-providers 数量应为 46，实际 {len(providers)}")

    if "fallback" in data["dns"] or "fallback-filter" in data["dns"]:
        fail(f"{rel}: dns.nameserver 已走代理 DoH，不应保留冗余 fallback")

    rules: list[str] = data["rules"]
    if "RULE-SET,Lan,DIRECT,no-resolve" not in rules:
        fail(f"{rel}: RULE-SET,Lan 缺少 no-resolve")

    try:
        idx_proxy = rules.index("RULE-SET,ProxyAll,Proxy")
        idx_asn = rules.index("RULE-SET,ChinaASN,CN")
        idx_ip = rules.index("RULE-SET,ChinaIP,CN")
        idx_geo = rules.index("GEOIP,CN,CN")
        if not (idx_proxy < idx_asn < idx_ip < idx_geo):
            fail(f"{rel}: ChinaASN/ChinaIP/GEOIP 未按序置于 ProxyAll 之后")
    except ValueError as e:
        fail(f"{rel}: 缺少关键兜底规则 ({e})")

    for line in rules:
        parts = line.split(",")
        target = parts[1] if parts[0] == "MATCH" else (parts[-1] if parts[0] == "AND" else parts[2])
        if target not in groups and target not in builtins:
            fail(f"{rel}: 规则目标不存在: {line}")

    if not is_lite:
        for grp in [*REGION_SAMPLES.keys(), *APP_GROUPS]:
            if grp not in groups:
                fail(f"{rel}: 缺少策略组 {grp}")
        for app in APP_GROUPS:
            if not groups[app].get("include-all"):
                fail(f"{rel}: 策略组 {app} 缺少 include-all: true（无法直接锁单节点）")
        for rname, samples in REGION_SAMPLES.items():
            if groups[rname].get("interval") != 1800 or groups[rname].get("tolerance") != 150:
                fail(f"{rel}: 地区组 {rname} 应为 interval=1800 / tolerance=150")
            pat = groups[rname].get("filter", "")
            for s in samples:
                if not re.search(pat, s):
                    fail(f"{rel}: 地区组 {rname} 正则未命中正例 {s!r}")
            for s in REGION_NEGATIVES:
                if re.search(pat, s):
                    fail(f"{rel}: 地区组 {rname} 正则误命中反例 {s!r}")

    proxy_g = groups["Proxy"]
    info_pat = proxy_g.get("exclude-filter") or proxy_g.get("filter", "")
    ok(f"{rel}: YAML 合法，{len(providers)} 个规则集，{len(groups)} 个策略组")
    return rs_names, info_pat


def check_singbox(rel: str, is_lite: bool) -> tuple[set[str], str]:
    p = ROOT / rel
    sb = json.loads(p.read_text(encoding="utf-8"))
    outbounds = {o["tag"]: o for o in sb["outbounds"]}

    for tag, o in outbounds.items():
        for sub in o.get("outbounds", []):
            if sub not in outbounds:
                fail(f"{rel}: 出站 {tag} 引用了不存在的子出站 {sub}")

    auto = outbounds["Auto"]
    if "use_all_providers" in auto:
        fail(f"{rel}: Auto 不应同时配置 providers 和 use_all_providers")

    route = sb["route"]
    if route.get("default_http_client") != "download":
        fail(f"{rel}: route.default_http_client 应为 download")

    rs_list = route["rule_set"]
    if len(rs_list) != 45:
        fail(f"{rel}: rule_set 数量应为 45，实际 {len(rs_list)}")
    rs_names = {normalize_rs_name(r["tag"]) for r in rs_list}

    rules = route["rules"]
    for r in rules:
        if "outbound" in r and r["outbound"] not in outbounds:
            fail(f"{rel}: 路由规则引用了不存在的出站 {r['outbound']}")

    idx_priv = next((i for i, r in enumerate(rules) if r.get("ip_is_private")), 999)
    idx_quic = next((i for i, r in enumerate(rules) if r.get("network") == "udp" and r.get("port") == 443), -1)
    if not (idx_priv < idx_quic):
        fail(f"{rel}: ip_is_private 应排在 QUIC 拦截之前")

    if not is_lite:
        for grp in [*REGION_SAMPLES.keys(), *APP_GROUPS]:
            if grp not in outbounds:
                fail(f"{rel}: 缺少出站组 {grp}")
        for app in APP_GROUPS:
            if outbounds[app].get("providers") != ["airport"]:
                fail(f"{rel}: 出站组 {app} 缺少 providers: [airport]（无法直接锁单节点）")
        for rname, samples in REGION_SAMPLES.items():
            if outbounds[rname].get("interval") != "30m" or outbounds[rname].get("tolerance") != 150:
                fail(f"{rel}: 地区组 {rname} 应为 interval=30m / tolerance=150")
            pat = outbounds[rname].get("include", "")
            if "(?!" in pat or "(?<" in pat:
                fail(f"{rel}: {rname} 正则包含 RE2 不支持的环视语法")
            for s in samples:
                if not re.search(pat, s):
                    fail(f"{rel}: 地区组 {rname} 正则未命中正例 {s!r}")
            for s in REGION_NEGATIVES:
                if re.search(pat, s):
                    fail(f"{rel}: 地区组 {rname} 正则误命中反例 {s!r}")

    info_pat = sb["providers"][0].get("exclude", "")
    ok(f"{rel}: JSON 合法，{len(rs_list)} 个规则集，{len(outbounds)} 个出站")
    return rs_names, info_pat


def check_egern(rel: str, is_lite: bool) -> tuple[set[str], str]:
    p = ROOT / rel
    eg = load_yaml(p)
    groups: dict[str, tuple[str, dict]] = {}
    for pg in eg["policy_groups"]:
        gtype, body = next(iter(pg.items()))
        groups[body["name"]] = (gtype, body)
    builtins = {"DIRECT", "REJECT", "REJECT-DROP"}

    fwd = eg["dns"]["forward"]
    fwd_ssids = {
        entry["ssid"].get("match"): entry["ssid"].get("value")
        for entry in fwd[: len(DIRECT_WIFIS)]
        if isinstance(entry, dict) and "ssid" in entry
    }
    for ssid, ip in DIRECT_WIFIS:
        if fwd_ssids.get(ssid) != ip:
            fail(f"{rel}: dns.forward 顶部缺少 {ssid} -> {ip} 的 ssid DNS 转发")

    for name, (gtype, body) in groups.items():
        for sub in body.get("policies", []):
            if sub not in groups and sub not in builtins:
                fail(f"{rel}: 策略组 {name} 引用了不存在的子策略 {sub}")
        if gtype == "conditional":
            if body["default_policy"] not in groups and body["default_policy"] not in builtins:
                fail(f"{rel}: conditional 组 {name} default_policy 不存在: {body['default_policy']}")
            for ssid, _ in DIRECT_WIFIS:
                matched = [r["ssid"]["policy"] for r in body["rules"] if "ssid" in r and r["ssid"]["match"] == ssid]
                if matched != ["DIRECT"]:
                    fail(f"{rel}: conditional 组 {name} 未将 {ssid} 指向 DIRECT")

    rs_entries = [r["rule_set"] for r in eg["rules"] if "rule_set" in r]
    if len(rs_entries) != 46:
        fail(f"{rel}: rule_set 数量应为 46，实际 {len(rs_entries)}")
    for r in rs_entries:
        if r["policy"] == "REJECT-NO-DROP":
            fail(f"{rel}: {r['name']} 不应使用语义相反的 REJECT-NO-DROP")
        if r["policy"] not in groups and r["policy"] not in builtins:
            fail(f"{rel}: 规则 {r['name']} 指向不存在策略 {r['policy']}")
        if r["name"] == "Lan" and not r.get("no_resolve"):
            fail(f"{rel}: Lan 规则集缺少 no_resolve: true")
        if r["policy"] not in {"REJECT-DROP", "REJECT", "DIRECT", "CN"}:
            if groups[r["policy"]][0] != "conditional":
                fail(f"{rel}: 海外规则 {r['name']} 绕过了 YUQI conditional 场景组（指向 {r['policy']}）")

    names_order = [r["name"] for r in rs_entries]
    if not (names_order.index("ProxyAll") < names_order.index("ChinaASN") < names_order.index("ChinaIP")):
        fail(f"{rel}: ChinaASN/ChinaIP 未置于 ProxyAll 之后")

    if not is_lite:
        for grp in [*REGION_SAMPLES.keys(), *APP_GROUPS]:
            if grp not in groups:
                fail(f"{rel}: 缺少策略组 {grp}")
        for app in APP_GROUPS:
            if not groups[app][1].get("urls"):
                fail(f"{rel}: 策略组 {app} 缺少 urls 复用（无法直接锁单节点）")
        for rname, samples in REGION_SAMPLES.items():
            if groups[rname][1].get("interval") != 1800 or groups[rname][1].get("tolerance") != 150:
                fail(f"{rel}: 地区组 {rname} 应为 interval=1800 / tolerance=150")
            pat = groups[rname][1].get("filter", "")
            for s in samples:
                if not re.search(pat, s):
                    fail(f"{rel}: 地区组 {rname} 正则未命中正例 {s!r}")
            for s in REGION_NEGATIVES:
                if re.search(pat, s):
                    fail(f"{rel}: 地区组 {rname} 正则误命中反例 {s!r}")

    info_pat = groups["机场订阅"][1].get("filter", "")
    ok(f"{rel}: YAML 合法，{len(rs_entries)} 个规则集，{len(groups)} 个策略组，透明代理 Wi-Fi 全覆盖")
    return {normalize_rs_name(r["name"]) for r in rs_entries}, info_pat


def check_surge(rel: str, is_lite: bool) -> tuple[set[str], str]:
    txt = (ROOT / rel).read_text(encoding="utf-8")
    local_txt = (ROOT / "surge/local.conf").read_text(encoding="utf-8")

    # Merge [Proxy Group] from local.conf + surge.conf
    groups: dict[str, tuple[str, str]] = {}
    for src in (get_ini_section(local_txt, "Proxy Group"), get_ini_section(txt, "Proxy Group")):
        for line in src.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            name, rhs = [x.strip() for x in line.split("=", 1)]
            groups[name] = (rhs.split(",")[0].strip(), rhs)

    # Check [SSID Setting] DNS overrides for all transparent-proxy Wi-Fis
    ssid_sec = get_ini_section(txt, "SSID Setting")
    for ssid, ip in DIRECT_WIFIS:
        expr = f'"SSID:{ssid}"' if " " in ssid else f"SSID:{ssid}"
        expected_line = f"{expr} dns-server={ip},encrypted-dns-server=off"
        if not any(l.strip() == expected_line for l in ssid_sec.splitlines()):
            fail(f"{rel}: [SSID Setting] 缺少 {expected_line}")

    # Check Tailscale proxy, subnet bypass groups & rule ordering
    proxy_sec = get_ini_section(txt, "Proxy")
    if "Tailscale = tailscale" not in proxy_sec:
        fail(f"{rel}: [Proxy] 缺少 Tailscale 策略")
    for ts_grp, req_tokens in (
        ("Tailscale-1", ("default=Tailscale", "SSID:QWRT_AX6600=DIRECT", "SSID:QWRT_AX6600_5G=DIRECT", "hidden=true")),
        ("Tailscale-11", ("default=Tailscale", '"SSID:Softbank Air6 CPE_5G"=DIRECT', "ROUTER:192.168.11.1=DIRECT", "hidden=true")),
    ):
        if ts_grp not in groups or groups[ts_grp][0] != "subnet":
            fail(f"{rel}: 缺少隐藏 subnet 组 {ts_grp}")
        else:
            for tok in req_tokens:
                if tok not in groups[ts_grp][1]:
                    fail(f"{rel}: {ts_grp} 缺少 {tok}")
    rule_sec = get_ini_section(txt, "Rule")
    active_rules = [l.strip() for l in rule_sec.splitlines() if l.strip() and not l.strip().startswith("#")]
    lan_idx = next((i for i, l in enumerate(active_rules) if "/Lan.list," in l), -1)
    for ts_rule in (
        "IP-CIDR,192.168.1.0/24,Tailscale-1,no-resolve",
        "IP-CIDR,192.168.11.0/24,Tailscale-11,no-resolve",
    ):
        ts_idx = next((i for i, l in enumerate(active_rules) if l == ts_rule), -1)
        if ts_idx == -1:
            fail(f"{rel}: [Rule] 缺少 Tailscale 子网路由规则 {ts_rule}")
        elif lan_idx != -1 and ts_idx > lan_idx:
            fail(f"{rel}: Tailscale 子网路由规则 {ts_rule} 必须排在 Lan.list 之前")

    rs_matches = re.findall(
        r"^RULE-SET,https://[^,]+/Surge/Rules/([^,]+)\.list,([^,\n]+)(,[^\n]*)?",
        txt,
        re.M,
    )
    if len(rs_matches) != 46:
        fail(f"{rel}: RULE-SET 数量应为 46，实际 {len(rs_matches)}")

    builtins = {"DIRECT", "REJECT", "REJECT-DROP"}
    rs_order: list[str] = []
    for name, pol, rest in rs_matches:
        rs_order.append(name)
        if pol not in groups and pol not in builtins:
            fail(f"{rel}: RULE-SET {name} 指向不存在策略 {pol}")
        if name == "Lan" and "no-resolve" not in (rest or ""):
            fail(f"{rel}: Lan.list 缺少 no-resolve")
        if pol not in {"DIRECT", "REJECT", "CN"}:
            gtype, rhs = groups[pol]
            if gtype != "subnet":
                fail(f"{rel}: 海外规则 {name} 指向 {pol}，未通过 subnet 组")
            else:
                for ssid, _ in DIRECT_WIFIS:
                    token = f'"SSID:{ssid}"=DIRECT' if " " in ssid else f"SSID:{ssid}=DIRECT"
                    if token not in rhs:
                        fail(f"{rel}: 海外规则 {name} 指向 {pol}，缺少 {token}")

    if not (rs_order.index("Proxy") < rs_order.index("ChinaASN") < rs_order.index("ChinaIP")):
        fail(f"{rel}: ChinaASN/ChinaIP 未置于 Proxy.list 之后")

    # Auto & all region url-test groups must exclude Tailscale
    if "Tailscale" not in groups["Auto"][1]:
        fail(f"{rel}: Auto 未排除 Tailscale 策略")

    if not is_lite:
        for grp in [*REGION_SAMPLES.keys(), *APP_GROUPS]:
            if grp not in groups:
                fail(f"{rel}: 缺少策略组 {grp}")
        for app in APP_GROUPS:
            rhs = groups[app][1]
            if "include-other-group=机场订阅" not in rhs or "Tailscale" not in rhs:
                fail(f"{rel}: 策略组 {app} 缺少单节点引入或 Tailscale 排除")
        for rname, samples in REGION_SAMPLES.items():
            if "interval=1800" not in groups[rname][1] or "tolerance=150" not in groups[rname][1]:
                fail(f"{rel}: 地区组 {rname} 应为 interval=1800 / tolerance=150")
            m = re.search(r"policy-regex-filter=([^,\n]+)", groups[rname][1])
            if not m:
                fail(f"{rel}: 地区组 {rname} 缺少 policy-regex-filter")
                continue
            pat = m.group(1)
            if "Tailscale" not in pat:
                fail(f"{rel}: 地区组 {rname} 未排除 Tailscale 策略")
            if re.search(pat, "剩余流量 100G 香港官网"):
                fail(f"{rel}: 地区组 {rname} 未剔除机场信息节点")
            for s in samples:
                if not re.search(pat, s):
                    fail(f"{rel}: 地区组 {rname} 正则未命中正例 {s!r}")
            for s in REGION_NEGATIVES:
                if re.search(pat, s):
                    fail(f"{rel}: 地区组 {rname} 正则误命中反例 {s!r}")

    m_info = re.search(r"policy-regex-filter=([^,\n]+)", groups["机场订阅"][1])
    info_pat = m_info.group(1) if m_info else ""
    ok(f"{rel}: 解析通过，{len(rs_matches)} 个规则集，{len(groups)} 个策略组（含 local.conf），透明代理 Wi-Fi & Tailscale 校验通过")
    return set(rs_order), info_pat


def check_loon(rel: str, is_lite: bool) -> tuple[set[str], str]:
    txt = (ROOT / rel).read_text(encoding="utf-8")
    gen_sec = get_ini_section(txt, "General")
    if not re.search(r"^\s*ip-mode\s*=\s*v4-only\s*$", gen_sec, re.M):
        fail(f"{rel}: [General] ip-mode 应为 v4-only（与其余四端统一关闭 IPv6）")
    if not re.search(r"^\s*ipv6-vif\s*=\s*off\s*$", gen_sec, re.M):
        fail(f"{rel}: [General] ipv6-vif 应为 off（Loon 官方关闭值）")
    rf_sec = get_ini_section(txt, "Remote Filter")
    filters: dict[str, str] = {}
    for line in rf_sec.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r'^(\w+)\s*=\s*NameRegex,\s*FilterKey\s*=\s*"(.+)"$', line)
        if m:
            filters[m.group(1)] = m.group(2)

    pg_sec = get_ini_section(txt, "Proxy Group")
    groups: dict[str, tuple[str, str]] = {}
    for line in pg_sec.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, rhs = [x.strip() for x in line.split("=", 1)]
        groups[name] = (rhs.split(",")[0].strip(), rhs)

    host_sec = get_ini_section(txt, "Host")
    for ssid, ip in DIRECT_WIFIS:
        expected_host = f"ssid:{ssid} = server:{ip}"
        if not any(l.strip() == expected_host for l in host_sec.splitlines()):
            fail(f"{rel}: [Host] 缺少 {expected_host}")

    rule_sec = get_ini_section(txt, "Rule")
    if re.search(r"^\s*GEOIP,CN", rule_sec, re.M):
        fail(f"{rel}: 本地 [Rule] 不应写 GEOIP,CN（会抢在 [Remote Rule] 广告拦截之前命中）")

    rr_matches = re.findall(
        r"Repcz/Tool/X/Loon/Rules/([^,]+)\.list,\s*policy=([^,\n]+)",
        txt,
    )
    if len(rr_matches) != 46:
        fail(f"{rel}: Remote Rule 数量应为 46，实际 {len(rr_matches)}")

    builtins = {"DIRECT", "REJECT"}
    rs_order: list[str] = []
    for name, pol in rr_matches:
        rs_order.append(name)
        if pol not in groups and pol not in builtins:
            fail(f"{rel}: Remote Rule {name} 指向不存在策略 {pol}")
        if pol not in {"DIRECT", "REJECT", "CN"}:
            gtype, rhs = groups[pol]
            if gtype != "ssid":
                fail(f"{rel}: 海外规则 {name} 指向 {pol}，未通过 ssid 组")
            else:
                for ssid, _ in DIRECT_WIFIS:
                    token = f'"{ssid}"=DIRECT'
                    if token not in rhs:
                        fail(f"{rel}: 海外规则 {name} 指向 {pol}，缺少 {token}")

    if not (rs_order.index("Proxy") < rs_order.index("ChinaASN") < rs_order.index("ChinaIP")):
        fail(f"{rel}: ChinaASN/ChinaIP 未置于 Proxy.list 之后")

    if not is_lite:
        region_to_filter = {
            "🇭🇰 香港": "HKNodes",
            "🇺🇸 美国": "USNodes",
            "🇯🇵 日本": "JPNodes",
            "🇨🇳 台湾": "TWNodes",
            "🇰🇷 韩国": "KRNodes",
            "🇸🇬 新加坡": "SGNodes",
        }
        for grp in [*REGION_SAMPLES.keys(), *APP_GROUPS]:
            if grp not in groups:
                fail(f"{rel}: 缺少策略组 {grp}")
        for app in APP_GROUPS:
            if "AllNodes" not in groups[app][1]:
                fail(f"{rel}: 策略组 {app} 缺少 AllNodes（无法直接锁单节点）")
        for rname, fkey in region_to_filter.items():
            if "interval = 1800" not in groups[rname][1] or "tolerance = 150" not in groups[rname][1]:
                fail(f"{rel}: 地区组 {rname} 应为 interval = 1800 / tolerance = 150")
            pat = filters.get(fkey, "")
            if not pat:
                fail(f"{rel}: 缺少 Remote Filter {fkey}")
                continue
            if re.search(pat, "剩余流量 100G 香港官网"):
                fail(f"{rel}: {fkey} 未剔除机场信息节点")
            for s in REGION_SAMPLES[rname]:
                if not re.search(pat, s):
                    fail(f"{rel}: {fkey} 正则未命中正例 {s!r}")
            for s in REGION_NEGATIVES:
                if re.search(pat, s):
                    fail(f"{rel}: {fkey} 正则误命中反例 {s!r}")

    info_pat = filters.get("AllNodes", "")
    ok(f"{rel}: 解析通过，{len(rr_matches)} 个远程规则集，{len(groups)} 个策略组，透明代理 Wi-Fi 全覆盖")
    return set(rs_order), info_pat


def extract_info_tokens(pat: str) -> set[str]:
    m = re.search(r"群\|[^)]+", pat)
    if not m:
        return set()
    return set(m.group(0).split("|"))


def check_cross_client(label: str, results: dict[str, tuple[set[str], str]]) -> None:
    print(f"\n跨端一致性检查（{label}）")
    base_rs = results["mihomo"][0]
    for client in ("egern", "surge", "loon"):
        diff1 = base_rs - results[client][0]
        diff2 = results[client][0] - base_rs
        if diff1 or diff2:
            fail(f"[{label}] {client} 规则集与 mihomo 不一致: 缺 {diff1}, 多 {diff2}")
    expected_sb = base_rs - {"ChinaASN"}
    if results["singbox"][0] != expected_sb:
        fail(
            f"[{label}] sing-box 规则集与 mihomo(去 ChinaASN) 不一致: "
            f"缺 {expected_sb - results['singbox'][0]}, 多 {results['singbox'][0] - expected_sb}"
        )
    else:
        ok(f"[{label}] 五端规则集清单完全对齐（46 / 46 / 46 / 46 / 45）")

    base_tokens = extract_info_tokens(results["mihomo"][1])
    token_ok = True
    for client, (_, pat) in results.items():
        toks = extract_info_tokens(pat)
        if toks != base_tokens:
            token_ok = False
            fail(
                f"[{label}] {client} 节点排除词表与 mihomo 不一致: "
                f"缺 {base_tokens - toks}, 多 {toks - base_tokens}"
            )
    if token_ok:
        ok(f"[{label}] 五端节点排除正则词表完全一致（{len(base_tokens)} 项）")


def check_singbox_schema() -> None:
    print("\n5. sing-box reF1nd JSON Schema 校验")
    try:
        import jsonschema  # type: ignore
    except ImportError:
        print("  [SKIP] 本机未安装 jsonschema，跳过在线 Schema 校验（GitHub Actions 会自动执行）")
        return

    schema_cache: dict[str, dict] = {}
    for rel in ("singbox/config.json", "singbox/config-lite.json"):
        cfg = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        schema_url = cfg.get("$schema")
        if not schema_url:
            fail(f"{rel}: 缺少 $schema 声明")
            continue
        if schema_url not in schema_cache:
            try:
                req = urllib.request.Request(schema_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=15) as r:
                    schema_cache[schema_url] = json.loads(r.read().decode("utf-8"))
            except Exception as e:
                warn(f"无法拉取 {schema_url}（网络原因跳过）: {e}")
                return
        validator_cls = jsonschema.validators.validator_for(schema_cache[schema_url])
        validator = validator_cls(schema_cache[schema_url])
        errs = sorted(validator.iter_errors(cfg), key=lambda e: list(e.path))
        if errs:
            for e in errs[:5]:
                path_str = ".".join(str(x) for x in e.path) or "<root>"
                fail(f"{rel} Schema 错误 [{path_str}]: {e.message[:200]}")
        else:
            ok(f"{rel}: 通过 reF1nd 官方 JSON Schema 校验")


def check_optional_cli() -> None:
    print("\n可选内核 CLI 校验")
    mihomo_bin = shutil.which("mihomo")
    if mihomo_bin:
        dummy_proxies = (
            "\nproxies:\n"
            "  - {name: '🇭🇰 香港 01', type: socks5, server: 127.0.0.1, port: 1080}\n"
            "  - {name: '🇯🇵 日本 01', type: socks5, server: 127.0.0.1, port: 1080}\n"
            "  - {name: '🇰🇷 韩国 01', type: socks5, server: 127.0.0.1, port: 1080}\n"
            "  - {name: '🇸🇬 新加坡 01', type: socks5, server: 127.0.0.1, port: 1080}\n"
            "  - {name: '🇺🇸 美国 01', type: socks5, server: 127.0.0.1, port: 1080}\n"
            "  - {name: '🇹🇼 台湾 01', type: socks5, server: 127.0.0.1, port: 1080}\n"
        )
        for rel in ("mihomo/mihomo.yaml", "mihomo/mihomo-lite.yaml"):
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp = Path(tmpdir)
                raw = (ROOT / rel).read_text(encoding="utf-8")
                # Pre-populate local rule-provider cache stubs so mihomo -t validates full config
                # without needing live proxy downloads in CI.
                rs_dir = tmp / "ruleset"
                rs_dir.mkdir(parents=True, exist_ok=True)
                for fname in re.findall(r"path:\s*\./ruleset/([^\s,}]+)", raw):
                    (rs_dir / fname).write_text("DOMAIN-SUFFIX,example.invalid\n", encoding="utf-8")
                cfg_path = tmp / "config.yaml"
                cfg_path.write_text(raw + dummy_proxies, encoding="utf-8")
                res = subprocess.run(
                    [mihomo_bin, "-t", "-d", str(tmp), "-f", str(cfg_path)],
                    capture_output=True,
                    text=True,
                )
                if res.returncode != 0:
                    fail(f"mihomo -t 失败 ({rel}): {res.stderr.strip() or res.stdout.strip()}")
                else:
                    ok(f"mihomo -t 内核校验通过: {rel}")
    else:
        print("  [SKIP] 本机未安装 mihomo，跳过内核校验")

    sb_bin = shutil.which("sing-box")
    if sb_bin:
        for rel in ("singbox/config.json", "singbox/config-lite.json"):
            res = subprocess.run([sb_bin, "check", "-c", str(ROOT / rel)], capture_output=True, text=True)
            if res.returncode != 0:
                fail(f"sing-box check 失败 ({rel}): {res.stderr.strip() or res.stdout.strip()}")
            else:
                ok(f"sing-box check 通过: {rel}")
    else:
        print("  [SKIP] 本机未安装 sing-box，跳过内核校验")


def check_surge_install_html() -> None:
    print("\n4. Surge 安装页与 local*.conf 同步校验")
    html = (ROOT / "surge/install.html").read_text(encoding="utf-8")
    for area_id, rel in (("local-config", "surge/local.conf"), ("local-lite-config", "surge/local-lite.conf")):
        m = re.search(rf'<textarea id="{area_id}"[^>]*>(.*?)</textarea>', html, re.S)
        if not m:
            fail(f"surge/install.html 缺少 textarea#{area_id}")
            continue
        expected = (ROOT / rel).read_text(encoding="utf-8").strip()
        actual = m.group(1).strip()
        if actual != expected:
            fail(f"surge/install.html 中的 {area_id} 与 {rel} 内容不一致")
        else:
            ok(f"surge/install.html #{area_id} 与 {rel} 完全同步")


def main() -> int:
    parser = argparse.ArgumentParser(description="Proxy-Config 五端一致性与语法自检")
    parser.add_argument("--schema", action="store_true", help="启用 sing-box reF1nd 在线 JSON Schema 校验")
    args = parser.parse_args()

    check_secrets()

    print("\n2. 主配置校验")
    main_res = {
        "mihomo": check_mihomo("mihomo/mihomo.yaml", is_lite=False),
        "singbox": check_singbox("singbox/config.json", is_lite=False),
        "egern": check_egern("egern/egern.yaml", is_lite=False),
        "surge": check_surge("surge/surge.conf", is_lite=False),
        "loon": check_loon("loon/loon.lcf", is_lite=False),
    }
    check_cross_client("主配置", main_res)

    print("\n3. 精简版 (-lite) 校验")
    lite_res = {
        "mihomo": check_mihomo("mihomo/mihomo-lite.yaml", is_lite=True),
        "singbox": check_singbox("singbox/config-lite.json", is_lite=True),
        "egern": check_egern("egern/egern-lite.yaml", is_lite=True),
        "surge": check_surge("surge/surge-lite.conf", is_lite=True),
        "loon": check_loon("loon/loon-lite.lcf", is_lite=True),
    }
    check_cross_client("精简版", lite_res)

    check_surge_install_html()
    if args.schema:
        check_singbox_schema()
    check_optional_cli()

    print("\n" + "=" * 50)
    if ERRORS:
        print(f"自检失败：共 {len(ERRORS)} 项错误，{len(WARNINGS)} 项警告。")
        return 1
    print(f"全部自检通过！（0 错误，{len(WARNINGS)} 项警告）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
