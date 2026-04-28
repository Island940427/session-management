#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
会话管理框架 - 消息重要性评分模块

基于多维度评估消息的重要性，用于智能压缩和上下文管理。

评分维度:
- 内容长度 (length)
- 关键词密度 (keywords)
- 用户互动 (interaction)
- 时间新鲜度 (recency)
- 消息类型 (type)
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional
from enum import Enum
from datetime import datetime, timedelta
import re
import math


class MessageType(Enum):
    """消息类型"""
    USER_QUERY = "user_query"          # 用户查询
    ASSISTANT_RESPONSE = "assistant_response"  # 助手回复
    SYSTEM_MESSAGE = "system_message"   # 系统消息
    TOOL_CALL = "tool_call"            # 工具调用
    TOOL_RESULT = "tool_result"        # 工具结果
    ERROR_MESSAGE = "error_message"     # 错误消息
    CODE_BLOCK = "code_block"          # 代码块
    NORMAL_CHAT = "normal_chat"        # 普通聊天


@dataclass
class ImportanceConfig:
    """重要性评分配置"""
    # 权重配置
    weight_length: float = 0.15        # 内容长度权重
    weight_keywords: float = 0.25      # 关键词密度权重
    weight_interaction: float = 0.20   # 用户互动权重
    weight_recency: float = 0.25       # 时间新鲜度权重
    weight_type: float = 0.15          # 消息类型权重
    
    # 参数配置
    length_min: int = 10               # 最小有效长度
    length_optimal: int = 100          # 最佳长度
    length_max: int = 1000             # 最大长度
    
    # 时间衰减参数
    recency_half_life_hours: float = 7.0  # 半衰期 (小时)
    
    # 关键词配置
    important_keywords: List[str] = field(default_factory=lambda: [
        # 技术关键词
        "代码", "bug", "错误", "异常", "修复", "实现", "功能",
        "配置", "部署", "测试", "性能", "优化", "架构", "设计",
        # 业务关键词
        "投资", "股票", "买入", "卖出", "止损", "止盈", "仓位",
        "计划", "目标", "策略", "分析", "报告", "数据",
        # 重要操作
        "删除", "修改", "创建", "执行", "运行", "安装", "配置",
        # 紧急程度
        "紧急", "重要", "立即", "尽快", "必须", "一定",
    ])
    
    # 消息类型权重
    type_weights: Dict[MessageType, float] = field(default_factory=lambda: {
        MessageType.USER_QUERY: 1.0,
        MessageType.ASSISTANT_RESPONSE: 0.9,
        MessageType.SYSTEM_MESSAGE: 0.3,
        MessageType.TOOL_CALL: 0.7,
        MessageType.TOOL_RESULT: 0.8,
        MessageType.ERROR_MESSAGE: 0.6,
        MessageType.CODE_BLOCK: 0.8,
        MessageType.NORMAL_CHAT: 0.4,
    })


@dataclass
class ImportanceScore:
    """重要性评分结果"""
    total_score: float              # 总分 (0-1)
    length_score: float             # 长度评分 (0-1)
    keywords_score: float           # 关键词评分 (0-1)
    interaction_score: float        # 互动评分 (0-1)
    recency_score: float            # 新鲜度评分 (0-1)
    type_score: float               # 类型评分 (0-1)
    
    # 元数据
    message_length: int = 0
    keyword_count: int = 0
    hours_old: float = 0.0
    message_type: MessageType = MessageType.NORMAL_CHAT
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "total_score": round(self.total_score, 4),
            "length_score": round(self.length_score, 4),
            "keywords_score": round(self.keywords_score, 4),
            "interaction_score": round(self.interaction_score, 4),
            "recency_score": round(self.recency_score, 4),
            "type_score": round(self.type_score, 4),
            "message_length": self.message_length,
            "keyword_count": self.keyword_count,
            "hours_old": round(self.hours_old, 2),
            "message_type": self.message_type.value,
        }
    
    def __str__(self) -> str:
        return (
            f"重要性评分：{self.total_score:.4f} "
            f"(长度:{self.length_score:.2f}, 关键词:{self.keywords_score:.2f}, "
            f"互动:{self.interaction_score:.2f}, 新鲜度:{self.recency_score:.2f}, "
            f"类型:{self.type_score:.2f})"
        )


