#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI 交易信号生成示例

演示如何使用 NewAPI 生成交易信号并与 AIAutoDeal 集成
"""

import asyncio
import sys
from datetime import datetime

# Windows UTF-8 编码支持
if sys.platform == "win32":
    import codecs
    sys.stdout = codecs.getwriter("utf-8")(sys.stdout.detach())


# 模拟导入（实际使用时需要安装项目）
try:
    from aiautodeal.adapters.ai import NewAPIClient, system_message, user_message
    from aiautodeal.config import settings
    INSTALLED = True
except ImportError:
    print("⚠️  项目未安装，使用模拟模式")
    INSTALLED = False
    import httpx


# 模拟市场数据
SAMPLE_MARKET_DATA = {
    "AAPL": {
        "price": 175.50,
        "change_pct": 2.3,
        "volume": 52400000,
        "avg_volume": 48000000,
        "rsi": 58,
        "macd": "bullish_crossover",
        "ma_50": 170.20,
        "ma_200": 180.50,
        "sentiment": "positive",
        "news": "新产品发布会成功",
    },
    "TSLA": {
        "price": 245.80,
        "change_pct": -1.5,
        "volume": 95000000,
        "avg_volume": 100000000,
        "rsi": 42,
        "macd": "bearish",
        "ma_50": 250.00,
        "ma_200": 255.00,
        "sentiment": "neutral",
        "news": "季度交付量低于预期",
    },
}


async def generate_ai_signal_direct(symbol: str, market_data: dict) -> dict:
    """
    直接使用 httpx 生成交易信号（不依赖项目安装）
    """
    API_KEY = "sk-x7Dfpt1Xayuxqxuce8Gu0eqmw81KIqOkeXZhA2h0Z2tZwZka"
    BASE_URL = "https://newapi.letuzhixing.com/v1"

    # 构建市场分析提示词
    prompt = f"""
分析以下市场数据并生成交易信号：

【标的信息】
标的: {symbol}
当前价格: ${market_data['price']}
24h 涨跌: {market_data['change_pct']:+.2f}%
成交量: {market_data['volume']:,} (平均: {market_data['avg_volume']:,})

【技术指标】
RSI(14): {market_data['rsi']} {"(超买)" if market_data['rsi'] > 70 else "(超卖)" if market_data['rsi'] < 30 else "(中性)"}
MACD: {market_data['macd']}
50日均线: ${market_data['ma_50']}
200日均线: ${market_data['ma_200']}
价格位置: 价格 {"高于" if market_data['price'] > market_data['ma_50'] else "低于"} 50日均线

【基本面】
市场情绪: {market_data['sentiment']}
最新消息: {market_data['news']}

【任务】
基于以上信息，生成一个交易信号。请严格按照以下格式输出：

格式: DIRECTION|CONFIDENCE|REASON

其中：
- DIRECTION: LONG（做多）、SHORT（做空）或 FLAT（观望）
- CONFIDENCE: 0.0-1.0 的置信度（保留两位小数）
- REASON: 简短的分析原因（不超过50字）

示例: LONG|0.75|技术面强势突破，MACD金叉且成交量放大

请直接输出，不要有其他内容。
"""

    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": "你是一位专业的量化交易分析师，擅长技术分析和基本面分析。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.3,  # 较低温度保证输出稳定
        "max_tokens": 200,
        "stream": False,
    }

    async with httpx.AsyncClient(
        base_url=BASE_URL,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}",
        },
        timeout=30.0,
    ) as client:
        response = await client.post("/chat/completions", json=payload)
        response.raise_for_status()
        data = response.json()

        content = data["choices"][0]["message"]["content"].strip()
        usage = data.get("usage", {})

        # 解析响应
        try:
            parts = content.split("|")
            if len(parts) >= 3:
                return {
                    "symbol": symbol,
                    "direction": parts[0].strip(),
                    "confidence": float(parts[1].strip()),
                    "reason": parts[2].strip(),
                    "raw_content": content,
                    "tokens_used": usage.get("total_tokens", 0),
                    "timestamp": datetime.now().isoformat(),
                }
            else:
                # 格式不正确，返回原始内容
                return {
                    "symbol": symbol,
                    "direction": "FLAT",
                    "confidence": 0.0,
                    "reason": "AI 响应格式错误",
                    "raw_content": content,
                    "tokens_used": usage.get("total_tokens", 0),
                    "timestamp": datetime.now().isoformat(),
                }
        except (ValueError, IndexError) as e:
            return {
                "symbol": symbol,
                "direction": "FLAT",
                "confidence": 0.0,
                "reason": f"解析错误: {e}",
                "raw_content": content,
                "tokens_used": usage.get("total_tokens", 0),
                "timestamp": datetime.now().isoformat(),
            }


async def generate_ai_signal_integrated(symbol: str, market_data: dict) -> dict:
    """
    使用 AIAutoDeal 集成的客户端生成信号（需要项目安装）
    """
    from aiautodeal.services.container import get_ai_client

    client = get_ai_client()

    prompt = f"""
