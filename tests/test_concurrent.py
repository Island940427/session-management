#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""并发处理模块测试。"""

import time
import unittest
from datetime import datetime

from src.concurrent import AsyncLoader, ConcurrentScorer
from src.importance import ImportanceScorer


class DummyLoader:
    """测试用加载器。"""

    def load_page(self, session_id: str, page: int):
        time.sleep(0.01)
        return {"session_id": session_id, "page": page, "loaded_count": 1}


class TestConcurrentScorer(unittest.TestCase):
    def test_score_batch(self):
        scorer = ImportanceScorer()
        concurrent_scorer = ConcurrentScorer(scorer, max_workers=2)
        messages = [
            {"content": "重要 bug 修复", "timestamp": datetime.now()},
            {"content": "普通消息", "timestamp": datetime.now()},
        ]

        results = concurrent_scorer.score_batch(messages)
        concurrent_scorer.shutdown()

        self.assertEqual(len(results), 2)
        self.assertTrue(all("score" in result for result in results))


class TestAsyncLoader(unittest.TestCase):
    def test_async_loader_result_and_cache(self):
        loader = AsyncLoader(DummyLoader())
        task_id = loader.load_async("session-1", page=2)

        deadline = time.time() + 1
        while not loader.is_ready(task_id) and time.time() < deadline:
            time.sleep(0.01)

        result = loader.get_result(task_id, timeout=0.5)
        loader.shutdown()

        self.assertIsNotNone(result)
        self.assertEqual(result["session_id"], "session-1")
        self.assertEqual(result["page"], 2)
        self.assertEqual(loader.get_cached("session-1", page=2), result)


if __name__ == "__main__":
    unittest.main()
