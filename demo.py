#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
消息重要性评分演示脚本
"""

import sys
import os
from datetime import datetime, timedelta

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.importance import (
    ImportanceConfig,
    ImportanceScorer,
    MessageType,
)


def demo_basic_usage():
    """基础使用演示"""
    print("="*70)
    print("🎯 基础使用演示")
    print("="*70)
    
    # 创建评分器
    config = ImportanceConfig()
    scorer = ImportanceScorer(config)
    now = datetime.now()
    
    # 测试消息
    messages = [
        ("你好", MessageType.NORMAL_CHAT, 0),
        ("这个 bug 怎么修复？代码一直报错，紧急！", MessageType.USER_QUERY, 5),
        ("投资建议：建议买入长江电力，设置止损位 26.00，目标价 30.00", MessageType.ASSISTANT_RESPONSE, 10),
        ("系统错误：连接超时", MessageType.ERROR_MESSAGE, 0),
    ]
    
    print()
    for i, (content, msg_type, interactions) in enumerate(messages, 1):
        score = scorer.score(
            content=content,
            timestamp=now,
            message_type=msg_type,
            interaction_count=interactions,
        )
        
        print(f"消息 {i}: {content[:40]}...")
        print(f"  总分：{score.total_score:.4f}")
        print(f"  维度：长度={score.length_score:.2f}, 关键词={score.keywords_score:.2f}, "
              f"互动={score.interaction_score:.2f}, 新鲜度={score.recency_score:.2f}, "
              f"类型={score.type_score:.2f}")
        print()
    
    print("="*70)


def demo_time_decay():
    """时间衰减演示"""
    print("="*70)
    print("⏰ 时间衰减演示")
    print("="*70)
    
    config = ImportanceConfig()
    scorer = ImportanceScorer(config)
    now = datetime.now()
    
    # 不同时间的消息
    time_offsets = [0, 1, 6, 12, 24, 48, 168]  # 小时
    content = "这是一条测试消息"
    
    print()
    print(f"{'时间 (小时)':<12} {'新鲜度评分':<12} {'总分':<12}")
    print("-"*40)
    
    for hours in time_offsets:
        timestamp = now - timedelta(hours=hours)
        score = scorer.score(
            content=content,
            timestamp=timestamp,
            message_type=MessageType.NORMAL_CHAT,
        )
        
        print(f"{hours:<12} {score.recency_score:<12.4f} {score.total_score:<12.4f}")
    
    print("="*70)


def demo_keyword_impact():
    """关键词影响演示"""
    print("="*70)
    print("🔑 关键词影响演示")
    print("="*70)
    
    config = ImportanceConfig()
    scorer = ImportanceScorer(config)
    now = datetime.now()
    
    # 不同关键词密度的消息
    messages = [
        "今天天气不错",
        "今天天气不错 出去走走",
        "代码 bug 修复 错误 异常",
        "代码 bug 修复 错误 异常 实现 功能 配置 部署 测试 性能 优化",
    ]
    
    print()
    print(f"{'消息':<40} {'关键词数':<8} {'关键词评分':<12}")
    print("-"*65)
    
    for content in messages:
        score = scorer.score(
            content=content,
            timestamp=now,
        )
        
        print(f"{content[:38]:<40} {score.keyword_count:<8} {score.keywords_score:<12.4f}")
    
    print("="*70)


def demo_batch_scoring():
    """批量评分演示"""
    print("="*70)
    print("📦 批量评分演示")
    print("="*70)
    
    config = ImportanceConfig()
    scorer = ImportanceScorer(config)
    now = datetime.now()
    
    # 模拟会话消息
    messages = [
        {"content": "你好，我想咨询一下投资问题", "timestamp": now - timedelta(hours=2)},
        {"content": "好的，请问您想了解什么？", "timestamp": now - timedelta(hours=1.9)},
        {"content": "我想买入长江电力，有什么建议？", "timestamp": now - timedelta(hours=1.8)},
        {"content": "建议：当前价 26.87，可以分批建仓", "timestamp": now - timedelta(hours=1.7)},
        {"content": "止损位设置多少？", "timestamp": now - timedelta(hours=1.6)},
        {"content": "建议止损位 26.00，目标价 30.00", "timestamp": now - timedelta(hours=1.5)},
        {"content": "好的，谢谢", "timestamp": now - timedelta(hours=1.4)},
        {"content": "不客气", "timestamp": now - timedelta(hours=1.3)},
    ]
    
    print()
    scores = scorer.batch_score(messages)
    
    # 计算阈值
    threshold = scorer.get_importance_threshold(messages)
    print(f"推荐阈值：{threshold:.4f}")
    print()
    
    print(f"{'#':<3} {'内容':<35} {'总分':<8} {'分类':<8}")
    print("-"*60)
    
    important_count = 0
    normal_count = 0
    
    for i, (msg, score) in enumerate(zip(messages, scores), 1):
        category = "重要" if score.total_score >= threshold else "普通"
        if category == "重要":
            important_count += 1
        else:
            normal_count += 1
        
        content = msg["content"][:33] + "..." if len(msg["content"]) > 35 else msg["content"]
        print(f"{i:<3} {content:<35} {score.total_score:<8.4f} {category:<8}")
    
    print()
    print(f"重要消息：{important_count} 条 | 普通消息：{normal_count} 条")
    print("="*70)


def demo_compression_recommendation():
    """压缩建议演示"""
    print("="*70)
    print("🗜️ 压缩建议演示")
    print("="*70)
    
    config = ImportanceConfig()
    scorer = ImportanceScorer(config)
    now = datetime.now()
    
    # 模拟长会话
    messages = [
        {"content": "你好", "timestamp": now - timedelta(hours=24)},
        {"content": "你好，有什么可以帮助你的？", "timestamp": now - timedelta(hours=23.9)},
        {"content": "我想问一下关于代码优化的问题", "timestamp": now - timedelta(hours=23.8)},
        {"content": "好的，请问是什么方面的优化？", "timestamp": now - timedelta(hours=23.7)},
        {"content": "Python 代码性能优化，有什么建议？", "timestamp": now - timedelta(hours=23.6)},
        {"content": "建议使用 profile 工具分析瓶颈", "timestamp": now - timedelta(hours=23.5)},
        {"content": "具体怎么用？", "timestamp": now - timedelta(hours=23.4)},
        {"content": "import cProfile; cProfile.run('your_code()')", "timestamp": now - timedelta(hours=23.3)},
        {"content": "好的，我试试", "timestamp": now - timedelta(hours=23.2)},
        {"content": "好的，有问题随时问我", "timestamp": now - timedelta(hours=23.1)},
        {"content": "谢谢", "timestamp": now - timedelta(hours=23)},
        {"content": "不客气", "timestamp": now - timedelta(hours=22.9)},
    ]
    
    print()
    scores = scorer.batch_score(messages)
    threshold = scorer.get_importance_threshold(messages)
    
    # 分类消息
    important_msgs = []
    normal_msgs = []
    
    for msg, score in zip(messages, scores):
        if score.total_score >= threshold:
            important_msgs.append((msg, score))
        else:
            normal_msgs.append((msg, score))
    
    print(f"原始消息数：{len(messages)}")
    print(f"重要消息数：{len(important_msgs)}")
    print(f"普通消息数：{len(normal_msgs)}")
    print()
    
    print("建议保留的重要消息:")
    for msg, score in important_msgs:
        print(f"  - {msg['content']} (评分：{score.total_score:.4f})")
    
    print()
    print("可压缩/删除的普通消息:")
    for msg, score in normal_msgs:
        print(f"  - {msg['content']} (评分：{score.total_score:.4f})")
    
    print()
    compression_rate = len(normal_msgs) / len(messages) * 100
    print(f"压缩率：{compression_rate:.1f}%")
    print("="*70)


if __name__ == "__main__":
    print("\n🎯 消息重要性评分演示系统\n")
    
    demo_basic_usage()
    demo_time_decay()
    demo_keyword_impact()
    demo_batch_scoring()
    demo_compression_recommendation()
    
    print("\n✅ 所有演示完成！\n")
