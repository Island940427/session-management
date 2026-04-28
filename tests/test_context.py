#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
上下文优先级模块 - 单元测试
"""

import unittest
from datetime import datetime, timedelta
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.context import (
    ContextConfig,
    ContextWindow,
    ContextPriorityManager,
    SmartContextManager,
    PriorityLevel,
    PrioritizedMessage,
)


class TestPriorityLevel(unittest.TestCase):
    """测试 PriorityLevel 枚举"""
    
    def test_priority_values(self):
        """测试优先级值"""
        self.assertEqual(PriorityLevel.CRITICAL.name, "CRITICAL")
        self.assertEqual(PriorityLevel.HIGH.name, "HIGH")
        self.assertEqual(PriorityLevel.NORMAL.name, "NORMAL")
        self.assertEqual(PriorityLevel.LOW.name, "LOW")
        self.assertEqual(PriorityLevel.BACKGROUND.name, "BACKGROUND")


class TestPrioritizedMessage(unittest.TestCase):
    """测试 PrioritizedMessage"""
    
    def test_message_creation(self):
        """测试消息创建"""
        now = datetime.now()
        msg = PrioritizedMessage(
            priority=0.8,
            timestamp=now,
            message={"content": "测试消息"},
            message_id="msg_1",
            context_id="ctx_1",
        )
        
        self.assertEqual(msg.priority, 0.8)
        self.assertEqual(msg.message["content"], "测试消息")
        self.assertEqual(msg.message_id, "msg_1")
    
    def test_message_to_dict(self):
        """测试消息转字典"""
        now = datetime.now()
        msg = PrioritizedMessage(
            priority=0.5,
            timestamp=now,
            message={"content": "测试"},
            message_id="msg_2",
            context_id="ctx_2",
        )
        
        msg_dict = msg.to_dict()
        
        self.assertIn("priority", msg_dict)
        self.assertIn("message", msg_dict)
        self.assertEqual(msg_dict["message_id"], "msg_2")


class TestContextConfig(unittest.TestCase):
    """测试 ContextConfig"""
    
    def test_default_config(self):
        """测试默认配置"""
        config = ContextConfig()
        
        self.assertEqual(config.max_context_size, 100)
        self.assertEqual(config.min_context_size, 10)
        self.assertEqual(config.target_context_size, 50)
        self.assertTrue(config.enable_dynamic_adjustment)
    
    def test_custom_config(self):
        """测试自定义配置"""
        config = ContextConfig(
            max_context_size=50,
            max_contexts=5,
        )
        
        self.assertEqual(config.max_context_size, 50)
        self.assertEqual(config.max_contexts, 5)


class TestContextWindow(unittest.TestCase):
    """测试 ContextWindow"""
    
    def test_window_creation(self):
        """测试窗口创建"""
        window = ContextWindow(
            context_id="test_ctx",
            max_size=10,
        )
        
        self.assertEqual(window.context_id, "test_ctx")
        self.assertEqual(window.max_size, 10)
        self.assertEqual(window.size, 0)
        self.assertFalse(window.is_full)
    
    def test_add_message(self):
        """测试添加消息"""
        window = ContextWindow(context_id="test", max_size=5)
        now = datetime.now()
        
        msg = PrioritizedMessage(
            priority=0.8,
            timestamp=now,
            message={"content": "测试"},
            message_id="msg_1",
            context_id="test",
        )
        
        window.add_message(msg)
        
        self.assertEqual(window.size, 1)
        self.assertFalse(window.is_full)
    
    def test_window_full(self):
        """测试窗口满"""
        window = ContextWindow(context_id="test", max_size=3)
        now = datetime.now()
        
        # 添加 3 条消息
        for i in range(3):
            msg = PrioritizedMessage(
                priority=0.5 + i * 0.1,
                timestamp=now,
                message={"content": f"消息{i}"},
                message_id=f"msg_{i}",
                context_id="test",
            )
            window.add_message(msg)
        
        self.assertEqual(window.size, 3)
        self.assertTrue(window.is_full)
        
        # 添加第 4 条消息，应该移除最低优先级的
        msg4 = PrioritizedMessage(
            priority=0.9,
            timestamp=now,
            message={"content": "消息 3"},
            message_id="msg_3",
            context_id="test",
        )
        window.add_message(msg4)
        
        # 大小应该保持为 3
        self.assertEqual(window.size, 3)
    
    def test_get_top_messages(self):
        """测试获取前 N 条消息"""
        window = ContextWindow(context_id="test", max_size=10)
        now = datetime.now()
        
        # 添加不同优先级的消息
        priorities = [0.3, 0.9, 0.5, 0.7, 0.1]
        for i, priority in enumerate(priorities):
            msg = PrioritizedMessage(
                priority=priority,
                timestamp=now,
                message={"content": f"消息{i}"},
                message_id=f"msg_{i}",
                context_id="test",
            )
            window.add_message(msg)
        
        # 获取前 3 条
        top = window.get_top_messages(3)
        
        self.assertEqual(len(top), 3)
        
        # 应该按优先级降序排列
        for i in range(len(top) - 1):
            self.assertGreaterEqual(top[i].priority, top[i+1].priority)
    
    def test_window_to_dict(self):
        """测试窗口转字典"""
        window = ContextWindow(context_id="test", max_size=5)
        
        window_dict = window.to_dict()
        
        self.assertIn("context_id", window_dict)
        self.assertIn("size", window_dict)
        self.assertIn("max_size", window_dict)
        self.assertEqual(window_dict["context_id"], "test")


class TestContextPriorityManager(unittest.TestCase):
    """测试 ContextPriorityManager"""
    
    def setUp(self):
        """测试前准备"""
        self.config = ContextConfig()
        self.manager = ContextPriorityManager(self.config)
    
    def test_add_message(self):
        """测试添加消息"""
        msg = self.manager.add_message(
            context_id="test",
            message={"content": "测试消息"},
            priority_level=PriorityLevel.HIGH,
        )
        
        self.assertIsNotNone(msg)
        self.assertEqual(msg.message["content"], "测试消息")
    
    def test_get_context(self):
        """测试获取上下文"""
        self.manager.add_message(
            context_id="test_ctx",
            message={"content": "测试"},
        )
        
        context = self.manager.get_context("test_ctx")
        
        self.assertIsNotNone(context)
        self.assertEqual(context.context_id, "test_ctx")
    
    def test_get_all_contexts(self):
        """测试获取所有上下文"""
        self.manager.add_message("ctx_1", {"content": "消息 1"})
        self.manager.add_message("ctx_2", {"content": "消息 2"})
        self.manager.add_message("ctx_3", {"content": "消息 3"})
        
        contexts = self.manager.get_all_contexts()
        
        self.assertEqual(len(contexts), 3)
        self.assertIn("ctx_1", contexts)
        self.assertIn("ctx_2", contexts)
        self.assertIn("ctx_3", contexts)
    
    def test_get_top_contexts(self):
        """测试获取前 N 个上下文"""
        self.manager.add_message("ctx_1", {"content": "消息 1"})
        time.sleep(0.01)
        self.manager.add_message("ctx_2", {"content": "消息 2"})
        
        top = self.manager.get_top_contexts(1)
        
        self.assertEqual(len(top), 1)
        self.assertEqual(top[0].context_id, "ctx_2")  # 最新的
    
    def test_remove_context(self):
        """测试删除上下文"""
        self.manager.add_message("to_remove", {"content": "测试"})
        
        result = self.manager.remove_context("to_remove")
        
        self.assertTrue(result)
        self.assertIsNone(self.manager.get_context("to_remove"))
    
    def test_clear_all_contexts(self):
        """测试清除所有上下文"""
        self.manager.add_message("ctx_1", {"content": "消息 1"})
        self.manager.add_message("ctx_2", {"content": "消息 2"})
        
        self.manager.clear_all_contexts()
        
        contexts = self.manager.get_all_contexts()
        self.assertEqual(len(contexts), 0)
    
    def test_get_context_stats(self):
        """测试获取上下文统计"""
        for i in range(5):
            self.manager.add_message(
                "test_stats",
                {"content": f"消息{i}"},
                priority_level=PriorityLevel.HIGH,
            )
        
        stats = self.manager.get_context_stats("test_stats")
        
        self.assertIn("context_id", stats)
        self.assertIn("size", stats)
        self.assertEqual(stats["size"], 5)
        self.assertIn("avg_priority", stats)
    
    def test_get_all_stats(self):
        """测试获取所有统计"""
        self.manager.add_message("ctx_1", {"content": "消息 1"})
        self.manager.add_message("ctx_2", {"content": "消息 2"})
        
        stats = self.manager.get_all_stats()
        
        self.assertIn("total_contexts", stats)
        self.assertIn("contexts", stats)
        self.assertEqual(stats["total_contexts"], 2)
    
    def test_dynamic_adjustment(self):
        """测试动态调整"""
        # 添加多条高优先级消息
        for i in range(15):
            self.manager.add_message(
                "dynamic_test",
                {"content": f"消息{i}"},
                priority_level=PriorityLevel.HIGH,
            )
        
        # 获取上下文
        context = self.manager.get_context("dynamic_test")
        
        self.assertIsNotNone(context)
        self.assertEqual(context.size, 15)


class TestSmartContextManager(unittest.TestCase):
    """测试 SmartContextManager"""
    
    def setUp(self):
        """测试前准备"""
        self.manager = SmartContextManager()
    
    def test_add_message(self):
        """测试添加消息"""
        msg = self.manager.add_message(
            content="测试消息",
            priority=PriorityLevel.HIGH,
        )
        
        self.assertIsNotNone(msg)
        self.assertEqual(msg.message["content"], "测试消息")
    
    def test_get_context(self):
        """测试获取上下文"""
        self.manager.add_message("测试")
        
        context = self.manager.get_context()
        
        self.assertIsNotNone(context)
        self.assertGreater(context.size, 0)
    
    def test_switch_context(self):
        """测试切换上下文"""
        self.manager.add_message("消息 1")
        
        self.manager.switch_context("new_ctx")
        self.manager.add_message("消息 2")
        
        # 新上下文应该有 1 条消息
        new_context = self.manager.get_context("new_ctx")
        self.assertEqual(new_context.size, 1)
    
    def test_get_top_messages(self):
        """测试获取前 N 条消息"""
        # 添加不同优先级的消息
        priorities = [
            ("高优先级 1", PriorityLevel.HIGH),
            ("高优先级 2", PriorityLevel.HIGH),
            ("高优先级 3", PriorityLevel.HIGH),
            ("普通 1", PriorityLevel.NORMAL),
            ("普通 2", PriorityLevel.NORMAL),
        ]
        
        for content, priority in priorities:
            self.manager.add_message(content, priority)
        
        top = self.manager.get_top_messages(5)
        
        self.assertEqual(len(top), 5)
        
        # 前 3 条应该是高优先级
        for i in range(3):
            self.assertIn("高优先级", top[i].message["content"])
    
    def test_get_stats(self):
        """测试获取统计"""
        self.manager.add_message("测试 1")
        self.manager.add_message("测试 2")
        
        stats = self.manager.get_stats()
        
        self.assertIn("total_contexts", stats)
        self.assertIn("contexts", stats)


if __name__ == "__main__":
    # 运行测试
    unittest.main(verbosity=2)
