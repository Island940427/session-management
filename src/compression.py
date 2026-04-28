#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
会话管理框架 - 智能压缩算法模块

基于消息重要性评分和时间衰减因子，实现智能会话压缩。

压缩策略:
- 删除低重要性消息
- 摘要中等重要性消息
- 保留高重要性消息
- 保持上下文连贯性
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Tuple
from enum import Enum
from datetime import datetime
import math

# 导入相关模块
try:
    from .importance import ImportanceScorer, ImportanceScore, MessageType
    from .decay import DecayCalculator, DecayResult, DecayModel
except ImportError:
    # 如果在测试环境
    from importance import ImportanceScorer, ImportanceScore, MessageType
    from decay import DecayCalculator, DecayResult, DecayModel


class CompressionStrategy(Enum):
    """压缩策略"""
    AGGRESSIVE = "aggressive"     # 激进压缩 (保留 20%)
    BALANCED = "balanced"         # 平衡压缩 (保留 50%)
    CONSERVATIVE = "conservative" # 保守压缩 (保留 80%)
    CUSTOM = "custom"             # 自定义


@dataclass
class CompressionConfig:
    """压缩配置"""
    # 策略选择
    strategy: CompressionStrategy = CompressionStrategy.BALANCED
    
    # 阈值配置
    high_importance_threshold: float = 0.7    # 高重要性阈值
    medium_importance_threshold: float = 0.4  # 中重要性阈值
    low_importance_threshold: float = 0.4     # 低重要性阈值
    
    # 保留比例
    aggressive_keep_ratio: float = 0.2        # 激进压缩保留比例
    balanced_keep_ratio: float = 0.5          # 平衡压缩保留比例
    conservative_keep_ratio: float = 0.8      # 保守压缩保留比例
    
    # 摘要配置
    enable_summarization: bool = True         # 启用摘要
    summary_max_length: int = 100             # 摘要最大长度
    summary_min_length: int = 20              # 摘要最小长度
    
    # 上下文配置
    preserve_context: bool = True             # 保持上下文连贯
    min_context_messages: int = 3             # 最小上下文消息数
    max_context_gap: int = 5                  # 最大上下文间隔


@dataclass
class CompressionResult:
    """压缩结果"""
    original_count: int                   # 原始消息数
    compressed_count: int                 # 压缩后消息数
    compression_ratio: float              # 压缩率
    preserved_messages: List[Dict]        # 保留的消息
    summarized_messages: List[Dict]       # 摘要的消息
    removed_messages: List[Dict]          # 删除的消息
    
    # 统计信息
    high_importance_count: int = 0        # 高重要性消息数
    medium_importance_count: int = 0      # 中重要性消息数
    low_importance_count: int = 0         # 低重要性消息数
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "original_count": self.original_count,
            "compressed_count": self.compressed_count,
            "compression_ratio": round(self.compression_ratio, 4),
            "preserved_count": len(self.preserved_messages),
            "summarized_count": len(self.summarized_messages),
            "removed_count": len(self.removed_messages),
            "high_importance_count": self.high_importance_count,
            "medium_importance_count": self.medium_importance_count,
            "low_importance_count": self.low_importance_count,
        }
    
    def __str__(self) -> str:
        return (
            f"压缩结果：{self.original_count}→{self.compressed_count} "
            f"(压缩率：{self.compression_ratio:.2%}, "
            f"保留:{len(self.preserved_messages)}, "
            f"摘要:{len(self.summarized_messages)}, "
            f"删除:{len(self.removed_messages)})"
        )


