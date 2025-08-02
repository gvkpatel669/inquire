"""
Tests for the Graph-R1 ingestion pipeline components.
Tests document parsing, knowledge graph construction, and OpenSearch integration.
"""

import pytest
import os
import json
import tempfile
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

# Import the components to test
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.document_parser import DocumentParser
from src.graph_r1_builder import GraphR1Builder
from src.opensearch_client import InquireOpenSearchClient


class TestDocumentParser:
    """Test document parser functionality."""
    
    def test_supported_formats(self):
        """Test that supported formats are correctly identified."""
        parser = DocumentParser()
        
        supported_files = [
            'document.pdf',
            'report.docx',
            'data.txt',
            'presentation.pptx',
            'spreadsheet.xlsx'
        ]
        
        unsupported_files = [
            'image.jpg',
            'video.mp4',
            'archive.zip',
            'script.py'
        ]
        
        for filename in supported_files:
            assert parser.is_supported_format(filename), f"{filename} should be supported"
        
        for filename in unsupported_files:
            assert not parser.is_supported_format(filename), f"{filename} should not be supported"
    
    def test_file_extension_extraction(self):
        """Test file extension extraction."""
        parser = DocumentParser()
        
        test_cases = [
            ('document.pdf', '.pdf'),
            ('report.docx', '.docx'),
            ('data.txt', '.txt'),
            ('presentation.pptx', '.pptx'),
            ('spreadsheet.xlsx', '.xlsx'),
            ('file.PDF', '.pdf'),  # Case insensitive
            ('no_extension', ''),
            ('multiple.dots.pdf', '.pdf')
        ]
        
        for filename, expected_extension in test_cases:
            assert parser.get_file_extension(filename) == expected_extension
    
    @patch('boto3.client')
    def test_download_document_success(self, mock_boto3_client):
        """Test successful document download from S3."""
        # Mock S3 client
        mock_s3_client = Mock()
        mock_boto3_client.return_value = mock_s3_client
        
        # Mock S3 response
        mock_response = Mock()
        mock_body = Mock()
        mock_body.read.return_value = b"test document content"
        mock_response.__getitem__.return_value = mock_body
        mock_s3_client.get_object.return_value = mock_response
        
        parser = DocumentParser(mock_s3_client)
        content = parser.download_document('test-bucket', 'uploads/test.pdf')
        
        assert content == b"test document content"
        mock_s3_client.get_object.assert_called_once_with(Bucket='test-bucket', Key='uploads/test.pdf')
    
    @patch('boto3.client')
    def test_download_document_not_found(self, mock_boto3_client):
        """Test document download when file doesn't exist."""
        from botocore.exceptions import ClientError
        
        # Mock S3 client that raises NoSuchKey error
        mock_s3_client = Mock()
        mock_s3_client.get_object.side_effect = ClientError(
            {'Error': {'Code': 'NoSuchKey', 'Message': 'Not found'}},
            'GetObject'
        )
        mock_boto3_client.return_value = mock_s3_client
        
        parser = DocumentParser(mock_s3_client)
        
        with pytest.raises(Exception, match="Document not found"):
            parser.download_document('test-bucket', 'uploads/nonexistent.pdf')
    
    def test_parse_txt_success(self):
        """Test successful TXT file parsing."""
        parser = DocumentParser()
        content = b"This is a test document.\nIt has multiple lines.\nAnd some content."
        
        result = parser.parse_txt(content)
        
        assert result['success'] is True
        assert "This is a test document" in result['text']
        assert result['metadata']['format'] == 'TXT'
        assert result['metadata']['character_count'] > 0
        assert result['metadata']['line_count'] == 3
    
    def test_parse_txt_encoding_fallback(self):
        """Test TXT parsing with encoding fallback."""
        parser = DocumentParser()
        
        # Test with different encodings
        test_content = "Test content with special chars: éñü"
        
        # UTF-8
        content_utf8 = test_content.encode('utf-8')
        result_utf8 = parser.parse_txt(content_utf8)
        assert result_utf8['success'] is True
        
        # Latin-1
        content_latin1 = test_content.encode('latin-1')
        result_latin1 = parser.parse_txt(content_latin1)
        assert result_latin1['success'] is True
    
    @patch('PyPDF2.PdfReader')
    def test_parse_pdf_success(self, mock_pdf_reader):
        """Test successful PDF parsing."""
        # Mock PDF reader
        mock_reader = Mock()
        mock_page1 = Mock()
        mock_page1.extract_text.return_value = "Page 1 content"
        mock_page2 = Mock()
        mock_page2.extract_text.return_value = "Page 2 content"
        mock_reader.pages = [mock_page1, mock_page2]
        mock_reader.metadata = {
            '/Title': 'Test Document',
            '/Author': 'Test Author'
        }
        mock_pdf_reader.return_value = mock_reader
        
        parser = DocumentParser()
        content = b"fake pdf content"
        
        result = parser.parse_pdf(content)
        
        assert result['success'] is True
        assert "Page 1 content" in result['text']
        assert "Page 2 content" in result['text']
        assert result['metadata']['format'] == 'PDF'
        assert result['metadata']['page_count'] == 2
        assert result['metadata']['extracted_pages'] == 2
        assert result['metadata']['pdf_metadata']['title'] == 'Test Document'


