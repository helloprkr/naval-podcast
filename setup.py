#!/usr/bin/env python
"""Setup script for Atomic Ideas Graph."""

from setuptools import setup, find_packages

# Read the long description from README.md
with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="atomic-ideas-graph",
    version="0.2.0",
    author="AIG Team",
    description="Atomic Ideas Graph for Naval Podcast — bootstrap + induction + PMI + editorial tools",
    long_description=long_description,
    long_description_content_type="text/markdown",
    python_requires=">=3.9",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=[
        "typer>=0.9.0",
        "rich>=13.7.0",
        "pandas>=2.1.4",
        "numpy>=1.24.4",
        "scikit-learn>=1.3.2",
        "sentence-transformers>=2.2.2",
        "networkx>=3.2.1",
        "beautifulsoup4>=4.12.2",
        "requests>=2.31.0",
        "pytube>=15.0.0",
        "python-slugify>=8.0.1",
    ],
    entry_points={
        "console_scripts": [
            "aig=aig.cli:app",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
)