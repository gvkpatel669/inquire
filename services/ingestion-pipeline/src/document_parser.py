"""
Document parser for extracting text content from various file formats.
Supports PDF, DOCX, TXT, PPTX, and XLSX formats.
"""

import logging
import os
import io
from typing import Dict, Any, Optional, List
import boto3
from botocore.exceptions import ClientError

# Document processing libraries
try:
    import PyPDF2
    from docx import Document
    from openpyxl import load_workbook
    from pptx import Presentation
except ImportError as e:
    logging.warning(f"Some document processing libraries not available: {e}")

logger = logging.getLogger(__name__)

class DocumentParser:
    """
    Parser for extracting text content from various document formats.
    """
    
    def __init__(self, s3_client=None):
        """
        Initialize the document parser.
        
        Args:
            s3_client: Boto3 S3 client for downloading documents
        """
        self.s3_client = s3_client or boto3.client('s3')
        self.logger = logging.getLogger(__name__)
        
        # Supported file extensions and their MIME types
        self.supported_formats = {
            '.pdf': 'application/pdf',
            '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            '.txt': 'text/plain',
            '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
            '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        }
    
    def download_document(self, bucket: str, key: str) -> bytes:
        """
        Download document from S3.
        
        Args:
            bucket: S3 bucket name
            key: S3 object key
            
        Returns:
            Document content as bytes
            
        Raises:
            Exception: If download fails
        """
        try:
            self.logger.info(f"Downloading document: s3://{bucket}/{key}")
            response = self.s3_client.get_object(Bucket=bucket, Key=key)
            content = response['Body'].read()
            self.logger.info(f"Downloaded {len(content)} bytes")
            return content
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'NoSuchKey':
                raise Exception(f"Document not found: s3://{bucket}/{key}")
            elif error_code == 'NoSuchBucket':
                raise Exception(f"Bucket not found: {bucket}")
            else:
                raise Exception(f"Failed to download document: {str(e)}")
        except Exception as e:
            raise Exception(f"Unexpected error downloading document: {str(e)}")
    
    def parse_pdf(self, content: bytes) -> Dict[str, Any]:
        """
        Parse PDF document and extract text content.
        
        Args:
            content: PDF file content as bytes
            
        Returns:
            Dictionary containing extracted text and metadata
        """
        try:
            pdf_file = io.BytesIO(content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            
            text_content = []
            metadata = {
                'page_count': len(pdf_reader.pages),
                'format': 'PDF',
                'extracted_pages': 0
            }
            
            # Extract text from each page
            for page_num, page in enumerate(pdf_reader.pages):
                try:
                    page_text = page.extract_text()
                    if page_text.strip():
                        text_content.append(f"Page {page_num + 1}:\n{page_text}")
                        metadata['extracted_pages'] += 1
                except Exception as e:
                    self.logger.warning(f"Failed to extract text from page {page_num + 1}: {str(e)}")
                    continue
            
            # Extract document metadata if available
            if pdf_reader.metadata:
                metadata['pdf_metadata'] = {
                    'title': pdf_reader.metadata.get('/Title', ''),
                    'author': pdf_reader.metadata.get('/Author', ''),
                    'subject': pdf_reader.metadata.get('/Subject', ''),
                    'creator': pdf_reader.metadata.get('/Creator', '')
                }
            
            return {
                'text': '\n\n'.join(text_content),
                'metadata': metadata,
                'success': True
            }
            
        except Exception as e:
            self.logger.error(f"Failed to parse PDF: {str(e)}")
            return {
                'text': '',
                'metadata': {'format': 'PDF', 'error': str(e)},
                'success': False
            }
    
    def parse_docx(self, content: bytes) -> Dict[str, Any]:
        """
        Parse DOCX document and extract text content.
        
        Args:
            content: DOCX file content as bytes
            
        Returns:
            Dictionary containing extracted text and metadata
        """
        try:
            doc_file = io.BytesIO(content)
            doc = Document(doc_file)
            
            text_content = []
            metadata = {
                'paragraph_count': len(doc.paragraphs),
                'format': 'DOCX',
                'extracted_paragraphs': 0
            }
            
            # Extract text from paragraphs
            for para in doc.paragraphs:
                if para.text.strip():
                    text_content.append(para.text)
                    metadata['extracted_paragraphs'] += 1
            
            # Extract document properties
            core_props = doc.core_properties
            if core_props:
                metadata['docx_metadata'] = {
                    'title': core_props.title or '',
                    'author': core_props.author or '',
                    'subject': core_props.subject or '',
                    'created': str(core_props.created) if core_props.created else '',
                    'modified': str(core_props.modified) if core_props.modified else ''
                }
            
            return {
                'text': '\n\n'.join(text_content),
                'metadata': metadata,
                'success': True
            }
            
        except Exception as e:
            self.logger.error(f"Failed to parse DOCX: {str(e)}")
            return {
                'text': '',
                'metadata': {'format': 'DOCX', 'error': str(e)},
                'success': False
            }
    
    def parse_txt(self, content: bytes) -> Dict[str, Any]:
        """
        Parse plain text document.
        
        Args:
            content: Text file content as bytes
            
        Returns:
            Dictionary containing extracted text and metadata
        """
        try:
            # Try different encodings
            encodings = ['utf-8', 'latin-1', 'cp1252']
            text_content = None
            
            for encoding in encodings:
                try:
                    text_content = content.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            
            if text_content is None:
                raise Exception("Failed to decode text content with any supported encoding")
            
            metadata = {
                'format': 'TXT',
                'character_count': len(text_content),
                'line_count': len(text_content.splitlines())
            }
            
            return {
                'text': text_content,
                'metadata': metadata,
                'success': True
            }
            
        except Exception as e:
            self.logger.error(f"Failed to parse TXT: {str(e)}")
            return {
                'text': '',
                'metadata': {'format': 'TXT', 'error': str(e)},
                'success': False
            }
    
    def parse_pptx(self, content: bytes) -> Dict[str, Any]:
        """
        Parse PPTX presentation and extract text content.
        
        Args:
            content: PPTX file content as bytes
            
        Returns:
            Dictionary containing extracted text and metadata
        """
        try:
            pptx_file = io.BytesIO(content)
            presentation = Presentation(pptx_file)
            
            text_content = []
            metadata = {
                'slide_count': len(presentation.slides),
                'format': 'PPTX',
                'extracted_slides': 0
            }
            
            # Extract text from each slide
            for slide_num, slide in enumerate(presentation.slides):
                slide_text = []
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_text.append(shape.text)
                
                if slide_text:
                    text_content.append(f"Slide {slide_num + 1}:\n" + '\n'.join(slide_text))
                    metadata['extracted_slides'] += 1
            
            # Extract presentation properties
            core_props = presentation.core_properties
            if core_props:
                metadata['pptx_metadata'] = {
                    'title': core_props.title or '',
                    'author': core_props.author or '',
                    'subject': core_props.subject or '',
                    'created': str(core_props.created) if core_props.created else '',
                    'modified': str(core_props.modified) if core_props.modified else ''
                }
            
            return {
                'text': '\n\n'.join(text_content),
                'metadata': metadata,
                'success': True
            }
            
        except Exception as e:
            self.logger.error(f"Failed to parse PPTX: {str(e)}")
            return {
                'text': '',
                'metadata': {'format': 'PPTX', 'error': str(e)},
                'success': False
            }
    
    def parse_xlsx(self, content: bytes) -> Dict[str, Any]:
        """
        Parse XLSX spreadsheet and extract text content.
        
        Args:
            content: XLSX file content as bytes
            
        Returns:
            Dictionary containing extracted text and metadata
        """
        try:
            xlsx_file = io.BytesIO(content)
            workbook = load_workbook(xlsx_file, data_only=True)
            
            text_content = []
            metadata = {
                'sheet_count': len(workbook.sheetnames),
                'format': 'XLSX',
                'extracted_sheets': 0,
                'sheet_names': workbook.sheetnames
            }
            
            # Extract text from each worksheet
            for sheet_name in workbook.sheetnames:
                sheet = workbook[sheet_name]
                sheet_text = []
                
                # Extract text from cells
                for row in sheet.iter_rows(values_only=True):
                    row_text = []
                    for cell_value in row:
                        if cell_value is not None and str(cell_value).strip():
                            row_text.append(str(cell_value))
                    if row_text:
                        sheet_text.append(' | '.join(row_text))
                
                if sheet_text:
                    text_content.append(f"Sheet: {sheet_name}\n" + '\n'.join(sheet_text))
                    metadata['extracted_sheets'] += 1
            
            return {
                'text': '\n\n'.join(text_content),
                'metadata': metadata,
                'success': True
            }
            
        except Exception as e:
            self.logger.error(f"Failed to parse XLSX: {str(e)}")
            return {
                'text': '',
                'metadata': {'format': 'XLSX', 'error': str(e)},
                'success': False
            }
    
    def get_file_extension(self, filename: str) -> str:
        """
        Get file extension from filename.
        
        Args:
            filename: Name of the file
            
        Returns:
            File extension (lowercase)
        """
        return os.path.splitext(filename)[1].lower()
    
    def is_supported_format(self, filename: str) -> bool:
        """
        Check if file format is supported.
        
        Args:
            filename: Name of the file
            
        Returns:
            True if format is supported, False otherwise
        """
        extension = self.get_file_extension(filename)
        return extension in self.supported_formats
    
    def parse_document(self, bucket: str, key: str) -> Dict[str, Any]:
        """
        Parse document from S3 and extract text content.
        
        Args:
            bucket: S3 bucket name
            key: S3 object key
            
        Returns:
            Dictionary containing extracted text, metadata, and processing status
        """
        try:
            # Check if format is supported
            if not self.is_supported_format(key):
                raise Exception(f"Unsupported file format: {self.get_file_extension(key)}")
            
            # Download document
            content = self.download_document(bucket, key)
            
            # Parse based on file format
            extension = self.get_file_extension(key)
            
            if extension == '.pdf':
                result = self.parse_pdf(content)
            elif extension == '.docx':
                result = self.parse_docx(content)
            elif extension == '.txt':
                result = self.parse_txt(content)
            elif extension == '.pptx':
                result = self.parse_pptx(content)
            elif extension == '.xlsx':
                result = self.parse_xlsx(content)
            else:
                raise Exception(f"Unsupported file format: {extension}")
            
            # Add common metadata
            result['metadata'].update({
                'file_size': len(content),
                's3_bucket': bucket,
                's3_key': key,
                'filename': os.path.basename(key)
            })
            
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to parse document s3://{bucket}/{key}: {str(e)}")
            return {
                'text': '',
                'metadata': {
                    's3_bucket': bucket,
                    's3_key': key,
                    'filename': os.path.basename(key),
                    'error': str(e)
                },
                'success': False
            } 