#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
会话管理框架 - 历史加载优化模块

提供智能的历史消息加载策略：
- 懒加载 (Lazy Loading)
- 分页加载 (Pagination)
- 预加载 (Preloading)
- 缓存管理 (Cache Management)
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Callable, Iterator, Tuple
from enum import Enum
from datetime import datetime, timedelta
import time


class LoadStrategy(Enum):
    """加载策略"""
    LAZY = "lazy"           # 懒加载
    EAGER = "eager"         # 预加载
    HYBRID = "hybrid"       # 混合加载


@dataclass
class LoadConfig:
    """加载配置"""
    # 策略选择
    strategy: LoadStrategy = LoadStrategy.HYBRID
    
    # 分页配置
    page_size: int = 20                 # 每页消息数
    max_pages: int = 50                 # 最大页数
    prefetch_pages: int = 2             # 预取页数
    
    # 懒加载配置
    lazy_load_threshold: int = 100      # 触发懒加载的阈值
    lazy_load_batch_size: int = 20      # 懒加载批次大小
    
    # 预加载配置
    enable_preload: bool = True         # 启用预加载
    preload_ahead_time_hours: float = 2.0  # 预加载提前时间 (小时)
    
    # 缓存配置
    enable_cache: bool = True           # 启用缓存
    cache_max_size: int = 1000          # 缓存最大大小
    cache_ttl_seconds: float = 300.0    # 缓存 TTL (秒)
    
    # 性能配置
    load_timeout_seconds: float = 5.0   # 加载超时
    max_concurrent_loads: int = 3       # 最大并发加载数


@dataclass
class LoadResult:
    """加载结果"""
    messages: List[Dict]                # 加载的消息
    total_count: int                    # 总消息数
    loaded_count: int                   # 已加载数
    has_more: bool                      # 是否有更多
    page: int = 1                       # 当前页
    page_size: int = 20                 # 页大小
    load_time_ms: float = 0.0           # 加载时间 (ms)
    from_cache: bool = False            # 是否来自缓存
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "messages": self.messages,
            "total_count": self.total_count,
            "loaded_count": self.loaded_count,
            "has_more": self.has_more,
            "page": self.page,
            "page_size": self.page_size,
            "load_time_ms": round(self.load_time_ms, 2),
            "from_cache": self.from_cache,
        }
    
    def __str__(self) -> str:
        return (
            f"加载结果：{self.loaded_count}/{self.total_count} "
            f"(页{self.page}, 耗时{self.load_time_ms:.1f}ms, "
            f"缓存:{'是' if self.from_cache else '否'})"
        )


@dataclass
class CacheStats:
    """缓存统计"""
    hits: int = 0                       # 命中次数
    misses: int = 0                     # 未命中次数
    evictions: int = 0                  # 淘汰次数
    size: int = 0                       # 当前大小
    
    @property
    def hit_rate(self) -> float:
        """命中率"""
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "hits": self.hits,
            "misses": self.misses,
            "evictions": self.evictions,
            "size": self.size,
            "hit_rate": round(self.hit_rate, 4),
        }


