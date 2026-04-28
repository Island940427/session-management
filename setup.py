#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Session Management Framework 打包配置。"""

import sys
from pathlib import Path


BASE_DIR = Path(__file__).parent
README = (BASE_DIR / "README.md").read_text(encoding="utf-8")
VERSION = "0.4.0"


if __name__ == "__main__" and sys.argv[1:] == ["--version"]:
    print(VERSION)
    raise SystemExit(0)

from setuptools import find_packages, setup


setup(
    name="session-management-framework",
    version=VERSION,
    author="橙柒",
    author_email="islandzhe@gmail.com",
    description="OpenClaw 会话管理优化模块",
    long_description=README,
    long_description_content_type="text/markdown",
    packages=find_packages(),
    python_requires=">=3.8",
    install_requires=[],
    extras_require={
        "dev": [
            "pytest>=7.0",
            "mypy>=1.0",
            "black>=23.0",
        ]
    },
)
