"""
Unit tests for the Inquire Admin UI Streamlit application.
Tests file validation, S3 upload functionality, and UI components.
"""

import pytest
import os
import tempfile
import io
from unittest.mock import Mock, patch, MagicMock
import boto3
from datetime import datetime

# Import the functions to test
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import validate_file, upload_file_to_s3, get_document_list, get_s3_client


class TestFileValidation:
    """Test file validation functionality."""
    
    def test_valid_pdf_file(self):
        """Test validation of a valid PDF file."""
        # Create a mock file object
        mock_file = Mock()
        mock_file.name = "test_document.pdf"
        mock_file.size = 1024 * 1024  # 1MB
        mock_file.type = "application/pdf"
        
        result = validate_file(mock_file)
        
        assert result['valid'] is True
        assert len(result['errors']) == 0
    
    def test_valid_docx_file(self):
        """Test validation of a valid DOCX file."""
        mock_file = Mock()
        mock_file.name = "test_document.docx"
        mock_file.size = 2 * 1024 * 1024  # 2MB
        mock_file.type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        
        result = validate_file(mock_file)
        
        assert result['valid'] is True
        assert len(result['errors']) == 0
    
    def test_file_too_large(self):
        """Test validation fails for files exceeding size limit."""
        mock_file = Mock()
        mock_file.name = "large_file.pdf"
        mock_file.size = 60 * 1024 * 1024  # 60MB (exceeds 50MB limit)
        mock_file.type = "application/pdf"
        
        result = validate_file(mock_file)
        
        assert result['valid'] is False
        assert len(result['errors']) == 1
        assert "exceeds maximum allowed size" in result['errors'][0]
    
    def test_unsupported_file_type(self):
        """Test validation fails for unsupported file types."""
        mock_file = Mock()
        mock_file.name = "test_file.exe"
        mock_file.size = 1024 * 1024  # 1MB
        mock_file.type = "application/x-executable"
        
        result = validate_file(mock_file)
        
        assert result['valid'] is False
        assert len(result['errors']) == 1
        assert "not supported" in result['errors'][0]
    
    def test_malicious_filename(self):
        """Test validation fails for malicious filenames."""
        malicious_names = [
            "test..file.pdf",
            "test/file.pdf",
            "test\\file.pdf",
            "test:file.pdf",
            "test*file.pdf",
            "test?file.pdf",
            "test\"file.pdf",
            "test<file.pdf",
            "test>file.pdf",
            "test|file.pdf"
        ]
        
        for filename in malicious_names:
            mock_file = Mock()
            mock_file.name = filename
            mock_file.size = 1024 * 1024  # 1MB
            mock_file.type = "application/pdf"
            
            result = validate_file(mock_file)
            
            assert result['valid'] is False
            assert len(result['errors']) == 1
            assert "invalid characters" in result['errors'][0]
    
    def test_unexpected_mime_type_warning(self):
        """Test warning for unexpected MIME types."""
        mock_file = Mock()
        mock_file.name = "test_file.pdf"
        mock_file.size = 1024 * 1024  # 1MB
        mock_file.type = "text/plain"  # Unexpected for PDF
        
        # Mock mimetypes.guess_type to return an unexpected MIME type for PDF
        with patch('mimetypes.guess_type', return_value=('application/octet-stream', None)):
            result = validate_file(mock_file)
            
            assert result['valid'] is True
            assert len(result['warnings']) == 1
            assert "Unexpected MIME type" in result['warnings'][0]


class TestS3Client:
    """Test S3 client initialization."""
    
    @patch('boto3.client')
    def test_s3_client_success(self, mock_boto3_client):
        """Test successful S3 client initialization."""
        mock_client = Mock()
        mock_boto3_client.return_value = mock_client
        
        with patch.dict(os.environ, {
            'AWS_ACCESS_KEY_ID': 'test_key',
            'AWS_SECRET_ACCESS_KEY': 'test_secret',
            'AWS_DEFAULT_REGION': 'us-east-1'
        }):
            client = get_s3_client()
            
            assert client is not None
            mock_boto3_client.assert_called_once_with(
                's3',
                region_name='us-east-1',
                aws_access_key_id='test_key',
                aws_secret_access_key='test_secret'
            )
    
    @patch('boto3.client')
    def test_s3_client_failure(self, mock_boto3_client):
        """Test S3 client initialization failure."""
        mock_boto3_client.side_effect = Exception("AWS credentials not found")
        
        with patch.dict(os.environ, {}, clear=True):
            client = get_s3_client()
            
            assert client is None


