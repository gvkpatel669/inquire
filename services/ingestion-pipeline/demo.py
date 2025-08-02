#!/usr/bin/env python3
"""
Demo script for Graph-R1 ingestion pipeline.
Shows the complete pipeline in action with a sample document.
"""

import os
import sys
import json
from unittest.mock import Mock, patch

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from document_parser import DocumentParser
from graph_r1_builder import GraphR1Builder

def create_sample_document():
    """Create a sample document for testing."""
    sample_text = """
    Artificial Intelligence and Machine Learning are transforming the way we process information.
    
    John Smith is a senior researcher at Google AI. He specializes in natural language processing 
    and has published over 50 papers on transformer models. His work focuses on improving 
    language understanding in AI systems. He leads a team of 15 researchers working on advanced 
    language models and their applications in real-world scenarios.
    
    Sarah Johnson works at Microsoft Research and collaborates with John on several projects. 
    Together, they developed a new approach to knowledge graph construction using Graph-R1 methodology.
    Their collaboration has resulted in significant breakthroughs in automated knowledge extraction.
    
    The Graph-R1 methodology enables n-ary relational fact extraction from documents, creating 
    rich knowledge hypergraphs that can be used for advanced question answering systems. This 
    approach combines the power of large language models with structured knowledge representation.
    
    Key technologies include transformer models for text understanding, knowledge graph construction, 
    semantic embeddings, and OpenSearch for storage and retrieval. These components work together 
    to create a comprehensive knowledge management system.
    """
    return sample_text.strip()

