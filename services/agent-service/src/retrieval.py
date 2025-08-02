"""
Multi-turn retrieval logic for intelligent query processing.
Handles conversation context and document retrieval using Graph-R1 dual-path methodology.
"""

import logging
import json
import time
import hashlib
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timezone
import numpy as np
from opensearchpy import OpenSearch, RequestsHttpConnection
from opensearchpy.exceptions import NotFoundError, ConnectionError
from sentence_transformers import SentenceTransformer
import boto3
import os

logger = logging.getLogger(__name__)

class GraphR1Retrieval:
    """
    Graph-R1 dual-path retrieval system for knowledge hypergraph queries.
    Implements entity-based and direct hyperedge retrieval with reciprocal rank fusion.
    """
    
    def __init__(self, opensearch_host: str, opensearch_port: int = 443):
        """
        Initialize Graph-R1 retrieval system.
        
        Args:
            opensearch_host: OpenSearch domain endpoint
            opensearch_port: OpenSearch port (default: 443 for HTTPS)
        """
        self.logger = logging.getLogger(__name__)
        
        # Initialize OpenSearch client
        self.opensearch_client = OpenSearch(
            hosts=[{'host': opensearch_host, 'port': opensearch_port}],
            use_ssl=True,
            verify_certs=True,
            connection_class=RequestsHttpConnection,
            timeout=30,
            max_retries=3,
            retry_on_timeout=True
        )
        
        # Initialize sentence transformer for embeddings
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        
        # Index names
        self.entities_index = 'inquire-entities'
        self.hyperedges_index = 'inquire-hyperedges'
        self.documents_index = 'inquire-documents'
        
        # Conversation context storage (in production, use DynamoDB)
        self.conversation_contexts = {}
        
        self.logger.info("Graph-R1 retrieval system initialized")
    
    def generate_query_embedding(self, query: str) -> List[float]:
        """
        Generate semantic embedding for query using shared encoder.
        
        Args:
            query: Natural language query
            
        Returns:
            Query embedding vector
        """
        try:
            embedding = self.embedding_model.encode(query, convert_to_tensor=False)
            return embedding.tolist()
        except Exception as e:
            self.logger.error(f"Error generating query embedding: {str(e)}")
            raise
    
    def entity_based_retrieval(self, query_embedding: List[float], limit: int = 10) -> List[Dict[str, Any]]:
        """
        Perform entity-based hyperedge retrieval (RV) following Graph-R1 methodology.
        
        Args:
            query_embedding: Query embedding vector
            limit: Maximum number of results
            
        Returns:
            List of relevant hyperedges retrieved via entity matching
        """
        try:
            # Search for relevant entities first
            entity_query = {
                "size": limit * 2,  # Get more entities to find hyperedges
                "query": {
                    "knn": {
                        "embedding": {
                            "vector": query_embedding,
                            "k": limit * 2
                        }
                    }
                },
                "_source": ["entity_id", "entity_text", "entity_type", "document_id", "importance"]
            }
            
            entity_results = self.opensearch_client.search(
                index=self.entities_index,
                body=entity_query
            )
            
            # Extract entity IDs from results
            entity_ids = [hit['_source']['entity_id'] for hit in entity_results['hits']['hits']]
            
            if not entity_ids:
                return []
            
            # Search for hyperedges containing these entities
            hyperedge_query = {
                "size": limit,
                "query": {
                    "bool": {
                        "should": [
                            {
                                "terms": {
                                    "entity_set": entity_ids
                                }
                            }
                        ]
                    }
                },
                "_source": [
                    "hyperedge_id", "knowledge_segment", "entity_set", 
                    "document_id", "relation_type", "metadata"
                ]
            }
            
            hyperedge_results = self.opensearch_client.search(
                index=self.hyperedges_index,
                body=hyperedge_query
            )
            
            # Format results with retrieval path information
            results = []
            for hit in hyperedge_results['hits']['hits']:
                source = hit['_source']
                results.append({
                    'hyperedge_id': source['hyperedge_id'],
                    'knowledge_segment': source['knowledge_segment'],
                    'entity_set': source['entity_set'],
                    'document_id': source['document_id'],
                    'relation_type': source.get('relation_type', ''),
                    'metadata': source.get('metadata', {}),
                    'score': hit['_score'],
                    'retrieval_path': 'entity-based',
                    'source': 'entity_retrieval'
                })
            
            return results
            
        except Exception as e:
            self.logger.error(f"Error in entity-based retrieval: {str(e)}")
            return []
    
    def direct_hyperedge_retrieval(self, query_embedding: List[float], limit: int = 10) -> List[Dict[str, Any]]:
        """
        Perform direct hyperedge retrieval (RH) following Graph-R1 methodology.
        
        Args:
            query_embedding: Query embedding vector
            limit: Maximum number of results
            
        Returns:
            List of relevant hyperedges retrieved directly
        """
        try:
            # Direct k-NN search on hyperedge embeddings
            hyperedge_query = {
                "size": limit,
                "query": {
                    "knn": {
                        "hyperedge_embedding": {
                            "vector": query_embedding,
                            "k": limit
                        }
                    }
                },
                "_source": [
                    "hyperedge_id", "knowledge_segment", "entity_set", 
                    "document_id", "relation_type", "metadata"
                ]
            }
            
            hyperedge_results = self.opensearch_client.search(
                index=self.hyperedges_index,
                body=hyperedge_query
            )
            
            # Format results with retrieval path information
            results = []
            for hit in hyperedge_results['hits']['hits']:
                source = hit['_source']
                results.append({
                    'hyperedge_id': source['hyperedge_id'],
                    'knowledge_segment': source['knowledge_segment'],
                    'entity_set': source['entity_set'],
                    'document_id': source['document_id'],
                    'relation_type': source.get('relation_type', ''),
                    'metadata': source.get('metadata', {}),
                    'score': hit['_score'],
                    'retrieval_path': 'direct-hyperedge',
                    'source': 'direct_retrieval'
                })
            
            return results
            
        except Exception as e:
            self.logger.error(f"Error in direct hyperedge retrieval: {str(e)}")
            return []
    
    def reciprocal_rank_fusion(self, entity_results: List[Dict[str, Any]], 
                              direct_results: List[Dict[str, Any]], 
                              k: int = 60) -> List[Dict[str, Any]]:
        """
        Perform reciprocal rank fusion to combine results from both retrieval paths.
        
        Args:
            entity_results: Results from entity-based retrieval
            direct_results: Results from direct hyperedge retrieval
            k: Parameter for reciprocal rank fusion (default: 60)
            
        Returns:
            Combined and ranked results
        """
        try:
            # Create score mapping for each result
            scores = {}
            
            # Process entity-based results
            for i, result in enumerate(entity_results):
                hyperedge_id = result['hyperedge_id']
                if hyperedge_id not in scores:
                    scores[hyperedge_id] = {
                        'entity_score': 0,
                        'direct_score': 0,
                        'result': result
                    }
                scores[hyperedge_id]['entity_score'] = 1 / (k + i + 1)
            
            # Process direct hyperedge results
            for i, result in enumerate(direct_results):
                hyperedge_id = result['hyperedge_id']
                if hyperedge_id not in scores:
                    scores[hyperedge_id] = {
                        'entity_score': 0,
                        'direct_score': 0,
                        'result': result
                    }
                scores[hyperedge_id]['direct_score'] = 1 / (k + i + 1)
            
            # Calculate fusion scores
            fusion_results = []
            for hyperedge_id, score_data in scores.items():
                fusion_score = score_data['entity_score'] + score_data['direct_score']
                result = score_data['result'].copy()
                result['fusion_score'] = fusion_score
                result['entity_score'] = score_data['entity_score']
                result['direct_score'] = score_data['direct_score']
                fusion_results.append(result)
            
            # Sort by fusion score (descending)
            fusion_results.sort(key=lambda x: x['fusion_score'], reverse=True)
            
            return fusion_results
            
        except Exception as e:
            self.logger.error(f"Error in reciprocal rank fusion: {str(e)}")
            # Fallback to direct results if fusion fails
            return direct_results
    
    def get_document_metadata(self, document_ids: List[str]) -> Dict[str, Any]:
        """
        Retrieve document metadata for source attribution.
        
        Args:
            document_ids: List of document IDs
            
        Returns:
            Dictionary mapping document IDs to metadata
        """
        try:
            if not document_ids:
                return {}
            
            # Get unique document IDs
            unique_doc_ids = list(set(document_ids))
            
            # Search for documents
            query = {
                "size": len(unique_doc_ids),
                "query": {
                    "terms": {
                        "document_id": unique_doc_ids
                    }
                },
                "_source": ["document_id", "filename", "file_type", "upload_date", "file_size"]
            }
            
            results = self.opensearch_client.search(
                index=self.documents_index,
                body=query
            )
            
            # Create metadata mapping
            metadata = {}
            for hit in results['hits']['hits']:
                source = hit['_source']
                metadata[source['document_id']] = {
                    'filename': source['filename'],
                    'file_type': source['file_type'],
                    'upload_date': source.get('upload_date', ''),
                    'file_size': source.get('file_size', 0)
                }
            
            return metadata
            
        except Exception as e:
            self.logger.error(f"Error retrieving document metadata: {str(e)}")
            return {}
    
    def calculate_confidence_scores(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Calculate confidence scores and coherence metrics for retrieved results.
        
        Args:
            results: Retrieved hyperedge results
            
        Returns:
            Results with confidence scores and coherence metrics
        """
        try:
            for result in results:
                # Calculate confidence based on fusion score
                fusion_score = result.get('fusion_score', 0)
                confidence = min(1.0, fusion_score * 2)  # Scale to 0-1 range
                
                # Calculate coherence based on entity set size and relation type
                entity_count = len(result.get('entity_set', []))
                relation_type = result.get('relation_type', '')
                
                # Coherence increases with more entities and specific relation types
                coherence = min(1.0, (entity_count / 5) * 0.5 + 0.5)
                
                result['confidence_score'] = confidence
                result['coherence_score'] = coherence
                result['entity_count'] = entity_count
            
            return results
            
        except Exception as e:
            self.logger.error(f"Error calculating confidence scores: {str(e)}")
            return results
    
    def retrieve_relevant_documents(self, query: str, conversation_id: str = None, 
                                  limit: int = 10, threshold: float = 0.1) -> List[Dict[str, Any]]:
        """
        Retrieve relevant documents using Graph-R1 dual-path methodology.
        
        Args:
            query: User query
            conversation_id: Optional conversation ID for context
            limit: Maximum number of results
            threshold: Minimum confidence threshold
            
        Returns:
            List of relevant documents with metadata
        """
        try:
            start_time = time.time()
            self.logger.info(f"Starting Graph-R1 retrieval for query: {query}")
            
            # Generate query embedding
            query_embedding = self.generate_query_embedding(query)
            
            # Perform dual-path retrieval
            entity_results = self.entity_based_retrieval(query_embedding, limit)
            direct_results = self.direct_hyperedge_retrieval(query_embedding, limit)
            
            self.logger.info(f"Entity-based results: {len(entity_results)}, Direct results: {len(direct_results)}")
            
            # Perform reciprocal rank fusion
            fusion_results = self.reciprocal_rank_fusion(entity_results, direct_results)
            
            # Apply confidence threshold
            filtered_results = [r for r in fusion_results if r.get('fusion_score', 0) >= threshold]
            
            # Calculate confidence scores
            scored_results = self.calculate_confidence_scores(filtered_results)
            
            # Get document metadata
            document_ids = [r['document_id'] for r in scored_results]
            document_metadata = self.get_document_metadata(document_ids)
            
            # Format final results
            final_results = []
            for result in scored_results[:limit]:
                doc_metadata = document_metadata.get(result['document_id'], {})
                
                final_result = {
                    'hyperedge_id': result['hyperedge_id'],
                    'knowledge_segment': result['knowledge_segment'],
                    'entity_set': result['entity_set'],
                    'relation_type': result['relation_type'],
                    'document_id': result['document_id'],
                    'filename': doc_metadata.get('filename', 'Unknown'),
                    'file_type': doc_metadata.get('file_type', 'Unknown'),
                    'upload_date': doc_metadata.get('upload_date', ''),
                    'confidence_score': result['confidence_score'],
                    'coherence_score': result['coherence_score'],
                    'fusion_score': result['fusion_score'],
                    'retrieval_path': result['retrieval_path'],
                    'entity_count': result['entity_count'],
                    'metadata': result.get('metadata', {})
                }
                final_results.append(final_result)
            
            query_time = time.time() - start_time
            self.logger.info(f"Graph-R1 retrieval completed in {query_time:.2f}s, found {len(final_results)} results")
            
            return final_results
            
        except Exception as e:
            self.logger.error(f"Error in document retrieval: {str(e)}")
            return []
    
    def get_conversation_context(self, conversation_id: str) -> List[Dict[str, Any]]:
        """
        Get conversation context for multi-turn interactions.
        
        Args:
            conversation_id: Unique conversation identifier
            
        Returns:
            List of previous conversation turns
        """
        return self.conversation_contexts.get(conversation_id, [])
    
    def update_conversation_context(self, conversation_id: str, query: str, response: str, sources: List[Dict[str, Any]]):
        """
        Update conversation context with new interaction.
        
        Args:
            conversation_id: Unique conversation identifier
            query: User query
            response: Generated response
            sources: Source documents used
        """
        if conversation_id not in self.conversation_contexts:
            self.conversation_contexts[conversation_id] = []
        
        turn = {
            'query': query,
            'response': response,
            'sources': sources,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
        
        self.conversation_contexts[conversation_id].append(turn)
        
        # Limit context length to prevent memory issues
        if len(self.conversation_contexts[conversation_id]) > 10:
            self.conversation_contexts[conversation_id] = self.conversation_contexts[conversation_id][-10:]
    
    def generate_response(self, query: str, documents: List[Dict[str, Any]], conversation_id: str = None) -> Dict[str, Any]:
        """
        Generate response using retrieved documents and conversation context.
        
        Args:
            query: User query
            documents: Retrieved relevant documents
            conversation_id: Optional conversation ID for context
            
        Returns:
            Generated response with metadata
        """
        # TODO: Implement LLM response generation
        # This is a placeholder implementation that will be enhanced in Story 2.4
        
        # Get conversation context
        context = self.get_conversation_context(conversation_id) if conversation_id else []
        
        # Create response structure with retrieved knowledge
        response_text = f"Based on the knowledge base, here's what I found about '{query}':\n\n"
        
        if documents:
            for i, doc in enumerate(documents[:3], 1):  # Show top 3 results
                response_text += f"{i}. {doc['knowledge_segment']}\n"
                response_text += f"   Source: {doc['filename']} (Confidence: {doc['confidence_score']:.2f})\n\n"
        else:
            response_text += "I couldn't find specific information about this query in the knowledge base."
        
        # Create response structure
        response = {
            'response': response_text,
            'sources': [
                {
                    'document_id': doc['document_id'],
                    'filename': doc['filename'],
                    'relevance_score': doc['confidence_score'],
                    'excerpt': doc['knowledge_segment'][:200] + '...' if len(doc['knowledge_segment']) > 200 else doc['knowledge_segment'],
                    'retrieval_path': doc['retrieval_path'],
                    'entity_count': doc['entity_count']
                }
                for doc in documents
            ],
            'confidence_score': np.mean([doc['confidence_score'] for doc in documents]) if documents else 0.0,
            'processing_time_ms': 1500  # Placeholder
        }
        
        # Update conversation context
        if conversation_id:
            self.update_conversation_context(conversation_id, query, response_text, response['sources'])
        
        return response
    
    def process_query(self, query: str, conversation_id: str = None, 
                     limit: int = 10, threshold: float = 0.1) -> Dict[str, Any]:
        """
        Complete query processing pipeline using Graph-R1 methodology.
        
        Args:
            query: User query
            conversation_id: Optional conversation ID for context
            limit: Maximum number of results
            threshold: Minimum confidence threshold
            
        Returns:
            Complete response with metadata
        """
        try:
            start_time = time.time()
            self.logger.info(f"Processing query: {query}")
            self.logger.info(f"Conversation ID: {conversation_id}")
            
            # Retrieve relevant documents using Graph-R1 dual-path retrieval
            documents = self.retrieve_relevant_documents(query, conversation_id, limit, threshold)
            self.logger.info(f"Retrieved {len(documents)} relevant documents")
            
            # Generate response
            response = self.generate_response(query, documents, conversation_id)
            
            processing_time = (time.time() - start_time) * 1000
            response['processing_time_ms'] = processing_time
            
            self.logger.info(f"Generated response successfully in {processing_time:.2f}ms")
            
            return {
                'success': True,
                'response': response,
                'conversation_id': conversation_id,
                'query_id': f"query_{hashlib.md5(query.encode()).hexdigest()[:8]}",
                'retrieval_stats': {
                    'total_results': len(documents),
                    'processing_time_ms': processing_time,
                    'retrieval_paths': list(set(doc['retrieval_path'] for doc in documents))
                }
            }
            
        except Exception as e:
            self.logger.error(f"Error processing query: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'conversation_id': conversation_id
            }

# Backward compatibility alias
MultiTurnRetrieval = GraphR1Retrieval 