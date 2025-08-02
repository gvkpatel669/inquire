"""
Tests for the ingestion pipeline Lambda handler.
"""

import pytest
import json
import sys
import os
from unittest.mock import Mock, patch

# Add src directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from handler import lambda_handler

def test_lambda_handler_success():
    """Test successful document ingestion."""
    # Mock S3 event
    event = {
        'Records': [{
            's3': {
                'bucket': {'name': 'test-bucket'},
                'object': {'key': 'test-document.pdf'}
            }
        }]
    }
    
    context = Mock()
    
    # Test the handler
    response = lambda_handler(event, context)
    
    assert response['statusCode'] == 200
    assert 'message' in json.loads(response['body'])
    assert 'Document ingestion completed successfully' in json.loads(response['body'])['message']

def test_lambda_handler_missing_bucket():
    """Test handler with missing bucket information."""
    event = {
        'Records': [{
            's3': {
                'object': {'key': 'test-document.pdf'}
            }
        }]
    }
    
    context = Mock()
    
    response = lambda_handler(event, context)
    
    assert response['statusCode'] == 500
    assert 'error' in json.loads(response['body'])

def test_lambda_handler_missing_object():
    """Test handler with missing object information."""
    event = {
        'Records': [{
            's3': {
                'bucket': {'name': 'test-bucket'}
            }
        }]
    }
    
    context = Mock()
    
    response = lambda_handler(event, context)
    
    assert response['statusCode'] == 500
    assert 'error' in json.loads(response['body'])

def test_lambda_handler_empty_event():
    """Test handler with empty event."""
    event = {}
    context = Mock()
    
    response = lambda_handler(event, context)
    
    assert response['statusCode'] == 500
    assert 'error' in json.loads(response['body']) 