#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
会话管理框架 - 时间衰减因子模块

提供多种时间衰减模型，用于评估消息随时间的重要性降低。

支持的衰减模型:
- 指数衰减 (Exponential Decay)
- 线性衰减 (Linear Decay)
- 对数衰减 (Logarithmic Decay)
- 分段衰减 (Piecewise Decay)
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Callable
from enum import Enum
from datetime import datetime, timedelta
import math


class DecayModel(Enum):
    """衰减模型类型"""
    EXPONENTIAL = "exponential"      # 指数衰减
    LINEAR = "linear"               # 线性衰减
    LOGARITHMIC = "logarithmic"     # 对数衰减
    PIECEWISE = "piecewise"         # 分段衰减
    CUSTOM = "custom"               # 自定义衰减


@dataclass
class DecayConfig:
    """衰减配置"""
    # 模型选择
    model: DecayModel = DecayModel.EXPONENTIAL
    
    # 指数衰减参数
    exp_half_life_hours: float = 7.0    # 半衰期 (小时)
    exp_decay_rate: Optional[float] = None  # 衰减率 (可选，默认由半衰期计算)
    
    # 线性衰减参数
    linear_duration_hours: float = 24.0  # 完全衰减时间 (小时)
    linear_min_score: float = 0.1        # 最小评分
    
    # 对数衰减参数
    log_base: float = 10.0              # 对数底数
    log_scale: float = 1.0              # 缩放因子
    
    # 分段衰减参数
    piecewise_segments: List[Dict[str, Any]] = field(default_factory=lambda: [
        {"hours": 1, "min_score": 0.9},     # 1 小时内保持 0.9
        {"hours": 6, "min_score": 0.5},     # 6 小时内保持 0.5
        {"hours": 24, "min_score": 0.2},    # 24 小时内保持 0.2
        {"hours": float('inf'), "min_score": 0.0},  # 之后趋于 0
    ])
    
    # 自定义衰减函数
    custom_func: Optional[Callable[[float], float]] = None
    
    def __post_init__(self):
        """初始化后处理"""
        # 如果未指定衰减率，根据半衰期计算
        if self.exp_decay_rate is None:
            self.exp_decay_rate = math.log(2) / self.exp_half_life_hours


@dataclass
class DecayResult:
    """衰减计算结果"""
    decay_score: float                # 衰减后评分 (0-1)
    original_score: float             # 原始评分
    hours_old: float                  # 消息年龄 (小时)
    decay_model: DecayModel           # 使用的衰减模型
    decay_factor: float               # 衰减因子
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "decay_score": round(self.decay_score, 4),
            "original_score": round(self.original_score, 4),
            "hours_old": round(self.hours_old, 2),
            "decay_model": self.decay_model.value,
            "decay_factor": round(self.decay_factor, 4),
        }
    
    def __str__(self) -> str:
        return (
            f"衰减结果：{self.decay_score:.4f} "
            f"(原始:{self.original_score:.2f}, 时长:{self.hours_old:.1f}h, "
            f"模型:{self.decay_model.value})"
        )


