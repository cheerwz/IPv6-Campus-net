@echo off
REM ====================================================================
REM  IPv6校园网配置验证脚本 - Cisco设备端
REM  用法: 在Cisco设备特权模式下逐段粘贴执行
REM  或: 通过SSH批量执行 (配合expect/ansible)
REM ====================================================================

echo ================================================================
echo  [1/8] 基础系统状态检查
echo ================================================================
show version | include IOS
show running-config | include hostname
show clock
show ipv6 unicast-routing

echo ================================================================
echo  [2/8] 接口IPv6状态检查
echo ================================================================
show ipv6 interface brief
show ipv6 interface Vlan10
show ipv6 interface Vlan20
show ipv6 interface Vlan30
show ipv6 interface GigabitEthernet0/0
show ipv6 interface Loopback0

echo ================================================================
echo  [3/8] OSPFv3路由协议检查
echo ================================================================
show ipv6 ospf neighbor
show ipv6 ospf 1 neighbor detail
show ipv6 ospf interface brief
show ipv6 ospf database
show ipv6 route ospf
show ipv6 route summary

echo ================================================================
echo  [4/8] DHCPv6服务检查
echo ================================================================
show ipv6 dhcp pool
show ipv6 dhcp binding
show ipv6 dhcp interface
show ipv6 dhcp conflict
show ipv6 dhcp statistics

echo ================================================================
echo  [5/8] IPv6 ACL命中统计检查
echo ================================================================
show ipv6 access-list TEACHING-ACL
show ipv6 access-list OFFICE-ACL
show ipv6 access-list DORM-ACL
show ipv6 access-list MGMT-ACCESS
show ipv6 access-list INTERNET-IN
show ipv6 access-list AUTHORIZED-ROUTERS

echo ================================================================
echo  [6/8] IPsec安全关联检查 (仅边界路由器)
echo ================================================================
show crypto ikev2 sa
show crypto ikev2 sa detail
show crypto ipsec sa
show crypto ipsec sa peer 2001:DB8:BEEF::2
show crypto session detail
show crypto ikev2 statistics
show interface Tunnel0
show interface Tunnel0 statistics

echo ================================================================
echo  [7/8] NAT64转换检查 (仅边界路由器)
echo ================================================================
show nat64 translations
show nat64 statistics
show nat64 prefix stateful
show nat64 timeouts
show platform hardware throughput level

echo ================================================================
echo  [8/8] NDP邻居与安全状态检查
echo ================================================================
show ipv6 neighbors
show ipv6 neighbors Vlan10
show ipv6 neighbors Vlan20
show ipv6 neighbors Vlan30
show ipv6 nd raguard policy RA-GUARD-POLICY
show ipv6 dhcp snooping binding
show ipv6 dhcp snooping statistics

echo ================================================================
echo  所有验证命令执行完毕，请逐项检查输出结果
echo ================================================================
