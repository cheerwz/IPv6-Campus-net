# IPv6 校园网 — Cisco IOS 完整配置方案

## 项目概览

基于 Cisco IOS 的纯 IPv6 校园网配置，涵盖三层架构、DHCPv6、OSPFv3、IPsec、ACL 安全策略及 IPv4 过渡机制。

| 项目 | 说明 |
|------|------|
| 地址计划 | `2001:DB8:ACAD::/48` (RFC 3849 文档地址) |
| 路由协议 | OSPFv3 (Area 0 骨干 + 多区域) |
| 地址分配 | DHCPv6 状态化 (M=1, O=1) |
| 安全机制 | IPsec AES-256 + RA Guard + DHCPv6 Snooping + ACL |
| 过渡方案 | Dual-Stack 核心 + NAT64/DNS64 边界 |
| 虚拟平台 | GNS3 / EVE-NG / Cisco CML |

## 配置文件清单

| 文件 | 设备 | 关键功能 |
|------|------|----------|
| [01-core-switch.cfg](01-core-switch.cfg) | Core-SW-1 (L3) | VLAN SVI、DHCPv6 Server、OSPFv3 Area 0、ACL |
| [02-border-router.cfg](02-border-router.cfg) | BR-1 边界路由器 | OSPFv3 ASBR、**IPsec AES-256**、NAT64、QoS |
| [03-access-switch.cfg](03-access-switch.cfg) | Access-SW-1 (L2) | 端口安全、RA Guard、DHCPv6 Snooping、Source Guard |

## 快速部署步骤

### 第一阶段：拓扑搭建

```bash
# 1. 在 GNS3/EVE-NG 中导入 Cisco 镜像
#    - IOSv (L3 功能) → 用于 Core-SW-1
#    - CSR1000v / C8000v  → 用于 BR-1
#    - IOSvL2 (L2 功能) → 用于 Access-SW-1

# 2. 按拓扑图完成连线:
#    BR-1 Gi0/0  ←→  Core-SW-1 Gi0/0  (2001:DB8:ACAD:FF::/127)
#    BR-1 Gi0/1  ←→  Cloud/ISP
#    Core-SW-1   ←→  Access-SW-1       (Trunk: VLAN 10,20,30,99)
```

### 第二阶段：逐设备配置

```
设备启动顺序:
1. Core-SW-1     → 先配 VLAN + DHCPv6 + OSPFv3 (网络基础)
2. BR-1          → 配出口路由 + IPsec + NAT64
3. Access-SW-1   → 配接入端口 + 安全策略
```

### 第三阶段：验证检查清单

| # | 验证项 | 命令 | 预期结果 |
|---|--------|------|----------|
| 1 | OSPFv3 邻居 | `show ipv6 ospf neighbor` | FULL 状态 |
| 2 | IPv6 路由表 | `show ipv6 route` | 含 O 标记的路由 |
| 3 | DHCPv6 绑定 | `show ipv6 dhcp binding` | 终端获取地址记录 |
| 4 | IPsec SA | `show crypto ipsec sa` | pkts encrypt/decrypt > 0 |
| 5 | ACL 命中 | `show ipv6 access-list` | 有匹配计数 |
| 6 | 端到端 Ping | `ping ipv6 2001:DB8:ACAD:10::1` | !!!!! |
| 7 | Traceroute | `traceroute ipv6 2001:DB8:BEEF::1` | 路径正确 |

## VLAN 与子网对照表

| VLAN | 名称 | 前缀 | 网关 | 用途 |
|------|------|------|------|------|
| 10 | Teaching | `2001:DB8:ACAD:10::/64` | `::10:1` | 教室/机房/多媒体 |
| 20 | Office | `2001:DB8:ACAD:20::/64` | `::20:1` | 行政/教师办公 |
| 30 | Dormitory | `2001:DB8:ACAD:30::/64` | `::30:1` | 学生宿舍 |
| 99 | Management | `2001:DB8:ACAD:0::/64` | `::0:1` | 网络设备管理 |

## IPsec 加密策略摘要

| 参数 | 配置值 |
|------|--------|
| 协议版本 | IKEv2 |
| 加密算法 | AES-256-CBC |
| 完整性 | SHA-256 |
| DH 组 | Group 14 (2048-bit MODP) |
| PFS | 启用 (Group 14) |
| SA 生存时间 | 3600 秒 / 250GB |
| DPD | 10秒间隔, 3次失败清除 |

## 安全策略层级

```
┌─────────────────────────────────────────┐
│  管理面保护: CoPP + VTY ACL + SSHv2      │
├─────────────────────────────────────────┤
│  控制面保护: OSPFv3认证 + RA Guard       │
├─────────────────────────────────────────┤
│  数据面保护: IPsec + ACL + Source Guard  │
├─────────────────────────────────────────┤
│  接入层保护: Port-Security + DHCPv6      │
│              Snooping + BPDU Guard       │
└─────────────────────────────────────────┘
```

## 注意事项

1. **RFC 3849 文档地址**: 配置中使用的是 `2001:DB8::/32` 文档前缀。**生产环境必须替换**为从 CNNIC/APNIC 申请的正式 GUA 前缀。

2. **预共享密钥**: IPsec 示例中使用的是预共享密钥；**生产环境强烈建议**部署 PKI 证书体系 (CA + SCEP 自动注册)。

3. **虚拟环境限制**: CSR1000v 默认吞吐量受限于 100Mbps (无 HSEC license)；如需性能测试，建议评估实际 license 需求。

4. **RA 抑制**: Core-SW-1 配置中 `ipv6 nd suppress-ra` 后紧跟 `no ipv6 nd suppress-ra`，是为确保 DHCPv6 配置就绪后才开始发送 RA。实际部署时建议先 `suppress-ra`，待 DHCPv6 完成配置后再 `no suppress-ra`。

5. **NDP 安全**: SEND (Secure NDP, RFC 3971) 在当前 Cisco IOS 主流版本中支持有限。本方案采用 RA Guard + 静态绑定作为实用替代方案。

## 排错速查

| 问题 | 检查命令 |
|------|----------|
| 终端获取不到 IPv6 地址 | `show ipv6 dhcp pool` + `debug ipv6 dhcp` |
| OSPFv3 邻居 Down | `show ipv6 ospf neighbor` + `debug ipv6 ospf hello` |
| IPsec SA 不建立 | `debug crypto ikev2` + `show crypto ikev2 sa` |
| IPv6 通信中断但路由正常 | `show ipv6 access-list` (检查是否有 deny 计数递增) |
| 无法 Ping 但 NDP 表正常 | 检查 MTU 和 PMTUD: `show ipv6 interface` |