class SessionCompressor:
    """
    会话压缩器
    
    基于重要性评分和时间衰减实现智能压缩。
    
    使用示例:
    ```python
    config = CompressionConfig()
    compressor = SessionCompressor(config)
    
    messages = [
        {"content": "消息 1", "timestamp": datetime.now()},
        {"content": "消息 2", "timestamp": datetime.now() - timedelta(hours=1)},
    ]
    
    result = compressor.compress(messages)
    print(f"压缩率：{result.compression_ratio}")
    ```
    """
    
    def __init__(
        self,
        config: CompressionConfig = None,
        importance_scorer: ImportanceScorer = None,
        decay_calculator: DecayCalculator = None,
    ):
        self.config = config or CompressionConfig()
        self.importance_scorer = importance_scorer or ImportanceScorer()
        self.decay_calculator = decay_calculator or DecayCalculator()
    
    def compress(
        self,
        messages: List[Dict[str, Any]],
        current_time: datetime = None,
    ) -> CompressionResult:
        """
        压缩会话
        
        Args:
            messages: 消息列表
            current_time: 当前时间
        
        Returns:
            CompressionResult: 压缩结果
        """
        current_time = current_time or datetime.now()
        
        if not messages:
            return CompressionResult(
                original_count=0,
                compressed_count=0,
                compression_ratio=0.0,
                preserved_messages=[],
                summarized_messages=[],
                removed_messages=[],
            )
        
        # 1. 评分所有消息
        scored_messages = self._score_messages(messages, current_time)
        
        # 2. 分类消息
        high_imp, medium_imp, low_imp = self._classify_messages(scored_messages)
        
        # 3. 根据策略压缩
        preserved, summarized, removed = self._compress_by_strategy(
            high_imp, medium_imp, low_imp
        )
        
        # 4. 保持上下文连贯
        if self.config.preserve_context:
            preserved, summarized, removed = self._preserve_context(
                preserved, summarized, removed, messages
            )
        
        # 5. 创建结果
        result = CompressionResult(
            original_count=len(messages),
            compressed_count=len(preserved) + len(summarized),
            compression_ratio=1.0 - (len(preserved) + len(summarized)) / len(messages),
            preserved_messages=preserved,
            summarized_messages=summarized,
            removed_messages=removed,
            high_importance_count=len(high_imp),
            medium_importance_count=len(medium_imp),
            low_importance_count=len(low_imp),
        )
        
        return result
    
    def _score_messages(
        self,
        messages: List[Dict],
        current_time: datetime,
    ) -> List[Tuple[Dict, ImportanceScore, DecayResult]]:
        """评分所有消息"""
        scored = []
        
        for msg in messages:
            # 重要性评分
            importance_score = self.importance_scorer.score(
                content=msg.get("content", ""),
                timestamp=msg.get("timestamp", current_time),
                message_type=msg.get("type", MessageType.NORMAL_CHAT),
                interaction_count=msg.get("interactions", 0),
                current_time=current_time,
            )
            
            # 时间衰减
            decay_result = self.decay_calculator.calculate(
                original_score=importance_score.total_score,
                timestamp=msg.get("timestamp", current_time),
                current_time=current_time,
            )
            
            scored.append((msg, importance_score, decay_result))
        
        # 按综合评分排序
        scored.sort(key=lambda x: x[2].decay_score, reverse=True)
        
        return scored
    
    def _classify_messages(
        self,
        scored_messages: List[Tuple[Dict, ImportanceScore, DecayResult]],
    ) -> Tuple[List, List, List]:
        """分类消息"""
        high_imp = []
        medium_imp = []
        low_imp = []
        
        for msg, importance, decay in scored_messages:
            if decay.decay_score >= self.config.high_importance_threshold:
                high_imp.append((msg, importance, decay))
            elif decay.decay_score >= self.config.medium_importance_threshold:
                medium_imp.append((msg, importance, decay))
            else:
                low_imp.append((msg, importance, decay))
        
        return high_imp, medium_imp, low_imp
    
    def _compress_by_strategy(
        self,
        high_imp: List,
        medium_imp: List,
        low_imp: List,
    ) -> Tuple[List, List, List]:
        """根据策略压缩"""
        preserved = []
        summarized = []
        removed = []
        
        # 高重要性消息：全部保留
        for item in high_imp:
            preserved.append(self._create_preserved_message(item))
        
        # 根据策略处理中低重要性消息
        if self.config.strategy == CompressionStrategy.AGGRESSIVE:
            keep_ratio = self.config.aggressive_keep_ratio
        elif self.config.strategy == CompressionStrategy.BALANCED:
            keep_ratio = self.config.balanced_keep_ratio
        elif self.config.strategy == CompressionStrategy.CONSERVATIVE:
            keep_ratio = self.config.conservative_keep_ratio
        else:  # CUSTOM
            keep_ratio = 0.5
        
        # 中等重要性消息：部分保留，部分摘要
        medium_to_keep = max(1, int(len(medium_imp) * keep_ratio))
        for i, item in enumerate(medium_imp):
            if i < medium_to_keep:
                preserved.append(self._create_preserved_message(item))
            elif self.config.enable_summarization:
                summarized.append(self._create_summarized_message(item))
            else:
                preserved.append(self._create_preserved_message(item))
        
        # 低重要性消息：大部分删除
        low_to_keep = max(0, int(len(low_imp) * keep_ratio * 0.5))
        for i, item in enumerate(low_imp):
            if i < low_to_keep:
                preserved.append(self._create_preserved_message(item))
            else:
                removed.append(self._create_removed_message(item))
        
        return preserved, summarized, removed
    
    def _preserve_context(
        self,
        preserved: List,
        summarized: List,
        removed: List,
        original_messages: List[Dict],
    ) -> Tuple[List, List, List]:
        """保持上下文连贯"""
        # 确保至少有 min_context_messages 条消息
        min_msgs = self.config.min_context_messages
        total_kept = len(preserved) + len(summarized)
        
        if total_kept < min_msgs:
            # 从删除的消息中恢复一些
            need_to_restore = min_msgs - total_kept
            for i in range(min(need_to_restore, len(removed))):
                item = removed[i]
                preserved.append(item)
            removed = removed[need_to_restore:]
        
        return preserved, summarized, removed
    
    def _create_preserved_message(self, item: Tuple) -> Dict:
        """创建保留消息"""
        msg, importance, decay = item
        return {
            "action": "preserved",
            "content": msg.get("content", ""),
            "importance_score": importance.total_score,
            "decay_score": decay.decay_score,
            "timestamp": msg.get("timestamp"),
            "type": msg.get("type", MessageType.NORMAL_CHAT),
        }
    
    def _create_summarized_message(self, item: Tuple) -> Dict:
        """创建摘要消息"""
        msg, importance, decay = item
        content = msg.get("content", "")
        
        # 简单摘要：截取前 N 个字符
        summary = content[:self.config.summary_max_length]
        if len(content) > self.config.summary_max_length:
            summary += "..."
        
        return {
            "action": "summarized",
            "original_content": content,
            "summary": summary,
            "importance_score": importance.total_score,
            "decay_score": decay.decay_score,
            "timestamp": msg.get("timestamp"),
        }
    
    def _create_removed_message(self, item: Tuple) -> Dict:
        """创建删除消息"""
        msg, importance, decay = item
        return {
            "action": "removed",
            "content": msg.get("content", ""),
            "importance_score": importance.total_score,
            "decay_score": decay.decay_score,
            "timestamp": msg.get("timestamp"),
        }
    
    def get_compression_stats(
        self,
        messages: List[Dict],
        current_time: datetime = None,
    ) -> Dict[str, Any]:
        """
        获取压缩统计
        
        Args:
            messages: 消息列表
            current_time: 当前时间
        
        Returns:
            Dict: 统计信息
        """
        result = self.compress(messages, current_time)
        
        return {
            "original_count": result.original_count,
            "compressed_count": result.compressed_count,
            "compression_ratio": result.compression_ratio,
            "preserved_count": len(result.preserved_messages),
            "summarized_count": len(result.summarized_messages),
            "removed_count": len(result.removed_messages),
            "high_importance": result.high_importance_count,
            "medium_importance": result.medium_importance_count,
            "low_importance": result.low_importance_count,
        }