class TestS3Upload:
    """Test S3 upload functionality."""
    
    @patch('app.get_s3_client')
    def test_successful_upload(self, mock_get_s3_client):
        """Test successful file upload to S3."""
        # Mock S3 client
        mock_s3_client = Mock()
        mock_get_s3_client.return_value = mock_s3_client
        
        # Mock progress bar
        mock_progress_bar = Mock()
        
        # Create mock file
        mock_file = Mock()
        mock_file.name = "test_document.pdf"
        mock_file.type = "application/pdf"
        mock_file.size = 1024 * 1024  # 1MB
        mock_file.read.return_value = b"test file content"
        mock_file.seek.return_value = None
        
        result = upload_file_to_s3(mock_file, mock_progress_bar)
        
        assert result['success'] is True
        assert 'file_id' in result
        assert 's3_key' in result
        assert 'file_hash' in result
        assert result['filename'] == "test_document.pdf"
        
        # Verify S3 upload was called
        mock_s3_client.put_object.assert_called_once()
        call_args = mock_s3_client.put_object.call_args
        assert call_args[1]['Bucket'] == 'inquire-documents-dev'
        assert call_args[1]['Key'].startswith('uploads/')
        assert call_args[1]['ContentType'] == 'application/pdf'
        
        # Verify progress bar was updated
        assert mock_progress_bar.progress.call_count >= 2
    
    @patch('app.get_s3_client')
    def test_upload_failure(self, mock_get_s3_client):
        """Test upload failure handling."""
        # Mock S3 client that raises an exception
        mock_s3_client = Mock()
        mock_s3_client.put_object.side_effect = Exception("S3 upload failed")
        mock_get_s3_client.return_value = mock_s3_client
        
        # Mock progress bar
        mock_progress_bar = Mock()
        
        # Create mock file
        mock_file = Mock()
        mock_file.name = "test_document.pdf"
        mock_file.type = "application/pdf"
        mock_file.size = 1024 * 1024  # 1MB
        mock_file.read.return_value = b"test file content"
        mock_file.seek.return_value = None
        
        result = upload_file_to_s3(mock_file, mock_progress_bar)
        
        assert result['success'] is False
        assert 'error' in result
        assert "S3 upload failed" in result['error']
        
        # Verify progress bar was reset
        mock_progress_bar.progress.assert_called_with(0)
    
    @patch('app.get_s3_client')
    def test_s3_client_unavailable(self, mock_get_s3_client):
        """Test upload when S3 client is unavailable."""
        mock_get_s3_client.return_value = None
        
        # Mock progress bar
        mock_progress_bar = Mock()
        
        # Create mock file
        mock_file = Mock()
        mock_file.name = "test_document.pdf"
        mock_file.type = "application/pdf"
        mock_file.size = 1024 * 1024  # 1MB
        
        result = upload_file_to_s3(mock_file, mock_progress_bar)
        
        assert result['success'] is False
        assert result['error'] == 'S3 client not available'


