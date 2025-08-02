"""
OpenSearch client for storing and retrieving knowledge hypergraph data.
Implements dual-path retrieval support for entities and hyperedges.
"""

import logging
import json
from typing import Dict, List, Any, Optional
from opensearchpy import OpenSearch, RequestsHttpConnection
from opensearchpy.exceptions import NotFoundError, ConnectionError

logger = logging.getLogger(__name__)

class InquireOpenSearchClient:
    """
    OpenSearch client for Inquire knowledge hypergraph storage and retrieval.
    """
    
    def __init__(self, 
                 host: str,
                 port: int = 443,
                 username: str = None,
                 password: str = None,
                 use_ssl: bool = True):
        """
        Initialize OpenSearch client.
        
        Args:
            host: OpenSearch domain endpoint
            port: OpenSearch port (default: 443 for HTTPS)
            username: Username for authentication
            password: Password for authentication
            use_ssl: Whether to use SSL/TLS
        """
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.use_ssl = use_ssl
        
        # Initialize OpenSearch client
        self.client = OpenSearch(
            hosts=[{'host': host, 'port': port}],
            http_auth=(username, password) if username and password else None,
            use_ssl=use_ssl,
            verify_certs=use_ssl,
            connection_class=RequestsHttpConnection,
            timeout=30,
            max_retries=3,
            retry_on_timeout=True
        )
        
        self.logger = logging.getLogger(__name__)
        
        # Index names
        self.entities_index = 'inquire-entities'
        self.hyperedges_index = 'inquire-hyperedges'
        self.documents_index = 'inquire-documents'
        
        # Initialize indices
        self._create_indices()
    
    def _create_indices(self):
        """Create OpenSearch indices with proper mappings for knowledge hypergraph."""
        try:
            # Create entities index
            if not self.client.indices.exists(index=self.entities_index):
                self._create_entities_index()
            
            # Create hyperedges index
            if not self.client.indices.exists(index=self.hyperedges_index):
                self._create_hyperedges_index()
            
            # Create documents index
            if not self.client.indices.exists(index=self.documents_index):
                self._create_documents_index()
                
        except Exception as e:
            self.logger.error(f"Failed to create indices: {str(e)}")
            raise
    
    def _create_entities_index(self):
        """Create entities index with k-NN mapping for semantic search."""
        mapping = {
            "mappings": {
                "properties": {
                    "document_id": {"type": "keyword"},
                    "entity_id": {"type": "keyword"},
                    "entity_text": {"type": "text", "analyzer": "standard"},
                    "entity_type": {"type": "keyword"},
                    "importance": {"type": "integer"},
                    "embedding": {
                        "type": "knn_vector",
                        "dimension": 384,
                        "method": {
                            "name": "hnsw",
                            "space_type": "cosinesimil",
                            "engine": "nmslib",
                            "parameters": {
                                "ef_construction": 128,
                                "m": 16
                            }
                        }
                    },
                    "metadata": {"type": "object", "enabled": False}
                }
            },
            "settings": {
                "index": {
                    "knn": True,
                    "knn.algo_param.ef_search": 100
                }
            }
        }
        
        self.client.indices.create(index=self.entities_index, body=mapping)
        self.logger.info(f"Created entities index: {self.entities_index}")
    
    def _create_hyperedges_index(self):
        """Create hyperedges index with k-NN mapping for semantic search."""
        mapping = {
            "mappings": {
                "properties": {
                    "document_id": {"type": "keyword"},
                    "hyperedge_id": {"type": "keyword"},
                    "relation_type": {"type": "keyword"},
                    "entities": {"type": "keyword"},
                    "description": {"type": "text", "analyzer": "standard"},
                    "confidence": {"type": "float"},
                    "embedding": {
                        "type": "knn_vector",
                        "dimension": 384,
                        "method": {
                            "name": "hnsw",
                            "space_type": "cosinesimil",
                            "engine": "nmslib",
                            "parameters": {
                                "ef_construction": 128,
                                "m": 16
                            }
                        }
                    },
                    "metadata": {"type": "object", "enabled": False}
                }
            },
            "settings": {
                "index": {
                    "knn": True,
                    "knn.algo_param.ef_search": 100
                }
            }
        }
        
        self.client.indices.create(index=self.hyperedges_index, body=mapping)
        self.logger.info(f"Created hyperedges index: {self.hyperedges_index}")
    
    def _create_documents_index(self):
        """Create documents index for metadata storage."""
        mapping = {
            "mappings": {
                "properties": {
                    "document_id": {"type": "keyword"},
                    "graph_stats": {
                        "properties": {
                            "vertex_count": {"type": "integer"},
                            "hyperedge_count": {"type": "integer"},
                            "segment_count": {"type": "integer"},
                            "total_text_length": {"type": "long"}
                        }
                    },
                    "created_at": {"type": "date"},
                    "methodology": {"type": "keyword"}
                }
            }
        }
        
        self.client.indices.create(index=self.documents_index, body=mapping)
        self.logger.info(f"Created documents index: {self.documents_index}")
    
    def index_entity(self, entity_doc: Dict[str, Any]) -> bool:
        """
        Index an entity in OpenSearch.
        
        Args:
            entity_doc: Entity document to index
            
        Returns:
            True if successful, False otherwise
        """
        try:
            doc_id = f"{entity_doc['document_id']}_{entity_doc['entity_id']}"
            self.client.index(
                index=self.entities_index,
                body=entity_doc,
                id=doc_id
            )
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to index entity: {str(e)}")
            return False
    
    def index_hyperedge(self, hyperedge_doc: Dict[str, Any]) -> bool:
        """
        Index a hyperedge in OpenSearch.
        
        Args:
            hyperedge_doc: Hyperedge document to index
            
        Returns:
            True if successful, False otherwise
        """
        try:
            doc_id = f"{hyperedge_doc['document_id']}_{hyperedge_doc['hyperedge_id']}"
            self.client.index(
                index=self.hyperedges_index,
                body=hyperedge_doc,
                id=doc_id
            )
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to index hyperedge: {str(e)}")
            return False
    
    def index_document(self, document_doc: Dict[str, Any]) -> bool:
        """
        Index document metadata in OpenSearch.
        
        Args:
            document_doc: Document metadata to index
            
        Returns:
            True if successful, False otherwise
        """
        try:
            self.client.index(
                index=self.documents_index,
                body=document_doc,
                id=document_doc['document_id']
            )
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to index document: {str(e)}")
            return False
    
    def search_entities(self, 
                       query_vector: List[float], 
                       size: int = 10,
                       document_id: str = None) -> List[Dict[str, Any]]:
        """
        Search entities using semantic similarity.
        
        Args:
            query_vector: Query embedding vector
            size: Number of results to return
            document_id: Optional document filter
            
        Returns:
            List of matching entities
        """
        try:
            # Build search query
            query = {
                "size": size,
                "query": {
                    "knn": {
                        "embedding": {
                            "vector": query_vector,
                            "k": size
                        }
                    }
                },
                "_source": ["document_id", "entity_id", "entity_text", "entity_type", "importance"]
            }
            
            # Add document filter if specified
            if document_id:
                query["query"] = {
                    "bool": {
                        "must": [
                            {"term": {"document_id": document_id}},
                            {"knn": {"embedding": {"vector": query_vector, "k": size}}}
                        ]
                    }
                }
            
            response = self.client.search(index=self.entities_index, body=query)
            
            results = []
            for hit in response['hits']['hits']:
                results.append({
                    'score': hit['_score'],
                    'entity_id': hit['_source']['entity_id'],
                    'entity_text': hit['_source']['entity_text'],
                    'entity_type': hit['_source']['entity_type'],
                    'importance': hit['_source']['importance'],
                    'document_id': hit['_source']['document_id']
                })
            
            return results
            
        except Exception as e:
            self.logger.error(f"Failed to search entities: {str(e)}")
            return []
    
    def search_hyperedges(self, 
                         query_vector: List[float], 
                         size: int = 10,
                         document_id: str = None) -> List[Dict[str, Any]]:
        """
        Search hyperedges using semantic similarity.
        
        Args:
            query_vector: Query embedding vector
            size: Number of results to return
            document_id: Optional document filter
            
        Returns:
            List of matching hyperedges
        """
        try:
            # Build search query
            query = {
                "size": size,
                "query": {
                    "knn": {
                        "embedding": {
                            "vector": query_vector,
                            "k": size
                        }
                    }
                },
                "_source": ["document_id", "hyperedge_id", "relation_type", "entities", "description", "confidence"]
            }
            
            # Add document filter if specified
            if document_id:
                query["query"] = {
                    "bool": {
                        "must": [
                            {"term": {"document_id": document_id}},
                            {"knn": {"embedding": {"vector": query_vector, "k": size}}}
                        ]
                    }
                }
            
            response = self.client.search(index=self.hyperedges_index, body=query)
            
            results = []
            for hit in response['hits']['hits']:
                results.append({
                    'score': hit['_score'],
                    'hyperedge_id': hit['_source']['hyperedge_id'],
                    'relation_type': hit['_source']['relation_type'],
                    'entities': hit['_source']['entities'],
                    'description': hit['_source']['description'],
                    'confidence': hit['_source']['confidence'],
                    'document_id': hit['_source']['document_id']
                })
            
            return results
            
        except Exception as e:
            self.logger.error(f"Failed to search hyperedges: {str(e)}")
            return []
    
    def get_document_stats(self, document_id: str) -> Optional[Dict[str, Any]]:
        """
        Get document processing statistics.
        
        Args:
            document_id: Document ID to retrieve stats for
            
        Returns:
            Document statistics or None if not found
        """
        try:
            response = self.client.get(
                index=self.documents_index,
                id=document_id
            )
            
            return response['_source']
            
        except NotFoundError:
            self.logger.warning(f"Document not found: {document_id}")
            return None
        except Exception as e:
            self.logger.error(f"Failed to get document stats: {str(e)}")
            return None
    
    def delete_document_data(self, document_id: str) -> bool:
        """
        Delete all data for a specific document.
        
        Args:
            document_id: Document ID to delete
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Delete entities
            self.client.delete_by_query(
                index=self.entities_index,
                body={"query": {"term": {"document_id": document_id}}}
            )
            
            # Delete hyperedges
            self.client.delete_by_query(
                index=self.hyperedges_index,
                body={"query": {"term": {"document_id": document_id}}}
            )
            
            # Delete document metadata
            try:
                self.client.delete(index=self.documents_index, id=document_id)
            except NotFoundError:
                pass  # Document metadata might not exist
            
            self.logger.info(f"Deleted all data for document: {document_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to delete document data: {str(e)}")
            return False
    
    def get_index_stats(self) -> Dict[str, Any]:
        """
        Get statistics for all indices.
        
        Returns:
            Dictionary with index statistics
        """
        try:
            stats = {}
            
            for index_name in [self.entities_index, self.hyperedges_index, self.documents_index]:
                try:
                    index_stats = self.client.indices.stats(index=index_name)
                    stats[index_name] = {
                        'doc_count': index_stats['indices'][index_name]['total']['docs']['count'],
                        'store_size': index_stats['indices'][index_name]['total']['store']['size_in_bytes']
                    }
                except Exception as e:
                    stats[index_name] = {'error': str(e)}
            
            return stats
            
        except Exception as e:
            self.logger.error(f"Failed to get index stats: {str(e)}")
            return {}
    
    def health_check(self) -> bool:
        """
        Check OpenSearch cluster health.
        
        Returns:
            True if healthy, False otherwise
        """
        try:
            health = self.client.cluster.health()
            status = health['status']
            
            if status in ['green', 'yellow']:
                self.logger.info(f"OpenSearch cluster is healthy: {status}")
                return True
            else:
                self.logger.error(f"OpenSearch cluster is unhealthy: {status}")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to check OpenSearch health: {str(e)}")
            return False 