分析市场数据并生成交易信号：
标的: {symbol}
价格: ${market_data['price']} ({market_data['change_pct']:+.2f}%)
RSI: {market_data['rsi']}
MACD: {market_data['macd']}

输出格式: DIRECTION|CONFIDENCE|REASON
"""

    response = await client.chat(
        [system_message("你是量化交易分析师"), user_message(prompt)], temperature=0.3
    )

    parts = response.content.strip().split("|")
    return {
        "symbol": symbol,
        "direction": parts[0].strip(),
        "confidence": float(parts[1].strip()),
        "reason": parts[2].strip(),
        "tokens_used": response.total_tokens,
        "timestamp": datetime.now().isoformat(),
    }


def print_signal(signal: dict) -> None:
    """格式化打印交易信号"""
    print(f"\n{'=' * 60}")
    print(f"📊 交易信号 - {signal['symbol']}")
    print(f"{'=' * 60}")

    # 方向图标
    direction_icon = {
        "LONG": "📈",
        "SHORT": "📉",
        "FLAT": "➡️",
    }.get(signal["direction"], "❓")

    print(f"{direction_icon} 方向: {signal['direction']}")

    # 置信度条
    confidence = signal["confidence"]
    bar_length = int(confidence * 20)
    bar = "█" * bar_length + "░" * (20 - bar_length)
    print(f"🎯 置信度: {confidence:.2f} [{bar}]")

    print(f"💡 原因: {signal['reason']}")
    print(f"⏰ 时间: {signal['timestamp']}")
    print(f"🔢 Token: {signal['tokens_used']}")

    # 建议
    if signal["direction"] == "LONG" and confidence >= 0.7:
        print(f"\n✅ 建议: 考虑建立多头仓位（置信度较高）")
    elif signal["direction"] == "SHORT" and confidence >= 0.7:
        print(f"\n⚠️  建议: 考虑建立空头仓位（置信度较高）")
    elif signal["direction"] == "FLAT" or confidence < 0.5:
        print(f"\n🛑 建议: 暂时观望（信号不明确）")
    else:
        print(f"\n⚡ 建议: 可小仓位尝试（中等置信度）")

    print(f"{'=' * 60}")


async def main():
    """主函数"""
    print("=" * 60)
    print("  AIAutoDeal - AI 交易信号生成示例")
    print("=" * 60)
    print("\n📝 说明:")
    print("  本示例演示如何使用 NewAPI 生成交易信号")
    print("  使用模拟市场数据进行分析\n")

    # 选择实现方式
    if INSTALLED:
        print("✓ 检测到项目已安装，使用集成客户端")
        generate_func = generate_ai_signal_integrated
    else:
        print("⚠️  项目未安装，使用独立实现")
        generate_func = generate_ai_signal_direct

    # 分析所有标的
    for symbol, market_data in SAMPLE_MARKET_DATA.items():
        try:
            print(f"\n🔍 正在分析 {symbol}...")
            signal = await generate_func(symbol, market_data)
            print_signal(signal)

            # 暂停一下避免请求过快
            await asyncio.sleep(1)

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 402:
                print(f"\n❌ {symbol} 分析失败: API 账户余额不足")
                print("   请访问 NewAPI 平台充值后重试")
                break
            else:
                print(f"\n❌ {symbol} 分析失败: HTTP {e.response.status_code}")
                print(f"   错误: {e.response.text}")
        except Exception as e:
            print(f"\n❌ {symbol} 分析失败: {e}")

    # 总结
    print("\n" + "=" * 60)
    print("📖 更多信息")
    print("=" * 60)
    print("  - 文档: docs/newapi_integration.md")
    print("  - 配置: .env.example")
    print("  - 测试: python scripts/test_newapi_simple.py")
    print("=" * 60)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n⏹️  程序被用户中断")
    except Exception as e:
        print(f"\n\n❌ 程序错误: {e}")
        import traceback

        traceback.print_exc()