class ImportanceScorer:
    """
    重要性评分器
    
    基于多维度评估消息的重要性。
    
    使用示例:
    ```python
    config = ImportanceConfig()
    scorer = ImportanceScorer(config)
    
    score = scorer.score(
        content="这是一条重要消息",
        timestamp=datetime.now(),
        message_type=MessageType.USER_QUERY,
        interaction_count=5,
    )
    
    print(f"重要性评分：{score.total_score}")
    ```
    """
    
    def __init__(self, config: ImportanceConfig = None):
        self.config = config or ImportanceConfig()
        # 预编译关键词列表 (性能优化)
        self._compiled_keywords = [k.lower() for k in self.config.important_keywords]
        # 关键词缓存 (LRU 缓存)
        self._keyword_cache: Dict[str, int] = {}
        self._cache_max_size = 1000
    
    def score(
        self,
        content: str,
        timestamp: datetime,
        message_type: MessageType = MessageType.NORMAL_CHAT,
        interaction_count: int = 0,
        current_time: datetime = None,
    ) -> ImportanceScore:
        """
        计算消息重要性评分
        
        Args:
            content: 消息内容
            timestamp: 消息时间戳
            message_type: 消息类型
            interaction_count: 互动次数 (回复、点赞等)
            current_time: 当前时间 (默认现在)
        
        Returns:
            ImportanceScore: 评分结果
        """
        current_time = current_time or datetime.now()
        
        # 1. 长度评分
        length_score = self._score_length(content)
        
        # 2. 关键词评分
        keywords_score = self._score_keywords(content)
        
        # 3. 互动评分
        interaction_score = self._score_interaction(interaction_count)
        
        # 4. 新鲜度评分
        recency_score = self._score_recency(timestamp, current_time)
        
        # 5. 类型评分
        type_score = self._score_type(message_type)
        
        # 加权总分
        total_score = (
            self.config.weight_length * length_score +
            self.config.weight_keywords * keywords_score +
            self.config.weight_interaction * interaction_score +
            self.config.weight_recency * recency_score +
            self.config.weight_type * type_score
        )
        
        # 确保在 0-1 范围内
        total_score = max(0.0, min(1.0, total_score))
        
        # 计算消息年龄 (小时)
        hours_old = (current_time - timestamp).total_seconds() / 3600
        
        # 统计关键词数量
        keyword_count = self._count_keywords(content)
        
        return ImportanceScore(
            total_score=total_score,
            length_score=length_score,
            keywords_score=keywords_score,
            interaction_score=interaction_score,
            recency_score=recency_score,
            type_score=type_score,
            message_length=len(content),
            keyword_count=keyword_count,
            hours_old=hours_old,
            message_type=message_type,
        )
    
    def _score_length(self, content: str) -> float:
        """
        长度评分
        
        评分逻辑:
        - 太短 (<length_min): 低分
        - 适中 (length_min ~ length_optimal): 高分
        - 太长 (>length_max): 适度降低
        """
        length = len(content)
        
        if length < self.config.length_min:
            # 太短，线性评分
            return length / self.config.length_min * 0.5
        
        elif length < self.config.length_optimal:
            # 适中，高分
            progress = (length - self.config.length_min) / (self.config.length_optimal - self.config.length_min)
            return 0.5 + progress * 0.5
        
        elif length < self.config.length_max:
            # 略长，适度降低
            progress = (length - self.config.length_optimal) / (self.config.length_max - self.config.length_optimal)
            return 1.0 - progress * 0.2
        
        else:
            # 太长，低分
            return 0.8
    
    def _score_keywords(self, content: str) -> float:
        """
        关键词评分
        
        基于重要关键词的密度评分。
        """
        keyword_count = self._count_keywords(content)
        content_length = len(content)
        
        if content_length == 0:
            return 0.0
        
        # 计算关键词密度
        density = keyword_count / (content_length / 100)  # 每 100 字的关键词数
        
        # 密度评分 (0-2 个/百字为最佳)
        if density < 0.5:
            return density / 0.5 * 0.5
        elif density < 2.0:
            progress = (density - 0.5) / 1.5
            return 0.5 + progress * 0.5
        else:
            # 密度过高，可能是堆砌
            return 1.0 - min(0.3, (density - 2.0) * 0.1)
    
    def _count_keywords(self, content: str) -> int:
        """
        统计关键词数量 (优化版)
        
        优化策略:
        1. 预编译关键词列表
        2. 使用缓存避免重复计算
        3. 批量匹配
        """
        # 检查缓存
        if content in self._keyword_cache:
            return self._keyword_cache[content]
        
        # 预转换内容为小写 (只转换一次)
        content_lower = content.lower()
        
        # 批量匹配关键词 (使用预编译列表)
        count = sum(1 for keyword in self._compiled_keywords if keyword in content_lower)
        
        # 缓存结果 (LRU 策略)
        if len(self._keyword_cache) >= self._cache_max_size:
            # 删除最旧的 10% 缓存
            keys_to_remove = list(self._keyword_cache.keys())[:max(1, len(self._keyword_cache) // 10)]
            for key in keys_to_remove:
                del self._keyword_cache[key]
        
        self._keyword_cache[content] = count
        
        return count
    
    def _score_interaction(self, interaction_count: int) -> float:
        """
        互动评分
        
        基于互动次数评分。
        """
        # 确保 interaction_count 非负
        interaction_count = max(0, interaction_count)
        
        if interaction_count == 0:
            return 0.5  # 基础分
        
        # 对数增长，避免过度影响
        import math
        score = 0.5 + math.log10(1 + interaction_count) * 0.3
        
        return min(1.0, score)
    
    def _score_recency(self, timestamp: datetime, current_time: datetime) -> float:
        """
        新鲜度评分
        
        基于时间衰减模型。
        """
        # 计算时间差 (小时)
        delta = current_time - timestamp
        hours_old = delta.total_seconds() / 3600
        
        # 指数衰减 (使用自然对数)
        lambda_param = math.log(2) / self.config.recency_half_life_hours
        score = math.exp(-lambda_param * hours_old)
        
        return max(0.0, min(1.0, score))
    
    def _score_type(self, message_type: MessageType) -> float:
        """
        类型评分
        
        基于消息类型的基础权重。
        """
        return self.config.type_weights.get(message_type, 0.5)
    
    def batch_score(
        self,
        messages: List[Dict[str, Any]],
        current_time: datetime = None,
    ) -> List[ImportanceScore]:
        """
        批量评分
        
        Args:
            messages: 消息列表，每个消息包含:
                - content: 消息内容
                - timestamp: 时间戳
                - type: 消息类型 (可选)
                - interactions: 互动次数 (可选)
            current_time: 当前时间
        
        Returns:
            List[ImportanceScore]: 评分列表
        """
        current_time = current_time or datetime.now()
        scores = []
        
        for msg in messages:
            score = self.score(
                content=msg.get("content", ""),
                timestamp=msg.get("timestamp", current_time),
                message_type=msg.get("type", MessageType.NORMAL_CHAT),
                interaction_count=msg.get("interactions", 0),
                current_time=current_time,
            )
            scores.append(score)
        
        return scores
    
    def get_importance_threshold(self, messages: List[Dict[str, Any]]) -> float:
        """
        动态获取重要性阈值
        
        基于消息分布自动调整阈值。
        
        Returns:
            float: 推荐阈值
        """
        if not messages:
            return 0.5
        
        scores = self.batch_score(messages)
        total_scores = [s.total_score for s in scores]
        
        # 使用中位数作为阈值
        import statistics
        median = statistics.median(total_scores)
        
        # 确保阈值在合理范围
        return max(0.3, min(0.7, median))


# ==================== 使用示例 ====================

if __name__ == "__main__":
    print("🎯 消息重要性评分演示\n")
    
    # 创建评分器
    config = ImportanceConfig()
    scorer = ImportanceScorer(config)
    
    # 测试消息
    test_messages = [
        {
            "content": "你好",
            "timestamp": datetime.now(),
            "type": MessageType.NORMAL_CHAT,
        },
        {
            "content": "这个 bug 怎么修复？代码一直报错，紧急！",
            "timestamp": datetime.now(),
            "type": MessageType.USER_QUERY,
            "interactions": 5,
        },
        {
            "content": "投资建议：建议买入长江电力，设置止损位 26.00，目标价 30.00",
            "timestamp": datetime.now() - timedelta(hours=1),
            "type": MessageType.ASSISTANT_RESPONSE,
            "interactions": 10,
        },
        {
            "content": "系统错误：连接超时",
            "timestamp": datetime.now() - timedelta(hours=24),
            "type": MessageType.ERROR_MESSAGE,
        },
    ]
    
    # 评分
    print("="*70)
    for i, msg in enumerate(test_messages, 1):
        score = scorer.score(
            content=msg["content"],
            timestamp=msg["timestamp"],
            message_type=msg["type"],
            interaction_count=msg.get("interactions", 0),
        )
        
        print(f"\n消息 {i}:")
        print(f"内容：{msg['content'][:50]}...")
        print(f"评分：{score}")
        print(f"详情：{score.to_dict()}")
    
    print("\n" + "="*70)
    
    # 批量评分
    print("\n批量评分:")
    scores = scorer.batch_score(test_messages)
    for i, score in enumerate(scores, 1):
        print(f"消息 {i}: {score.total_score:.4f}")
    
    # 获取阈值
    threshold = scorer.get_importance_threshold(test_messages)
    print(f"\n推荐阈值：{threshold:.4f}")
    
    # 分类消息
    print("\n消息分类:")
    important = [msg for msg, score in zip(test_messages, scores) if score.total_score >= threshold]
    normal = [msg for msg, score in zip(test_messages, scores) if score.total_score < threshold]
    
    print(f"重要消息：{len(important)} 条")
    print(f"普通消息：{len(normal)} 条")
    
    print("\n✅ 演示完成！")
