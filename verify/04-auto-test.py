#!/usr/bin/env python3
"""
IPv6 校园网自动化测试脚本
支持: ping6连通性 / DHCPv6验证 / DNS解析 / 路径发现 / 报告生成

用法:
  python 04-auto-test.py              # 交互模式
  python 04-auto-test.py --quick      # 快速连通性检查
  python 04-auto-test.py --full       # 完整测试套件
  python 04-auto-test.py --report     # 生成HTML报告

前置条件:
  - Python 3.7+
  - 本机已获取IPv6地址 (2001:DB8:ACAD::/48范围内)
  - Windows: 系统自带ping/tracert/nslookup
  - Linux:   系统自带ping6/traceroute6/dig
"""

import subprocess, sys, json, socket, time, re, argparse, os
from datetime import datetime
from pathlib import Path

# ============================================================
#  测试目标配置 (按实际环境修改)
# ============================================================
TARGETS = {
    "gateway_teaching":  "2001:DB8:ACAD:10::1",
    "gateway_office":    "2001:DB8:ACAD:20::1",
    "gateway_dorm":      "2001:DB8:ACAD:30::1",
    "dns_server":        "2001:DB8:ACAD::53",
    "core_loopback":     "2001:DB8:ACAD::1",
    "border_router":     "2001:DB8:ACAD::2",
    "web_server":        "2001:DB8:ACAD:1::10",
    "ntp_server":        "2001:DB8:ACAD::10",
}

# 测试用域名
DOMAINS = [
    "teaching.campus6.example.edu",
    "office.campus6.example.edu",
    "dorm.campus6.example.edu",
]

# 全网关键节点(用于traceroute收集)
TRACE_TARGETS = [
    "2001:DB8:ACAD::1",
    "2001:DB8:ACAD::2",
    "2001:DB8:ACAD:FF::1",
]

RESULTS = {"timestamp": "", "tests": [], "summary": {}}

# ============================================================
#  OS检测与命令选择
# ============================================================
IS_WINDOWS = sys.platform == "win32"

def cmd_ping6(target, count=4, size=None, df=False):
    """跨平台ping6封装"""
    if IS_WINDOWS:
        args = ["ping", "-6", "-n", str(count)]
        if size:
            args += ["-l", str(size)]
        if df:
            args += ["-f"]
    else:
        args = ["ping6", "-c", str(count)]
        if size:
            args += ["-s", str(size)]
        if df:
            args += ["-M", "do"]
    args.append(target)
    return run_cmd(args, timeout=15)

def cmd_traceroute6(target):
    """跨平台traceroute6封装"""
    if IS_WINDOWS:
        args = ["tracert", "-6", "-d", "-w", "2000", target]
        timeout = 120
    else:
        args = ["traceroute6", "-n", "-w", "2", target]
        timeout = 60
    return run_cmd(args, timeout=timeout)

def cmd_dns_query(name, server):
    """跨平台DNS查询封装 (AAAA记录)"""
    if IS_WINDOWS:
        args = ["nslookup", "-type=AAAA", name, server]
    else:
        args = ["dig", "AAAA", name, f"@{server}", "+short"]
    return run_cmd(args, timeout=8)

def cmd_curl(url):
    """跨平台HTTP测试"""
    args = ["curl", "-6", "-s", "-o", "NUL" if IS_WINDOWS else "/dev/null",
            "-w", "%{http_code}", "--connect-timeout", "5", url]
    return run_cmd(args, timeout=10)

def cmd_show_local_ipv6():
    """获取本机IPv6地址"""
    if IS_WINDOWS:
        return run_cmd(["ipconfig"], timeout=5)
    else:
        return run_cmd(["ip", "-6", "addr", "show"], timeout=5)

# ============================================================
#  核心工具函数
# ============================================================
def run_cmd(args, timeout=10):
    """执行命令并返回 (returncode, stdout, stderr)"""
    try:
        p = subprocess.run(args, capture_output=True, text=True,
                           timeout=timeout, shell=False)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, "", "TIMEOUT"
    except FileNotFoundError:
        return -2, "", f"COMMAND_NOT_FOUND: {args[0]}"

def log_result(name, status, detail="", duration=0):
    """记录测试结果"""
    result = {
        "name": name,
        "status": status,       # PASS / FAIL / SKIP / WARN
        "detail": str(detail)[:500],
        "duration_ms": round(duration * 1000, 1),
        "time": datetime.now().strftime("%H:%M:%S"),
    }
    RESULTS["tests"].append(result)
    mark = {"PASS": "[√]", "FAIL": "[×]", "SKIP": "[-]", "WARN": "[!]"}.get(status, "[?]")
    print(f"  {mark} {name:<45s} {detail[:80]}")
    return result

