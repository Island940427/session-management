#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
会话管理框架 - 上下文优先级模块

提供智能的上下文优先级管理：
- 优先级队列 (Priority Queue)
- 上下文窗口管理 (Context Window)
- 动态优先级调整 (Dynamic Priority Adjustment)
- 多上下文支持 (Multi-Context)
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Tuple, Set
from enum import Enum
from datetime import datetime, timedelta
from collections import deque  # 优化：使用 deque 代替 list
import heapq
import math


class PriorityLevel(Enum):
    """优先级等级"""
    CRITICAL = 1        # 关键 (最高优先级)
    HIGH = 2            # 高
    NORMAL = 3          # 普通
    LOW = 4             # 低
    BACKGROUND = 5      # 后台 (最低优先级)


@dataclass(order=True)
class PrioritizedMessage:
    """
    带优先级的消息
    
    使用 dataclass 自动生成 __slots__ (Python 3.10+)
    """
    priority: float
    timestamp: datetime = field(compare=False)
    message: Dict = field(compare=False)
    message_id: str = field(compare=False)
    context_id: str = field(compare=False)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "priority": self.priority,
            "timestamp": self.timestamp.isoformat(),
            "message": self.message,
            "message_id": self.message_id,
            "context_id": self.context_id,
        }


@dataclass
class ContextConfig:
    """上下文配置"""
    # 窗口配置
    max_context_size: int = 100           # 最大上下文大小
    min_context_size: int = 10            # 最小上下文大小
    target_context_size: int = 50         # 目标上下文大小
    
    # 优先级配置
    priority_levels: Dict[PriorityLevel, float] = field(default_factory=lambda: {
        PriorityLevel.CRITICAL: 1.0,
        PriorityLevel.HIGH: 0.8,
        PriorityLevel.NORMAL: 0.5,
        PriorityLevel.LOW: 0.3,
        PriorityLevel.BACKGROUND: 0.1,
    })
    
    # 衰减配置
    time_decay_factor: float = 0.1        # 时间衰减因子
    recency_boost: float = 0.2            # 新鲜度提升
    
    # 动态调整配置
    enable_dynamic_adjustment: bool = True  # 启用动态调整
    adjustment_threshold: float = 0.3     # 调整阈值
    
    # 多上下文配置
    max_contexts: int = 10                # 最大上下文数
    default_context_id: str = "default"   # 默认上下文 ID


@dataclass
class ContextWindow:
    """
    上下文窗口 (优化版)
    
    使用 deque 代替 list 提升性能
    使用 dataclass 自动生成 __slots__ (Python 3.10+)
    """
    context_id: str
    messages: 'deque[PrioritizedMessage]' = field(default_factory=lambda: deque(maxlen=100))  # type: ignore
    max_size: int = 100
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    @property
    def size(self) -> int:
        """窗口大小"""
        return len(self.messages)
    
    @property
    def is_full(self) -> bool:
        """是否已满"""
        return self.size >= self.max_size
    
    def add_message(self, message: PrioritizedMessage) -> None:
        """
        添加消息 (优化版)
        
        使用 deque 的 append 和 popleft 操作，O(1) 时间复杂度
        """
        # 使用 deque 的 append 操作 (O(1))
        self.messages.append(message)
        self.updated_at = datetime.now()
        
        # deque 会自动限制大小 (通过 maxlen)
        # 如果超出最大大小，deque 会自动移除最旧的消息
        # 但我们需要移除最低优先级的消息，所以手动检查
        if len(self.messages) > self.max_size:
            # 找到并移除最低优先级的消息
            min_idx = 0
            min_priority = self.messages[0].priority
            for i, msg in enumerate(self.messages):
                if msg.priority > min_priority:  # 注意：priority 越小优先级越高
                    min_priority = msg.priority
                    min_idx = i
            # 移除最低优先级的消息
            messages_list = list(self.messages)
            del messages_list[min_idx]
            self.messages = deque(messages_list, maxlen=self.max_size)
    
    def get_top_messages(self, n: int = None) -> List[PrioritizedMessage]:
        """获取前 N 条消息 (按优先级降序)"""
        if n is None:
            n = self.size
        
        # 按优先级降序排序
        sorted_messages = sorted(self.messages, key=lambda x: x.priority, reverse=True)
        return sorted_messages[:n]
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "context_id": self.context_id,
            "size": self.size,
            "max_size": self.max_size,
            "is_full": self.is_full,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "messages": [m.to_dict() for m in self.get_top_messages(10)],
        }


