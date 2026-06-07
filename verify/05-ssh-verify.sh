#!/bin/bash
# ====================================================================
#  IPv6校园网 - Cisco设备远程批量验证脚本 (Linux/Bash)
#  用法:
#    bash 05-ssh-verify.sh              # 交互式选择设备
#    bash 05-ssh-verify.sh core-sw      # 测试核心交换机
#    bash 05-ssh-verify.sh border       # 测试边界路由器
#    bash 05-ssh-verify.sh all          # 全部设备
#
#  前置: 安装 sshpass (非交互式SSH)
#    sudo apt install sshpass -y      # Debian/Ubuntu
#    sudo yum install sshpass -y      # RHEL/CentOS
# ====================================================================

set -euo pipefail

# ---- 设备清单 (按实际环境修改) ----
declare -A DEVICES
DEVICES["core-sw"]="netadmin@2001:DB8:ACAD:0::1"
DEVICES["border"]="netadmin@2001:DB8:ACAD:0::2"
DEVICES["access-sw"]="netadmin@2001:DB8:ACAD:0::10"

# SSH通用参数 (生产环境请用SSH密钥代替密码)
SSH_OPTS="-o StrictHostKeyChecking=no -o ConnectTimeout=8 -o UserKnownHostsFile=/dev/null"
SSH_PASS="YourPasswordHere"   # <<< 修改为实际密码, 或配置SSH密钥

# ---- 颜色输出 ----
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
pass_msg() { echo -e "  ${GREEN}[√]${NC} $1"; }
fail_msg() { echo -e "  ${RED}[×]${NC} $1"; }
info_msg() { echo -e "  ${YELLOW}[→]${NC} $1"; }
section()  { echo -e "\n${YELLOW}===== $1 =====${NC}"; }

# ---- SSH执行Cisco命令 ----
cisco_exec() {
    local device_name="$1"; shift
    local host="${DEVICES[$device_name]}"
    local commands="$*"
    info_msg "连接设备: $device_name ($host)"

    if command -v sshpass &>/dev/null; then
        sshpass -p "$SSH_PASS" ssh $SSH_OPTS "$host" "$commands" 2>/dev/null || {
            fail_msg "SSH执行失败 (设备不可达或认证错误)"; return 1; }
    else
        ssh $SSH_OPTS "$host" "$commands" 2>/dev/null || {
            fail_msg "SSH执行失败 (安装sshpass可免交互)"; return 1; }
    fi
    return 0
}

# ---- 测试: 核心交换机 ----
test_core_switch() {
    section "核心交换机 (Core-SW-1) 验证"
    local cmd=""

    # 1. 接口状态
    cmd="show ipv6 interface brief | exclude unassigned"
    cisco_exec "core-sw" "$cmd" && pass_msg "接口状态" || fail_msg "接口状态"

    # 2. VLAN SVI
    cmd="show ipv6 interface Vlan10 | include (is up|link-local|Global)"
    cisco_exec "core-sw" "$cmd" 2>/dev/null && pass_msg "VLAN10 SVI" || fail_msg "VLAN10 SVI"

    # 3. OSPFv3邻居
    cmd="show ipv6 ospf neighbor | include (Neighbor|FULL)"
    cisco_exec "core-sw" "$cmd" && pass_msg "OSPFv3邻居" || fail_msg "OSPFv3邻居"

    # 4. DHCPv6绑定
    cmd="show ipv6 dhcp binding | include (Client|2001)"
    cisco_exec "core-sw" "$cmd" && pass_msg "DHCPv6绑定" || fail_msg "DHCPv6绑定"

    # 5. IPv6路由表摘要
    cmd="show ipv6 route summary"
    cisco_exec "core-sw" "$cmd" && pass_msg "路由表摘要" || fail_msg "路由表摘要"

    # 6. ACL命中
    cmd="show ipv6 access-list TEACHING-ACL | include (permit|deny|matches)"
    cisco_exec "core-sw" "$cmd" && pass_msg "ACL统计" || fail_msg "ACL统计"
}

# ---- 测试: 边界路由器 ----
test_border_router() {
    section "边界路由器 (BR-1) 验证"
    local cmd=""

    # 1. 接口状态
    cmd="show ipv6 interface brief | exclude unassigned"
    cisco_exec "border" "$cmd" && pass_msg "接口状态" || fail_msg "接口状态"

    # 2. OSPFv3邻居 + 默认路由
    cmd="show ipv6 route ::/0"
    cisco_exec "border" "$cmd" && pass_msg "默认路由" || fail_msg "默认路由"

    # 3. IPsec SA
    cmd="show crypto ipsec sa | include (pkts|SPI|ident)"
    cisco_exec "border" "$cmd" && pass_msg "IPsec SA" || fail_msg "IPsec SA"

    # 4. IKEv2 SA
    cmd="show crypto ikev2 sa | include (Tunnel|Local|Remote|Status)"
    cisco_exec "border" "$cmd" && pass_msg "IKEv2 SA" || fail_msg "IKEv2 SA"

    # 5. NAT64转换
    cmd="show nat64 translations | include (---|tcp|udp|icmp)"
    cisco_exec "border" "$cmd" && pass_msg "NAT64转换" || fail_msg "NAT64转换"

    # 6. 隧道接口
    cmd="show interface Tunnel0 | include (is up|line protocol|packets)"
    cisco_exec "border" "$cmd" && pass_msg "Tunnel0状态" || fail_msg "Tunnel0状态"
}

