"""
Pytest configuration for admin-ui tests.
"""

import pytest
import os
import sys
from unittest.mock import Mock

# Add the parent directory to the path so we can import the app module
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def mock_s3_client():
    """Mock S3 client for testing."""
    return Mock()


@pytest.fixture
def mock_streamlit():
    """Mock Streamlit components for testing."""
    mock_st = Mock()
    mock_st.progress.return_value = Mock()
    mock_st.error.return_value = None
    mock_st.success.return_value = None
    mock_st.warning.return_value = None
    mock_st.info.return_value = None
    return mock_st


@pytest.fixture
def sample_pdf_file():
    """Create a mock PDF file for testing."""
    mock_file = Mock()
    mock_file.name = "test_document.pdf"
    mock_file.type = "application/pdf"
    mock_file.size = 1024 * 1024  # 1MB
    mock_file.read.return_value = b"test PDF content"
    mock_file.seek.return_value = None
    return mock_file


@pytest.fixture
def sample_docx_file():
    """Create a mock DOCX file for testing."""
    mock_file = Mock()
    mock_file.name = "test_document.docx"
    mock_file.type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    mock_file.size = 2 * 1024 * 1024  # 2MB
    mock_file.read.return_value = b"test DOCX content"
    mock_file.seek.return_value = None
    return mock_file


@pytest.fixture
def sample_txt_file():
    """Create a mock TXT file for testing."""
    mock_file = Mock()
    mock_file.name = "test_document.txt"
    mock_file.type = "text/plain"
    mock_file.size = 512 * 1024  # 512KB
    mock_file.read.return_value = b"test text content"
    mock_file.seek.return_value = None
    return mock_file


@pytest.fixture
def large_file():
    """Create a mock large file for testing size limits."""
    mock_file = Mock()
    mock_file.name = "large_document.pdf"
    mock_file.type = "application/pdf"
    mock_file.size = 60 * 1024 * 1024  # 60MB (exceeds 50MB limit)
    mock_file.read.return_value = b"large file content"
    mock_file.seek.return_value = None
    return mock_file


@pytest.fixture
def malicious_file():
    """Create a mock file with malicious filename for testing."""
    mock_file = Mock()
    mock_file.name = "test..file.pdf"
    mock_file.type = "application/pdf"
    mock_file.size = 1024 * 1024  # 1MB
    mock_file.read.return_value = b"malicious file content"
    mock_file.seek.return_value = None
    return mock_file


@pytest.fixture
def unsupported_file():
    """Create a mock unsupported file for testing."""
    mock_file = Mock()
    mock_file.name = "test_file.exe"
    mock_file.type = "application/x-executable"
    mock_file.size = 1024 * 1024  # 1MB
    mock_file.read.return_value = b"executable content"
    mock_file.seek.return_value = None
    return mock_file


@pytest.fixture
def sample_documents():
    """Sample document list for testing."""
    return [
        {
            'file_id': 'doc1',
            'filename': 'document1.pdf',
            'size': 1024 * 1024,
            'upload_date': '2024-12-19T10:30:00',
            'status': 'UPLOADED',
            's3_key': 'uploads/doc1.pdf'
        },
        {
            'file_id': 'doc2',
            'filename': 'document2.docx',
            'size': 2 * 1024 * 1024,
            'upload_date': '2024-12-19T11:00:00',
            'status': 'COMPLETED',
            's3_key': 'uploads/doc2.docx'
        },
        {
            'file_id': 'doc3',
            'filename': 'document3.txt',
            'size': 512 * 1024,
            'upload_date': '2024-12-19T12:00:00',
            'status': 'PROCESSING',
            's3_key': 'uploads/doc3.txt'
        }
    ] 