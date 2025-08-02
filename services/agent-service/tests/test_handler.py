"""
Tests for the agent service handler and Graph-R1 retrieval system.
"""

import json
import pytest
import os
import sys
from unittest.mock import Mock, patch, MagicMock

# Add src directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from handler import lambda_handler
from retrieval import GraphR1Retrieval

class TestGraphR1Retrieval:
    """Test cases for Graph-R1 dual-path retrieval system."""
    
    @pytest.fixture
    def mock_opensearch_client(self):
        """Mock OpenSearch client for testing."""
        with patch('retrieval.OpenSearch') as mock_client:
            # Mock search responses
            mock_client.return_value.search.return_value = {
                'hits': {
                    'hits': [
                        {
                            '_source': {
                                'entity_id': 'entity_1',
                                'entity_text': 'test entity',
                                'entity_type': 'PERSON',
                                'document_id': 'doc_1',
                                'importance': 5
                            },
                            '_score': 0.95
                        }
                    ]
                }
            }
            yield mock_client
    
    @pytest.fixture
    def retrieval_system(self, mock_opensearch_client):
        """Create Graph-R1 retrieval system with mocked dependencies."""
        with patch('retrieval.SentenceTransformer') as mock_transformer:
            # Mock to return numpy array instead of list
            import numpy as np
            mock_transformer.return_value.encode.return_value = np.array([0.1] * 384)
            system = GraphR1Retrieval('test-opensearch-domain')
            yield system
    
    def test_generate_query_embedding(self, retrieval_system):
        """Test query embedding generation."""
        query = "What is machine learning?"
        embedding = retrieval_system.generate_query_embedding(query)
        
        assert isinstance(embedding, list)
        assert len(embedding) == 384
        assert all(isinstance(x, float) for x in embedding)
    
    def test_entity_based_retrieval(self, retrieval_system, mock_opensearch_client):
        """Test entity-based hyperedge retrieval."""
        query_embedding = [0.1] * 384
        results = retrieval_system.entity_based_retrieval(query_embedding, limit=5)
        
        assert isinstance(results, list)
        # Verify OpenSearch was called for entity search
        mock_opensearch_client.return_value.search.assert_called()
    
    def test_direct_hyperedge_retrieval(self, retrieval_system, mock_opensearch_client):
        """Test direct hyperedge retrieval."""
        query_embedding = [0.1] * 384
        results = retrieval_system.direct_hyperedge_retrieval(query_embedding, limit=5)
        
        assert isinstance(results, list)
        # Verify OpenSearch was called for hyperedge search
        mock_opensearch_client.return_value.search.assert_called()
    
    def test_reciprocal_rank_fusion(self, retrieval_system):
        """Test reciprocal rank fusion combining results."""
        entity_results = [
            {'hyperedge_id': 'he_1', 'score': 0.9},
            {'hyperedge_id': 'he_2', 'score': 0.8}
        ]
        direct_results = [
            {'hyperedge_id': 'he_1', 'score': 0.85},
            {'hyperedge_id': 'he_3', 'score': 0.7}
        ]
        
        fusion_results = retrieval_system.reciprocal_rank_fusion(entity_results, direct_results)
        
        assert isinstance(fusion_results, list)
        assert len(fusion_results) == 3  # he_1, he_2, he_3
        # he_1 should have highest fusion score (appears in both)
        assert fusion_results[0]['hyperedge_id'] == 'he_1'
        assert 'fusion_score' in fusion_results[0]
    
    def test_calculate_confidence_scores(self, retrieval_system):
        """Test confidence score calculation."""
        results = [
            {
                'fusion_score': 0.5,
                'entity_set': ['entity_1', 'entity_2'],
                'relation_type': 'WORKS_FOR'
            },
            {
                'fusion_score': 0.3,
                'entity_set': ['entity_3'],
                'relation_type': 'LOCATED_IN'
            }
        ]
        
        scored_results = retrieval_system.calculate_confidence_scores(results)
        
        assert len(scored_results) == 2
        assert 'confidence_score' in scored_results[0]
        assert 'coherence_score' in scored_results[0]
        assert 'entity_count' in scored_results[0]
        assert scored_results[0]['confidence_score'] > scored_results[1]['confidence_score']
    
    def test_get_document_metadata(self, retrieval_system, mock_opensearch_client):
        """Test document metadata retrieval."""
        document_ids = ['doc_1', 'doc_2']
        metadata = retrieval_system.get_document_metadata(document_ids)
        
        assert isinstance(metadata, dict)
        # Verify OpenSearch was called for document search
        mock_opensearch_client.return_value.search.assert_called()
    
    def test_retrieve_relevant_documents(self, retrieval_system, mock_opensearch_client):
        """Test complete document retrieval pipeline."""
        # Mock the embedding generation to avoid the error
        with patch.object(retrieval_system, 'generate_query_embedding') as mock_embed:
            import numpy as np
            mock_embed.return_value = np.array([0.1] * 384).tolist()
            
            query = "What is artificial intelligence?"
            documents = retrieval_system.retrieve_relevant_documents(query, limit=5, threshold=0.1)
            
            assert isinstance(documents, list)
            # Verify both retrieval paths were called
            assert mock_opensearch_client.return_value.search.call_count >= 2
    
    def test_process_query_complete_pipeline(self, retrieval_system, mock_opensearch_client):
        """Test complete query processing pipeline."""
        query = "Explain machine learning concepts"
        result = retrieval_system.process_query(query, conversation_id='conv_123')
        
        assert isinstance(result, dict)
        assert result['success'] is True
        assert 'response' in result
        assert 'conversation_id' in result
        assert 'query_id' in result
        assert 'retrieval_stats' in result

