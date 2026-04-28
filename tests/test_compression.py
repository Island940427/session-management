#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能压缩算法模块 - 单元测试
"""

import unittest
from datetime import datetime, timedelta
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.compression import (
    CompressionConfig,
    CompressionResult,
    CompressionStrategy,
    SessionCompressor,
)


class TestCompressionConfig(unittest.TestCase):
    """测试 CompressionConfig"""
    
    def test_default_config(self):
        """测试默认配置"""
        config = CompressionConfig()
        
        self.assertEqual(config.strategy, CompressionStrategy.BALANCED)
        self.assertEqual(config.high_importance_threshold, 0.7)
        self.assertEqual(config.medium_importance_threshold, 0.4)
        self.assertTrue(config.enable_summarization)
    
    def test_custom_config(self):
        """测试自定义配置"""
        config = CompressionConfig(
            strategy=CompressionStrategy.AGGRESSIVE,
            high_importance_threshold=0.8,
            enable_summarization=False,
        )
        
        self.assertEqual(config.strategy, CompressionStrategy.AGGRESSIVE)
        self.assertEqual(config.high_importance_threshold, 0.8)
        self.assertFalse(config.enable_summarization)


class TestCompressionResult(unittest.TestCase):
    """测试 CompressionResult"""
    
    def test_result_creation(self):
        """测试结果创建"""
        result = CompressionResult(
            original_count=100,
            compressed_count=50,
            compression_ratio=0.5,
            preserved_messages=[{"action": "preserved"}],
            summarized_messages=[{"action": "summarized"}],
            removed_messages=[{"action": "removed"}] * 98,
        )
        
        self.assertEqual(result.original_count, 100)
        self.assertEqual(result.compressed_count, 50)
        self.assertEqual(result.compression_ratio, 0.5)
        self.assertEqual(len(result.preserved_messages), 1)
        self.assertEqual(len(result.summarized_messages), 1)
        self.assertEqual(len(result.removed_messages), 98)
    
    def test_result_to_dict(self):
        """测试结果转字典"""
        result = CompressionResult(
            original_count=100,
            compressed_count=50,
            compression_ratio=0.5,
            preserved_messages=[{"action": "preserved"}],
            summarized_messages=[],
            removed_messages=[],
        )
        
        result_dict = result.to_dict()
        
        self.assertIn("original_count", result_dict)
        self.assertIn("compressed_count", result_dict)
        self.assertIn("compression_ratio", result_dict)
        self.assertEqual(result_dict["preserved_count"], 1)
    
    def test_result_str(self):
        """测试结果字符串表示"""
        result = CompressionResult(
            original_count=100,
            compressed_count=50,
            compression_ratio=0.5,
            preserved_messages=[{"action": "preserved"}],
            summarized_messages=[],
            removed_messages=[],
        )
        
        result_str = str(result)
        self.assertIn("压缩结果", result_str)
        self.assertIn("100→50", result_str)


class TestSessionCompressor(unittest.TestCase):
    """测试 SessionCompressor"""
    
    def setUp(self):
        """测试前准备"""
        self.now = datetime.now()
        self.config = CompressionConfig()
        self.compressor = SessionCompressor(self.config)
    
    def test_compress_empty_messages(self):
        """测试空消息列表压缩"""
        result = self.compressor.compress([])
        
        self.assertEqual(result.original_count, 0)
        self.assertEqual(result.compressed_count, 0)
        self.assertEqual(result.compression_ratio, 0.0)
    
    def test_compress_single_message(self):
        """测试单条消息压缩"""
        messages = [
            {"content": "单条消息", "timestamp": self.now},
        ]
        
        result = self.compressor.compress(messages)
        
        self.assertEqual(result.original_count, 1)
        self.assertGreaterEqual(result.compressed_count, 1)
    
    def test_compress_multiple_messages(self):
        """测试多条消息压缩"""
        messages = [
            {"content": f"消息{i}", "timestamp": self.now - timedelta(hours=i)}
            for i in range(10)
        ]
        
        result = self.compressor.compress(messages)
        
        self.assertEqual(result.original_count, 10)
        self.assertLessEqual(result.compressed_count, 10)
        self.assertGreaterEqual(result.compression_ratio, 0.0)
    
    def test_compress_with_different_strategies(self):
        """测试不同策略压缩"""
        messages = [
            {"content": f"消息{i}", "timestamp": self.now - timedelta(hours=i)}
            for i in range(20)
        ]
        
        # 激进压缩
        aggressive_config = CompressionConfig(strategy=CompressionStrategy.AGGRESSIVE)
        aggressive_compressor = SessionCompressor(aggressive_config)
        aggressive_result = aggressive_compressor.compress(messages)
        
        # 保守压缩
        conservative_config = CompressionConfig(strategy=CompressionStrategy.CONSERVATIVE)
        conservative_compressor = SessionCompressor(conservative_config)
        conservative_result = conservative_compressor.compress(messages)
        
        # 激进压缩应该保留更少消息
        self.assertLess(
            aggressive_result.compressed_count,
            conservative_result.compressed_count,
        )
        self.assertGreater(
            aggressive_result.compression_ratio,
            conservative_result.compression_ratio,
        )
    
    def test_preserve_high_importance(self):
        """测试保留高重要性消息"""
        # 创建包含重要消息的列表
        messages = [
            {"content": "紧急 bug 修复", "timestamp": self.now, "type": "user_query", "interactions": 10},
            {"content": "普通聊天 1", "timestamp": self.now - timedelta(hours=1)},
            {"content": "普通聊天 2", "timestamp": self.now - timedelta(hours=2)},
        ]
        
        result = self.compressor.compress(messages)
        
        # 重要消息应该被保留
        self.assertGreater(len(result.preserved_messages), 0)
    
    def test_compression_stats(self):
        """测试压缩统计"""
        messages = [
            {"content": f"消息{i}", "timestamp": self.now - timedelta(hours=i)}
            for i in range(10)
        ]
        
        stats = self.compressor.get_compression_stats(messages)
        
        self.assertIn("original_count", stats)
        self.assertIn("compressed_count", stats)
        self.assertIn("compression_ratio", stats)
        self.assertIn("preserved_count", stats)
    
    def test_summarization(self):
        """测试摘要功能"""
        messages = [
            {"content": "这是一条很长的消息，需要被摘要 " * 10, "timestamp": self.now - timedelta(hours=6)},
        ]
        
        config = CompressionConfig(enable_summarization=True)
        compressor = SessionCompressor(config)
        result = compressor.compress(messages)
        
        # 长消息应该被摘要
        if result.summarized_messages:
            summary = result.summarized_messages[0]["summary"]
            self.assertLessEqual(len(summary), self.config.summary_max_length + 3)  # +3 for "..."
    
    def test_context_preservation(self):
        """测试上下文保持"""
        messages = [
            {"content": f"消息{i}", "timestamp": self.now - timedelta(hours=i)}
            for i in range(20)
        ]
        
        config = CompressionConfig(
            preserve_context=True,
            min_context_messages=5,
        )
        compressor = SessionCompressor(config)
        result = compressor.compress(messages)
        
        # 应该至少保留 min_context_messages 条消息
        total_kept = len(result.preserved_messages) + len(result.summarized_messages)
        self.assertGreaterEqual(total_kept, config.min_context_messages)


class TestCompressionStrategy(unittest.TestCase):
    """测试 CompressionStrategy 枚举"""
    
    def test_strategy_values(self):
        """测试策略值"""
        self.assertEqual(CompressionStrategy.AGGRESSIVE.value, "aggressive")
        self.assertEqual(CompressionStrategy.BALANCED.value, "balanced")
        self.assertEqual(CompressionStrategy.CONSERVATIVE.value, "conservative")
        self.assertEqual(CompressionStrategy.CUSTOM.value, "custom")


if __name__ == "__main__":
    # 运行测试
    unittest.main(verbosity=2)
