from setuptools import setup, find_packages

setup(
    name="pap-shared",
    version="0.1.0",
    description="Shared utilities for Personal AI Platform",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "pydantic>=2.0",
        "pydantic-settings>=2.0",
        "httpx>=0.25",
    ],
    extras_require={
        "redis": ["redis>=5.0"],
        "qdrant": ["qdrant-client>=1.7"],
        "postgres": ["asyncpg>=0.29"],
        "kafka": ["kafka-python>=2.0"],
        "monitoring": ["prometheus-client>=0.19"],
        "all": [
            "redis>=5.0",
            "qdrant-client>=1.7",
            "asyncpg>=0.29",
            "kafka-python>=2.0",
            "prometheus-client>=0.19",
        ],
    },
)
