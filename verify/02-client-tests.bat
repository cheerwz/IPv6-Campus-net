REM ====================================================================
REM  IPv6校园网测试命令 - 客户端侧
REM  用法: Windows客户端以管理员身份运行CMD, 逐段粘贴执行
REM  Linux客户端用法见对应shell脚本段
REM ====================================================================

echo.
echo ================================================================
echo  [1] Windows客户端 - 查看本机IPv6地址
echo ================================================================
ipconfig /all | findstr /i "ipv6"
netsh interface ipv6 show addresses
netsh interface ipv6 show neighbors

echo ================================================================
echo  [2] Windows客户端 - DHCPv6地址获取测试
echo ================================================================
ipconfig /release6
ipconfig /renew6
ipconfig /all | findstr "2001:DB8"

echo ================================================================
echo  [3] Windows客户端 - 基础连通性测试 (逐跳ping)
echo ================================================================
echo --- 测试1: 网关连通性 ---
ping -6 2001:DB8:ACAD:10::1
echo --- 测试2: DNS服务器 ---
ping -6 2001:DB8:ACAD::53
echo --- 测试3: 核心交换机Loopback ---
ping -6 2001:DB8:ACAD::1
echo --- 测试4: 边界路由器 ---
ping -6 2001:DB8:ACAD::2
echo --- 测试5: 跨子网通信(教学区->办公区) ---
ping -6 2001:DB8:ACAD:20::1

echo ================================================================
echo  [4] Windows客户端 - 路径追踪
echo ================================================================
tracert -6 2001:DB8:ACAD::1
tracert -6 2001:DB8:ACAD:FF::1

echo ================================================================
echo  [5] Windows客户端 - DNS解析测试
echo ================================================================
nslookup -type=AAAA teaching.campus6.example.edu 2001:DB8:ACAD::53
nslookup -type=AAAA office.campus6.example.edu 2001:DB8:ACAD::53

echo ================================================================
echo  [6] Windows客户端 - NDP邻居表检查
echo ================================================================
netsh interface ipv6 show neighbors
netsh interface ipv6 show destinationcache

echo ================================================================
echo  [7] Windows客户端 - MTU与PMTUD测试
echo ================================================================
REM 测试PMTUD: 发送大数据包禁止分片
ping -6 2001:DB8:ACAD::1 -l 1400 -f
ping -6 2001:DB8:ACAD::1 -l 1472 -f
ping -6 2001:DB8:ACAD::1 -l 1500 -f
REM 注: -l 1500 -f 若成功则路径MTU>=1500; 若失败则PMTUD在工作

echo ================================================================
echo  [8] Windows客户端 - HTTP服务测试(校内服务器)
echo ================================================================
curl -6 -v http://[2001:DB8:ACAD:1::10]/
curl -6 -v -k https://[2001:DB8:ACAD:1::10]/

echo ================================================================
echo  [9] Windows客户端 - 组播/MLD测试
echo ================================================================
netsh interface ipv6 show joins

echo ================================================================
echo  [10] Windows客户端 - 重置网络测试
echo ================================================================
echo 若连通性异常, 可执行:
echo   netsh interface ipv6 reset
echo   ipconfig /flushdns
echo   ipconfig /release6 && ipconfig /renew6
echo ================================================================


REM ====================================================================
REM  Linux客户端等效命令 (在Linux终端中执行)
REM ====================================================================
echo.
echo ================================================================
echo  Linux客户端等效命令参考
echo ================================================================
echo.
echo # 查看IPv6地址
echo ip -6 addr show
echo ip -6 route show
echo.
echo # DHCPv6客户端 (dhclient)
echo sudo dhclient -6 -v eth0
echo # 或 systemd-networkd: networkctl status
echo.
echo # ping6测试
echo ping6 -c 4 2001:DB8:ACAD:10::1
echo ping6 -c 4 -s 1400 -M do 2001:DB8:ACAD::1   # PMTUD测试
echo.
echo # traceroute6
echo traceroute6 2001:DB8:ACAD::1
echo # 或 mtr -6 2001:DB8:ACAD::1
echo.
echo # 查看邻居表
echo ip -6 neigh show
echo.
echo # DNS解析
echo dig AAAA teaching.campus6.example.edu @2001:DB8:ACAD::53
echo.
echo # curl测试
echo curl -6 -v 'http://[2001:DB8:ACAD:1::10]/'
echo.
echo # 查看组播
echo ip -6 maddr show
echo.
echo # 抓包调试
echo sudo tcpdump -i eth0 -n ip6
echo sudo tcpdump -i eth0 -n icmp6