class MessageLoader:
    """
    消息加载器
    
    提供智能的历史消息加载功能。
    
    使用示例:
    ```python
    config = LoadConfig()
    loader = MessageLoader(config)
    
    # 加载第一页
    result = loader.load_page(
        session_id="session_123",
        page=1,
    )
    
    # 懒加载迭代
    for batch in loader.lazy_load(session_id="session_123"):
        print(f"加载了 {len(batch)} 条消息")
    ```
    """
    
    def __init__(
        self,
        config: LoadConfig = None,
        message_source: Callable = None,
    ):
        self.config = config or LoadConfig()
        self.message_source = message_source
        self._cache: Dict[str, Tuple[List[Dict], float]] = {}
        self._cache_stats = CacheStats()
        self._loading_sessions: Dict[str, bool] = {}
    
    def load_page(
        self,
        session_id: str,
        page: int = 1,
        page_size: int = None,
        force_refresh: bool = False,
    ) -> LoadResult:
        """
        分页加载
        
        Args:
            session_id: 会话 ID
            page: 页码 (从 1 开始)
            page_size: 每页大小
            force_refresh: 强制刷新
        
        Returns:
            LoadResult: 加载结果
        """
        start_time = time.perf_counter()
        page_size = page_size or self.config.page_size
        
        # 检查缓存
        cache_key = f"{session_id}:page:{page}:size:{page_size}"
        if not force_refresh and self.config.enable_cache:
            cached = self._get_from_cache(cache_key)
            if cached is not None:
                load_time = (time.perf_counter() - start_time) * 1000
                self._cache_stats.hits += 1
                return LoadResult(
                    messages=cached,
                    total_count=len(cached),
                    loaded_count=len(cached),
                    has_more=False,
                    page=page,
                    page_size=page_size,
                    load_time_ms=load_time,
                    from_cache=True,
                )
        
        self._cache_stats.misses += 1
        
        # 模拟加载消息 (实际应从数据源加载)
        if self.message_source:
            messages = self.message_source(session_id, page, page_size)
        else:
            messages = self._simulate_load_messages(session_id, page, page_size)
        
        # 缓存结果
        if self.config.enable_cache:
            self._add_to_cache(cache_key, messages)
        
        load_time = (time.perf_counter() - start_time) * 1000
        
        return LoadResult(
            messages=messages,
            total_count=len(messages),
            loaded_count=len(messages),
            has_more=page < self.config.max_pages,
            page=page,
            page_size=page_size,
            load_time_ms=load_time,
        )
    
    def lazy_load(
        self,
        session_id: str,
        batch_size: int = None,
    ) -> Iterator[List[Dict]]:
        """
        懒加载迭代器
        
        Args:
            session_id: 会话 ID
            batch_size: 批次大小
        
        Yields:
            List[Dict]: 消息批次
        """
        batch_size = batch_size or self.config.lazy_load_batch_size
        page = 1
        
        while page <= self.config.max_pages:
            result = self.load_page(session_id, page, batch_size)
            
            if not result.messages:
                break
            
            yield result.messages
            page += 1
    
    def preload(
        self,
        session_id: str,
        current_page: int = 1,
    ) -> None:
        """
        预加载
        
        Args:
            session_id: 会话 ID
            current_page: 当前页
        """
        if not self.config.enable_preload:
            return
        
        # 预加载后续几页
        for i in range(1, self.config.prefetch_pages + 1):
            next_page = current_page + i
            if next_page > self.config.max_pages:
                break
            
            # 后台加载 (不等待结果)
            cache_key = f"{session_id}:page:{next_page}:size:{self.config.page_size}"
            if cache_key not in self._cache:
                # 触发预加载
                self.load_page(session_id, next_page, force_refresh=False)
    
    def get_cache_stats(self) -> CacheStats:
        """获取缓存统计"""
        self._cache_stats.size = len(self._cache)
        return self._cache_stats
    
    def clear_cache(self, session_id: str = None) -> None:
        """
        清除缓存
        
        Args:
            session_id: 会话 ID (可选，默认清除所有)
        """
        if session_id:
            # 清除特定会话的缓存
            keys_to_remove = [
                k for k in self._cache.keys()
                if k.startswith(f"{session_id}:")
            ]
            for key in keys_to_remove:
                del self._cache[key]
                self._cache_stats.evictions += 1
        else:
            # 清除所有缓存
            self._cache.clear()
            self._cache_stats.evictions += len(self._cache)
    
    def _get_from_cache(self, cache_key: str) -> Optional[List[Dict]]:
        """从缓存获取"""
        if cache_key in self._cache:
            messages, timestamp = self._cache[cache_key]
            
            # 检查是否过期
            if time.time() - timestamp < self.config.cache_ttl_seconds:
                return messages
            else:
                # 过期，删除
                del self._cache[cache_key]
                self._cache_stats.evictions += 1
        
        return None
    
    def _add_to_cache(self, cache_key: str, messages: List[Dict]) -> None:
        """添加到缓存"""
        # 检查缓存大小
        if len(self._cache) >= self.config.cache_max_size:
            # LRU 淘汰：删除最旧的
            if self._cache:
                oldest_key = next(iter(self._cache))
                del self._cache[oldest_key]
                self._cache_stats.evictions += 1
        
        self._cache[cache_key] = (messages, time.time())
    
    def _simulate_load_messages(
        self,
        session_id: str,
        page: int,
        page_size: int,
    ) -> List[Dict]:
        """模拟加载消息 (用于测试)"""
        import random
        
        messages = []
        start_idx = (page - 1) * page_size
        
        for i in range(page_size):
            msg_idx = start_idx + i
            messages.append({
                "id": f"msg_{msg_idx}",
                "content": f"消息{msg_idx} - {session_id}",
                "timestamp": datetime.now() - timedelta(hours=msg_idx),
                "type": random.choice(["user_query", "assistant_response", "normal_chat"]),
                "interactions": random.randint(0, 10),
            })
        
        return messages


