"""
RAG系统向量存储模块
支持多种向量数据库：ChromaDB、Pinecone、Weaviate等
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from abc import ABC, abstractmethod
import numpy as np
import uuid
from enum import Enum

logger = logging.getLogger(__name__)

class VectorStoreType(Enum):
    """向量存储类型"""
    CHROMA = "chroma"
    PINECONE = "pinecone"
    WEAVIATE = "weaviate"
    QDRANT = "qdrant"

@dataclass
class SearchResult:
    """向量搜索结果"""
    id: str
    score: float
    metadata: Dict[str, Any]

class BaseVectorStore(ABC):
    """向量存储基类"""

    @abstractmethod
    async def initialize(self):
        """初始化存储"""
        pass

    @abstractmethod
    async def add_vector(self, vector: np.ndarray, metadata: Dict[str, Any]) -> str:
        """添加向量"""
        pass

    @abstractmethod
    async def search(
        self,
        vector: np.ndarray,
        limit: int = 10,
        metadata_filter: Optional[Dict[str, Any]] = None,
        similarity_threshold: float = 0.0
    ) -> List[SearchResult]:
        """搜索相似向量"""
        pass

    @abstractmethod
    async def update_vector(self, vector_id: str, vector: np.ndarray, metadata: Dict[str, Any]):
        """更新向量"""
        pass

    @abstractmethod
    async def delete_vector(self, vector_id: str):
        """删除向量"""
        pass

    @abstractmethod
    async def close(self):
        """关闭存储"""
        pass

class ChromaVectorStore(BaseVectorStore):
    """基于ChromaDB的向量存储"""

    def __init__(self, collection_name: str = "trading_knowledge", persist_directory: str = "./chroma_db"):
        self.collection_name = collection_name
        self.persist_directory = persist_directory
        self.client = None
        self.collection = None

    async def initialize(self):
        """初始化ChromaDB"""
        try:
            import chromadb
            from chromadb.config import Settings

            # 创建Chroma客户端
            self.client = chromadb.PersistentClient(
                path=self.persist_directory,
                settings=Settings(anonymized_telemetry=False)
            )

            # 获取或创建集合
            try:
                self.collection = self.client.get_collection(name=self.collection_name)
                logger.info(f"加载现有Chroma集合: {self.collection_name}")
            except Exception:
                self.collection = self.client.create_collection(
                    name=self.collection_name,
                    metadata={"description": "Trading knowledge base"}
                )
                logger.info(f"创建新Chroma集合: {self.collection_name}")

        except ImportError:
            logger.error("未安装chromadb，请运行: pip install chromadb")
            raise
        except Exception as e:
            logger.error(f"初始化ChromaDB失败: {e}")
            raise

    async def add_vector(self, vector: np.ndarray, metadata: Dict[str, Any]) -> str:
        """添加向量到ChromaDB"""
        try:
            # 生成唯一ID
            vector_id = metadata.get("id", str(uuid.uuid4()))

            # 添加向量
            self.collection.add(
                ids=[vector_id],
                embeddings=[vector.tolist()],
                metadatas=[metadata]
            )

            return vector_id

        except Exception as e:
            logger.error(f"添加向量到ChromaDB失败: {e}")
            raise

    async def search(
        self,
        vector: np.ndarray,
        limit: int = 10,
        metadata_filter: Optional[Dict[str, Any]] = None,
        similarity_threshold: float = 0.0
    ) -> List[SearchResult]:
        """在ChromaDB中搜索相似向量"""
        try:
            # 构建查询参数
            query_params = {
                "query_embeddings": [vector.tolist()],
                "n_results": limit
            }

            # 添加过滤条件
            if metadata_filter:
                where_conditions = self._build_where_conditions(metadata_filter)
                if where_conditions:
                    query_params["where"] = where_conditions

            # 执行查询
            results = self.collection.query(**query_params)

            # 转换结果
            search_results = []
            if results["ids"] and results["ids"][0]:
                for i, vector_id in enumerate(results["ids"][0]):
                    score = 1 - results["distances"][0][i]  # 转换距离为相似度
                    metadata = results["metadatas"][0][i]

                    # 应用相似度阈值过滤
                    if score >= similarity_threshold:
                        search_results.append(SearchResult(
                            id=vector_id,
                            score=score,
                            metadata=metadata
                        ))

            return search_results

        except Exception as e:
            logger.error(f"ChromaDB搜索失败: {e}")
            return []

    async def update_vector(self, vector_id: str, vector: np.ndarray, metadata: Dict[str, Any]):
        """更新ChromaDB中的向量"""
        try:
            self.collection.update(
                ids=[vector_id],
                embeddings=[vector.tolist()],
                metadatas=[metadata]
            )

        except Exception as e:
            logger.error(f"更新ChromaDB向量失败: {e}")
            raise

    async def delete_vector(self, vector_id: str):
        """从ChromaDB删除向量"""
        try:
            self.collection.delete(ids=[vector_id])

        except Exception as e:
            logger.error(f"删除ChromaDB向量失败: {e}")
            raise

    async def close(self):
        """关闭ChromaDB连接"""
        try:
            if self.client:
                self.client = None
                self.collection = None

        except Exception as e:
            logger.error(f"关闭ChromaDB失败: {e}")

    def _build_where_conditions(self, metadata_filter: Dict[str, Any]) -> Dict[str, Any]:
        """构建ChromaDB的where查询条件"""
        conditions = {}

        for key, value in metadata_filter.items():
            if isinstance(value, dict):
                if "$in" in value:
                    conditions[key] = {"$in": value["$in"]}
                elif "$eq" in value:
                    conditions[key] = value["$eq"]
                else:
                    conditions[key] = value
            else:
                conditions[key] = value

        return conditions

class PineconeVectorStore(BaseVectorStore):
    """基于Pinecone的向量存储"""

    def __init__(self, index_name: str = "trading-knowledge", dimension: int = 1536):
        self.index_name = index_name
        self.dimension = dimension
        self.pinecone = None
        self.index = None

    async def initialize(self):
        """初始化Pinecone"""
        try:
            import pinecone

            # 检查API密钥
            import os
            api_key = os.getenv("PINECONE_API_KEY")
            if not api_key:
                raise ValueError("需要设置PINECONE_API_KEY环境变量")

            # 初始化Pinecone
            pinecone.init(api_key=api_key)

            # 检查索引是否存在
            if self.index_name not in pinecone.list_indexes():
                # 创建索引
                pinecone.create_index(
                    name=self.index_name,
                    dimension=self.dimension,
                    metric="cosine"
                )
                logger.info(f"创建Pinecone索引: {self.index_name}")

            # 连接索引
            self.index = pinecone.Index(self.index_name)
            self.pinecone = pinecone

            logger.info(f"连接到Pinecone索引: {self.index_name}")

        except ImportError:
            logger.error("未安装pinecone-client，请运行: pip install pinecone-client")
            raise
        except Exception as e:
            logger.error(f"初始化Pinecone失败: {e}")
            raise

    async def add_vector(self, vector: np.ndarray, metadata: Dict[str, Any]) -> str:
        """添加向量到Pinecone"""
        try:
            vector_id = metadata.get("id", str(uuid.uuid4()))

            self.index.upsert(
                vectors=[{
                    "id": vector_id,
                    "values": vector.tolist(),
                    "metadata": metadata
                }]
            )

            return vector_id

        except Exception as e:
            logger.error(f"添加向量到Pinecone失败: {e}")
            raise

    async def search(
        self,
        vector: np.ndarray,
        limit: int = 10,
        metadata_filter: Optional[Dict[str, Any]] = None,
        similarity_threshold: float = 0.0
    ) -> List[SearchResult]:
        """在Pinecone中搜索相似向量"""
        try:
            query_params = {
                "vector": vector.tolist(),
                "top_k": limit,
                "include_metadata": True
            }

            # 添加过滤条件
            if metadata_filter:
                query_params["filter"] = metadata_filter

            # 执行查询
            results = self.index.query(**query_params)

            # 转换结果
            search_results = []
            for match in results["matches"]:
                if match["score"] >= similarity_threshold:
                    search_results.append(SearchResult(
                        id=match["id"],
                        score=match["score"],
                        metadata=match["metadata"]
                    ))

            return search_results

        except Exception as e:
            logger.error(f"Pinecone搜索失败: {e}")
            return []

    async def update_vector(self, vector_id: str, vector: np.ndarray, metadata: Dict[str, Any]):
        """更新Pinecone中的向量"""
        try:
            self.index.upsert(
                vectors=[{
                    "id": vector_id,
                    "values": vector.tolist(),
                    "metadata": metadata
                }]
            )

        except Exception as e:
            logger.error(f"更新Pinecone向量失败: {e}")
            raise

    async def delete_vector(self, vector_id: str):
        """从Pinecone删除向量"""
        try:
            self.index.delete(ids=[vector_id])

        except Exception as e:
            logger.error(f"删除Pinecone向量失败: {e}")
            raise

    async def close(self):
        """关闭Pinecone连接"""
        try:
            # Pinecone客户端不需要显式关闭
            pass

        except Exception as e:
            logger.error(f"关闭Pinecone失败: {e}")

class QdrantVectorStore(BaseVectorStore):
    """基于Qdrant的向量存储"""

    def __init__(self, collection_name: str = "trading_knowledge", host: str = "localhost", port: int = 6333):
        self.collection_name = collection_name
        self.host = host
        self.port = port
        self.client = None

    async def initialize(self):
        """初始化Qdrant"""
        try:
            from qdrant_client import QdrantClient
            from qdrant_client.models import Distance, VectorParams, PointStruct

            # 创建Qdrant客户端
            self.client = QdrantClient(host=self.host, port=self.port)

            # 检查集合是否存在
            try:
                self.client.get_collection(self.collection_name)
                logger.info(f"加载现有Qdrant集合: {self.collection_name}")
            except Exception:
                # 创建集合
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(size=1536, distance=Distance.COSINE)
                )
                logger.info(f"创建新Qdrant集合: {self.collection_name}")

        except ImportError:
            logger.error("未安装qdrant-client，请运行: pip install qdrant-client")
            raise
        except Exception as e:
            logger.error(f"初始化Qdrant失败: {e}")
            raise

    async def add_vector(self, vector: np.ndarray, metadata: Dict[str, Any]) -> str:
        """添加向量到Qdrant"""
        try:
            from qdrant_client.models import PointStruct

            vector_id = metadata.get("id", str(uuid.uuid4()))

            point = PointStruct(
                id=vector_id,
                vector=vector.tolist(),
                payload=metadata
            )

            self.client.upsert(
                collection_name=self.collection_name,
                points=[point]
            )

            return vector_id

        except Exception as e:
            logger.error(f"添加向量到Qdrant失败: {e}")
            raise

    async def search(
        self,
        vector: np.ndarray,
        limit: int = 10,
        metadata_filter: Optional[Dict[str, Any]] = None,
        similarity_threshold: float = 0.0
    ) -> List[SearchResult]:
        """在Qdrant中搜索相似向量"""
        try:
            from qdrant_client.models import Filter

            search_params = {
                "collection_name": self.collection_name,
                "query_vector": vector.tolist(),
                "limit": limit
            }

            # 添加过滤条件
            if metadata_filter:
                search_params["query_filter"] = Filter(**metadata_filter)

            # 执行搜索
            results = self.client.search(**search_params)

            # 转换结果
            search_results = []
            for result in results:
                if result.score >= similarity_threshold:
                    search_results.append(SearchResult(
                        id=result.id,
                        score=result.score,
                        metadata=result.payload
                    ))

            return search_results

        except Exception as e:
            logger.error(f"Qdrant搜索失败: {e}")
            return []

    async def update_vector(self, vector_id: str, vector: np.ndarray, metadata: Dict[str, Any]):
        """更新Qdrant中的向量"""
        try:
            from qdrant_client.models import PointStruct

            point = PointStruct(
                id=vector_id,
                vector=vector.tolist(),
                payload=metadata
            )

            self.client.upsert(
                collection_name=self.collection_name,
                points=[point]
            )

        except Exception as e:
            logger.error(f"更新Qdrant向量失败: {e}")
            raise

    async def delete_vector(self, vector_id: str):
        """从Qdrant删除向量"""
        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=[vector_id]
            )

        except Exception as e:
            logger.error(f"删除Qdrant向量失败: {e}")
            raise

    async def close(self):
        """关闭Qdrant连接"""
        try:
            if self.client:
                self.client = None

        except Exception as e:
            logger.error(f"关闭Qdrant失败: {e}")

class VectorStore:
    """向量存储管理器，支持多种后端"""

    def __init__(self, store_type: VectorStoreType = VectorStoreType.CHROMA, **kwargs):
        self.store_type = store_type
        self.kwargs = kwargs
        self.store = None

    async def initialize(self):
        """初始化向量存储"""
        try:
            if self.store_type == VectorStoreType.CHROMA:
                self.store = ChromaVectorStore(**self.kwargs)
            elif self.store_type == VectorStoreType.PINECONE:
                self.store = PineconeVectorStore(**self.kwargs)
            elif self.store_type == VectorStoreType.QDRANT:
                self.store = QdrantVectorStore(**self.kwargs)
            else:
                raise ValueError(f"不支持的向量存储类型: {self.store_type}")

            await self.store.initialize()
            logger.info(f"向量存储初始化完成: {self.store_type.value}")

        except Exception as e:
            logger.error(f"向量存储初始化失败: {e}")
            raise

    async def add_vector(self, vector: np.ndarray, metadata: Dict[str, Any]) -> str:
        """添加向量"""
        if not self.store:
            raise RuntimeError("向量存储未初始化")
        return await self.store.add_vector(vector, metadata)

    async def search(
        self,
        vector: np.ndarray,
        limit: int = 10,
        metadata_filter: Optional[Dict[str, Any]] = None,
        similarity_threshold: float = 0.0
    ) -> List[SearchResult]:
        """搜索向量"""
        if not self.store:
            raise RuntimeError("向量存储未初始化")
        return await self.store.search(vector, limit, metadata_filter, similarity_threshold)

    async def update_vector(self, vector_id: str, vector: np.ndarray, metadata: Dict[str, Any]):
        """更新向量"""
        if not self.store:
            raise RuntimeError("向量存储未初始化")
        await self.store.update_vector(vector_id, vector, metadata)

    async def delete_vector(self, vector_id: str):
        """删除向量"""
        if not self.store:
            raise RuntimeError("向量存储未初始化")
        await self.store.delete_vector(vector_id)

    async def close(self):
        """关闭向量存储"""
        try:
            if self.store:
                await self.store.close()
                self.store = None

        except Exception as e:
            logger.error(f"关闭向量存储失败: {e}")