class DecayCalculator:
    """
    衰减计算器
    
    提供多种时间衰减模型的计算功能。
    
    使用示例:
    ```python
    config = DecayConfig(model=DecayModel.EXPONENTIAL)
    calculator = DecayCalculator(config)
    
    result = calculator.calculate(
        original_score=0.8,
        timestamp=datetime.now() - timedelta(hours=6),
    )
    
    print(f"衰减后评分：{result.decay_score}")
    ```
    """
    
    def __init__(self, config: DecayConfig = None):
        self.config = config or DecayConfig()
    
    def calculate(
        self,
        original_score: float,
        timestamp: datetime,
        current_time: datetime = None,
    ) -> DecayResult:
        """
        计算时间衰减
        
        Args:
            original_score: 原始评分 (0-1)
            timestamp: 消息时间戳
            current_time: 当前时间 (默认现在)
        
        Returns:
            DecayResult: 衰减结果
        """
        current_time = current_time or datetime.now()
        
        # 计算消息年龄 (小时)
        delta = current_time - timestamp
        hours_old = delta.total_seconds() / 3600
        
        # 根据模型计算衰减因子
        if self.config.model == DecayModel.EXPONENTIAL:
            decay_factor = self._exponential_decay(hours_old)
        elif self.config.model == DecayModel.LINEAR:
            decay_factor = self._linear_decay(hours_old)
        elif self.config.model == DecayModel.LOGARITHMIC:
            decay_factor = self._logarithmic_decay(hours_old)
        elif self.config.model == DecayModel.PIECEWISE:
            decay_factor = self._piecewise_decay(hours_old)
        elif self.config.model == DecayModel.CUSTOM:
            decay_factor = self._custom_decay(hours_old)
        else:
            decay_factor = 1.0
        
        # 确保衰减因子在 0-1 范围内
        decay_factor = max(0.0, min(1.0, decay_factor))
        
        # 计算衰减后评分
        decay_score = original_score * decay_factor
        
        return DecayResult(
            decay_score=decay_score,
            original_score=original_score,
            hours_old=hours_old,
            decay_model=self.config.model,
            decay_factor=decay_factor,
        )
    
    def _exponential_decay(self, hours_old: float) -> float:
        """
        指数衰减
        
        公式：decay(t) = e^(-λt)
        其中 λ = ln(2) / 半衰期
        """
        decay_rate = self.config.exp_decay_rate
        return math.exp(-decay_rate * hours_old)
    
    def _linear_decay(self, hours_old: float) -> float:
        """
        线性衰减
        
        公式：decay(t) = max(min_score, 1 - t/duration)
        """
        duration = self.config.linear_duration_hours
        min_score = self.config.linear_min_score
        
        if hours_old >= duration:
            return min_score
        
        decay = 1.0 - (hours_old / duration)
        return max(min_score, decay)
    
    def _logarithmic_decay(self, hours_old: float) -> float:
        """
        对数衰减
        
        公式：decay(t) = 1 / (1 + scale * log_base(t + 1))
        """
        base = self.config.log_base
        scale = self.config.log_scale
        
        if hours_old <= 0:
            return 1.0
        
        decay = 1.0 / (1.0 + scale * math.log(hours_old + 1, base))
        return max(0.0, decay)
    
    def _piecewise_decay(self, hours_old: float) -> float:
        """
        分段衰减
        
        在不同时间段使用不同的最小评分。
        """
        segments = self.config.piecewise_segments
        
        for segment in segments:
            if hours_old <= segment["hours"]:
                return segment["min_score"]
        
        # 如果超出所有段，返回最后一段的最小值
        return segments[-1]["min_score"] if segments else 0.0
    
    def _custom_decay(self, hours_old: float) -> float:
        """
        自定义衰减
        
        使用用户提供的衰减函数。
        """
        if self.config.custom_func is None:
            return 1.0
        
        try:
            return self.config.custom_func(hours_old)
        except Exception:
            return 1.0
    
    def batch_calculate(
        self,
        items: List[Dict[str, Any]],
        current_time: datetime = None,
    ) -> List[DecayResult]:
        """
        批量计算衰减
        
        Args:
            items: 项目列表，每个项目包含:
                - original_score: 原始评分
                - timestamp: 时间戳
            current_time: 当前时间
        
        Returns:
            List[DecayResult]: 衰减结果列表
        """
        current_time = current_time or datetime.now()
        results = []
        
        for item in items:
            result = self.calculate(
                original_score=item.get("original_score", 1.0),
                timestamp=item.get("timestamp", current_time),
                current_time=current_time,
            )
            results.append(result)
        
        return results
    
    def get_decay_curve(
        self,
        original_score: float = 1.0,
        max_hours: float = 168.0,
        step_hours: float = 1.0,
    ) -> List[Dict[str, float]]:
        """
        获取衰减曲线
        
        Args:
            original_score: 原始评分
            max_hours: 最大时长 (小时)
            step_hours: 步长 (小时)
        
        Returns:
            List[Dict]: 衰减曲线数据点
        """
        curve = []
        now = datetime.now()
        
        hours = 0.0
        while hours <= max_hours:
            timestamp = now - timedelta(hours=hours)
            result = self.calculate(
                original_score=original_score,
                timestamp=timestamp,
                current_time=now,
            )
            
            curve.append({
                "hours": hours,
                "decay_score": result.decay_score,
                "decay_factor": result.decay_factor,
            })
            
            hours += step_hours
        
        return curve
    
    def compare_models(
        self,
        original_score: float = 1.0,
        hours_old: float = 24.0,
    ) -> Dict[str, float]:
        """
        比较不同模型的衰减效果
        
        Args:
            original_score: 原始评分
            hours_old: 消息年龄 (小时)
        
        Returns:
            Dict[str, float]: 各模型的衰减后评分
        """
        now = datetime.now()
        timestamp = now - timedelta(hours=hours_old)
        
        models = {
            "exponential": DecayModel.EXPONENTIAL,
            "linear": DecayModel.LINEAR,
            "logarithmic": DecayModel.LOGARITHMIC,
            "piecewise": DecayModel.PIECEWISE,
        }
        
        results = {}
        
        for name, model in models.items():
            # 创建临时配置
            temp_config = DecayConfig(model=model)
            temp_calculator = DecayCalculator(temp_config)
            
            result = temp_calculator.calculate(
                original_score=original_score,
                timestamp=timestamp,
                current_time=now,
            )
            
            results[name] = result.decay_score
        
        return results


