#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
历史加载优化模块 - 单元测试
"""

import unittest
from datetime import datetime, timedelta
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.loader import (
    LoadConfig,
    LoadResult,
    LoadStrategy,
    MessageLoader,
    CacheStats,
    SmartSessionManager,
    SessionContext,
)


class TestLoadConfig(unittest.TestCase):
    """测试 LoadConfig"""
    
    def test_default_config(self):
        """测试默认配置"""
        config = LoadConfig()
        
        self.assertEqual(config.strategy, LoadStrategy.HYBRID)
        self.assertEqual(config.page_size, 20)
        self.assertTrue(config.enable_cache)
        self.assertTrue(config.enable_preload)
    
    def test_custom_config(self):
        """测试自定义配置"""
        config = LoadConfig(
            strategy=LoadStrategy.LAZY,
            page_size=50,
            cache_max_size=500,
        )
        
        self.assertEqual(config.strategy, LoadStrategy.LAZY)
        self.assertEqual(config.page_size, 50)
        self.assertEqual(config.cache_max_size, 500)


class TestLoadResult(unittest.TestCase):
    """测试 LoadResult"""
    
    def test_result_creation(self):
        """测试结果创建"""
        result = LoadResult(
            messages=[{"id": 1}, {"id": 2}],
            total_count=100,
            loaded_count=20,
            has_more=True,
            page=1,
            page_size=20,
        )
        
        self.assertEqual(result.total_count, 100)
        self.assertEqual(result.loaded_count, 20)
        self.assertTrue(result.has_more)
        self.assertEqual(result.page, 1)
    
    def test_result_to_dict(self):
        """测试结果转字典"""
        result = LoadResult(
            messages=[{"id": 1}],
            total_count=10,
            loaded_count=10,
            has_more=False,
        )
        
        result_dict = result.to_dict()
        
        self.assertIn("messages", result_dict)
        self.assertIn("total_count", result_dict)
        self.assertIn("loaded_count", result_dict)
    
    def test_result_str(self):
        """测试结果字符串表示"""
        result = LoadResult(
            messages=[],
            total_count=100,
            loaded_count=20,
            has_more=True,
            page=1,
            load_time_ms=5.5,
        )
        
        result_str = str(result)
        self.assertIn("加载结果", result_str)
        self.assertIn("20/100", result_str)


class TestCacheStats(unittest.TestCase):
    """测试 CacheStats"""
    
    def test_stats_creation(self):
        """测试统计创建"""
        stats = CacheStats(hits=80, misses=20)
        
        self.assertEqual(stats.hits, 80)
        self.assertEqual(stats.misses, 20)
        self.assertAlmostEqual(stats.hit_rate, 0.8, places=2)
    
    def test_stats_to_dict(self):
        """测试统计转字典"""
        stats = CacheStats(hits=50, misses=50)
        
        stats_dict = stats.to_dict()
        
        self.assertIn("hits", stats_dict)
        self.assertIn("misses", stats_dict)
        self.assertIn("hit_rate", stats_dict)
        self.assertEqual(stats_dict["hit_rate"], 0.5)


class TestMessageLoader(unittest.TestCase):
    """测试 MessageLoader"""
    
    def setUp(self):
        """测试前准备"""
        self.config = LoadConfig()
        self.loader = MessageLoader(self.config)
    
    def test_load_page(self):
        """测试分页加载"""
        result = self.loader.load_page("session_1", page=1)
        
        self.assertEqual(result.page, 1)
        self.assertGreater(result.loaded_count, 0)
        self.assertGreaterEqual(result.load_time_ms, 0)
    
    def test_load_multiple_pages(self):
        """测试多页加载"""
        results = []
        for page in range(1, 4):
            result = self.loader.load_page("session_1", page)
            results.append(result)
        
        # 每页应该有消息
        for result in results:
            self.assertGreater(result.loaded_count, 0)
    
    def test_cache_hit(self):
        """测试缓存命中"""
        # 第一次加载
        result1 = self.loader.load_page("session_cache", page=1)
        
        # 第二次加载 (应该命中缓存)
        result2 = self.loader.load_page("session_cache", page=1)
        
        # 第二次应该来自缓存
        self.assertTrue(result2.from_cache)
        self.assertLess(result2.load_time_ms, result1.load_time_ms)
    
    def test_cache_miss(self):
        """测试缓存未命中"""
        result = self.loader.load_page("session_new", page=1)
        
        # 新会话应该未命中缓存
        self.assertFalse(result.from_cache)
    
    def test_lazy_load(self):
        """测试懒加载"""
        batches = []
        for batch in self.loader.lazy_load("session_lazy", batch_size=5):
            batches.append(batch)
            
            if len(batches) >= 3:
                break
        
        # 应该加载了至少 3 批
        self.assertGreaterEqual(len(batches), 3)
        
        # 每批应该有消息
        for batch in batches:
            self.assertGreater(len(batch), 0)
    
    def test_preload(self):
        """测试预加载"""
        # 加载第一页
        self.loader.load_page("session_preload", page=1)
        
        # 预加载后续页
        self.loader.preload("session_preload", current_page=1)
        
        # 后续页应该在缓存中
        result = self.loader.load_page("session_preload", page=2)
        self.assertTrue(result.from_cache)
    
    def test_clear_cache(self):
        """测试清除缓存"""
        # 加载一些消息
        self.loader.load_page("session_clear", page=1)
        
        # 清除缓存
        self.loader.clear_cache("session_clear")
        
        # 再次加载应该未命中缓存
        result = self.loader.load_page("session_clear", page=1)
        self.assertFalse(result.from_cache)
    
    def test_cache_stats(self):
        """测试缓存统计"""
        # 加载一些消息
        self.loader.load_page("session_stats", page=1)
        self.loader.load_page("session_stats", page=1)  # 应该命中缓存
        
        stats = self.loader.get_cache_stats()
        
        self.assertGreaterEqual(stats.hits, 1)
        self.assertGreaterEqual(stats.misses, 1)
        self.assertGreater(stats.hit_rate, 0)


class TestSmartSessionManager(unittest.TestCase):
    """测试 SmartSessionManager"""
    
    def setUp(self):
        """测试前准备"""
        self.config = LoadConfig()
        self.manager = SmartSessionManager(self.config)
    
    def test_get_session(self):
        """测试获取会话"""
        session = self.manager.get_session("session_1")
        
        self.assertIsInstance(session, SessionContext)
        self.assertEqual(session.session_id, "session_1")
    
    def test_session_load_messages(self):
        """测试会话加载消息"""
        session = self.manager.get_session("session_2")
        
        result = session.load_messages(page=1)
        
        self.assertGreater(result.loaded_count, 0)
        self.assertEqual(session.current_page, 1)
    
    def test_session_prefetch(self):
        """测试会话预取"""
        session = self.manager.get_session("session_3")
        
        # 加载第一页
        session.load_messages(page=1)
        
        # 预加载下一页
        session.prefetch_next_page()
        
        # 下一页应该在缓存中
        result = session.loader.load_page(session.session_id, 2)
        self.assertTrue(result.from_cache)
    
    def test_get_all_stats(self):
        """测试获取所有统计"""
        self.manager.get_session("session_4")
        self.manager.get_session("session_5")
        
        stats = self.manager.get_all_stats()
        
        self.assertIn("active_sessions", stats)
        self.assertIn("cache", stats)
        self.assertEqual(stats["active_sessions"], 2)


class TestLoadStrategy(unittest.TestCase):
    """测试 LoadStrategy 枚举"""
    
    def test_strategy_values(self):
        """测试策略值"""
        self.assertEqual(LoadStrategy.LAZY.value, "lazy")
        self.assertEqual(LoadStrategy.EAGER.value, "eager")
        self.assertEqual(LoadStrategy.HYBRID.value, "hybrid")


if __name__ == "__main__":
    # 运行测试
    unittest.main(verbosity=2)