class SmartSessionManager:
    """
    智能会话管理器
    
    结合加载策略和缓存管理。
    
    使用示例:
    ```python
    config = LoadConfig(strategy=LoadStrategy.HYBRID)
    manager = SmartSessionManager(config)
    
    # 获取会话
    session = manager.get_session("session_123")
    
    # 加载消息
    messages = session.load_messages(page=1)
    
    # 预加载下一页
    session.prefetch_next_page()
    ```
    """
    
    def __init__(
        self,
        config: LoadConfig = None,
    ):
        self.config = config or LoadConfig()
        self.loader = MessageLoader(config)
        self._sessions: Dict[str, "SessionContext"] = {}
    
    def get_session(self, session_id: str) -> "SessionContext":
        """获取会话上下文"""
        if session_id not in self._sessions:
            self._sessions[session_id] = SessionContext(session_id, self.loader)
        return self._sessions[session_id]
    
    def get_all_stats(self) -> Dict[str, Any]:
        """获取所有统计"""
        cache_stats = self.loader.get_cache_stats()
        
        return {
            "active_sessions": len(self._sessions),
            "cache": cache_stats.to_dict(),
        }


@dataclass
class SessionContext:
    """会话上下文"""
    session_id: str
    loader: MessageLoader
    current_page: int = 1
    loaded_messages: List[Dict] = field(default_factory=list)
    
    def load_messages(self, page: int = None) -> LoadResult:
        """加载消息"""
        if page is None:
            page = self.current_page
        
        result = self.loader.load_page(self.session_id, page)
        
        if result.messages:
            self.loaded_messages.extend(result.messages)
            self.current_page = page
        
        return result
    
    def prefetch_next_page(self) -> None:
        """预加载下一页"""
        next_page = self.current_page + 1
        self.loader.preload(self.session_id, self.current_page)
    
    def get_cache_stats(self) -> CacheStats:
        """获取缓存统计"""
        return self.loader.get_cache_stats()


# ==================== 使用示例 ====================

if __name__ == "__main__":
    print("📚 历史加载优化演示\n")
    
    # 创建加载器
    config = LoadConfig(
        strategy=LoadStrategy.HYBRID,
        page_size=10,
        enable_cache=True,
    )
    loader = MessageLoader(config)
    
    session_id = "demo_session"
    
    # 演示 1: 分页加载
    print("="*70)
    print("演示 1: 分页加载")
    print("="*70)
    
    for page in range(1, 4):
        result = loader.load_page(session_id, page)
        print(f"页{page}: {result}")
    
    # 演示 2: 缓存命中
    print("\n" + "="*70)
    print("演示 2: 缓存命中测试")
    print("="*70)
    
    result1 = loader.load_page(session_id, 1)
    result2 = loader.load_page(session_id, 1)
    
    print(f"第 1 次加载：{result1.load_time_ms:.2f}ms (缓存:{result1.from_cache})")
    print(f"第 2 次加载：{result2.load_time_ms:.2f}ms (缓存:{result2.from_cache})")
    
    # 演示 3: 懒加载
    print("\n" + "="*70)
    print("演示 3: 懒加载迭代")
    print("="*70)
    
    batch_count = 0
    total_messages = 0
    
    for batch in loader.lazy_load(session_id, batch_size=5):
        batch_count += 1
        total_messages += len(batch)
        print(f"批次{batch_count}: 加载{len(batch)}条消息")
        
        if batch_count >= 3:  # 只演示 3 批
            break
    
    print(f"总计：{batch_count} 批次，{total_messages} 条消息")
    
    # 演示 4: 缓存统计
    print("\n" + "="*70)
    print("演示 4: 缓存统计")
    print("="*70)
    
    stats = loader.get_cache_stats()
    print(f"缓存统计：{stats.to_dict()}")
    print(f"命中率：{stats.hit_rate:.2%}")
    
    # 演示 5: 会话管理
    print("\n" + "="*70)
    print("演示 5: 智能会话管理")
    print("="*70)
    
    manager = SmartSessionManager(config)
    session = manager.get_session("session_456")
    
    # 加载消息
    result = session.load_messages(page=1)
    print(f"加载消息：{result}")
    
    # 预加载
    session.prefetch_next_page()
    print("已预加载下一页")
    
    # 统计
    all_stats = manager.get_all_stats()
    print(f"会话统计：{all_stats}")
    
    print("\n" + "="*70)
    print("✅ 演示完成！\n")
