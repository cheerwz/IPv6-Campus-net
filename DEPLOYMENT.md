# IPv6 校园网 — 完整部署文档

> **版本**: 1.0 | **日期**: 2026-06 | **适用范围**: 中等规模校园网（教学/办公/宿舍三区）  
> **地址方案**: `2001:DB8:ACAD::/48` (RFC 3849，生产环境需替换为正式 GUA)

---

## 目录

- [1. 项目概述与技术栈](#1-项目概述与技术栈)
- [2. 网络拓扑](#2-网络拓扑)
- [3. 完整配置清单](#3-完整配置清单)
- [4. 部署步骤 Checklist](#4-部署步骤-checklist)
- [5. 验证与测试方法](#5-验证与测试方法)
- [6. 故障排查指南](#6-故障排查指南)

---

## 1. 项目概述与技术栈

### 1.1 项目目标

构建纯 IPv6 校园网络，覆盖教学区、办公区和宿舍区，实现：

- **128 位 IPv6 地址**端到端通信
- **DHCPv6 有状态地址分配**（无 SLAAC 混合）
- **OSPFv3 动态路由**（分层区域设计）
- **原生 IPsec AES-256 加密**跨校区安全隧道
- **Dual-Stack + NAT64** 兼容残留 IPv4 资源
- **分层安全策略**（ACL + RA Guard + DHCPv6 Snooping + Source Guard）

### 1.2 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| 地址协议 | IPv6 (128-bit) | 全局单播 GUA + 链路本地 Link-Local |
| 地址分配 | DHCPv6 Stateful (M=1, O=1) | 有状态模式，完全由 DHCPv6 管理 |
| 路由协议 | OSPFv3 | Area 0 骨干 + 多区域 |
| 邻居发现 | ICMPv6 NDP (RFC 4861) | RA/RS/NS/NA + DAD |
| 过渡技术 | Dual-Stack + NAT64 + DNS64 | 核心双栈，边界 NAT64 |
| 安全加密 | IKEv2 + IPsec ESP (AES-256/SHA-256) | DH Group 14, PFS 启用 |
| 交换机安全 | RA Guard, DHCPv6 Snooping, Source Guard, Port Security | 接入层多层防护 |
| ACL | IPv6 ACL (inbound filtering) | 每 VLAN 独立策略 |
| 虚拟化 | Cisco CML / EVE-NG / GNS3 | IOSv, IOSvL2, CSR1000v, C8000v |
| 监控 | SNMPv3 + SYSLOG (over IPv6) | NTP 时间同步 |

### 1.3 地址规划总表

| VLAN | 名称 | 子网前缀 | 网关 (SVI) | DHCPv6 Pool | 终端规模 |
|------|------|----------|------------|-------------|----------|
| 10 | 教学区 | `2001:DB8:ACAD:10::/64` | `::10:1` | TEACHING-POOL | ~500 |
| 20 | 办公区 | `2001:DB8:ACAD:20::/64` | `::20:1` | OFFICE-POOL | ~300 |
| 30 | 宿舍区 | `2001:DB8:ACAD:30::/64` | `::30:1` | DORM-POOL | ~2000 |
| 99 | 管理网 | `2001:DB8:ACAD:0::/64` | `::0:1` | — | ~30 |
| — | DMZ 服务器 | `2001:DB8:ACAD:1::/64` | — | — | ~50 |
| — | 点对点链路 | `2001:DB8:ACAD:FF::/127` | — | — | 2 |
| — | IPsec 隧道 | `2001:DB8:ACAD:FE00::/64` | — | — | 2 |

---

## 2. 网络拓扑

### 2.1 物理拓扑（三层架构）

```mermaid
flowchart TB
    subgraph ISP["ISP / CERNET 出口"]
        WAN(("IPv6 Internet<br/>ISP Next-Hop<br/>2001:DB8:FEED::1"))
    end

    subgraph Border["边界层"]
        BR1["BR-1 边界路由器<br/>CSR1000v / C8000v<br/>━━━━━━━━━━<br/>• OSPFv3 ASBR<br/>• IPsec AES-256<br/>• NAT64 + DNS64<br/>• 默认路由注入"]
    end

    subgraph Core["核心层 (Area 0)"]
        CS1["Core-SW-1<br/>Catalyst 9500 / C9000v<br/>━━━━━━━━━━<br/>• L3 交换<br/>• DHCPv6 Server<br/>• OSPFv3 Area 0<br/>• 全网 ACL 策略"]
    end

    subgraph Access["接入层 (L2)"]
        AS1["Access-SW-1<br/>Catalyst 2960-X / 9200<br/>━━━━━━━━━━<br/>• L2 VLAN 隔离<br/>• RA Guard<br/>• DHCPv6 Snooping<br/>• Port Security<br/>• Source Guard"]
    end

    subgraph Endpoints["终端层"]
        T1["教学区<br/>VLAN 10<br/>2001:DB8:ACAD:10::/64"]
        T2["办公区<br/>VLAN 20<br/>2001:DB8:ACAD:20::/64"]
        T3["宿舍区<br/>VLAN 30<br/>2001:DB8:ACAD:30::/64"]
        T4["管理终端<br/>VLAN 99<br/>2001:DB8:ACAD:0::/64"]
    end

    WAN ---|"Gi0/1<br/>DHCPv6 Client"| BR1
    BR1 ---|"Gi0/0<br/>2001:DB8:ACAD:FF::/127"| CS1
    CS1 ---|"Trunk (LACP)<br/>VLAN 10,20,30,99"| AS1
    AS1 --> T1
    AS1 --> T2
    AS1 --> T3
    AS1 --> T4

    style ISP fill:#e1f5fe,stroke:#0288d1
    style Border fill:#fff3e0,stroke:#f57c00
    style Core fill:#e8f5e9,stroke:#388e3c
    style Access fill:#fce4ec,stroke:#c62828
    style Endpoints fill:#f3e5f5,stroke:#7b1fa2
```

### 2.2 OSPFv3 区域逻辑拓扑

```mermaid
flowchart LR
    subgraph Area0["Area 0 (骨干)"]
        BR1_Lo0["BR-1 Lo0<br/>2001:DB8:ACAD::2/128<br/>RID: 2.2.2.2"]
        CS1_Lo0["Core-SW-1 Lo0<br/>2001:DB8:ACAD::1/128<br/>RID: 1.1.1.1"]
        P2P["P2P Link<br/>2001:DB8:ACAD:FF::/127<br/>Cost: 10"]
    end

    subgraph AreaN["Area N (未来扩展)"]
        FUTURE["按楼宇划分<br/>Area 10: 教学区<br/>Area 20: 办公区<br/>Area 30: 宿舍区"]
    end

    BR1_Lo0 --- P2P --- CS1_Lo0
    CS1_Lo0 -.->|"未来扩展"| FUTURE

    style Area0 fill:#e8f5e9,stroke:#388e3c
    style AreaN fill:#fff8e1,stroke:#ffa000
```

### 2.3 安全防护层级

```mermaid
flowchart TB
    subgraph L4["第4层: 管理面保护"]
        VTY["VTY ACL + SSHv2<br/>仅允许管理网段<br/>IPv6 Access-Class"]
        COPP["CoPP (备注)<br/>控制平面限速"]
    end

    subgraph L3["第3层: 数据面过滤"]
        ACL6["IPv6 ACL (每VLAN Inbound)<br/>• ICMPv6 NDP 必需类型<br/>• DHCPv6 UDP 546/547<br/>• DNS/HTTP/HTTPS<br/>• 拒绝管理网访问"]
    end

    subgraph L2["第2层: 接入层安全"]
        RAG["RA Guard<br/>device-role host<br/>阻止非法RA/Redirect"]
        DHCPS["DHCPv6 Snooping<br/>信任口: 上行链路<br/>非信任口: 接入端口"]
        SG["IPv6 Source Guard<br/>IP-MAC-Port 绑定"]
        PS["Port Security<br/>最大MAC数限制<br/>违规: restrict/shutdown"]
    end

    subgraph L1["第1层: 边界防护"]
        WAN_ACL["WAN ACL<br/>• 反地址欺骗<br/>• 仅允许必要入站<br/>• ESP/IKE 放行"]
        IPSEC["IPsec Tunnel<br/>AES-256-GCM<br/>跨校区加密"]
    end

    L4 --> L3 --> L2 --> L1

    style L4 fill:#e8eaf6,stroke:#3949ab
    style L3 fill:#e3f2fd,stroke:#1976d2
    style L2 fill:#fff3e0,stroke:#f57c00
    style L1 fill:#ffebee,stroke:#c62828
```

---

## 3. 完整配置清单

### 3.1 配置文件索引

| 文件 | 设备 | 角色 | 关键功能 | 行数 |
|------|------|------|----------|------|
| [`01-core-switch.cfg`](01-core-switch.cfg) | Core-SW-1 | 核心 L3 交换机 | VLAN SVI, DHCPv6 Server, OSPFv3 Area 0, ACL | 386 |
| [`02-border-router.cfg`](02-border-router.cfg) | BR-1 | 边界路由器 | OSPFv3 ASBR, IPsec AES-256, NAT64, QoS | 313 |
| [`03-access-switch.cfg`](03-access-switch.cfg) | Access-SW-1 | 接入 L2 交换机 | Port Security, RA Guard, DHCPv6 Snooping, Source Guard | 231 |

### 3.2 测试工具索引

| 文件 | 类型 | 用途 |
|------|------|------|
| [`verify/01-cisco-verify.bat`](verify/01-cisco-verify.bat) | Cisco CLI | 设备端 show 命令批量验证 |
| [`verify/02-client-tests.bat`](verify/02-client-tests.bat) | Batch | 客户端 ping6/DNS/HTTP 测试 (Win+Linux) |
| [`verify/03-wireshark-filters.txt`](verify/03-wireshark-filters.txt) | 过滤表达式库 | 11 类抓包场景 (DHCPv6/ICMPv6/ESP/OSPFv3) |
| [`verify/04-auto-test.py`](verify/04-auto-test.py) | Python 3.7+ | 自动化端到端测试 + JSON/HTML 报告 |
| [`verify/05-ssh-verify.sh`](verify/05-ssh-verify.sh) | Bash | SSH 远程批量验证 Cisco 设备 |

### 3.3 关键配置参数速查

| 参数 | 值 |
|------|-----|
| 全局前缀 | `2001:DB8:ACAD::/48` |
| DHCPv6 Pool | TEACHING-POOL / OFFICE-POOL / DORM-POOL |
| DNS 服务器 | `2001:DB8:ACAD::53` |
| NTP 服务器 | `2001:DB8:ACAD::10` |
| OSPFv3 Router-ID (Core) | `1.1.1.1` |
| OSPFv3 Router-ID (Border) | `2.2.2.2` |
| IPsec 加密 | IKEv2 + ESP AES-256-CBC / SHA-256 / DH Group 14 |
| NAT64 前缀 | `64:ff9b::/96` (Well-Known) |
| 管理 ACL | MGMT-ACCESS (仅 SSH/SNMP/ICMPv6 from 管理网) |

---

## 4. 部署步骤 Checklist

### 阶段 0：环境准备

- [ ] **0.1** 安装虚拟化平台 (GNS3 / EVE-NG / Cisco CML)
- [ ] **0.2** 导入 Cisco 镜像：
  - IOSv (L3) → Core-SW-1
  - CSR1000v 或 C8000v → BR-1
  - IOSvL2 (L2) → Access-SW-1
- [ ] **0.3** 创建实验拓扑并按图连线
- [ ] **0.4** 确认所有设备可正常启动，控制台可达
- [ ] **0.5** 替换配置中 `2001:DB8:` 为正式 GUA 前缀（生产环境）

### 阶段 1：核心交换机基础配置（预计 20 分钟）

- [ ] **1.1** 加载 `01-core-switch.cfg` 到 Core-SW-1
- [ ] **1.2** 验证主机名和基础安全：`show run | include (hostname|enable|ip ssh|username)`
- [ ] **1.3** 验证 IPv6 已启用：`show ipv6 unicast-routing`
- [ ] **1.4** 验证 VLAN 数据库：`show vlan brief`
- [ ] **1.5** 验证 VLAN SVI 状态：`show ipv6 interface brief | exclude unassigned`
- [ ] **1.6** 验证 DHCPv6 池：`show ipv6 dhcp pool`
- [ ] **1.7** **临时抑制 RA**（待 DHCPv6 全部配置完再开启）：`ipv6 nd suppress-ra`（在各 SVI 上）
- [ ] **1.8** 保存配置：`write memory`

### 阶段 2：边界路由器配置（预计 15 分钟）

- [ ] **2.1** 加载 `02-border-router.cfg` 到 BR-1
- [ ] **2.2** 验证接口状态：`show ipv6 interface brief`
- [ ] **2.3** 验证 OSPFv3 进程：`show ipv6 ospf 1`
- [ ] **2.4** 验证默认路由注入：`show ipv6 route ::/0`
- [ ] **2.5** 验证 IPsec Profile：`show crypto ipsec profile IPSEC-PROFILE`
- [ ] **2.6** 验证 NAT64：`show nat64 prefix stateful`
- [ ] **2.7** 保存配置：`write memory`

### 阶段 3：OSPFv3 邻居建立（预计 10 分钟）

- [ ] **3.1** 在 Core-SW-1 检查邻居：`show ipv6 ospf neighbor` → 预期 **FULL**
- [ ] **3.2** 在 BR-1 检查邻居：`show ipv6 ospf neighbor` → 预期 **FULL**
- [ ] **3.3** 检查路由表：`show ipv6 route ospf` → 应有 O IA 标记的路由
- [ ] **3.4** ping 对端 Loopback：
  - Core → BR: `ping ipv6 2001:DB8:ACAD::2`
  - BR → Core: `ping ipv6 2001:DB8:ACAD::1`
- [ ] **3.5** 若邻居 Down，检查：
  - `show ipv6 ospf interface Gi0/0` → Area 0, Point-to-Point
  - `debug ipv6 ospf hello` (生产慎用)

### 阶段 4：接入交换机配置（预计 15 分钟）

- [ ] **4.1** 加载 `03-access-switch.cfg` 到 Access-SW-1
- [ ] **4.2** 验证 Trunk 状态：`show interface trunk`
- [ ] **4.3** 验证 Port-Channel：`show etherchannel summary` → 预期 **(SU)**
- [ ] **4.4** 验证管理 SVI：`ping ipv6 2001:DB8:ACAD:0::1`（ping 核心交换机）
- [ ] **4.5** 验证 RA Guard：`show ipv6 nd raguard policy RA-GUARD-POLICY`
- [ ] **4.6** 验证 DHCPv6 Snooping：`show ipv6 dhcp snooping`
- [ ] **4.7** 连接测试 PC 到接入端口，验证 STP PortFast：端口应立即进入 Forwarding
- [ ] **4.8** 保存配置：`write memory`

### 阶段 5：DHCPv6 + RA 最终启用（预计 10 分钟）

- [ ] **5.1** Core-SW-1：`no ipv6 nd suppress-ra`（在所有用户 VLAN SVI 上）
- [ ] **5.2** 验证 M/O 标志：`show ipv6 interface Vlan10 | include (MANAGED|OTHER|DHCP)`
  - 预期：`ND managed-config-flag is SET` 和 `ND other-config-flag is SET`
- [ ] **5.3** 验证 RA 发送：`show ipv6 interface Vlan10 | include "sent every"`
- [ ] **5.4** 测试 PC 端：
  - Windows: `ipconfig /release6 && ipconfig /renew6`
  - Linux: `sudo dhclient -6 -v eth0`
- [ ] **5.5** 验证 DHCPv6 绑定：`show ipv6 dhcp binding` → 应有绑定记录
- [ ] **5.6** 检查 PC 获取的地址：ipconfig / ifconfig → 应出现 `2001:DB8:ACAD:XX::` 地址

### 阶段 6：IPsec 隧道建立（预计 10 分钟，需对端设备）

- [ ] **6.1** 确认 Tunnel0 接口 up：`show interface Tunnel0`
- [ ] **6.2** 检查 IKEv2 SA：`show crypto ikev2 sa` → 对端应出现
- [ ] **6.3** 检查 IPsec SA：`show crypto ipsec sa peer 2001:DB8:BEEF::2`
  - 预期：`pkts encapsulate > 0` 和 `pkts decapsulate > 0`
- [ ] **6.4** ping 隧道对端：`ping ipv6 2001:DB8:ACAD:FE00::2 source Loopback0`
- [ ] **6.5** 若 SA 不建立：`debug crypto ikev2` (生产慎用)

### 阶段 7：ACL 生效验证（预计 10 分钟）

- [ ] **7.1** 查看 ACL 命中计数：`show ipv6 access-list`
  - 所有 permit 行应有匹配计数 > 0
  - deny 行应仅反映被正确拦截的非法流量
- [ ] **7.2** 教学区 PC 尝试 ping 管理网 → 应超时（被 ACL deny）
- [ ] **7.3** 宿舍区 PC 尝试 ping 办公区内网 → 应超时（被 ACL deny）
- [ ] **7.4** 从管理网 SSH 到核心交换机 → 应成功
- [ ] **7.5** 从宿舍区 SSH 到核心交换机 → 应被拒绝

---

## 5. 验证与测试方法

### 5.1 快速验证（3 步确认）

```bash
# Step 1: Python 自动化快速测试（在任意客户端运行）
cd verify/
python 04-auto-test.py --quick

# Step 2: Cisco 设备端批量验证（在特权模式下逐段粘贴）
# 使用 verify/01-cisco-verify.bat

# Step 3: 端到端连通性抽查
ping -6 2001:DB8:ACAD:10::1    # ping 网关
ping -6 2001:DB8:ACAD::1       # ping 核心
ping -6 2001:DB8:ACAD::2       # ping 边界路由器
```

### 5.2 完整测试流程

```bash
# 完整自动化测试 + HTML 报告
python verify/04-auto-test.py --full --report

# 远程 SSH 批量检查 Cisco 设备
export SSH_PASS="your_password"
bash verify/05-ssh-verify.sh all
```

测试覆盖：
- 本机 IPv6 地址获取
- 网关/核心/边界路由器 ping
- 跨子网通信
- DNS AAAA 解析
- HTTP 服务可达性
- PMTUD（路径 MTU 发现）
- 全网 traceroute

### 5.3 抓包验证（关键协议）

```bash
# DHCPv6 四步握手
tcpdump -i eth0 -n -vv '(udp port 546 or udp port 547)'

# RA 报文（检查 M/O 标志）
tcpdump -i eth0 -n -vv 'icmp6[icmp6type]==134'

# OSPFv3 Hello
tcpdump -i eth0 -n 'proto 89'

# IPsec 协商
tcpdump -i eth0 -n 'udp port 500 or udp port 4500 or esp'
```

Wireshark 完整过滤表达式库参见 [`verify/03-wireshark-filters.txt`](verify/03-wireshark-filters.txt)。

### 5.4 各阶段验证项速查

| 部署阶段 | 验证命令 | 预期结果 |
|----------|----------|----------|
| 基础连通 | `show ipv6 unicast-routing` | 全局 IPv6 路由已启用 |
| VLAN SVI | `show ipv6 interface brief` | Vlan10/20/30/99 [up/up] |
| OSPFv3 | `show ipv6 ospf neighbor` | FULL/DROTHER |
| DHCPv6 | `show ipv6 dhcp binding` | 至少 1 条绑定记录 |
| RA | `show ipv6 interface Vlan10 \| include DHCP` | "use DHCP to obtain" |
| IPsec | `show crypto ipsec sa` | `pkts encapsulate > 0` |
| NAT64 | `show nat64 translations` | 有转换表项 |
| ACL | `show ipv6 access-list` | permit 行有命中计数 |

---

## 6. 故障排查指南

### 6.1 问题：PC 无法获取 IPv6 地址（最常见）

**诊断步骤**：

```cisco
! 1. 检查 RA 标志
show ipv6 interface Vlan10 | include (MANAGED|OTHER|DHCP|suppress)
! 预期: "Managed address configuration" = SET, "Other stateful configuration" = SET
! 如果看到 "stateless autoconfig" → M/O 标志未置 1 ← 根因!

! 2. 检查 RA 是否发送
show ipv6 interface Vlan10 | include "sent every"
! 预期: "ND router advertisements are sent every 200 seconds"

! 3. 检查 DHCPv6 池绑定
show ipv6 dhcp interface Vlan10
! 预期: "DHCPv6 server is enabled"

! 4. 打开 debug 观察
debug ipv6 dhcp detail
! 观察 Solicit 是否到达, Advertise 是否发出
no debug all
```

**修复**：

```cisco
interface Vlan10
 ipv6 nd managed-config-flag     ← M=1
 ipv6 nd other-config-flag       ← O=1
 no ipv6 nd suppress-ra          ← 取消 RA 抑制
 ipv6 dhcp server TEACHING-POOL  ← 绑定池
```

**抓包**：`icmpv6.type == 134 or dhcpv6.msgtype in {1 2 3 7}`

---

### 6.2 问题：OSPFv3 邻居 Down

**诊断步骤**：

```cisco
show ipv6 ospf neighbor          ← 邻居列表
show ipv6 ospf interface Gi0/0   ← 接口状态, Area, Network Type
show run int Gi0/0 | include ospf ← 接口配置
debug ipv6 ospf hello            ← 查看 Hello 收发
! Area 必须匹配, Network Type 必须兼容
! 点对点链路推荐 ipv6 ospf network point-to-point
```

**修复**：

```cisco
interface GigabitEthernet0/0
 ipv6 ospf 1 area 0
 ipv6 ospf network point-to-point
```

---

### 6.3 问题：IPsec SA 不建立

**诊断步骤**：

```cisco
show crypto ikev2 sa             ← IKEv2 安全关联
show crypto ipsec sa             ← IPsec 安全关联
show crypto session detail       ← 加密会话详情
show interface Tunnel0           ← 隧道接口状态
debug crypto ikev2               ← IKEv2 协商过程
```

**常见原因**：

| 原因 | 检查方法 |
|------|----------|
| 预共享密钥不匹配 | 核对两端 `pre-shared-key` |
| 对端地址不可达 | `ping ipv6 <对端公网地址>` |
| IKEv2 Proposal 不匹配 | 核对加密/完整性/DH 组 |
| IPsec Transform Set 不匹配 | `show crypto ipsec transform-set` |
| ACL 拦截 UDP 500/4500 或 ESP | `show ipv6 access-list WAN-IN` |
| `tunnel mode` 未在 `tunnel protection` 之前 | 检查配置顺序 |

**抓包**：`udp.port == 500 or esp`

---

### 6.4 问题：跨子网通信不通

**诊断步骤**：

```cisco
! 1. 检查本机路由表
show ipv6 route

! 2. 逐跳 traceroute
traceroute ipv6 <目标地址>

! 3. 检查 ACL 是否拦截
show ipv6 access-list | include <源前缀>

! 4. 检查 VLAN 间路由是否启用
show ipv6 interface Vlan10 | include "is up"
show ipv6 interface Vlan20 | include "is up"

! 5. 验证 OSPFv3 是否通告了该路由
show ipv6 route ospf | include <目标前缀>
```

---

### 6.5 问题：NAT64 转换失败 (IPv6 无法访问 IPv4 资源)

**诊断步骤**：

```cisco
show nat64 translations          ← 转换表
show nat64 statistics            ← 转换统计
show nat64 prefix stateful       ← NAT64 前缀
show ipv6 access-list NAT64-TRAFFIC  ← 匹配流量
```

**修复**：

```cisco
! 确保双端 nat64 enable
interface GigabitEthernet0/0
 nat64 enable                     ← IPv6 侧
interface GigabitEthernet0/1
 nat64 enable                     ← IPv4 侧

! 确保绑定正确
nat64 v6v4 list NAT64-TRAFFIC pool NAT64-POOL overload
```

**DNS64 验证**（在 DNS 服务器上）：
```bash
dig AAAA ipv4only.example.com @2001:DB8:ACAD::53
# 预期返回 64:ff9b:: + IPv4地址 的合成AAAA记录
```

---

### 6.6 通用应急调试序列

```cisco
! 按顺序执行, 逐步缩小范围:
show ipv6 interface brief              ! 接口 up?
show ipv6 route ::/0                   ! 默认路由存在?
show ipv6 ospf neighbor                ! 邻居正常?
show ipv6 dhcp binding                 ! 地址分配成功?
show ipv6 access-list                  ! ACL 有异常 deny 计数?
show logging | include (ERR|WARN|DOWN) ! 系统日志异常?
show ipv6 neighbors | include (INCOMPLETE|PROBE)  ! NDP 解析异常?
show interface | include (CRC|error|collision)    ! 物理层错误?
```

---

## 附录

### A. 生产环境迁移清单

- [ ] 申请正式 GUA 前缀（/48，从 CNNIC/APNIC）
- [ ] 全局替换 `2001:DB8:` → `<正式前缀>`
- [ ] 预共享密钥 → PKI 证书（部署 CA + SCEP）
- [ ] 评估物理设备型号（C9500/ISR4400 替代虚拟镜像）
- [ ] 评估 IPsec 吞吐量需求（HSEC license 是否需要）
- [ ] 部署 IPAM 系统（PHPIPAM / NetBox）
- [ ] 制定 IPv4 裁撤时间表（建议 3 年渐进）
- [ ] 准备灾备方案（双核心 VRRP、双出口 BGP）
- [ ] 全量配置备份到 Git + 离线存储

### B. 快速参考卡片

| 你想做什么 | 怎么做 |
|------------|--------|
| 检查全网状态 | SSH → `show ipv6 interface brief` + `show ipv6 ospf neighbor` |
| 查看谁获取了地址 | `show ipv6 dhcp binding` |
| 查看谁在攻击 | `show ipv6 access-list` → deny 计数器 |
| 抓 DHCPv6 包 | `tcpdump -i eth0 -n 'udp port 546 or udp port 547'` |
| 抓 RA 包 | `tcpdump -i eth0 -n -vv 'icmp6[icmp6type]==134'` |
| 重新协商 IPsec | `clear crypto ikev2 sa` |
| 重启动 DHCPv6 | `clear ipv6 dhcp binding *` + 客户端 `renew6` |
| 重置 PC 网络 | `ipconfig /release6 && ipconfig /renew6` |

### C. 相关文件

```
Ipv6校园网设计/
├── DEPLOYMENT.md            ← 本文档
├── README.md                ← 项目概述
├── 01-core-switch.cfg       ← 核心交换机配置
├── 02-border-router.cfg     ← 边界路由器配置
├── 03-access-switch.cfg     ← 接入交换机配置
└── verify/
    ├── 01-cisco-verify.bat  ← Cisco 设备验证命令
    ├── 02-client-tests.bat  ← 客户端测试命令
    ├── 03-wireshark-filters.txt ← 抓包过滤器库
    ├── 04-auto-test.py      ← Python 自动化测试
    └── 05-ssh-verify.sh     ← SSH 远程批量验证
```
