# IPv6 校园网 — 测试验证工具集

| 文件 | 类型 | 用途 | 运行环境 |
|------|------|------|----------|
| `01-cisco-verify.bat` | Cisco CLI 脚本 | 设备端 show 命令批量验证 | Cisco IOS 特权模式 |
| `02-client-tests.bat` | 批处理 | 客户端 ping6/DNS/HTTP 测试 | Windows CMD / Linux |
| `03-wireshark-filters.txt` | 过滤表达式 | 抓包分析 (DHCPv6/ICMPv6/ESP/OSPFv3) | Wireshark / tcpdump |
| `04-auto-test.py` | Python 脚本 | 自动化端到端测试 + HTML 报告 | Python 3.7+ (Win/Linux) |
| `05-ssh-verify.sh` | Bash 脚本 | SSH 远程批量检查 Cisco 设备 | Linux (需 sshpass) |

## 快速使用

```bash
# 1. 客户端快速测试
python verify/04-auto-test.py --quick

# 2. 完整测试 + HTML报告
python verify/04-auto-test.py --full --report

# 3. SSH远程批量验证 (Linux)
export SSH_PASS="your_password"
bash verify/05-ssh-verify.sh all
```
