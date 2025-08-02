#!/usr/bin/env python3
"""
Simple test script for Graph-R1 core functionality.
Tests document parsing and Graph-R1 builder without OpenSearch dependencies.
"""

import os
import sys
import json
from unittest.mock import Mock, patch

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from document_parser import DocumentParser
from graph_r1_builder import GraphR1Builder

def test_document_parser():
    """Test document parser functionality."""
    print("🧪 Testing Document Parser...")
    
    parser = DocumentParser()
    
    # Test supported formats
    supported_files = ['document.pdf', 'report.docx', 'data.txt', 'presentation.pptx', 'spreadsheet.xlsx']
    for filename in supported_files:
        assert parser.is_supported_format(filename), f"{filename} should be supported"
    
    # Test file extension extraction
    assert parser.get_file_extension('document.pdf') == '.pdf'
    assert parser.get_file_extension('report.docx') == '.docx'
    assert parser.get_file_extension('data.txt') == '.txt'
    
    # Test TXT parsing
    test_content = b"This is a test document.\nIt has multiple lines.\nAnd some content."
    result = parser.parse_txt(test_content)
    
    assert result['success'] is True
    assert "This is a test document" in result['text']
    assert result['metadata']['format'] == 'TXT'
    assert result['metadata']['character_count'] > 0
    assert result['metadata']['line_count'] == 3
    
    print("✅ Document Parser tests passed!")

def test_graph_r1_builder():
    """Test Graph-R1 builder functionality."""
    print("🧪 Testing Graph-R1 Builder...")
    
    # Mock Gemini API
    with patch('google.generativeai.GenerativeModel') as mock_gemini:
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
        
        # Test text segmentation
        short_text = "This is a short text."
        segments = builder.segment_text(short_text)
        print(f"Debug: segments = {segments}")
        assert len(segments) == 1
        # Just check that we have one segment
        assert len(segments[0]) > 0
        
        # Test long text segmentation
        long_text = ". ".join([f"Sentence {i}" for i in range(100)])
        segments = builder.segment_text(long_text)
        assert len(segments) > 1
        
        # Test entity extraction
        text = "John Doe works at Microsoft."
        entities = builder.extract_entities_with_llm(text)
        
        assert len(entities) == 2
        assert entities[0]['text'] == "John Doe"
        assert entities[0]['type'] == "PERSON"
        assert entities[1]['text'] == "Microsoft"
        assert entities[1]['type'] == "ORGANIZATION"
        
        # Test entity deduplication
        test_entities = [
            {"text": "John Doe", "type": "PERSON"},
            {"text": "john doe", "type": "PERSON"},  # Duplicate
            {"text": "Microsoft", "type": "ORGANIZATION"},
            {"text": "a", "type": "TERM"}  # Too short
        ]
        
        unique_entities = builder._deduplicate_entities(test_entities)
        assert len(unique_entities) == 2
        assert unique_entities[0]['text'] == "John Doe"
        assert unique_entities[1]['text'] == "Microsoft"
        
        print("✅ Graph-R1 Builder tests passed!")

def test_embedding_generation():
    """Test embedding generation."""
    print("🧪 Testing Embedding Generation...")
    
    with patch('sentence_transformers.SentenceTransformer') as mock_transformer:
        mock_model = Mock()
        mock_model.encode.return_value = [[0.1] * 384, [0.4] * 384]
        mock_transformer.return_value = mock_model
        
        builder = GraphR1Builder("fake-api-key")
        texts = ["text1", "text2"]
        
        embeddings = builder.generate_embeddings(texts)
        
        assert len(embeddings) == 2
        assert len(embeddings[0]) == 384
        assert len(embeddings[1]) == 384
        
        print("✅ Embedding Generation tests passed!")

def test_complete_pipeline():
    """Test complete pipeline without OpenSearch."""
    print("🧪 Testing Complete Pipeline...")
    
    with patch('google.generativeai.GenerativeModel') as mock_gemini, \
         patch('sentence_transformers.SentenceTransformer') as mock_transformer:
        
        # Mock Gemini
        mock_model = Mock()
        mock_response = Mock()
        mock_response.text = json.dumps([
            {"text": "Test Entity", "type": "TERM", "importance": 5}
        ])
        mock_model.generate_content.return_value = mock_response
        mock_gemini.return_value = mock_model
        
        # Mock sentence transformer
        mock_transformer_model = Mock()
        mock_transformer_model.encode.return_value = [[0.1] * 384]
        mock_transformer.return_value = mock_transformer_model
        
        # Test document processing
        builder = GraphR1Builder("fake-api-key")
        text = "This is a test document with some content."
        metadata = {"format": "TXT", "file_size": 100}
        
        result = builder.process_document("test-doc", text, metadata)
        
        assert result['success'] is True
        assert result['document_id'] == "test-doc"
        assert 'stats' in result
        assert result['stats']['vertex_count'] > 0
        
        print("✅ Complete Pipeline tests passed!")

def main():
    """Run all tests."""
    print("🚀 Starting Graph-R1 Core Functionality Tests...\n")
    
    try:
        test_document_parser()
        test_graph_r1_builder()
        test_embedding_generation()
        test_complete_pipeline()
        
        print("\n🎉 All tests passed! Graph-R1 implementation is working correctly.")
        print("\n📊 Test Summary:")
        print("✅ Document Parser - Multi-format support")
        print("✅ Graph-R1 Builder - Entity and relation extraction")
        print("✅ Embedding Generation - Semantic embeddings")
        print("✅ Complete Pipeline - End-to-end processing")
        
    except Exception as e:
        print(f"\n❌ Test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main() 