class TestGraphR1Builder:
    """Test Graph-R1 knowledge graph builder."""
    
    def test_text_segmentation(self):
        """Test text segmentation functionality."""
        builder = GraphR1Builder("fake-api-key")
        
        # Test short text (should not be segmented)
        short_text = "This is a short text."
        segments = builder.segment_text(short_text)
        assert len(segments) == 1
        assert segments[0].strip() == short_text.strip()
        
        # Test long text (should be segmented)
        long_text = ". ".join([f"Sentence {i}" for i in range(100)])
        segments = builder.segment_text(long_text)
        assert len(segments) > 1
        
        # Test that segments don't exceed max length
        for segment in segments:
            assert len(segment) <= builder.max_segment_length
    
    @patch('google.generativeai.GenerativeModel')
    def test_entity_extraction_with_llm(self, mock_gemini):
        """Test LLM-based entity extraction."""
        # Mock Gemini response
        mock_model = Mock()
        mock_response = Mock()
        mock_response.text = json.dumps([
            {
                "text": "John Doe",
                "type": "PERSON",
                "importance": 8
            },
            {
                "text": "Microsoft",
                "type": "ORGANIZATION",
                "importance": 9
            }
        ])
        mock_model.generate_content.return_value = mock_response
        mock_gemini.return_value = mock_model
        
        builder = GraphR1Builder("fake-api-key")
        text = "John Doe works at Microsoft."
        
        entities = builder.extract_entities_with_llm(text)
        
        assert len(entities) == 2
        assert entities[0]['text'] == "John Doe"
        assert entities[0]['type'] == "PERSON"
        assert entities[1]['text'] == "Microsoft"
        assert entities[1]['type'] == "ORGANIZATION"
    
    @patch('google.generativeai.GenerativeModel')
    def test_relation_extraction_with_llm(self, mock_gemini):
        """Test LLM-based relation extraction."""
        # Mock Gemini response
        mock_model = Mock()
        mock_response = Mock()
        mock_response.text = json.dumps([
            {
                "relation_type": "WORKS_AT",
                "entities": ["John Doe", "Microsoft"],
                "description": "John Doe works at Microsoft",
                "confidence": 0.9
            }
        ])
        mock_model.generate_content.return_value = mock_response
        mock_gemini.return_value = mock_model
        
        builder = GraphR1Builder("fake-api-key")
        text = "John Doe works at Microsoft."
        entities = [
            {"text": "John Doe", "type": "PERSON"},
            {"text": "Microsoft", "type": "ORGANIZATION"}
        ]
        
        relations = builder.extract_relations_with_llm(text, entities)
        
        assert len(relations) == 1
        assert relations[0]['relation_type'] == "WORKS_AT"
        assert "John Doe" in relations[0]['entities']
        assert "Microsoft" in relations[0]['entities']
        assert relations[0]['confidence'] == 0.9
    
    @patch('sentence_transformers.SentenceTransformer')
    def test_embedding_generation(self, mock_transformer):
        """Test semantic embedding generation."""
        # Mock sentence transformer
        mock_model = Mock()
        mock_model.encode.return_value = [[0.1] * 384, [0.4] * 384]
        mock_transformer.return_value = mock_model
        
        builder = GraphR1Builder("fake-api-key")
        texts = ["text1", "text2"]
        
        embeddings = builder.generate_embeddings(texts)
        
        assert len(embeddings) == 2
        assert len(embeddings[0]) == 384
        assert len(embeddings[1]) == 384
    
    def test_entity_deduplication(self):
        """Test entity deduplication functionality."""
        builder = GraphR1Builder("fake-api-key")
        
        entities = [
            {"text": "John Doe", "type": "PERSON"},
            {"text": "john doe", "type": "PERSON"},  # Duplicate (case insensitive)
            {"text": "Microsoft", "type": "ORGANIZATION"},
            {"text": "MS", "type": "ORGANIZATION"},  # Different entity
            {"text": "a", "type": "TERM"}  # Too short
        ]
        
        unique_entities = builder._deduplicate_entities(entities)
        
        # Should have 2 entities (removed duplicate and short one)
        assert len(unique_entities) == 2
        assert unique_entities[0]['text'] == "John Doe"
        assert unique_entities[1]['text'] == "Microsoft"