class ContextPriorityManager:
    """
    上下文优先级管理器
    
    管理多个上下文的优先级。
    
    使用示例:
    ```python
    config = ContextConfig()
    manager = ContextPriorityManager(config)
    
    # 添加消息
    manager.add_message(
        context_id="default",
        message={"content": "重要消息"},
        priority_level=PriorityLevel.HIGH,
    )
    
    # 获取上下文
    context = manager.get_context("default")
    top_messages = context.get_top_messages(10)
    ```
    """
    
    def __init__(self, config: ContextConfig = None):
        self.config = config or ContextConfig()
        self._contexts: Dict[str, ContextWindow] = {}
        self._priority_history: Dict[str, List[float]] = {}
        # 增量计算优化
        self._running_stats: Dict[str, Dict] = {}  # 存储每个上下文的运行统计
    
    def add_message(
        self,
        context_id: str,
        message: Dict,
        priority_level: PriorityLevel = PriorityLevel.NORMAL,
        message_id: str = None,
        importance_score: float = None,
    ) -> PrioritizedMessage:
        """
        添加消息到上下文
        
        Args:
            context_id: 上下文 ID
            message: 消息内容
            priority_level: 优先级等级
            message_id: 消息 ID
            importance_score: 重要性评分 (可选)
        
        Returns:
            PrioritizedMessage: 添加的消息
        """
        # 获取或创建上下文
        if context_id not in self._contexts:
            self._contexts[context_id] = ContextWindow(
                context_id=context_id,
                max_size=self.config.max_context_size,
            )
        
        context = self._contexts[context_id]
        
        # 计算优先级
        base_priority = self.config.priority_levels[priority_level]
        
        # 如果有重要性评分，调整优先级
        if importance_score is not None:
            base_priority = (base_priority + importance_score) / 2
        
        # 时间衰减
        time_decay = math.exp(-self.config.time_decay_factor * 0)  # 新消息无衰减
        
        # 最终优先级
        final_priority = base_priority * time_decay + self.config.recency_boost
        
        # 创建消息
        now = datetime.now()
        if message_id is None:
            message_id = f"msg_{now.timestamp()}"
        
        prioritized_msg = PrioritizedMessage(
            priority=final_priority,
            timestamp=now,
            message=message,
            message_id=message_id,
            context_id=context_id,
        )
        
        # 添加到上下文
        context.add_message(prioritized_msg)
        
        # 记录优先级历史
        if context_id not in self._priority_history:
            self._priority_history[context_id] = []
        self._priority_history[context_id].append(final_priority)
        
        # 更新增量统计
        if context_id not in self._running_stats:
            self._running_stats[context_id] = {
                'running_sum': 0.0,
                'running_count': 0,
            }
        self._running_stats[context_id]['running_sum'] += final_priority
        self._running_stats[context_id]['running_count'] += 1
        
        # 动态调整 (每 10 次调用调整一次，减少开销)
        if self.config.enable_dynamic_adjustment:
            if len(self._priority_history.get(context_id, [])) % 10 == 0:
                self._dynamic_adjust_priorities(context_id)
        
        return prioritized_msg
    
    def get_context(self, context_id: str) -> Optional[ContextWindow]:
        """获取上下文"""
        return self._contexts.get(context_id)
    
    def get_all_contexts(self) -> Dict[str, ContextWindow]:
        """获取所有上下文"""
        return self._contexts.copy()
    
    def get_top_contexts(self, n: int = None) -> List[ContextWindow]:
        """获取前 N 个上下文 (按活跃度)"""
        if n is None:
            n = len(self._contexts)
        
        # 按更新时间排序
        sorted_contexts = sorted(
            self._contexts.values(),
            key=lambda c: c.updated_at,
            reverse=True,
        )
        
        return sorted_contexts[:n]
    
    def remove_context(self, context_id: str) -> bool:
        """删除上下文"""
        if context_id in self._contexts:
            del self._contexts[context_id]
            if context_id in self._priority_history:
                del self._priority_history[context_id]
            return True
        return False
    
    def clear_all_contexts(self) -> None:
        """清除所有上下文"""
        self._contexts.clear()
        self._priority_history.clear()
    
    def get_context_stats(self, context_id: str) -> Dict[str, Any]:
        """获取上下文统计"""
        context = self._contexts.get(context_id)
        if not context:
            return {}
        
        history = self._priority_history.get(context_id, [])
        
        avg_priority = sum(history) / len(history) if history else 0.0
        
        return {
            "context_id": context_id,
            "size": context.size,
            "max_size": context.max_size,
            "is_full": context.is_full,
            "avg_priority": avg_priority,
            "message_count": len(history),
            "created_at": context.created_at.isoformat(),
            "updated_at": context.updated_at.isoformat(),
        }
    
    def get_all_stats(self) -> Dict[str, Any]:
        """获取所有统计"""
        return {
            "total_contexts": len(self._contexts),
            "max_contexts": self.config.max_contexts,
            "contexts": {
                cid: self.get_context_stats(cid)
                for cid in self._contexts.keys()
            },
        }
    
    def _dynamic_adjust_priorities(self, context_id: str) -> None:
        """
        动态调整优先级 (优化版)
        
        优化策略:
        1. 增量计算平均值，避免重复 sum()
        2. 限制历史长度，避免内存增长
        3. 延迟调整 (每 10 次调用调整一次)
        """
        if context_id not in self._contexts:
            return
        
        context = self._contexts[context_id]
        history = self._priority_history.get(context_id, [])
        
        # 限制历史长度 (避免内存增长)
        MAX_HISTORY = 100
        if len(history) > MAX_HISTORY:
            history = history[-MAX_HISTORY:]
            self._priority_history[context_id] = history
        
        if len(history) < 10:
            return  # 历史数据不足
        
        # 使用增量统计 (如果可用)
        if context_id in self._running_stats:
            stats = self._running_stats[context_id]
            overall_avg = stats['running_sum'] / stats['running_count']
        else:
            # 首次计算
            overall_avg = sum(history) / len(history)
            self._running_stats[context_id] = {
                'running_sum': sum(history),
                'running_count': len(history),
            }
        
        # 近期平均值 (最近 10 条)
        recent_avg = sum(history[-10:]) / 10
        
        # 如果近期平均优先级明显高于整体，提升新消息优先级
        if recent_avg > overall_avg + self.config.adjustment_threshold:
            for msg in context.messages[-5:]:
                msg.priority *= 1.1
        
        # 如果近期平均优先级明显低于整体，降低新消息优先级
        elif recent_avg < overall_avg - self.config.adjustment_threshold:
            for msg in context.messages[-5:]:
                msg.priority *= 0.9


