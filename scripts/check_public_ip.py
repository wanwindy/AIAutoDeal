#!/usr/bin/env python3
"""
检查公网IP地址
"""

import requests
import json

def get_public_ip():
    """获取当前公网IP地址"""
    print("=== 获取公网IP地址 ===")

    # 多个IP检查服务
    ip_services = [
        {
            'name': 'ipify',
            'url': 'https://api.ipify.org?format=json',
            'ip_field': 'ip'
        },
        {
            'name': 'ip-api',
            'url': 'http://ip-api.com/json/',
            'ip_field': 'query'
        },
        {
            'name': 'ipinfo',
            'url': 'https://ipinfo.io/json',
            'ip_field': 'ip'
        },
        {
            'name': 'myip',
            'url': 'https://api.myip.com',
            'ip_field': 'ip'
        }
    ]

    results = []

    for service in ip_services:
        try:
            print(f"\n检查 {service['name']}...")
            response = requests.get(service['url'], timeout=10)
            if response.status_code == 200:
                data = response.json()
                ip = data.get(service['ip_field'])
                if ip:
                    results.append(ip)
                    print(f"[OK] IP地址: {ip}")

                    # 显示额外信息（如果有）
                    if 'country' in data:
                        print(f"    国家: {data.get('country', 'N/A')}")
                    if 'city' in data:
                        print(f"    城市: {data.get('city', 'N/A')}")
                    if 'org' in data:
                        print(f"    ISP: {data.get('org', 'N/A')}")
                else:
                    print(f"[ERROR] 无法解析IP地址")
            else:
                print(f"[ERROR] HTTP错误: {response.status_code}")
        except Exception as e:
            print(f"[ERROR] 请求失败: {e}")

    # 统计结果
    if results:
        unique_ips = list(set(results))
        print(f"\n=== 检测结果 ===")

        if len(unique_ips) == 1:
            print(f"✅ 公网IP地址: {unique_ips[0]}")
            print("这是你需要在OKX API白名单中填写的IP地址")
        else:
            print(f"⚠️ 检测到多个IP地址: {unique_ips}")
            print("建议使用第一个检测结果，或者检查是否使用了代理")

        return unique_ips[0]
    else:
        print("❌ 无法获取IP地址")
        return None

def check_ip_with_proxy():
    """通过代理检查IP地址"""
    print("\n=== 通过代理检查IP地址 ===")

    proxies = {
        'http': 'http://127.0.0.1:10808',
        'https': 'http://127.0.0.1:10808',
    }

    try:
        response = requests.get('https://api.ipify.org?format=json', proxies=proxies, timeout=10)
        if response.status_code == 200:
            data = response.json()
            proxy_ip = data.get('ip')
            print(f"✅ 代理IP地址: {proxy_ip}")
            return proxy_ip
        else:
            print(f"❌ 代理请求失败: {response.status_code}")
            return None
    except Exception as e:
        print(f"❌ 代理连接失败: {e}")
        return None

def generate_okx_whitelist_guide():
    """生成OKX IP白名单配置指南"""
    print("\n" + "="*60)
    print("OKX API IP白名单配置指南")
    print("="*60)

    direct_ip = get_public_ip()
    proxy_ip = check_ip_with_proxy()

    print(f"""
📋 配置步骤：

1. 访问OKX模拟盘API管理页面：
   https://www.okx.com/account/testnet-api

2. 选择要修改的API密钥，或创建新的API密钥

3. 在IP白名单设置中填写以下IP地址：
""")

    if direct_ip:
        print(f"   直接连接IP: {direct_ip}")

    if proxy_ip and proxy_ip != direct_ip:
        print(f"   代理连接IP: {proxy_ip}")
        print(f"   (如果你通过代理访问，请使用代理IP)")

    if direct_ip:
        print(f"""
4. 填写格式说明：
   - 单个IP: {direct_ip}
   - 多个IP: {direct_ip},8.8.8.8,1.1.1.1
   - IP段: {direct_ip.rsplit('.', 1)[0]}.0/24
   - 无限制: 0.0.0.0/0 (不推荐，仅用于测试)

5. 安全建议：
   - 优先使用你的固定公网IP地址
   - 如果IP地址经常变化，考虑使用动态DNS服务
   - 不要设置0.0.0.0/0，除非是测试环境
   - 定期检查和更新IP白名单

6. 常见问题：
   - 如果使用代理，需要填写代理服务器的IP
   - 如果使用VPN，需要填写VPN出口IP
   - 如果IP地址变化，需要及时更新白名单
   - 家庭宽带IP可能动态分配，需要定期检查
""")

def main():
    """主函数"""
    print("OKX API IP白名单配置助手")
    print("=" * 50)

    generate_okx_whitelist_guide()

if __name__ == "__main__":
    main()