# ---- 测试: 接入交换机 ----
test_access_switch() {
    section "接入交换机 (Access-SW-1) 验证"
    local cmd=""

    # 1. VLAN
    cmd="show vlan brief | include (10|20|30|99)"
    cisco_exec "access-sw" "$cmd" && pass_msg "VLAN状态" || fail_msg "VLAN状态"

    # 2. 端口安全
    cmd="show port-security | include (Secure|Address|Violation)"
    cisco_exec "access-sw" "$cmd" && pass_msg "端口安全" || fail_msg "端口安全"

    # 3. DHCPv6 Snooping
    cmd="show ipv6 dhcp snooping binding | include (MacAddress|2001)"
    cisco_exec "access-sw" "$cmd" && pass_msg "Snooping绑定" || fail_msg "Snooping绑定"

    # 4. NDP邻居
    cmd="show ipv6 neighbors | include (Age|REACH|STALE)"
    cisco_exec "access-sw" "$cmd" && pass_msg "NDP邻居" || fail_msg "NDP邻居"
}

# ---- 全网端到端测试 ----
test_end_to_end() {
    section "全网端到端测试 (从核心交换机发起)"

    # ping各VLAN网关
    for gw in "2001:DB8:ACAD:10::1" "2001:DB8:ACAD:20::1" "2001:DB8:ACAD:30::1"; do
        cmd="ping ipv6 $gw repeat 2 timeout 2"
        cisco_exec "core-sw" "$cmd" && pass_msg "Ping $gw" || fail_msg "Ping $gw"
    done

    # ping边界路由器
    cmd="ping ipv6 2001:DB8:ACAD::2 repeat 2 timeout 2"
    cisco_exec "core-sw" "$cmd" && pass_msg "Ping BR-1" || fail_msg "Ping BR-1"

    # traceroute到边界路由器
    cmd="traceroute ipv6 2001:DB8:ACAD::2 timeout 2 probe 1"
    cisco_exec "core-sw" "$cmd" && pass_msg "Trace BR-1" || fail_msg "Trace BR-1"
}

# ---- 收集诊断信息 ----
collect_diag() {
    section "收集诊断信息 (保存到 diag_logs/)"
    local diag_dir="diag_logs_$(date +%Y%m%d_%H%M%S)"
    mkdir -p "$diag_dir"

    for dev in "core-sw" "border"; do
        info_msg "收集 $dev 诊断信息..."
        cisco_exec "$dev" "show ipv6 interface brief"           > "$diag_dir/${dev}_ipv6_int.txt" 2>/dev/null
        cisco_exec "$dev" "show ipv6 route"                     > "$diag_dir/${dev}_ipv6_route.txt" 2>/dev/null
        cisco_exec "$dev" "show ipv6 ospf neighbor"             > "$diag_dir/${dev}_ospf_neighbor.txt" 2>/dev/null
        cisco_exec "$dev" "show ipv6 dhcp binding"              > "$diag_dir/${dev}_dhcp_bind.txt" 2>/dev/null
        cisco_exec "$dev" "show logging | include (ERROR|WARN|DOWN|DUPLICATE|DENY)" \
                                                                > "$diag_dir/${dev}_errors.txt" 2>/dev/null
    done

    # 额外收集IPsec信息
    cisco_exec "border" "show crypto ipsec sa"                  > "$diag_dir/border_ipsec_sa.txt" 2>/dev/null
    cisco_exec "border" "show crypto ikev2 sa detail"           > "$diag_dir/border_ikev2_sa.txt" 2>/dev/null

    pass_msg "诊断日志已保存到: $diag_dir"
    echo "  文件列表:"
    ls -lh "$diag_dir/"
}

# ---- 主入口 ----
main() {
    local target="${1:-interactive}"

    echo "=============================================="
    echo "  IPv6 校园网 Cisco设备 SSH 批量验证"
    echo "  时间: $(date '+%Y-%m-%d %H:%M:%S')"
    echo "=============================================="

    if ! command -v ssh &>/dev/null; then
        fail_msg "需要SSH客户端, 请安装 openssh-client"
        exit 1
    fi

    case "$target" in
        "core-sw")
            test_core_switch
            ;;
        "border")
            test_border_router
            ;;
        "access-sw")
            test_access_switch
            ;;
        "all"|"full")
            test_core_switch
            test_border_router
            test_access_switch
            test_end_to_end
            collect_diag
            ;;
        *)
            echo "用法: $0 {core-sw|border|access-sw|all}"
            echo ""
            echo "  环境变量:"
            echo "    SSH_PASS=password  bash $0 all   (设置SSH密码)"
            echo "    或配置SSH密钥: ssh-copy-id netadmin@2001:DB8:ACAD:0::1"
            echo ""
            echo "  手动SSH连接测试:"
            echo "    ssh netadmin@2001:DB8:ACAD:0::1"
            ;;
    esac

    echo ""
    echo "============ 验证完成 ============"
}

main "$@"
