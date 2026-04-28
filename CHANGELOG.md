# Changelog

## [0.4.0] - 2026-04-28

### Added
- 新增 `src/concurrent.py`，提供稳定公共导入路径
- 新增 `setup.py`，补齐 `session-management` 打包入口
- 新增 `tests/test_concurrent.py`，覆盖并发评分与异步加载回归测试

### Changed
- `src/__init__.py` 统一导出并发模块能力
- `README.md` 版本与项目结构更新为 v0.4.0
- `AsyncLoader` 改为复用后台线程池，补齐显式 `shutdown()`
- `ConcurrentScorer` 为缺省消息类型回退到 `MessageType.NORMAL_CHAT`

### Fixed
- 修复 `from src.concurrent import ...` 导入路径缺失问题
- 修复异步加载线程池生命周期不清晰的问题
- 修复批量评分在缺省 `message_type` 下的异常

### Validation
- `tools-framework` 单测 27/27 通过
- `session-management` 单测 90/90 通过
- `setup.py --version` 输出 `0.4.0`
