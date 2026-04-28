#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
时间衰减因子演示脚本
"""

import sys
import os
from datetime import datetime, timedelta

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.decay import (
    DecayConfig,
    DecayCalculator,
    DecayModel,
)


def demo_decay_models():
    """衰减模型演示"""
    print("="*70)
    print("⏰ 时间衰减模型演示")
    print("="*70)
    
    calculator = DecayCalculator()
    now = datetime.now()
    original_score = 1.0
    
    # 不同时间点
    time_points = [0, 1, 3, 6, 12, 24, 48, 72, 168]  # 小时
    
    print(f"\n{'时间 (小时)':<12} {'指数衰减':<12} {'线性衰减':<12} {'对数衰减':<12} {'分段衰减':<12}")
    print("-"*65)
    
    for hours in time_points:
        timestamp = now - timedelta(hours=hours)
        
        # 指数衰减
        exp_config = DecayConfig(model=DecayModel.EXPONENTIAL)
        exp_calc = DecayCalculator(exp_config)
        exp_result = exp_calc.calculate(original_score, timestamp)
        
        # 线性衰减
        lin_config = DecayConfig(model=DecayModel.LINEAR)
        lin_calc = DecayCalculator(lin_config)
        lin_result = lin_calc.calculate(original_score, timestamp)
        
        # 对数衰减
        log_config = DecayConfig(model=DecayModel.LOGARITHMIC)
        log_calc = DecayCalculator(log_config)
        log_result = log_calc.calculate(original_score, timestamp)
        
        # 分段衰减
        piece_config = DecayConfig(model=DecayModel.PIECEWISE)
        piece_calc = DecayCalculator(piece_config)
        piece_result = piece_calc.calculate(original_score, timestamp)
        
        print(f"{hours:<12} {exp_result.decay_factor:<12.4f} {lin_result.decay_factor:<12.4f} "
              f"{log_result.decay_factor:<12.4f} {piece_result.decay_factor:<12.4f}")
    
    print("="*70)


def demo_half_life():
    """半衰期演示"""
    print("="*70)
    print("📊 半衰期影响演示")
    print("="*70)
    
    now = datetime.now()
    original_score = 1.0
    
    # 不同半衰期
    half_lives = [3, 7, 14, 24]  # 小时
    
    print(f"\n{'时间 (小时)':<12}", end="")
    for hl in half_lives:
        print(f"{hl}h 半衰期  ", end="")
    print()
    print("-"*(12 + 14*len(half_lives)))
    
    time_points = [0, 3, 6, 12, 24, 48]
    
    for hours in time_points:
        timestamp = now - timedelta(hours=hours)
        print(f"{hours:<12}", end="")
        
        for hl in half_lives:
            config = DecayConfig(model=DecayModel.EXPONENTIAL, exp_half_life_hours=hl)
            calc = DecayCalculator(config)
            result = calc.calculate(original_score, timestamp)
            print(f"{result.decay_factor:<14.4f}", end="")
        
        print()
    
    print("="*70)


def demo_combined_scoring():
    """综合评分演示"""
    print("="*70)
    print("🎯 综合评分演示 (重要性 + 衰减)")
    print("="*70)
    
    from src.importance import ImportanceScorer, MessageType
    
    importance_scorer = ImportanceScorer()
    decay_calculator = DecayCalculator()
    now = datetime.now()
    
    # 模拟消息
    messages = [
        {"content": "紧急 bug 修复", "hours_ago": 0, "type": MessageType.USER_QUERY, "interactions": 10},
        {"content": "投资建议", "hours_ago": 6, "type": MessageType.ASSISTANT_RESPONSE, "interactions": 5},
        {"content": "普通聊天", "hours_ago": 12, "type": MessageType.NORMAL_CHAT, "interactions": 0},
        {"content": "系统通知", "hours_ago": 24, "type": MessageType.SYSTEM_MESSAGE, "interactions": 0},
        {"content": "旧消息", "hours_ago": 72, "type": MessageType.NORMAL_CHAT, "interactions": 0},
    ]
    
    print(f"\n{'消息':<20} {'时间':<8} {'重要性':<10} {'衰减':<10} {'综合评分':<10}")
    print("-"*65)
    
    for msg in messages:
        # 计算重要性评分
        importance_result = importance_scorer.score(
            content=msg["content"],
            timestamp=now - timedelta(hours=msg["hours_ago"]),
            message_type=msg["type"],
            interaction_count=msg["interactions"],
        )
        
        # 计算衰减
        decay_result = decay_calculator.calculate(
            original_score=importance_result.total_score,
            timestamp=now - timedelta(hours=msg["hours_ago"]),
        )
        
        print(f"{msg['content']:<20} {msg['hours_ago']}h      "
              f"{importance_result.total_score:<10.4f} {decay_result.decay_factor:<10.4f} "
              f"{decay_result.decay_score:<10.4f}")
    
    print("="*70)


def demo_custom_decay():
    """自定义衰减演示"""
    print("="*70)
    print("🔧 自定义衰减函数演示")
    print("="*70)
    
    import math
    
    # 定义自定义衰减函数 (S 型曲线)
    def sigmoid_decay(hours_old: float) -> float:
        """S 型衰减曲线"""
        return 1.0 / (1.0 + math.exp(hours_old - 12))
    
    config = DecayConfig(
        model=DecayModel.CUSTOM,
        custom_func=sigmoid_decay,
    )
    calculator = DecayCalculator(config)
    now = datetime.now()
    
    time_points = [0, 6, 12, 18, 24, 36, 48]
    
    print(f"\n{'时间 (小时)':<12} {'衰减因子':<12}")
    print("-"*30)
    
    for hours in time_points:
        timestamp = now - timedelta(hours=hours)
        result = calculator.calculate(1.0, timestamp)
        print(f"{hours:<12} {result.decay_factor:<12.4f}")
    
    print("="*70)


if __name__ == "__main__":
    print("\n⏰ 时间衰减因子演示系统\n")
    
    demo_decay_models()
    demo_half_life()
    demo_combined_scoring()
    demo_custom_decay()
    
    print("\n✅ 所有演示完成！\n")
