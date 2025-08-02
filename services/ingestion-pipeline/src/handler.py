"""
Lambda function handler for document ingestion pipeline.
Processes uploaded documents and builds knowledge graph using Graph-R1 methodology.
"""

import json
import logging
import os
import time
from typing import Dict, Any
from datetime import datetime

# Import custom modules
from document_parser import DocumentParser
from graph_r1_builder import GraphR1Builder
from opensearch_client import InquireOpenSearchClient

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main Lambda handler for document ingestion using Graph-R1 methodology.
    
    Args:
        event: AWS Lambda event containing S3 bucket and key information
        context: AWS Lambda context
        
    Returns:
        Dict containing processing status and metadata
    """
    start_time = time.time()
    
    try:
        logger.info("Starting Graph-R1 document ingestion process")
        logger.info(f"Event: {json.dumps(event)}")
        
        # Extract S3 event information
        s3_event = event.get('Records', [{}])[0].get('s3', {})
        bucket_name = s3_event.get('bucket', {}).get('name')
        object_key = s3_event.get('object', {}).get('key')
        
        if not bucket_name or not object_key:
            raise ValueError("Missing S3 bucket or object key in event")
        
        logger.info(f"Processing document: s3://{bucket_name}/{object_key}")
        
        # Initialize components
        document_parser = DocumentParser()
        
        # Initialize OpenSearch client
        opensearch_host = os.environ.get('OPENSEARCH_DOMAIN')
        opensearch_username = os.environ.get('OPENSEARCH_USERNAME')
        opensearch_password = os.environ.get('OPENSEARCH_PASSWORD')
        
        if not opensearch_host:
            raise ValueError("OPENSEARCH_DOMAIN environment variable not set")
        
        opensearch_client = InquireOpenSearchClient(
            host=opensearch_host,
            username=opensearch_username,
            password=opensearch_password
        )
        
        # Initialize Graph-R1 builder
        gemini_api_key = os.environ.get('GEMINI_API_KEY')
        if not gemini_api_key:
            raise ValueError("GEMINI_API_KEY environment variable not set")
        
        graph_builder = GraphR1Builder(
            gemini_api_key=gemini_api_key,
            opensearch_client=opensearch_client
        )
        
        # Step 1: Parse document and extract text
        logger.info("Step 1: Parsing document and extracting text")
        parse_result = document_parser.parse_document(bucket_name, object_key)
        
        if not parse_result['success']:
            raise Exception(f"Document parsing failed: {parse_result['metadata'].get('error', 'Unknown error')}")
        
        text_content = parse_result['text']
        document_metadata = parse_result['metadata']
        
        if not text_content.strip():
            raise Exception("No text content extracted from document")
        
        logger.info(f"Extracted {len(text_content)} characters of text")
        
        # Step 2: Build knowledge hypergraph using Graph-R1 methodology
        logger.info("Step 2: Building knowledge hypergraph using Graph-R1 methodology")
        
        # Generate document ID from S3 key
        document_id = object_key.replace('uploads/', '').replace('/', '_')
        
        graph_result = graph_builder.process_document(
            document_id=document_id,
            text=text_content,
            metadata=document_metadata
        )
        
        if not graph_result['success']:
            raise Exception(f"Graph construction failed: {graph_result.get('error', 'Unknown error')}")
        
        # Step 3: Calculate processing metrics
        processing_time = time.time() - start_time
        text_length = len(text_content)
        tokens_processed = text_length // 4  # Rough estimate: 1 token ≈ 4 characters
        
        # Performance metrics
        tokens_per_second = tokens_processed / processing_time if processing_time > 0 else 0
        cost_per_million_tokens = 2.81  # Target from requirements
        
        logger.info(f"Processing completed in {processing_time:.2f} seconds")
        logger.info(f"Processed {tokens_processed} tokens at {tokens_per_second:.2f} tokens/second")
        
        # Step 4: Prepare response
        response_data = {
            'message': 'Graph-R1 document ingestion completed successfully',
            'document_id': document_id,
            'bucket': bucket_name,
            'key': object_key,
            'processing_status': 'completed',
            'processing_time_seconds': processing_time,
            'text_length': text_length,
            'tokens_processed': tokens_processed,
            'tokens_per_second': tokens_per_second,
            'cost_per_million_tokens': cost_per_million_tokens,
            'graph_stats': graph_result.get('stats', {}),
            'stored_in_opensearch': graph_result.get('stored', False),
            'created_at': datetime.now().isoformat()
        }
        
        response = {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps(response_data)
        }
        
        logger.info("Graph-R1 document ingestion completed successfully")
        return response
        
    except Exception as e:
        processing_time = time.time() - start_time
        logger.error(f"Error in Graph-R1 document ingestion: {str(e)}")
        
        error_response = {
            'error': 'Graph-R1 document ingestion failed',
            'message': str(e),
            'processing_time_seconds': processing_time,
            'created_at': datetime.now().isoformat()
        }
        
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps(error_response)
        } 