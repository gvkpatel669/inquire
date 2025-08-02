"""
Lambda function handler for agent service.
Processes user queries and provides intelligent responses using Graph-R1 dual-path retrieval.
"""

import json
import logging
import os
from typing import Dict, Any
from retrieval import GraphR1Retrieval

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main Lambda handler for query processing using Graph-R1 methodology.
    
    Args:
        event: API Gateway event containing query information
        context: AWS Lambda context
        
    Returns:
        Dict containing response and metadata
    """
    try:
        logger.info("Starting Graph-R1 query processing")
        logger.info(f"Event: {json.dumps(event)}")
        
        # Parse request body
        body = json.loads(event.get('body', '{}'))
        query = body.get('query', '')
        conversation_id = body.get('conversation_id', '')
        limit = body.get('limit', 10)
        threshold = body.get('threshold', 0.1)
        
        if not query:
            return {
                'statusCode': 400,
                'body': json.dumps({
                    'error': 'Query is required'
                })
            }
        
        logger.info(f"Processing query: {query}")
        logger.info(f"Conversation ID: {conversation_id}")
        logger.info(f"Limit: {limit}, Threshold: {threshold}")
        
        # Get OpenSearch domain from environment
        opensearch_domain = os.environ.get('OPENSEARCH_DOMAIN')
        if not opensearch_domain:
            logger.error("OPENSEARCH_DOMAIN environment variable not set")
            return {
                'statusCode': 500,
                'body': json.dumps({
                    'error': 'OpenSearch configuration not found'
                })
            }
        
        # Initialize Graph-R1 retrieval system
        retrieval_system = GraphR1Retrieval(opensearch_domain)
        
        # Process query using Graph-R1 dual-path retrieval
        result = retrieval_system.process_query(
            query=query,
            conversation_id=conversation_id,
            limit=limit,
            threshold=threshold
        )
        
        if not result['success']:
            logger.error(f"Query processing failed: {result.get('error', 'Unknown error')}")
            return {
                'statusCode': 500,
                'body': json.dumps({
                    'error': 'Query processing failed',
                    'message': result.get('error', 'Unknown error')
                })
            }
        
        # Format response
        response = {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Headers': 'Content-Type',
                'Access-Control-Allow-Methods': 'POST, OPTIONS'
            },
            'body': json.dumps({
                'response': result['response']['response'],
                'sources': result['response']['sources'],
                'conversation_id': result['conversation_id'],
                'query_id': result['query_id'],
                'confidence_score': result['response']['confidence_score'],
                'processing_time_ms': result['response']['processing_time_ms'],
                'retrieval_stats': result.get('retrieval_stats', {})
            })
        }
        
        logger.info("Graph-R1 query processing completed successfully")
        logger.info(f"Retrieved {len(result['response']['sources'])} sources")
        logger.info(f"Processing time: {result['response']['processing_time_ms']:.2f}ms")
        
        return response
        
    except Exception as e:
        logger.error(f"Error in query processing: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'error': 'Query processing failed',
                'message': str(e)
            })
        } 