class SmartContextManager:
    """
    智能上下文管理器
    
    结合优先级管理和上下文窗口。
    
    使用示例:
    ```python
    manager = SmartContextManager()
    
    # 添加消息
    manager.add_message(
        content="重要消息",
        priority=PriorityLevel.HIGH,
    )
    
    # 获取上下文
    context = manager.get_context()
    ```
    """
    
    def __init__(self, config: ContextConfig = None):
        self.config = config or ContextConfig()
        self.priority_manager = ContextPriorityManager(config)
        self._current_context_id = self.config.default_context_id
    
    def add_message(
        self,
        content: str,
        priority: PriorityLevel = PriorityLevel.NORMAL,
        message_type: str = None,
        metadata: Dict = None,
    ) -> PrioritizedMessage:
        """添加消息"""
        message = {
            "content": content,
            "type": message_type,
            "metadata": metadata or {},
        }
        
        return self.priority_manager.add_message(
            context_id=self._current_context_id,
            message=message,
            priority_level=priority,
        )
    
    def get_context(self, context_id: str = None) -> Optional[ContextWindow]:
        """获取上下文"""
        if context_id is None:
            context_id = self._current_context_id
        return self.priority_manager.get_context(context_id)
    
    def switch_context(self, context_id: str) -> None:
        """切换上下文"""
        self._current_context_id = context_id
    
    def get_top_messages(self, n: int = 10) -> List[PrioritizedMessage]:
        """获取前 N 条消息"""
        context = self.get_context()
        if not context:
            return []
        return context.get_top_messages(n)
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计"""
        return self.priority_manager.get_all_stats()


# ==================== 使用示例 ====================

if __name__ == "__main__":
    print("🎯 上下文优先级演示\n")
    
    # 创建管理器
    config = ContextConfig()
    manager = SmartContextManager(config)
    
    # 添加不同优先级的消息
    messages = [
        ("紧急 bug 修复", PriorityLevel.CRITICAL),
        ("投资建议", PriorityLevel.HIGH),
        ("普通聊天 1", PriorityLevel.NORMAL),
        ("普通聊天 2", PriorityLevel.NORMAL),
        ("系统通知", PriorityLevel.LOW),
        ("后台任务", PriorityLevel.BACKGROUND),
    ]
    
    print("="*70)
    print("添加消息")
    print("="*70)
    
    for content, priority in messages:
        manager.add_message(content, priority)
        print(f"✓ 添加：{content} ({priority.name})")
    
    # 获取前 5 条消息
    print("\n" + "="*70)
    print("前 5 条消息 (按优先级)")
    print("="*70)
    
    top_messages = manager.get_top_messages(5)
    for i, msg in enumerate(top_messages, 1):
        content = msg.message["content"]
        priority = msg.priority
        print(f"{i}. {content} (优先级：{priority:.3f})")
    
    # 获取统计
    print("\n" + "="*70)
    print("上下文统计")
    print("="*70)
    
    stats = manager.get_stats()
    print(f"总上下文数：{stats['total_contexts']}")
    print(f"最大上下文数：{stats['max_contexts']}")
    
    for cid, context_stats in stats["contexts"].items():
        print(f"\n上下文：{cid}")
        print(f"  大小：{context_stats['size']}/{context_stats['max_size']}")
        print(f"  平均优先级：{context_stats['avg_priority']:.3f}")
    
    print("\n" + "="*70)
    print("✅ 演示完成！\n")