# ============================================================
#  测试用例
# ============================================================
def test_local_ipv6():
    """检查本机是否已获取IPv6地址"""
    print("\n--- 测试: 本机IPv6地址 ---")
    rc, out, err = cmd_show_local_ipv6()
    if rc != 0:
        return log_result("本机IPv6地址检查", "FAIL", "无法执行ipconfig/ip命令")
    # 检查是否包含校园网前缀
    has_global = "2001:DB8:ACAD" in out.upper() or "2001:db8:acad" in out
    has_local = "fe80:" in out.lower()
    if has_global:
        return log_result("本机IPv6地址检查", "PASS", "已获取全局单播地址")
    elif has_local:
        return log_result("本机IPv6地址检查", "WARN", "仅有链路本地地址, 未获取GUA(DHCPv6可能异常)")
    else:
        return log_result("本机IPv6地址检查", "FAIL", "无任何IPv6地址, 检查网络连接")

def test_ping(target_name):
    """ping6连通性测试"""
    target = TARGETS[target_name]
    print(f"\n--- 测试: Ping [{target_name}] → {target} ---")
    t0 = time.time()
    rc, out, err = cmd_ping6(target, count=4)
    duration = time.time() - t0
    if rc == 0:
        # 提取丢包率和平均延迟
        # Windows: "丢失 = 0 (0% 丢失)"
        # Linux:   "0% packet loss"
        loss_match = re.search(r'(\d+)%', out)
        loss = loss_match.group(1) if loss_match else "?"
        # 提取平均延迟
        avg_match = re.search(r'平均\s*=\s*(\d+)ms|avg[^=]*=\s*([\d.]+)/', out + err)
        avg = avg_match.group(1) if avg_match else "?"
        return log_result(f"Ping {target_name}",
                         "PASS", f"丢包率={loss}% 平均={avg}ms", duration)
    else:
        return log_result(f"Ping {target_name}",
                         "FAIL", f"不可达 (rc={rc}) {err[:60]}", duration)

def test_traceroute(target_name):
    """路径追踪测试"""
    target = TARGETS.get(target_name, target_name)
    print(f"\n--- 测试: Traceroute → {target} ---")
    t0 = time.time()
    rc, out, err = cmd_traceroute6(target)
    duration = time.time() - t0
    if rc == 0:
        hops = len([l for l in out.split('\n') if l.strip() and l[0].isdigit()])
        return log_result(f"Trace {target_name}",
                         "PASS", f"路径可达, 约{hops}跳", duration)
    else:
        return log_result(f"Trace {target_name}",
                         "FAIL", f"路径追踪失败 {err[:60]}", duration)

def test_dns(domain):
    """DNS AAAA记录解析测试"""
    dns_server = TARGETS["dns_server"]
    print(f"\n--- 测试: DNS [{domain}] → {dns_server} ---")
    t0 = time.time()
    rc, out, err = cmd_dns_query(domain, dns_server)
    duration = time.time() - t0
    if rc == 0 and ("2001" in out or "2001" in err):
        return log_result(f"DNS {domain}", "PASS", "AAAA记录解析成功", duration)
    elif rc == 0:
        return log_result(f"DNS {domain}", "WARN",
                         f"查询成功但无AAAA记录 (可能仅返回A记录)", duration)
    else:
        return log_result(f"DNS {domain}", "FAIL",
                         f"解析失败: {err[:60]}", duration)

def test_http(url_name):
    """HTTP/HTTPS连通性测试"""
    url = f"http://[{TARGETS[url_name]}]/"
    print(f"\n--- 测试: HTTP → {url} ---")
    t0 = time.time()
    rc, http_code, err = cmd_curl(url)
    duration = time.time() - t0
    status_codes_ok = {"200", "301", "302", "401", "403"}
    if rc == 0 and http_code.strip() in status_codes_ok:
        return log_result(f"HTTP {url_name}", "PASS",
                         f"HTTP {http_code.strip()}", duration)
    elif rc == 0:
        return log_result(f"HTTP {url_name}", "WARN",
                         f"HTTP {http_code.strip()}", duration)
    else:
        return log_result(f"HTTP {url_name}", "FAIL",
                         f"连接失败: {err[:60]}", duration)

