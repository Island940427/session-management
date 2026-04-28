#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
消息重要性评分模块 - 单元测试
"""

import unittest
from datetime import datetime, timedelta
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.importance import (
    ImportanceConfig,
    ImportanceScore,
    ImportanceScorer,
    MessageType,
)


class TestImportanceConfig(unittest.TestCase):
    """测试 ImportanceConfig"""
    
    def test_default_config(self):
        """测试默认配置"""
        config = ImportanceConfig()
        
        # 测试权重
        self.assertEqual(config.weight_length, 0.15)
        self.assertEqual(config.weight_keywords, 0.25)
        self.assertEqual(config.weight_interaction, 0.20)
        self.assertEqual(config.weight_recency, 0.25)
        self.assertEqual(config.weight_type, 0.15)
        
        # 权重总和应为 1
        total = (
            config.weight_length +
            config.weight_keywords +
            config.weight_interaction +
            config.weight_recency +
            config.weight_type
        )
        self.assertAlmostEqual(total, 1.0)
    
    def test_custom_config(self):
        """测试自定义配置"""
        config = ImportanceConfig(
            weight_length=0.2,
            weight_keywords=0.3,
            recency_half_life_hours=14.0,
        )
        
        self.assertEqual(config.weight_length, 0.2)
        self.assertEqual(config.weight_keywords, 0.3)
        self.assertEqual(config.recency_half_life_hours, 14.0)


class TestImportanceScore(unittest.TestCase):
    """测试 ImportanceScore"""
    
    def test_score_creation(self):
        """测试评分创建"""
        score = ImportanceScore(
            total_score=0.8,
            length_score=0.7,
            keywords_score=0.9,
            interaction_score=0.8,
            recency_score=0.85,
            type_score=0.75,
            message_length=100,
            keyword_count=5,
            hours_old=2.0,
            message_type=MessageType.USER_QUERY,
        )
        
        self.assertEqual(score.total_score, 0.8)
        self.assertEqual(score.message_length, 100)
        self.assertEqual(score.keyword_count, 5)
        self.assertEqual(score.message_type, MessageType.USER_QUERY)
    
    def test_score_to_dict(self):
        """测试评分转字典"""
        score = ImportanceScore(
            total_score=0.8,
            length_score=0.7,
            keywords_score=0.9,
            interaction_score=0.8,
            recency_score=0.85,
            type_score=0.75,
            message_length=100,
            keyword_count=5,
            hours_old=2.0,
            message_type=MessageType.USER_QUERY,
        )
        
        score_dict = score.to_dict()
        
        self.assertIn("total_score", score_dict)
        self.assertIn("length_score", score_dict)
        self.assertEqual(score_dict["message_length"], 100)
        self.assertEqual(score_dict["message_type"], "user_query")
    
    def test_score_str(self):
        """测试评分字符串表示"""
        score = ImportanceScore(
            total_score=0.8,
            length_score=0.7,
            keywords_score=0.9,
            interaction_score=0.8,
            recency_score=0.85,
            type_score=0.75,
        )
        
        score_str = str(score)
        self.assertIn("重要性评分", score_str)
        self.assertIn("0.8000", score_str)


class TestImportanceScorer(unittest.TestCase):
    """测试 ImportanceScorer"""
    
    def setUp(self):
        """测试前准备"""
        self.config = ImportanceConfig()
        self.scorer = ImportanceScorer(self.config)
        self.now = datetime.now()
    
    def test_score_short_message(self):
        """测试短消息评分"""
        score = self.scorer.score(
            content="你好",
            timestamp=self.now,
            message_type=MessageType.NORMAL_CHAT,
        )
        
        # 短消息长度分应该较低
        self.assertLess(score.length_score, 0.5)
        self.assertGreaterEqual(score.total_score, 0.0)
        self.assertLessEqual(score.total_score, 1.0)
    
    def test_score_long_message(self):
        """测试长消息评分"""
        content = "这是一条非常重要的消息，包含了多个关键词：代码、bug、修复、实现、功能、配置、部署、测试、性能、优化。" * 10
        score = self.scorer.score(
            content=content,
            timestamp=self.now,
            message_type=MessageType.USER_QUERY,
        )
        
        # 长消息应该有较高的长度分和关键词分
        self.assertGreater(score.length_score, 0.7)
        self.assertGreater(score.keywords_score, 0.5)
    
    def test_score_keywords(self):
        """测试关键词评分"""
        content_with_keywords = "代码 bug 修复 错误 异常 实现 功能"
        content_without_keywords = "今天天气不错 出去走走"
        
        score_with = self.scorer.score(
            content=content_with_keywords,
            timestamp=self.now,
        )
        score_without = self.scorer.score(
            content=content_without_keywords,
            timestamp=self.now,
        )
        
        # 有关键词的消息应该评分更高
        self.assertGreater(score_with.keywords_score, score_without.keywords_score)
    
    def test_score_recency(self):
        """测试新鲜度评分"""
        now = datetime.now()
        old_time = now - timedelta(hours=24)
        
        score_new = self.scorer.score(
            content="新消息",
            timestamp=now,
        )
        score_old = self.scorer.score(
            content="旧消息",
            timestamp=old_time,
        )
        
        # 新消息的新鲜度分应该更高
        self.assertGreater(score_new.recency_score, score_old.recency_score)
    
    def test_score_interaction(self):
        """测试互动评分"""
        score_no_interaction = self.scorer.score(
            content="消息",
            timestamp=self.now,
            interaction_count=0,
        )
        score_high_interaction = self.scorer.score(
            content="消息",
            timestamp=self.now,
            interaction_count=100,
        )
        
        # 高互动消息应该评分更高
        self.assertGreater(score_high_interaction.interaction_score, score_no_interaction.interaction_score)
    
    def test_score_message_type(self):
        """测试消息类型评分"""
        score_query = self.scorer.score(
            content="查询",
            timestamp=self.now,
            message_type=MessageType.USER_QUERY,
        )
        score_system = self.scorer.score(
            content="系统消息",
            timestamp=self.now,
            message_type=MessageType.SYSTEM_MESSAGE,
        )
        
        # 用户查询应该比系统消息评分高
        self.assertGreater(score_query.type_score, score_system.type_score)
    
    def test_batch_score(self):
        """测试批量评分"""
        messages = [
            {"content": "消息 1", "timestamp": self.now},
            {"content": "消息 2", "timestamp": self.now},
            {"content": "消息 3", "timestamp": self.now},
        ]
        
        scores = self.scorer.batch_score(messages)
        
        self.assertEqual(len(scores), 3)
        for score in scores:
            self.assertIsInstance(score, ImportanceScore)
    
    def test_get_threshold(self):
        """测试阈值计算"""
        messages = [
            {"content": "重要消息", "timestamp": self.now, "type": MessageType.USER_QUERY},
            {"content": "普通消息", "timestamp": self.now, "type": MessageType.NORMAL_CHAT},
            {"content": "系统消息", "timestamp": self.now, "type": MessageType.SYSTEM_MESSAGE},
        ]
        
        threshold = self.scorer.get_importance_threshold(messages)
        
        # 阈值应在合理范围
        self.assertGreaterEqual(threshold, 0.3)
        self.assertLessEqual(threshold, 0.7)
    
    def test_score_range(self):
        """测试评分范围"""
        for _ in range(10):
            score = self.scorer.score(
                content="测试消息",
                timestamp=self.now,
            )
            
            # 所有评分应在 0-1 范围内
            self.assertGreaterEqual(score.total_score, 0.0)
            self.assertLessEqual(score.total_score, 1.0)
            self.assertGreaterEqual(score.length_score, 0.0)
            self.assertLessEqual(score.length_score, 1.0)
            self.assertGreaterEqual(score.keywords_score, 0.0)
            self.assertLessEqual(score.keywords_score, 1.0)


class TestMessageType(unittest.TestCase):
    """测试 MessageType 枚举"""
    
    def test_message_types(self):
        """测试消息类型"""
        self.assertEqual(MessageType.USER_QUERY.value, "user_query")
        self.assertEqual(MessageType.ASSISTANT_RESPONSE.value, "assistant_response")
        self.assertEqual(MessageType.SYSTEM_MESSAGE.value, "system_message")
        self.assertEqual(MessageType.TOOL_CALL.value, "tool_call")
        self.assertEqual(MessageType.TOOL_RESULT.value, "tool_result")
        self.assertEqual(MessageType.ERROR_MESSAGE.value, "error_message")
        self.assertEqual(MessageType.CODE_BLOCK.value, "code_block")
        self.assertEqual(MessageType.NORMAL_CHAT.value, "normal_chat")


if __name__ == "__main__":
    # 运行测试
    unittest.main(verbosity=2)