class TestDocumentList:
    """Test document list retrieval functionality."""
    
    @patch('app.get_s3_client')
    def test_successful_document_list(self, mock_get_s3_client):
        """Test successful document list retrieval."""
        # Mock S3 client
        mock_s3_client = Mock()
        mock_get_s3_client.return_value = mock_s3_client
        
        # Mock S3 list_objects_v2 response
        mock_s3_client.list_objects_v2.return_value = {
            'Contents': [
                {
                    'Key': 'uploads/doc1.pdf',
                    'Size': 1024 * 1024
                },
                {
                    'Key': 'uploads/doc2.docx',
                    'Size': 2 * 1024 * 1024
                }
            ]
        }
        
        # Mock S3 head_object responses
        mock_s3_client.head_object.side_effect = [
            {
                'Metadata': {
                    'original-filename': 'document1.pdf',
                    'file-size': '1048576',
                    'upload-date': '2024-12-19T10:30:00'
                }
            },
            {
                'Metadata': {
                    'original-filename': 'document2.docx',
                    'file-size': '2097152',
                    'upload-date': '2024-12-19T11:00:00'
                }
            }
        ]
        
        documents = get_document_list()
        
        assert len(documents) == 2
        # Documents are sorted by upload date in reverse order, so document2 comes first
        assert documents[0]['filename'] == 'document2.docx'
        assert documents[1]['filename'] == 'document1.pdf'
        assert documents[0]['size'] == 2 * 1024 * 1024
        assert documents[1]['size'] == 1024 * 1024
        assert documents[0]['status'] == 'UPLOADED'
        assert documents[1]['status'] == 'UPLOADED'
    
    @patch('app.get_s3_client')
    def test_empty_document_list(self, mock_get_s3_client):
        """Test document list when no documents exist."""
        # Mock S3 client
        mock_s3_client = Mock()
        mock_get_s3_client.return_value = mock_s3_client
        
        # Mock empty S3 list_objects_v2 response
        mock_s3_client.list_objects_v2.return_value = {
            'Contents': []
        }
        
        documents = get_document_list()
        
        assert len(documents) == 0
    
    @patch('app.get_s3_client')
    def test_document_list_failure(self, mock_get_s3_client):
        """Test document list retrieval failure."""
        # Mock S3 client that raises an exception
        mock_s3_client = Mock()
        mock_s3_client.list_objects_v2.side_effect = Exception("S3 list failed")
        mock_get_s3_client.return_value = mock_s3_client
        
        documents = get_document_list()
        
        assert len(documents) == 0
    
    @patch('app.get_s3_client')
    def test_s3_client_unavailable_for_list(self, mock_get_s3_client):
        """Test document list when S3 client is unavailable."""
        mock_get_s3_client.return_value = None
        
        documents = get_document_list()
        
        assert len(documents) == 0


class TestIntegration:
    """Integration tests for the admin UI."""
    
    def test_file_validation_integration(self):
        """Test file validation with real file-like objects."""
        # Create a temporary file
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as temp_file:
            temp_file.write(b"test content")
            temp_file.flush()
            
            # Create a mock file object that mimics Streamlit's UploadedFile
            mock_file = Mock()
            mock_file.name = os.path.basename(temp_file.name)
            mock_file.size = os.path.getsize(temp_file.name)
            mock_file.type = "application/pdf"
            
            result = validate_file(mock_file)
            
            assert result['valid'] is True
            assert len(result['errors']) == 0
        
        # Clean up
        os.unlink(temp_file.name)
    
    def test_file_hash_consistency(self):
        """Test that file hash is consistent for same content."""
        content = b"test file content for hashing"
        
        # Create two mock files with same content
        mock_file1 = Mock()
        mock_file1.name = "test1.pdf"
        mock_file1.type = "application/pdf"
        mock_file1.size = len(content)
        mock_file1.read.return_value = content
        mock_file1.seek.return_value = None
        
        mock_file2 = Mock()
        mock_file2.name = "test2.pdf"
        mock_file2.type = "application/pdf"
        mock_file2.size = len(content)
        mock_file2.read.return_value = content
        mock_file2.seek.return_value = None
        
        # Mock S3 client
        with patch('app.get_s3_client') as mock_get_s3_client:
            mock_s3_client = Mock()
            mock_get_s3_client.return_value = mock_s3_client
            
            # Mock progress bar
            mock_progress_bar = Mock()
            
            # Upload both files
            result1 = upload_file_to_s3(mock_file1, mock_progress_bar)
            result2 = upload_file_to_s3(mock_file2, mock_progress_bar)
            
            # Both should have the same hash
            assert result1['success'] is True
            assert result2['success'] is True
            assert result1['file_hash'] == result2['file_hash']


if __name__ == "__main__":
    pytest.main([__file__]) 