def test_pmtud():
    """PMTUD路径MTU发现测试"""
    target = TARGETS["core_loopback"]
    print(f"\n--- 测试: PMTUD → {target} ---")

    # 测试1500字节大小包(禁止分片)
    t0 = time.time()
    rc, out, err = cmd_ping6(target, count=2, size=1472, df=True)
    duration_ok = time.time() - t0

    t0 = time.time()
    rc2, out2, err2 = cmd_ping6(target, count=2, size=2000, df=True)
    duration_big = time.time() - t0

    if rc == 0:
        return log_result("PMTUD (MTU发现)", "PASS",
                         f"1472B OK → 路径MTU≥1500", duration_ok)
    elif rc != 0 and rc2 != 0:
        min_mtu = "?"
        # 二分法探测大致MTU
        for s in [1400, 1300, 1200]:
            r, _, _ = cmd_ping6(target, count=1, size=s-8, df=True)
            if r == 0:
                min_mtu = str(s)
                break
        return log_result("PMTUD (MTU发现)", "WARN",
                         f"路径MTU较小~{min_mtu}B, 检查链路", duration_big)
    else:
        return log_result("PMTUD (MTU发现)", "SKIP",
                         "ping不支持-f/M do标志或网络特殊")

def test_cross_subnet():
    """跨子网连通性测试"""
    print("\n--- 测试: 跨子网通信 ---")
    # 测试教学区网关 <-> 办公区网关 (都是core上的SVI, 通过OSPF/直连应互通)
    target = TARGETS["gateway_office"]
    t0 = time.time()
    rc, out, err = cmd_ping6(target, count=3)
    duration = time.time() - t0
    if rc == 0:
        # 获取延迟
        avg_match = re.search(r'平均\s*=\s*(\d+)ms|avg[^=]*=\s*([\d.]+)/', out + err)
        avg = avg_match.group(1) or avg_match.group(2) if avg_match else "?"
        return log_result("跨子网通信(教学→办公)", "PASS",
                         f"子网间路由正常 延迟={avg}ms", duration)
    else:
        return log_result("跨子网通信(教学→办公)", "FAIL",
                         f"子网间不通, 检查OSPFv3路由", duration)

def generate_report():
    """生成测试报告"""
    total = len(RESULTS["tests"])
    passed = sum(1 for t in RESULTS["tests"] if t["status"] == "PASS")
    failed = sum(1 for t in RESULTS["tests"] if t["status"] == "FAIL")
    warned = sum(1 for t in RESULTS["tests"] if t["status"] == "WARN")
    skipped = sum(1 for t in RESULTS["tests"] if t["status"] == "SKIP")

    RESULTS["timestamp"] = datetime.now().isoformat()
    RESULTS["summary"] = {
        "total": total, "passed": passed, "failed": failed,
        "warned": warned, "skipped": skipped,
        "pass_rate": f"{passed/max(total,1)*100:.1f}%"
    }

    print("\n" + "=" * 65)
    print("  测试报告")
    print("=" * 65)
    print(f"  总测试数: {total}  通过: {passed}  失败: {failed}  警告: {warned}")
    print(f"  通过率:   {RESULTS['summary']['pass_rate']}")
    print("=" * 65)

    if failed > 0:
        print("\n 失败项:")
        for t in RESULTS["tests"]:
            if t["status"] == "FAIL":
                print(f"    [×] {t['name']}: {t['detail']}")
    if warned > 0:
        print("\n 警告项:")
        for t in RESULTS["tests"]:
            if t["status"] == "WARN":
                print(f"    [!] {t['name']}: {t['detail']}")

    # 保存JSON
    json_path = Path(__file__).parent / "test_report.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(RESULTS, f, indent=2, ensure_ascii=False)
    print(f"\n  JSON报告已保存: {json_path}")
    return RESULTS["summary"]

def generate_html_report():
    """生成HTML报告"""
    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><title>IPv6校园网测试报告</title>