class TestOpenSearchClient:
    """Test OpenSearch client functionality."""
    
    @patch('opensearchpy.OpenSearch')
    def test_client_initialization(self, mock_opensearch):
        """Test OpenSearch client initialization."""
        mock_client = Mock()
        mock_client.indices.exists.return_value = True  # Indices already exist
        mock_opensearch.return_value = mock_client
        
        client = InquireOpenSearchClient(
            host="test-domain.amazonaws.com",
            username="test-user",
            password="test-pass"
        )
        
        assert client.host == "test-domain.amazonaws.com"
        assert client.username == "test-user"
        assert client.password == "test-pass"
        assert client.client is not None
    
    @patch('opensearchpy.OpenSearch')
    def test_index_creation(self, mock_opensearch):
        """Test index creation."""
        mock_client = Mock()
        mock_client.indices.exists.return_value = False
        mock_opensearch.return_value = mock_client
        
        # This will create indices since they don't exist
        client = InquireOpenSearchClient("test-domain.amazonaws.com")
        
        # Verify indices were created
        assert mock_client.indices.create.call_count == 3  # entities, hyperedges, documents
    
    @patch('opensearchpy.OpenSearch')
    def test_entity_indexing(self, mock_opensearch):
        """Test entity indexing."""
        mock_client = Mock()
        mock_client.indices.exists.return_value = True  # Indices already exist
        mock_opensearch.return_value = mock_client
        
        client = InquireOpenSearchClient("test-domain.amazonaws.com")
        
        entity_doc = {
            'document_id': 'doc123',
            'entity_id': 'entity456',
            'entity_text': 'Test Entity',
            'entity_type': 'PERSON',
            'importance': 8,
            'embedding': [0.1, 0.2, 0.3],
            'metadata': {}
        }
        
        success = client.index_entity(entity_doc)
        
        assert success is True
        mock_client.index.assert_called_once()
    
    @patch('opensearchpy.OpenSearch')
    def test_entity_search(self, mock_opensearch):
        """Test entity search functionality."""
        mock_client = Mock()
        mock_client.indices.exists.return_value = True
        mock_client.search.return_value = {
            'hits': {
                'hits': [
                    {
                        '_score': 0.95,
                        '_source': {
                            'document_id': 'doc123',
                            'entity_id': 'entity456',
                            'entity_text': 'Test Entity',
                            'entity_type': 'PERSON',
                            'importance': 8
                        }
                    }
                ]
            }
        }
        mock_opensearch.return_value = mock_client
        
        client = InquireOpenSearchClient("test-domain.amazonaws.com")
        query_vector = [0.1, 0.2, 0.3]
        
        results = client.search_entities(query_vector, size=5)
        
        assert len(results) == 1
        assert results[0]['entity_text'] == 'Test Entity'
        assert results[0]['score'] == 0.95
    
    @patch('opensearchpy.OpenSearch')
    def test_health_check(self, mock_opensearch):
        """Test OpenSearch health check."""
        mock_client = Mock()
        mock_client.indices.exists.return_value = True
        mock_client.cluster.health.return_value = {'status': 'green'}
        mock_opensearch.return_value = mock_client
        
        client = InquireOpenSearchClient("test-domain.amazonaws.com")
        
        is_healthy = client.health_check()
        
        assert is_healthy is True
        mock_client.cluster.health.assert_called_once()


class TestIntegration:
    """Integration tests for the complete pipeline."""
    
    @patch('google.generativeai.GenerativeModel')
    @patch('sentence_transformers.SentenceTransformer')
    @patch('opensearchpy.OpenSearch')
    def test_complete_pipeline(self, mock_opensearch, mock_transformer, mock_gemini):
        """Test complete document processing pipeline."""
        # Mock all dependencies
        mock_os_client = Mock()
        mock_os_client.indices.exists.return_value = True
        mock_opensearch.return_value = mock_os_client
        
        mock_model = Mock()
        mock_model.encode.return_value = [[0.1, 0.2, 0.3]]
        mock_transformer.return_value = mock_model
        
        mock_llm_model = Mock()
        mock_llm_response = Mock()
        mock_llm_response.text = json.dumps([
            {"text": "Test Entity", "type": "TERM", "importance": 5}
        ])
        mock_llm_model.generate_content.return_value = mock_llm_response
        mock_gemini.return_value = mock_llm_model
        
        # Test document processing
        builder = GraphR1Builder("fake-api-key", mock_os_client)
        text = "This is a test document with some content."
        metadata = {"format": "TXT", "file_size": 100}
        
        result = builder.process_document("test-doc", text, metadata)
        
        assert result['success'] is True
        assert result['document_id'] == "test-doc"
        assert 'stats' in result
        assert result['stats']['vertex_count'] > 0


if __name__ == "__main__":
    pytest.main([__file__]) 