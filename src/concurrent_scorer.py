#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
会话管理框架 - 并发处理模块

提供多线程和异步处理支持：
- 批量评分并发处理
- 异步加载支持
- 线程安全测试
"""

import concurrent.futures
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any, Dict, List, Optional

from .importance import MessageType


class ConcurrentScorer:
    """
    并发评分器
    
    使用线程池实现批量消息的并发评分
    """
    
    def __init__(self, scorer, max_workers: int = 4):
        """
        初始化并发评分器
        
        Args:
            scorer: ImportanceScorer 实例
            max_workers: 最大线程数
        """
        self.scorer = scorer
        self.max_workers = max_workers
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._lock = threading.Lock()
    
    def score_batch(self, messages: List[Dict], max_workers: int = None) -> List[Dict]:
        """
        批量并发评分
        
        Args:
            messages: 消息列表
            max_workers: 临时覆盖最大线程数
        
        Returns:
            评分结果列表
        """
        workers = max_workers or self.max_workers
        
        with ThreadPoolExecutor(max_workers=workers) as executor:
            # 提交所有任务
            future_to_msg = {
                executor.submit(
                    self.scorer.score,
                    content=msg.get("content", ""),
                    timestamp=msg.get("timestamp", datetime.now()),
                    message_type=msg.get("type") or MessageType.NORMAL_CHAT,
                    interaction_count=msg.get("interactions", 0),
                ): msg
                for msg in messages
            }
            
            # 收集结果
            results = []
            for future in as_completed(future_to_msg):
                msg = future_to_msg[future]
                try:
                    score = future.result()
                    results.append({
                        **msg,
                        "score": score.total_score,
                        "details": score.to_dict(),
                    })
                except Exception as e:
                    results.append({
                        **msg,
                        "error": str(e),
                    })
        
        return results
    
    def shutdown(self, wait: bool = True):
        """关闭线程池"""
        self._executor.shutdown(wait=wait)
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.shutdown()


class AsyncLoader:
    """
    异步加载器
    
    使用后台线程实现异步加载
    """
    
    def __init__(self, loader):
        """
        初始化异步加载器
        
        Args:
            loader: MessageLoader 实例
        """
        self.loader = loader
        self._cache: Dict[str, Any] = {}
        self._lock = threading.Lock()
        self._futures: Dict[str, Any] = {}
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=2)
    
    def load_async(self, session_id: str, page: int = 1) -> str:
        """
        异步加载
        
        Args:
            session_id: 会话 ID
            page: 页码
        
        Returns:
            任务 ID
        """
        task_id = f"{session_id}:{page}"
        
        with self._lock:
            if task_id in self._futures:
                return task_id  # 已在加载中
            
            # 启动后台线程加载
            future = self._executor.submit(self.loader.load_page, session_id, page)
            self._futures[task_id] = future
        
        return task_id
    
    def get_result(self, task_id: str, timeout: float = None) -> Optional[Any]:
        """
        获取加载结果
        
        Args:
            task_id: 任务 ID
            timeout: 超时时间 (秒)
        
        Returns:
            加载结果或 None
        """
        with self._lock:
            future = self._futures.get(task_id)

        if future is None:
            return None

        try:
            result = future.result(timeout=timeout)
            with self._lock:
                self._cache[task_id] = result
                self._futures.pop(task_id, None)
            return result
        except concurrent.futures.TimeoutError:
            return None
        except Exception:
            with self._lock:
                self._futures.pop(task_id, None)
            return None

    def is_ready(self, task_id: str) -> bool:
        """检查任务是否完成"""
        with self._lock:
            future = self._futures.get(task_id)
            if future is None:
                return False
            return future.done()

    def get_cached(self, session_id: str, page: int = 1) -> Optional[Any]:
        """从缓存获取结果"""
        task_id = f"{session_id}:{page}"
        with self._lock:
            return self._cache.get(task_id)

    def shutdown(self, wait: bool = True) -> None:
        """关闭后台线程池。"""
        self._executor.shutdown(wait=wait)

# ==================== 使用示例 ====================

if __name__ == "__main__":
    import sys
    import time
    
    sys.path.insert(0, '/Users/chengqi/.openclaw/workspace/projects/claw-code-integration/session-management')
    
    from src.importance import ImportanceScorer
    from src.loader import MessageLoader
    
    print("="*70)
    print("并发处理演示")
    print("="*70)
    
    # 准备测试数据
    scorer = ImportanceScorer()
    messages = [
        {"content": f"消息{i}", "timestamp": datetime.now()}
        for i in range(100)
    ]
    
    # 串行评分
    print("\n串行评分...")
    start = time.perf_counter()
    serial_results = [
        scorer.score(
            content=msg["content"],
            timestamp=msg["timestamp"],
        )
        for msg in messages
    ]
    serial_time = (time.perf_counter() - start) * 1000
    print(f"  耗时：{serial_time:.2f}ms")
    
    # 并发评分
    print("\n并发评分 (4 线程)...")
    start = time.perf_counter()
    with ConcurrentScorer(scorer, max_workers=4) as concurrent_scorer:
        concurrent_results = concurrent_scorer.score_batch(messages)
    concurrent_time = (time.perf_counter() - start) * 1000
    print(f"  耗时：{concurrent_time:.2f}ms")
    print(f"  加速比：{serial_time / concurrent_time:.2f}x")
    
    # 异步加载演示
    print("\n异步加载演示...")
    loader = MessageLoader()
    async_loader = AsyncLoader(loader)
    
    # 启动异步加载
    task_id = async_loader.load_async("test_session", page=1)
    print(f"  任务 ID: {task_id}")
    
    # 等待完成
    while not async_loader.is_ready(task_id):
        time.sleep(0.01)
    
    # 获取结果
    result = async_loader.get_result(task_id)
    if result:
        print(f"  加载了 {result.loaded_count} 条消息")
    
    print("\n" + "="*70)
    print("✅ 并发处理演示完成")
    print("="*70)