# ==================== 使用示例 ====================

if __name__ == "__main__":
    print("⏰ 时间衰减因子演示\n")
    
    # 创建计算器
    config = DecayConfig(model=DecayModel.EXPONENTIAL)
    calculator = DecayCalculator(config)
    now = datetime.now()
    
    # 演示 1: 不同时间的衰减
    print("="*70)
    print("演示 1: 不同时间的衰减效果")
    print("="*70)
    
    time_offsets = [0, 1, 3, 6, 12, 24, 48, 72, 168]  # 小时
    
    print(f"\n{'时间 (小时)':<12} {'衰减因子':<12} {'衰减后评分':<12}")
    print("-"*40)
    
    for hours in time_offsets:
        timestamp = now - timedelta(hours=hours)
        result = calculator.calculate(
            original_score=0.8,
            timestamp=timestamp,
        )
        
        print(f"{hours:<12} {result.decay_factor:<12.4f} {result.decay_score:<12.4f}")
    
    # 演示 2: 不同模型对比
    print("\n" + "="*70)
    print("演示 2: 不同衰减模型对比 (24 小时)")
    print("="*70)
    
    comparison = calculator.compare_models(original_score=1.0, hours_old=24.0)
    
    print(f"\n{'模型':<15} {'衰减后评分':<12}")
    print("-"*30)
    
    for model, score in sorted(comparison.items(), key=lambda x: x[1], reverse=True):
        print(f"{model:<15} {score:<12.4f}")
    
    # 演示 3: 衰减曲线
    print("\n" + "="*70)
    print("演示 3: 指数衰减曲线 (0-72 小时)")
    print("="*70)
    
    curve = calculator.get_decay_curve(original_score=1.0, max_hours=72.0, step_hours=6.0)
    
    print(f"\n{'时间 (小时)':<12} {'衰减因子':<12} {'衰减后评分':<12}")
    print("-"*40)
    
    for point in curve[::2]:  # 每 2 个点显示一次
        print(f"{point['hours']:<12.1f} {point['decay_factor']:<12.4f} {point['decay_score']:<12.4f}")
    
    # 演示 4: 分段衰减
    print("\n" + "="*70)
    print("演示 4: 分段衰减效果")
    print("="*70)
    
    piecewise_config = DecayConfig(model=DecayModel.PIECEWISE)
    piecewise_calculator = DecayCalculator(piecewise_config)
    
    test_hours = [0.5, 2, 8, 30, 100]
    
    print(f"\n{'时间 (小时)':<12} {'衰减因子':<12}")
    print("-"*30)
    
    for hours in test_hours:
        timestamp = now - timedelta(hours=hours)
        result = piecewise_calculator.calculate(
            original_score=1.0,
            timestamp=timestamp,
        )
        
        print(f"{hours:<12.1f} {result.decay_factor:<12.4f}")
    
    print("\n" + "="*70)
    print("✅ 演示完成！\n")