<style>
body{{font-family:'Segoe UI',Arial,sans-serif;margin:20px;background:#f5f5f5}}
h1{{color:#1a73e8}}.summary{{display:flex;gap:15px;margin:20px 0}}
.card{{background:#fff;border-radius:8px;padding:15px 25px;box-shadow:0 2px 4px rgba(0,0,0,.1);text-align:center}}
.card .num{{font-size:2em;font-weight:bold}}.card .label{{color:#666;font-size:.9em}}
.pass{{color:#0a0}}.fail{{color:#d00}}.warn{{color:#e6a100}}.skip{{color:#999}}
table{{width:100%;background:#fff;border-collapse:collapse;border-radius:8px;box-shadow:0 2px 4px rgba(0,0,0,.1)}}
th,td{{padding:10px 15px;text-align:left;border-bottom:1px solid #eee}}
th{{background:#1a73e8;color:#fff}}
tr:hover{{background:#f8f9fa}}.status-PASS{{border-left:4px solid #0a0}}
.status-FAIL{{border-left:4px solid #d00;background:#fff5f5}}
.status-WARN{{border-left:4px solid #e6a100;background:#fffdf5}}
.footer{{margin-top:20px;color:#999;font-size:.85em}}
</style></head><body>
<h1>IPv6 校园网自动化测试报告</h1>
<div class="summary">
<div class="card"><div class="num">{RESULTS['summary']['total']}</div><div class="label">测试总数</div></div>
<div class="card"><div class="num pass">{RESULTS['summary']['passed']}</div><div class="label">通过</div></div>
<div class="card"><div class="num fail">{RESULTS['summary']['failed']}</div><div class="label">失败</div></div>
<div class="card"><div class="num warn">{RESULTS['summary']['warned']}</div><div class="label">警告</div></div>
<div class="card"><div class="num">{RESULTS['summary']['pass_rate']}</div><div class="label">通过率</div></div>
</div>
<table>
<tr><th>时间</th><th>测试项</th><th>状态</th><th>详情</th><th>耗时(ms)</th></tr>
"""
    for t in RESULTS["tests"]:
        status_cn = {"PASS":"通过","FAIL":"失败","WARN":"警告","SKIP":"跳过"}.get(t["status"], t["status"])
        html += f'<tr class="status-{t["status"]}"><td>{t["time"]}</td><td>{t["name"]}</td>'
        html += f'<td><b class="{t["status"].lower()}">{status_cn}</b></td>'
        html += f'<td>{t["detail"]}</td><td>{t["duration_ms"]}</td></tr>\n'

    html += f'</table><div class="footer">生成时间: {RESULTS["timestamp"]} | 测试环境: {sys.platform}</div></body></html>'

    html_path = Path(__file__).parent / "test_report.html"
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"  HTML报告已保存: {html_path}")

# ============================================================
#  主入口
# ============================================================
def main():
    parser = argparse.ArgumentParser(description="IPv6校园网自动化测试工具")
    parser.add_argument("--quick", action="store_true", help="快速连通性检查")
    parser.add_argument("--full", action="store_true", help="完整测试套件")
    parser.add_argument("--report", action="store_true", help="生成HTML报告")
    parser.add_argument("--target", type=str, default="", help="单独测试指定目标")
    args = parser.parse_args()

    print("=" * 65)
    print("  IPv6 校园网自动化测试工具")
    print(f"  时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  平台: {sys.platform}")
    print("=" * 65)

    # ---- 单目标测试模式 ----
    if args.target:
        test_local_ipv6()
        test_ping(args.target)
        test_traceroute(args.target)
        generate_report()
        return

    # ---- 快速模式 ----
    if args.quick or (not args.full):
        print("\n>>> 快速连通性检查模式 <<<")
        test_local_ipv6()
        for name in ["gateway_teaching", "core_loopback", "dns_server", "border_router"]:
            test_ping(name)
        test_dns(DOMAINS[0])
        test_cross_subnet()

    # ---- 完整模式 ----
    if args.full:
        print("\n>>> 完整测试套件 <<<")
        test_local_ipv6()

        print("\n--- 第1轮: 网关连通性 ---")
        for name in ["gateway_teaching", "gateway_office", "gateway_dorm"]:
            test_ping(name)

        print("\n--- 第2轮: 核心设备 ---")
        for name in ["core_loopback", "border_router"]:
            test_ping(name)
            test_traceroute(name)

        print("\n--- 第3轮: 服务测试 ---")
        test_ping("dns_server")
        test_ping("web_server")
        test_ping("ntp_server")
        for domain in DOMAINS:
            test_dns(domain)
        test_http("web_server")

        print("\n--- 第4轮: 高级测试 ---")
        test_pmtud()
        test_cross_subnet()

        print("\n--- 第5轮: 全网路径发现 ---")
        for t in TRACE_TARGETS:
            test_traceroute(t)

    # ---- 生成报告 ----
    generate_report()
    if args.report:
        generate_html_report()

    # 返回退出码
    failed = sum(1 for t in RESULTS["tests"] if t["status"] == "FAIL")
    sys.exit(min(failed, 1))

if __name__ == "__main__":
    main()
