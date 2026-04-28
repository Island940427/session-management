#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
会话管理框架 - Session Management Framework

基于 claw-code 架构设计的 OpenClaw 会话管理优化模块。

核心功能:
- 消息重要性评分
- 时间衰减因子
- 智能压缩算法 (开发中)
- 历史加载优化 (开发中)
- 上下文优先级管理 (开发中)

版本：v0.4.0
"""

from .importance import (
    ImportanceConfig,
    ImportanceScore,
    ImportanceScorer,
    MessageType,
)

from .decay import (
    DecayConfig,
    DecayResult,
    DecayCalculator,
    DecayModel,
)

from .concurrent import (
    AsyncLoader,
    ConcurrentScorer,
)

__version__ = "0.4.0"
__all__ = [
    # 重要性评分
    "ImportanceConfig",
    "ImportanceScore",
    "ImportanceScorer",
    "MessageType",
    # 时间衰减
    "DecayConfig",
    "DecayResult",
    "DecayCalculator",
    "DecayModel",
    # 并发处理
    "ConcurrentScorer",
    "AsyncLoader",
]
