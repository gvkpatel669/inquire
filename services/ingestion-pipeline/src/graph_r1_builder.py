"""
Graph-R1 methodology implementation for knowledge hypergraph construction.
Implements n-ary relational fact extraction using LLM-based extractor (πext).
"""

import logging
import json
import uuid
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import numpy as np
from sentence_transformers import SentenceTransformer
import google.generativeai as genai

logger = logging.getLogger(__name__)

class GraphR1Builder:
    """
    Implements Graph-R1 methodology for knowledge hypergraph construction.
    Builds GH = (V, EH, φ) with n-ary relational facts using LLM-based extractor.
    """
    
    def __init__(self, 
                 gemini_api_key: str,
                 opensearch_client=None,
                 embedding_model: str = 'all-MiniLM-L6-v2'):
        """
        Initialize the Graph-R1 builder.
        
        Args:
            gemini_api_key: Google Gemini API key for LLM-based extraction
            opensearch_client: OpenSearch client for storing graph data
            embedding_model: Sentence transformer model for embeddings
        """
        # Configure Gemini
        genai.configure(api_key=gemini_api_key)
        self.gemini_model = genai.GenerativeModel('gemini-2.0-flash-exp')
        self.opensearch_client = opensearch_client
        self.embedding_model = SentenceTransformer(embedding_model)
        self.logger = logging.getLogger(__name__)
        
        # Graph-R1 configuration
        self.max_segment_length = 1000  # characters per segment
        self.max_entities_per_hyperedge = 5
        self.min_entity_length = 3  # minimum characters for entity
        
        # LLM extraction prompts
        self.entity_extraction_prompt = """
        Extract key entities from the following text segment. 
        Entities should be specific concepts, people, organizations, locations, or important terms.
        
        Text: {text}
        
        Return a JSON array of entities, each with:
        - "text": the entity text
        - "type": entity type (PERSON, ORGANIZATION, LOCATION, CONCEPT, TERM)
        - "importance": importance score (1-10)
        
        JSON:
        """
        
        self.relation_extraction_prompt = """
        Extract n-ary relations from the following text segment and entities.
        A relation connects multiple entities in a meaningful way.
        
        Text: {text}
        Entities: {entities}
        
        Return a JSON array of relations, each with:
        - "relation_type": type of relation
        - "entities": array of entity texts involved
        - "description": natural language description of the relation
        - "confidence": confidence score (0-1)
        
        JSON:
        """
    
    def segment_text(self, text: str) -> List[str]:
        """
        Segment text into smaller chunks for processing.
        
        Args:
            text: Input text to segment
            
        Returns:
            List of text segments
        """
        segments = []
        sentences = text.split('. ')
        
        current_segment = ""
        for sentence in sentences:
            if len(current_segment) + len(sentence) < self.max_segment_length:
                current_segment += sentence + ". "
            else:
                if current_segment.strip():
                    segments.append(current_segment.strip())
                current_segment = sentence + ". "
        
        if current_segment.strip():
            segments.append(current_segment.strip())
        
        return segments
    
    def extract_entities_with_llm(self, text: str) -> List[Dict[str, Any]]:
        """
        Extract entities using LLM-based extractor (πext).
        
        Args:
            text: Text segment to extract entities from
            
        Returns:
            List of extracted entities with metadata
        """
        try:
            prompt = self.entity_extraction_prompt.format(text=text)
            
            response = self.gemini_model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=500
                )
            )
            
            content = response.text.strip()
            
            # Parse JSON response
            try:
                entities = json.loads(content)
                if not isinstance(entities, list):
                    entities = []
            except json.JSONDecodeError:
                self.logger.warning(f"Failed to parse entity extraction JSON: {content}")
                entities = []
            
            # Validate and clean entities
            valid_entities = []
            for entity in entities:
                if isinstance(entity, dict) and 'text' in entity:
                    valid_entities.append({
                        'id': str(uuid.uuid4()),
                        'text': entity.get('text', '').strip(),
                        'type': entity.get('type', 'TERM'),
                        'importance': min(10, max(1, entity.get('importance', 5))),
                        'segment_text': text[:100] + "..." if len(text) > 100 else text
                    })
            
            return valid_entities
            
        except Exception as e:
            self.logger.error(f"Failed to extract entities with LLM: {str(e)}")
            return []
    
    def extract_relations_with_llm(self, text: str, entities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Extract n-ary relations using LLM-based extractor (πext).
        
        Args:
            text: Text segment to extract relations from
            entities: List of entities to consider for relations
            
        Returns:
            List of extracted relations
        """
        try:
            if len(entities) < 2:
                return []
            
            # Prepare entities for prompt
            entity_texts = [e['text'] for e in entities[:self.max_entities_per_hyperedge]]
            entities_str = ", ".join(entity_texts)
            
            prompt = self.relation_extraction_prompt.format(
                text=text,
                entities=entities_str
            )
            
            response = self.gemini_model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=800
                )
            )
            
            content = response.text.strip()
            
            # Parse JSON response
            try:
                relations = json.loads(content)
                if not isinstance(relations, list):
                    relations = []
            except json.JSONDecodeError:
                self.logger.warning(f"Failed to parse relation extraction JSON: {content}")
                relations = []
            
            # Validate and clean relations
            valid_relations = []
            for relation in relations:
                if isinstance(relation, dict) and 'entities' in relation:
                    valid_relations.append({
                        'id': str(uuid.uuid4()),
                        'relation_type': relation.get('relation_type', 'RELATED_TO'),
                        'entities': relation.get('entities', []),
                        'description': relation.get('description', ''),
                        'confidence': min(1.0, max(0.0, relation.get('confidence', 0.5))),
                        'segment_text': text[:100] + "..." if len(text) > 100 else text
                    })
            
            return valid_relations
            
        except Exception as e:
            self.logger.error(f"Failed to extract relations with LLM: {str(e)}")
            return []
    
    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generate semantic embeddings for entities and relations.
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of embedding vectors
        """
        try:
            if not texts:
                return []
            
            embeddings = self.embedding_model.encode(texts, convert_to_tensor=False)
            return embeddings.tolist() if hasattr(embeddings, 'tolist') else embeddings
            
        except Exception as e:
            self.logger.error(f"Failed to generate embeddings: {str(e)}")
            return [[0.0] * 384] * len(texts)  # Default embedding dimension
    
    def build_hypergraph(self, document_id: str, text: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Build knowledge hypergraph GH = (V, EH, φ) following Graph-R1 methodology.
        
        Args:
            document_id: Unique identifier for the document
            text: Document text content
            metadata: Document metadata
            
        Returns:
            Complete knowledge hypergraph structure
        """
        self.logger.info(f"Building Graph-R1 hypergraph for document: {document_id}")
        
        # Segment text
        segments = self.segment_text(text)
        self.logger.info(f"Created {len(segments)} text segments")
        
        # Extract entities and relations from each segment
        all_entities = []
        all_relations = []
        
        for i, segment in enumerate(segments):
            self.logger.info(f"Processing segment {i+1}/{len(segments)}")
            
            # Extract entities
            entities = self.extract_entities_with_llm(segment)
            all_entities.extend(entities)
            
            # Extract relations if we have entities
            if entities:
                relations = self.extract_relations_with_llm(segment, entities)
                all_relations.extend(relations)
        
        # Deduplicate entities
        unique_entities = self._deduplicate_entities(all_entities)
        self.logger.info(f"Extracted {len(unique_entities)} unique entities")
        
        # Generate embeddings for entities
        entity_texts = [e['text'] for e in unique_entities]
        entity_embeddings = self.generate_embeddings(entity_texts)
        
        # Add embeddings to entities
        for i, entity in enumerate(unique_entities):
            entity['embedding'] = entity_embeddings[i] if i < len(entity_embeddings) else [0.0] * 384
        
        # Generate embeddings for relations
        relation_texts = [r['description'] for r in all_relations]
        relation_embeddings = self.generate_embeddings(relation_texts)
        
        # Add embeddings to relations
        for i, relation in enumerate(all_relations):
            relation['embedding'] = relation_embeddings[i] if i < len(relation_embeddings) else [0.0] * 384
        
        # Create hypergraph structure
        hypergraph = {
            'document_id': document_id,
            'vertices': unique_entities,
            'hyperedges': all_relations,
            'metadata': {
                'document_metadata': metadata,
                'graph_stats': {
                    'vertex_count': len(unique_entities),
                    'hyperedge_count': len(all_relations),
                    'segment_count': len(segments),
                    'total_text_length': len(text)
                },
                'created_at': datetime.now().isoformat(),
                'methodology': 'Graph-R1',
                'embedding_model': self.embedding_model.get_sentence_embedding_dimension()
            }
        }
        
        self.logger.info(f"Built hypergraph with {len(unique_entities)} vertices and {len(all_relations)} hyperedges")
        return hypergraph
    
    def _deduplicate_entities(self, entities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Deduplicate entities based on text similarity.
        
        Args:
            entities: List of entities to deduplicate
            
        Returns:
            List of unique entities
        """
        unique_entities = []
        seen_texts = set()
        
        for entity in entities:
            text = entity['text'].lower().strip()
            if text not in seen_texts and len(text) >= self.min_entity_length:
                seen_texts.add(text)
                unique_entities.append(entity)
        
        return unique_entities
    
    def store_hypergraph(self, hypergraph: Dict[str, Any]) -> bool:
        """
        Store hypergraph in OpenSearch with dual-path retrieval support.
        
        Args:
            hypergraph: Knowledge hypergraph to store
            
        Returns:
            True if successful, False otherwise
        """
        if not self.opensearch_client:
            self.logger.warning("OpenSearch client not configured, skipping storage")
            return False
        
        try:
            document_id = hypergraph['document_id']
            
            # Index vertices (entities)
            for vertex in hypergraph['vertices']:
                vertex_doc = {
                    'document_id': document_id,
                    'entity_id': vertex['id'],
                    'entity_text': vertex['text'],
                    'entity_type': vertex['type'],
                    'importance': vertex['importance'],
                    'embedding': vertex['embedding'],
                    'metadata': hypergraph['metadata']
                }
                
                self.opensearch_client.index(
                    index='inquire-entities',
                    body=vertex_doc,
                    id=f"{document_id}_{vertex['id']}"
                )
            
            # Index hyperedges (relations)
            for hyperedge in hypergraph['hyperedges']:
                hyperedge_doc = {
                    'document_id': document_id,
                    'hyperedge_id': hyperedge['id'],
                    'relation_type': hyperedge['relation_type'],
                    'entities': hyperedge['entities'],
                    'description': hyperedge['description'],
                    'confidence': hyperedge['confidence'],
                    'embedding': hyperedge['embedding'],
                    'metadata': hypergraph['metadata']
                }
                
                self.opensearch_client.index(
                    index='inquire-hyperedges',
                    body=hyperedge_doc,
                    id=f"{document_id}_{hyperedge['id']}"
                )
            
            # Index document metadata
            doc_metadata = {
                'document_id': document_id,
                'graph_stats': hypergraph['metadata']['graph_stats'],
                'created_at': hypergraph['metadata']['created_at'],
                'methodology': hypergraph['metadata']['methodology']
            }
            
            self.opensearch_client.index(
                index='inquire-documents',
                body=doc_metadata,
                id=document_id
            )
            
            self.logger.info(f"Stored hypergraph for document: {document_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to store hypergraph: {str(e)}")
            return False
    
    def process_document(self, document_id: str, text: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Complete document processing pipeline using Graph-R1 methodology.
        
        Args:
            document_id: Unique identifier for the document
            text: Document text content
            metadata: Document metadata
            
        Returns:
            Processing result with hypergraph data
        """
        try:
            # Build knowledge hypergraph
            hypergraph = self.build_hypergraph(document_id, text, metadata)
            
            # Store in OpenSearch
            storage_success = self.store_hypergraph(hypergraph)
            
            return {
                'success': True,
                'document_id': document_id,
                'hypergraph': hypergraph,
                'stored': storage_success,
                'stats': hypergraph['metadata']['graph_stats']
            }
            
        except Exception as e:
            self.logger.error(f"Error processing document {document_id}: {str(e)}")
            return {
                'success': False,
                'document_id': document_id,
                'error': str(e)
            } 