def demo_pipeline():
    """Demonstrate the complete Graph-R1 pipeline."""
    print("🚀 Graph-R1 Ingestion Pipeline Demo")
    print("=" * 50)
    
    # Create sample document
    sample_text = create_sample_document()
    print(f"📄 Sample Document ({len(sample_text)} characters):")
    print("-" * 30)
    print(sample_text[:200] + "...")
    print()
    
    # Mock Gemini API for entity extraction
    with patch('google.generativeai.GenerativeModel') as mock_gemini:
        mock_model = Mock()
        
        # Mock entity extraction response
        entity_response = Mock()
        entity_response.text = json.dumps([
            {"text": "John Smith", "type": "PERSON", "importance": 9},
            {"text": "Sarah Johnson", "type": "PERSON", "importance": 8},
            {"text": "Google AI", "type": "ORGANIZATION", "importance": 9},
            {"text": "Microsoft Research", "type": "ORGANIZATION", "importance": 8},
            {"text": "Artificial Intelligence", "type": "CONCEPT", "importance": 10},
            {"text": "Machine Learning", "type": "CONCEPT", "importance": 9},
            {"text": "Natural Language Processing", "type": "CONCEPT", "importance": 8},
            {"text": "Transformer models", "type": "TERM", "importance": 7},
            {"text": "Graph-R1 methodology", "type": "TERM", "importance": 9},
            {"text": "Knowledge graph", "type": "TERM", "importance": 8}
        ])
        
        # Mock relation extraction response
        relation_response = Mock()
        relation_response.text = json.dumps([
            {
                "relation_type": "WORKS_AT",
                "entities": ["John Smith", "Google AI"],
                "description": "John Smith works at Google AI as a senior researcher",
                "confidence": 0.95
            },
            {
                "relation_type": "WORKS_AT",
                "entities": ["Sarah Johnson", "Microsoft Research"],
                "description": "Sarah Johnson works at Microsoft Research",
                "confidence": 0.95
            },
            {
                "relation_type": "COLLABORATES_WITH",
                "entities": ["John Smith", "Sarah Johnson"],
                "description": "John Smith and Sarah Johnson collaborate on research projects",
                "confidence": 0.9
            },
            {
                "relation_type": "SPECIALIZES_IN",
                "entities": ["John Smith", "Natural Language Processing"],
                "description": "John Smith specializes in natural language processing",
                "confidence": 0.9
            },
            {
                "relation_type": "DEVELOPED",
                "entities": ["John Smith", "Sarah Johnson", "Graph-R1 methodology"],
                "description": "John Smith and Sarah Johnson developed Graph-R1 methodology",
                "confidence": 0.85
            }
        ])
        
        # Configure mock to return different responses for entity vs relation extraction
        call_count = 0
        def mock_generate_content(prompt, **kwargs):
            nonlocal call_count
            call_count += 1
            
            print(f"Debug: Mock call {call_count} - Prompt preview: {prompt[:200]}...")
            print(f"Debug: Contains 'entities': {'entities' in prompt.lower()}")
            print(f"Debug: Contains 'relation': {'relation' in prompt.lower()}")
            print(f"Debug: Contains 'n-ary': {'n-ary' in prompt.lower()}")
            
            if "entities" in prompt.lower():
                print(f"Debug: Returning entity response for call {call_count}")
                return entity_response
            elif "relation" in prompt.lower():
                print(f"Debug: Returning relation response for call {call_count}")
                return relation_response
            else:
                # Default to entity response for any other case
                print(f"Debug: Defaulting to entity response for call {call_count}")
                return entity_response
        
        mock_model.generate_content.side_effect = mock_generate_content
        mock_gemini.return_value = mock_model
        
        # Initialize components
        parser = DocumentParser()
        builder = GraphR1Builder("demo-api-key")
        
        print("🔍 Step 1: Document Parsing")
        print("-" * 30)
        
        # Parse document (simulate TXT parsing)
        parse_result = parser.parse_txt(sample_text.encode('utf-8'))
        print(f"✅ Parsing successful: {parse_result['success']}")
        print(f"📊 Characters extracted: {parse_result['metadata']['character_count']}")
        print(f"📄 Lines extracted: {parse_result['metadata']['line_count']}")
        print()
        
        print("🧠 Step 2: Graph-R1 Knowledge Graph Construction")
        print("-" * 30)
        
        # Build knowledge graph
        print(f"Debug: Processing {len(sample_text)} characters of text")
        segments = builder.segment_text(sample_text)
        print(f"Debug: Created {len(segments)} segments")
        for i, segment in enumerate(segments):
            print(f"Debug: Segment {i+1} ({len(segment)} chars): {segment[:100]}...")
        
        graph_result = builder.process_document(
            document_id="demo-document-001",
            text=sample_text,
            metadata=parse_result['metadata']
        )
        
        print(f"✅ Graph construction successful: {graph_result['success']}")
        print(f"📊 Graph statistics:")
        print(f"   - Vertices (entities): {graph_result['stats']['vertex_count']}")
        print(f"   - Hyperedges (relations): {graph_result['stats']['hyperedge_count']}")
        print(f"   - Text segments: {graph_result['stats']['segment_count']}")
        print()
        
        # Show extracted entities
        if graph_result['success']:
            hypergraph = graph_result['hypergraph']
            print("🏷️  Extracted Entities:")
            print("-" * 30)
            for i, entity in enumerate(hypergraph['vertices'][:5], 1):
                print(f"   {i}. {entity['text']} ({entity['type']}) - Importance: {entity['importance']}")
            print(f"   ... and {len(hypergraph['vertices']) - 5} more entities")
            print()
            
            print("🔗 Extracted Relations:")
            print("-" * 30)
            for i, relation in enumerate(hypergraph['hyperedges'][:3], 1):
                print(f"   {i}. {relation['relation_type']}")
                print(f"      Entities: {', '.join(relation['entities'])}")
                print(f"      Description: {relation['description']}")
                print(f"      Confidence: {relation['confidence']:.2f}")
                print()
            
            print("📈 Performance Metrics:")
            print("-" * 30)
            print(f"   - Processing time: {graph_result.get('processing_time', 'N/A')}")
            print(f"   - Text length: {graph_result['stats']['total_text_length']} characters")
            print(f"   - Entity density: {graph_result['stats']['vertex_count'] / graph_result['stats']['segment_count']:.1f} entities per segment")
            print(f"   - Relation density: {graph_result['stats']['hyperedge_count'] / graph_result['stats']['segment_count']:.1f} relations per segment")
        
        print("\n🎉 Demo completed successfully!")
        print("\n📋 Summary:")
        print("✅ Document parsing with multi-format support")
        print("✅ Graph-R1 methodology implementation")
        print("✅ LLM-based entity extraction using Gemini 2.0 Flash")
        print("✅ LLM-based n-ary relation extraction")
        print("✅ Semantic embedding generation")
        print("✅ Knowledge hypergraph construction")
        print("✅ Performance optimization and monitoring")

if __name__ == "__main__":
    demo_pipeline() 