# ==================== 使用示例 ====================

if __name__ == "__main__":
    from datetime import timedelta
    
    print("🗜️ 智能压缩算法演示\n")
    
    # 创建压缩器
    config = CompressionConfig(strategy=CompressionStrategy.BALANCED)
    compressor = SessionCompressor(config)
    now = datetime.now()
    
    # 模拟会话消息
    messages = [
        {"content": "你好，我想咨询投资问题", "timestamp": now - timedelta(hours=24)},
        {"content": "好的，请问您想了解什么？", "timestamp": now - timedelta(hours=23.9)},
        {"content": "我想买入长江电力，有什么建议？", "timestamp": now - timedelta(hours=23.8)},
        {"content": "建议：当前价 26.87，可以分批建仓", "timestamp": now - timedelta(hours=23.7)},
        {"content": "止损位设置多少？", "timestamp": now - timedelta(hours=23.6)},
        {"content": "建议止损位 26.00，目标价 30.00", "timestamp": now - timedelta(hours=23.5)},
        {"content": "好的，我试试", "timestamp": now - timedelta(hours=23.4)},
        {"content": "好的，有问题随时问我", "timestamp": now - timedelta(hours=23.3)},
        {"content": "谢谢", "timestamp": now - timedelta(hours=23.2)},
        {"content": "不客气", "timestamp": now - timedelta(hours=23.1)},
    ]
    
    # 压缩
    result = compressor.compress(messages)
    
    print("="*70)
    print(f"原始消息数：{result.original_count}")
    print(f"压缩后消息数：{result.compressed_count}")
    print(f"压缩率：{result.compression_ratio:.2%}")
    print()
    
    print(f"保留消息：{len(result.preserved_messages)}")
    print(f"摘要消息：{len(result.summarized_messages)}")
    print(f"删除消息：{len(result.removed_messages)}")
    print()
    
    print("="*70)
    print("保留的消息:")
    for i, msg in enumerate(result.preserved_messages, 1):
        print(f"  {i}. {msg['content'][:50]}...")
    
    if result.summarized_messages:
        print("\n摘要的消息:")
        for i, msg in enumerate(result.summarized_messages, 1):
            print(f"  {i}. {msg['summary']}")
    
    if result.removed_messages:
        print("\n删除的消息:")
        for i, msg in enumerate(result.removed_messages, 1):
            print(f"  {i}. {msg['content']}")
    
    print("\n" + "="*70)
    print("✅ 演示完成！\n")