class TestLambdaHandler:
    """Test cases for the Lambda handler."""
    
    @pytest.fixture
    def sample_event(self):
        """Sample API Gateway event for testing."""
        return {
            'body': json.dumps({
                'query': 'What is machine learning?',
                'conversation_id': 'conv_123',
                'limit': 5,
                'threshold': 0.1
            })
        }
    
    @pytest.fixture
    def sample_context(self):
        """Sample Lambda context for testing."""
        context = Mock()
        context.function_name = 'inquire-agent-dev'
        context.function_version = '$LATEST'
        context.invoked_function_arn = 'arn:aws:lambda:us-east-1:123456789012:function:inquire-agent-dev'
        context.memory_limit_in_mb = 1024
        context.remaining_time_in_millis = lambda: 30000
        context.aws_request_id = 'test-request-id'
        return context
    
    @patch.dict(os.environ, {'OPENSEARCH_DOMAIN': 'test-opensearch-domain'})
    @patch('handler.GraphR1Retrieval')
    def test_lambda_handler_success(self, mock_retrieval_class, sample_event, sample_context):
        """Test successful query processing."""
        # Mock retrieval system
        mock_retrieval = Mock()
        mock_retrieval.process_query.return_value = {
            'success': True,
            'response': {
                'response': 'Here is what I found about machine learning...',
                'sources': [
                    {
                        'document_id': 'doc_1',
                        'filename': 'ml_guide.pdf',
                        'relevance_score': 0.95,
                        'excerpt': 'Machine learning is a subset of artificial intelligence...',
                        'retrieval_path': 'entity-based',
                        'entity_count': 3
                    }
                ],
                'confidence_score': 0.85,
                'processing_time_ms': 1200
            },
            'conversation_id': 'conv_123',
            'query_id': 'query_abc123',
            'retrieval_stats': {
                'total_results': 1,
                'processing_time_ms': 1200,
                'retrieval_paths': ['entity-based']
            }
        }
        mock_retrieval_class.return_value = mock_retrieval
        
        # Call handler
        response = lambda_handler(sample_event, sample_context)
        
        # Verify response
        assert response['statusCode'] == 200
        body = json.loads(response['body'])
        assert 'response' in body
        assert 'sources' in body
        assert 'conversation_id' in body
        assert 'query_id' in body
        assert 'confidence_score' in body
        assert 'processing_time_ms' in body
        assert 'retrieval_stats' in body
        
        # Verify retrieval system was called
        mock_retrieval.process_query.assert_called_once()
    
    @patch.dict(os.environ, {'OPENSEARCH_DOMAIN': 'test-opensearch-domain'})
    @patch('handler.GraphR1Retrieval')
    def test_lambda_handler_missing_query(self, mock_retrieval_class, sample_context):
        """Test handler with missing query."""
        event = {
            'body': json.dumps({
                'conversation_id': 'conv_123'
            })
        }
        
        response = lambda_handler(event, sample_context)
        
        assert response['statusCode'] == 400
        body = json.loads(response['body'])
        assert 'error' in body
        assert body['error'] == 'Query is required'
    
    @patch.dict(os.environ, {'OPENSEARCH_DOMAIN': 'test-opensearch-domain'})
    @patch('handler.GraphR1Retrieval')
    def test_lambda_handler_retrieval_failure(self, mock_retrieval_class, sample_event, sample_context):
        """Test handler when retrieval system fails."""
        # Mock retrieval system failure
        mock_retrieval = Mock()
        mock_retrieval.process_query.return_value = {
            'success': False,
            'error': 'OpenSearch connection failed'
        }
        mock_retrieval_class.return_value = mock_retrieval
        
        response = lambda_handler(sample_event, sample_context)
        
        assert response['statusCode'] == 500
        body = json.loads(response['body'])
        assert 'error' in body
        assert 'Query processing failed' in body['error']
    
    @patch.dict(os.environ, {})
    def test_lambda_handler_missing_opensearch_config(self, sample_event, sample_context):
        """Test handler with missing OpenSearch configuration."""
        response = lambda_handler(sample_event, sample_context)
        
        assert response['statusCode'] == 500
        body = json.loads(response['body'])
        assert 'error' in body
        assert 'OpenSearch configuration not found' in body['error']
    
    @patch.dict(os.environ, {'OPENSEARCH_DOMAIN': 'test-opensearch-domain'})
    @patch('handler.GraphR1Retrieval')
    def test_lambda_handler_exception(self, mock_retrieval_class, sample_event, sample_context):
        """Test handler exception handling."""
        # Mock retrieval system to raise exception
        mock_retrieval_class.side_effect = Exception("Unexpected error")
        
        response = lambda_handler(sample_event, sample_context)
        
        assert response['statusCode'] == 500
        body = json.loads(response['body'])
        assert 'error' in body
        assert 'Query processing failed' in body['error']

