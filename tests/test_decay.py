#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
时间衰减因子模块 - 单元测试
"""

import unittest
from datetime import datetime, timedelta
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.decay import (
    DecayConfig,
    DecayResult,
    DecayCalculator,
    DecayModel,
)


class TestDecayConfig(unittest.TestCase):
    """测试 DecayConfig"""
    
    def test_default_config(self):
        """测试默认配置"""
        config = DecayConfig()
        
        self.assertEqual(config.model, DecayModel.EXPONENTIAL)
        self.assertEqual(config.exp_half_life_hours, 7.0)
        self.assertIsNotNone(config.exp_decay_rate)
    
    def test_custom_config(self):
        """测试自定义配置"""
        config = DecayConfig(
            model=DecayModel.LINEAR,
            linear_duration_hours=48.0,
            linear_min_score=0.2,
        )
        
        self.assertEqual(config.model, DecayModel.LINEAR)
        self.assertEqual(config.linear_duration_hours, 48.0)
        self.assertEqual(config.linear_min_score, 0.2)
    
    def test_decay_rate_calculation(self):
        """测试衰减率自动计算"""
        import math
        
        config1 = DecayConfig(exp_half_life_hours=7.0)
        expected_rate1 = math.log(2) / 7.0
        self.assertAlmostEqual(config1.exp_decay_rate, expected_rate1, places=5)
        
        config2 = DecayConfig(exp_half_life_hours=14.0)
        expected_rate2 = math.log(2) / 14.0
        self.assertAlmostEqual(config2.exp_decay_rate, expected_rate2, places=5)


class TestDecayResult(unittest.TestCase):
    """测试 DecayResult"""
    
    def test_result_creation(self):
        """测试结果创建"""
        result = DecayResult(
            decay_score=0.6,
            original_score=0.8,
            hours_old=12.0,
            decay_model=DecayModel.EXPONENTIAL,
            decay_factor=0.75,
        )
        
        self.assertEqual(result.decay_score, 0.6)
        self.assertEqual(result.original_score, 0.8)
        self.assertEqual(result.hours_old, 12.0)
        self.assertEqual(result.decay_model, DecayModel.EXPONENTIAL)
        self.assertEqual(result.decay_factor, 0.75)
    
    def test_result_to_dict(self):
        """测试结果转字典"""
        result = DecayResult(
            decay_score=0.6,
            original_score=0.8,
            hours_old=12.0,
            decay_model=DecayModel.EXPONENTIAL,
            decay_factor=0.75,
        )
        
        result_dict = result.to_dict()
        
        self.assertIn("decay_score", result_dict)
        self.assertIn("original_score", result_dict)
        self.assertIn("hours_old", result_dict)
        self.assertEqual(result_dict["decay_model"], "exponential")
    
    def test_result_str(self):
        """测试结果字符串表示"""
        result = DecayResult(
            decay_score=0.6,
            original_score=0.8,
            hours_old=12.0,
            decay_model=DecayModel.EXPONENTIAL,
            decay_factor=0.75,
        )
        
        result_str = str(result)
        self.assertIn("衰减结果", result_str)
        self.assertIn("0.6000", result_str)


class TestDecayCalculator(unittest.TestCase):
    """测试 DecayCalculator"""
    
    def setUp(self):
        """测试前准备"""
        self.now = datetime.now()
    
    def test_exponential_decay(self):
        """测试指数衰减"""
        config = DecayConfig(model=DecayModel.EXPONENTIAL, exp_half_life_hours=7.0)
        calculator = DecayCalculator(config)
        
        # 0 小时应该无衰减
        result_0h = calculator.calculate(
            original_score=0.8,
            timestamp=self.now,
        )
        self.assertAlmostEqual(result_0h.decay_factor, 1.0, places=5)
        
        # 7 小时 (半衰期) 应该衰减到 50%
        result_7h = calculator.calculate(
            original_score=0.8,
            timestamp=self.now - timedelta(hours=7),
        )
        self.assertAlmostEqual(result_7h.decay_factor, 0.5, places=2)
        
        # 14 小时应该衰减到 25%
        result_14h = calculator.calculate(
            original_score=0.8,
            timestamp=self.now - timedelta(hours=14),
        )
        self.assertAlmostEqual(result_14h.decay_factor, 0.25, places=2)
    
    def test_linear_decay(self):
        """测试线性衰减"""
        config = DecayConfig(
            model=DecayModel.LINEAR,
            linear_duration_hours=24.0,
            linear_min_score=0.1,
        )
        calculator = DecayCalculator(config)
        
        # 0 小时应该无衰减
        result_0h = calculator.calculate(
            original_score=0.8,
            timestamp=self.now,
        )
        self.assertAlmostEqual(result_0h.decay_factor, 1.0, places=5)
        
        # 12 小时应该衰减到 50%
        result_12h = calculator.calculate(
            original_score=0.8,
            timestamp=self.now - timedelta(hours=12),
        )
        self.assertAlmostEqual(result_12h.decay_factor, 0.5, places=2)
        
        # 24 小时应该达到最小值
        result_24h = calculator.calculate(
            original_score=0.8,
            timestamp=self.now - timedelta(hours=24),
        )
        self.assertAlmostEqual(result_24h.decay_factor, 0.1, places=2)
    
    def test_logarithmic_decay(self):
        """测试对数衰减"""
        config = DecayConfig(model=DecayModel.LOGARITHMIC)
        calculator = DecayCalculator(config)
        
        # 0 小时应该无衰减
        result_0h = calculator.calculate(
            original_score=0.8,
            timestamp=self.now,
        )
        self.assertAlmostEqual(result_0h.decay_factor, 1.0, places=5)
        
        # 时间越长衰减越多
        result_24h = calculator.calculate(
            original_score=0.8,
            timestamp=self.now - timedelta(hours=24),
        )
        result_48h = calculator.calculate(
            original_score=0.8,
            timestamp=self.now - timedelta(hours=48),
        )
        
        self.assertGreater(result_24h.decay_factor, result_48h.decay_factor)
    
    def test_piecewise_decay(self):
        """测试分段衰减"""
        config = DecayConfig(model=DecayModel.PIECEWISE)
        calculator = DecayCalculator(config)
        
        # 1 小时内应该保持 0.9
        result_0_5h = calculator.calculate(
            original_score=0.8,
            timestamp=self.now - timedelta(minutes=30),
        )
        self.assertGreaterEqual(result_0_5h.decay_factor, 0.9)
        
        # 6 小时内应该保持 0.5
        result_3h = calculator.calculate(
            original_score=0.8,
            timestamp=self.now - timedelta(hours=3),
        )
        self.assertGreaterEqual(result_3h.decay_factor, 0.5)
        
        # 24 小时内应该保持 0.2
        result_12h = calculator.calculate(
            original_score=0.8,
            timestamp=self.now - timedelta(hours=12),
        )
        self.assertGreaterEqual(result_12h.decay_factor, 0.2)
    
    def test_score_range(self):
        """测试评分范围"""
        config = DecayConfig()
        calculator = DecayCalculator(config)
        
        for hours in [0, 1, 6, 12, 24, 48, 168]:
            result = calculator.calculate(
                original_score=0.8,
                timestamp=self.now - timedelta(hours=hours),
            )
            
            # 所有评分应在 0-1 范围内
            self.assertGreaterEqual(result.decay_score, 0.0)
            self.assertLessEqual(result.decay_score, 1.0)
            self.assertGreaterEqual(result.decay_factor, 0.0)
            self.assertLessEqual(result.decay_factor, 1.0)
    
    def test_batch_calculate(self):
        """测试批量计算"""
        config = DecayConfig()
        calculator = DecayCalculator(config)
        
        items = [
            {"original_score": 0.8, "timestamp": self.now},
            {"original_score": 0.6, "timestamp": self.now - timedelta(hours=6)},
            {"original_score": 0.9, "timestamp": self.now - timedelta(hours=12)},
        ]
        
        results = calculator.batch_calculate(items)
        
        self.assertEqual(len(results), 3)
        for result in results:
            self.assertIsInstance(result, DecayResult)
    
    def test_get_decay_curve(self):
        """测试获取衰减曲线"""
        config = DecayConfig()
        calculator = DecayCalculator(config)
        
        curve = calculator.get_decay_curve(
            original_score=1.0,
            max_hours=24.0,
            step_hours=6.0,
        )
        
        # 应该有 5 个点 (0, 6, 12, 18, 24)
        self.assertEqual(len(curve), 5)
        
        # 第一个点应该是 1.0
        self.assertAlmostEqual(curve[0]["decay_factor"], 1.0, places=5)
        
        # 衰减应该随时间递减
        for i in range(1, len(curve)):
            self.assertLessEqual(curve[i]["decay_factor"], curve[i-1]["decay_factor"])
    
    def test_compare_models(self):
        """测试模型对比"""
        calculator = DecayCalculator()
        
        comparison = calculator.compare_models(
            original_score=1.0,
            hours_old=24.0,
        )
        
        # 应该有 4 个模型的结果
        self.assertEqual(len(comparison), 4)
        
        # 所有结果应在 0-1 范围内
        for model, score in comparison.items():
            self.assertGreaterEqual(score, 0.0)
            self.assertLessEqual(score, 1.0)


class TestDecayModel(unittest.TestCase):
    """测试 DecayModel 枚举"""
    
    def test_model_values(self):
        """测试模型值"""
        self.assertEqual(DecayModel.EXPONENTIAL.value, "exponential")
        self.assertEqual(DecayModel.LINEAR.value, "linear")
        self.assertEqual(DecayModel.LOGARITHMIC.value, "logarithmic")
        self.assertEqual(DecayModel.PIECEWISE.value, "piecewise")
        self.assertEqual(DecayModel.CUSTOM.value, "custom")


if __name__ == "__main__":
    # 运行测试
    unittest.main(verbosity=2)