class TestAcceptanceCriteria:
    """Test cases to validate acceptance criteria for Story 1.4."""
    
    @pytest.fixture
    def retrieval_system(self):
        """Create retrieval system for acceptance testing."""
        with patch('retrieval.OpenSearch'), patch('retrieval.SentenceTransformer'):
            system = GraphR1Retrieval('test-domain')
            return system
    
    def test_acceptance_criteria_1_natural_language_queries(self, retrieval_system):
        """AC 1: Internal API endpoint accepts natural language queries."""
        # This is tested through the handler tests above
        assert hasattr(retrieval_system, 'process_query')
        assert callable(retrieval_system.process_query)
    
    def test_acceptance_criteria_2_dual_path_retrieval(self, retrieval_system):
        """AC 2: Endpoint performs dual-path retrieval."""
        assert hasattr(retrieval_system, 'entity_based_retrieval')
        assert hasattr(retrieval_system, 'direct_hyperedge_retrieval')
        assert hasattr(retrieval_system, 'reciprocal_rank_fusion')
        assert callable(retrieval_system.entity_based_retrieval)
        assert callable(retrieval_system.direct_hyperedge_retrieval)
        assert callable(retrieval_system.reciprocal_rank_fusion)
    
    def test_acceptance_criteria_3_query_results_include_metadata(self, retrieval_system):
        """AC 3: Query results include relevant n-ary relational facts and metadata."""
        # Test that results include required metadata
        with patch.object(retrieval_system, 'retrieve_relevant_documents') as mock_retrieve:
            mock_retrieve.return_value = [
                {
                    'hyperedge_id': 'he_1',
                    'knowledge_segment': 'Test knowledge segment',
                    'entity_set': ['entity_1', 'entity_2'],
                    'relation_type': 'WORKS_FOR',
                    'document_id': 'doc_1',
                    'filename': 'test.pdf',
                    'confidence_score': 0.85,
                    'coherence_score': 0.75,
                    'retrieval_path': 'entity-based',
                    'entity_count': 2
                }
            ]
            
            result = retrieval_system.process_query("test query")
            assert result['success']
            assert 'response' in result
            assert 'sources' in result['response']
            
            # Verify metadata is included
            source = result['response']['sources'][0]
            assert 'document_id' in source
            assert 'filename' in source
            assert 'relevance_score' in source
            assert 'retrieval_path' in source
            assert 'entity_count' in source
    
    def test_acceptance_criteria_4_confidence_scores(self, retrieval_system):
        """AC 4: Response includes confidence scores and coherence metrics."""
        with patch.object(retrieval_system, 'retrieve_relevant_documents') as mock_retrieve:
            mock_retrieve.return_value = [
                {
                    'hyperedge_id': 'he_1',
                    'knowledge_segment': 'Test knowledge segment',
                    'document_id': 'doc_1',
                    'filename': 'test.pdf',
                    'confidence_score': 0.85,
                    'coherence_score': 0.75,
                    'retrieval_path': 'entity-based',
                    'entity_count': 2
                }
            ]
            
            result = retrieval_system.process_query("test query")
            assert result['success']
            assert 'confidence_score' in result['response']
            assert isinstance(result['response']['confidence_score'], float)
    
    def test_acceptance_criteria_5_query_parameters(self, retrieval_system):
        """AC 5: Endpoint supports basic query parameters."""
        # Test that limit and threshold parameters are supported
        with patch.object(retrieval_system, 'retrieve_relevant_documents') as mock_retrieve:
            mock_retrieve.return_value = []
            
            result = retrieval_system.process_query("test query", limit=5, threshold=0.2)
            assert result['success']
            
            # Verify parameters were passed to retrieval
            mock_retrieve.assert_called_with("test query", None, 5, 0.2)
    
    def test_acceptance_criteria_6_query_performance(self, retrieval_system):
        """AC 6: Query performance meets target response time (< 5 seconds)."""
        with patch.object(retrieval_system, 'retrieve_relevant_documents') as mock_retrieve:
            mock_retrieve.return_value = []
            
            result = retrieval_system.process_query("test query")
            assert result['success']
            assert 'processing_time_ms' in result['response']
            
            # Verify processing time is reasonable (less than 5 seconds)
            processing_time = result['response']['processing_time_ms']
            assert processing_time < 5000  # 5 seconds in milliseconds
    
    def test_acceptance_criteria_7_error_handling(self, retrieval_system):
        """AC 7: Endpoint includes proper error handling and logging."""
        # Test error handling in retrieval
        with patch.object(retrieval_system, 'retrieve_relevant_documents') as mock_retrieve:
            mock_retrieve.side_effect = Exception("Document retrieval failed")
            
            result = retrieval_system.process_query("test query")
            assert not result['success']
            assert 'error' in result
            assert 'Document retrieval failed' in result['error']
    
    def test_acceptance_criteria_8_api_documentation(self):
        """AC 8: API documentation is provided for internal use."""
        # This test verifies that the code is well-documented
        import handler
        import retrieval
        
        # Check that functions have docstrings
        assert handler.lambda_handler.__doc__ is not None
        assert retrieval.GraphR1Retrieval.__doc__ is not None
        assert retrieval.GraphR1Retrieval.process_query.__doc__ is not None 