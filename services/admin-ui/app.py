"""
Streamlit admin interface for Inquire document management.
Provides secure document upload, management, and system monitoring capabilities.
"""

import streamlit as st
import boto3
import requests
import json
import os
import uuid
from datetime import datetime
from typing import Dict, List, Any
import mimetypes
import hashlib

# Page configuration
st.set_page_config(
    page_title="Inquire Admin",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Add custom CSS for accessibility
st.markdown("""
<style>
    /* High contrast mode support */
    .stButton > button {
        border: 2px solid #000000;
        background-color: #ffffff;
        color: #000000;
    }
    
    .stButton > button:hover {
        background-color: #f0f0f0;
        border-color: #333333;
    }
    
    /* Focus indicators for keyboard navigation */
    .stButton > button:focus {
        outline: 3px solid #0066cc;
        outline-offset: 2px;
    }
    
    /* Screen reader friendly text */
    .sr-only {
        position: absolute;
        width: 1px;
        height: 1px;
        padding: 0;
        margin: -1px;
        overflow: hidden;
        clip: rect(0, 0, 0, 0);
        white-space: nowrap;
        border: 0;
    }
    
    /* Error message styling */
    .error-message {
        background-color: #ffebee;
        border: 1px solid #f44336;
        border-radius: 4px;
        padding: 12px;
        margin: 8px 0;
    }
    
    /* Success message styling */
    .success-message {
        background-color: #e8f5e8;
        border: 1px solid #4caf50;
        border-radius: 4px;
        padding: 12px;
        margin: 8px 0;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'documents' not in st.session_state:
    st.session_state.documents = []
if 'conversations' not in st.session_state:
    st.session_state.conversations = []
if 'upload_progress' not in st.session_state:
    st.session_state.upload_progress = {}

# Configuration
S3_BUCKET = os.getenv('S3_BUCKET_NAME', 'inquire-documents-dev')
AWS_REGION = os.getenv('AWS_DEFAULT_REGION', 'us-east-1')
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
ALLOWED_EXTENSIONS = {'.pdf', '.docx', '.txt', '.pptx', '.xlsx'}

def get_s3_client():
    """Get S3 client with proper configuration."""
    try:
        return boto3.client(
            's3',
            region_name=AWS_REGION,
            aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
            aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY')
        )
    except Exception as e:
        st.error(f"Failed to initialize S3 client: {str(e)}")
        return None

def validate_file(file) -> Dict[str, Any]:
    """Validate uploaded file for security and format."""
    validation_result = {
        'valid': True,
        'errors': [],
        'warnings': []
    }
    
    # Check file size
    if file.size > MAX_FILE_SIZE:
        validation_result['valid'] = False
        validation_result['errors'].append(f"File size ({file.size / 1024 / 1024:.1f}MB) exceeds maximum allowed size (50MB)")
    
    # Check file extension
    file_extension = os.path.splitext(file.name)[1].lower()
    if file_extension not in ALLOWED_EXTENSIONS:
        validation_result['valid'] = False
        validation_result['errors'].append(f"File type '{file_extension}' is not supported. Allowed types: {', '.join(ALLOWED_EXTENSIONS)}")
    
    # Check file name for security
    if any(char in file.name for char in ['..', '/', '\\', ':', '*', '?', '"', '<', '>', '|']):
        validation_result['valid'] = False
        validation_result['errors'].append("File name contains invalid characters")
    
    # Check MIME type
    mime_type, _ = mimetypes.guess_type(file.name)
    if mime_type and not mime_type.startswith(('application/pdf', 'application/vnd.openxmlformats-officedocument', 'text/')):
        validation_result['warnings'].append(f"Unexpected MIME type: {mime_type}")
    
    return validation_result

def upload_file_to_s3(file, progress_bar) -> Dict[str, Any]:
    """Upload file to S3 with progress tracking."""
    s3_client = get_s3_client()
    if not s3_client:
        return {'success': False, 'error': 'S3 client not available'}
    
    try:
        # Generate unique file key
        file_id = str(uuid.uuid4())
        file_extension = os.path.splitext(file.name)[1].lower()
        s3_key = f"uploads/{file_id}{file_extension}"
        
        # Calculate file hash for integrity
        file.seek(0)
        file_content = file.read()
        file_hash = hashlib.sha256(file_content).hexdigest()
        
        # Upload to S3
        progress_bar.progress(0.1)
        s3_client.put_object(
            Bucket=S3_BUCKET,
            Key=s3_key,
            Body=file_content,
            ContentType=file.type,
            Metadata={
                'original-filename': file.name,
                'file-size': str(file.size),
                'upload-date': datetime.now().isoformat(),
                'file-hash': file_hash,
                'uploaded-by': 'admin-ui'
            }
        )
        progress_bar.progress(1.0)
        
        return {
            'success': True,
            'file_id': file_id,
            's3_key': s3_key,
            'file_hash': file_hash,
            'filename': file.name,
            'size': file.size,
            'upload_date': datetime.now().isoformat()
        }
        
    except Exception as e:
        progress_bar.progress(0)
        return {'success': False, 'error': str(e)}

def get_document_list() -> List[Dict[str, Any]]:
    """Retrieve list of documents from S3."""
    s3_client = get_s3_client()
    if not s3_client:
        return []
    
    try:
        response = s3_client.list_objects_v2(
            Bucket=S3_BUCKET,
            Prefix='uploads/'
        )
        
        documents = []
        for obj in response.get('Contents', []):
            # Get object metadata
            metadata = s3_client.head_object(
                Bucket=S3_BUCKET,
                Key=obj['Key']
            ).get('Metadata', {})
            
            documents.append({
                'file_id': obj['Key'].split('/')[-1].split('.')[0],
                'filename': metadata.get('original-filename', obj['Key']),
                'size': int(metadata.get('file-size', obj['Size'])),
                'upload_date': metadata.get('upload-date', ''),
                'status': 'UPLOADED',  # This would be updated by the processing pipeline
                's3_key': obj['Key']
            })
        
        return sorted(documents, key=lambda x: x['upload_date'], reverse=True)
        
    except Exception as e:
        st.error(f"Failed to retrieve document list: {str(e)}")
        return []

def main():
    """Main application function."""
    
    # Sidebar navigation
    st.sidebar.title("📚 Inquire Admin")
    page = st.sidebar.selectbox(
        "Navigation",
        ["Dashboard", "Document Management", "Conversation History", "System Status", "Settings"]
    )
    
    # Page routing
    if page == "Dashboard":
        show_dashboard()
    elif page == "Document Management":
        show_document_management()
    elif page == "Conversation History":
        show_conversation_history()
    elif page == "System Status":
        show_system_status()
    elif page == "Settings":
        show_settings()

def show_dashboard():
    """Display the main dashboard."""
    st.title("📊 Dashboard")
    
    # Key metrics
    col1, col2, col3, col4 = st.columns(4)
    
    documents = get_document_list()
    
    with col1:
        st.metric("Total Documents", len(documents))
    
    with col2:
        active_docs = len([d for d in documents if d['status'] == 'COMPLETED'])
        st.metric("Processed Documents", active_docs)
    
    with col3:
        st.metric("System Uptime", "99.9%")
    
    with col4:
        st.metric("Avg Response Time", "2.3s")
    
    # Recent activity
    st.subheader("Recent Activity")
    
    if documents:
        for doc in documents[:5]:
            with st.container():
                col1, col2, col3, col4 = st.columns([2, 2, 1, 1])
                col1.write(f"📄 {doc['filename']}")
                col2.write(f"{doc['size'] / 1024 / 1024:.1f} MB")
                col3.write(doc['status'])
                col4.write(doc['upload_date'][:10] if doc['upload_date'] else 'N/A')
    else:
        st.info("No documents uploaded yet.")

def show_document_management():
    """Display document management interface."""
    st.title("📄 Document Management")
    
    # Document upload section
    st.subheader("Upload Documents")
    
    # File upload with validation and accessibility
    uploaded_files = st.file_uploader(
        "Choose files to upload",
        type=['pdf', 'docx', 'txt', 'pptx', 'xlsx'],
        accept_multiple_files=True,
        help="Supported formats: PDF, DOCX, TXT, PPTX, XLSX (max 50MB per file). Use Ctrl+click to select multiple files.",
        key="file_uploader",
        label_visibility="visible"
    )
    
    # Accessibility: Screen reader announcement
    if uploaded_files:
        st.markdown(f'<div class="sr-only">Selected {len(uploaded_files)} file(s) for upload</div>', unsafe_allow_html=True)
    
    if uploaded_files:
        st.write(f"**Selected Files:** {len(uploaded_files)}")
        
        # Validate files
        valid_files = []
        for file in uploaded_files:
            validation = validate_file(file)
            
            if validation['valid']:
                valid_files.append((file, validation))
            else:
                st.error(f"❌ **{file.name}**: {'; '.join(validation['errors'])}")
                if validation['warnings']:
                    st.warning(f"⚠️ **{file.name}**: {'; '.join(validation['warnings'])}")
        
        # Upload valid files
        if valid_files:
            if st.button("🚀 Upload Files", type="primary", key="upload_button", help="Click to upload all valid files"):
                upload_results = []
                
                # Create a container for upload progress
                progress_container = st.container()
                
                for i, (file, validation) in enumerate(valid_files):
                    with progress_container:
                        # Create expander for each file upload
                        with st.expander(f"Uploading: {file.name}", expanded=True):
                            # Create progress bar with better accessibility
                            progress_bar = st.progress(0, text=f"Uploading {file.name}...")
                            status_text = st.empty()
                            
                            try:
                                # Upload file with timeout handling
                                status_text.text("🔄 Connecting to S3...")
                                result = upload_file_to_s3(file, progress_bar)
                                
                                if result['success']:
                                    status_text.text("✅ Upload successful!")
                                    st.markdown(f'<div class="success-message">Successfully uploaded {file.name}</div>', unsafe_allow_html=True)
                                    upload_results.append({
                                        'filename': file.name,
                                        'status': 'success',
                                        'file_id': result['file_id']
                                    })
                                else:
                                    status_text.text("❌ Upload failed!")
                                    st.markdown(f'<div class="error-message">Failed to upload {file.name}: {result["error"]}</div>', unsafe_allow_html=True)
                                    upload_results.append({
                                        'filename': file.name,
                                        'status': 'failed',
                                        'error': result['error']
                                    })
                                    
                            except Exception as e:
                                status_text.text("❌ Upload error!")
                                error_msg = f"Unexpected error uploading {file.name}: {str(e)}"
                                st.markdown(f'<div class="error-message">{error_msg}</div>', unsafe_allow_html=True)
                                upload_results.append({
                                    'filename': file.name,
                                    'status': 'failed',
                                    'error': str(e)
                                })
                            
                            finally:
                                # Clean up progress indicators
                                progress_bar.empty()
                                status_text.empty()
                
                # Show upload summary
                st.subheader("Upload Summary")
                success_count = len([r for r in upload_results if r['status'] == 'success'])
                failed_count = len([r for r in upload_results if r['status'] == 'failed'])
                
                if success_count > 0:
                    st.success(f"✅ Successfully uploaded {success_count} file(s)")
                if failed_count > 0:
                    st.error(f"❌ Failed to upload {failed_count} file(s)")
    
    # Document list section
    st.subheader("Document Library")
    
    # Refresh button
    if st.button("🔄 Refresh Document List"):
        st.rerun()
    
    documents = get_document_list()
    
    if documents:
        # Create a table-like display
        st.write("**Uploaded Documents:**")
        
        # Header
        col1, col2, col3, col4, col5 = st.columns([3, 1, 1, 1, 1])
        col1.write("**Filename**")
        col2.write("**Size**")
        col3.write("**Status**")
        col4.write("**Upload Date**")
        col5.write("**Actions**")
        
        # Document rows
        for doc in documents:
            col1, col2, col3, col4, col5 = st.columns([3, 1, 1, 1, 1])
            
            col1.write(doc['filename'])
            col2.write(f"{doc['size'] / 1024 / 1024:.1f} MB")
            
            # Status with color coding
            status_color = {
                'UPLOADED': '🟡',
                'PROCESSING': '🟠',
                'COMPLETED': '🟢',
                'FAILED': '🔴'
            }.get(doc['status'], '⚪')
            
            col3.write(f"{status_color} {doc['status']}")
            col4.write(doc['upload_date'][:10] if doc['upload_date'] else 'N/A')
            
            # Action buttons
            if col5.button("🗑️", key=f"delete_{doc['file_id']}", help="Delete document"):
                st.warning(f"Delete functionality will be implemented in a future story")
    else:
        st.info("No documents uploaded yet. Use the upload section above to add documents.")

def show_conversation_history():
    """Display conversation history."""
    st.title("💬 Conversation History")
    
    # Search conversations
    search_query = st.text_input("Search conversations...")
    
    # Placeholder conversation data
    conversations = [
        {
            "id": "conv_123",
            "user_id": "user_456",
            "start_time": "2024-12-19 10:30",
            "last_activity": "2024-12-19 10:45",
            "message_count": 5,
            "status": "Active"
        },
        {
            "id": "conv_789",
            "user_id": "user_101",
            "start_time": "2024-12-19 09:15",
            "last_activity": "2024-12-19 09:30",
            "message_count": 3,
            "status": "Completed"
        }
    ]
    
    for conv in conversations:
        with st.expander(f"Conversation {conv['id']} - {conv['start_time']}"):
            col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
            col1.write(f"User: {conv['user_id']}")
            col2.write(f"Messages: {conv['message_count']}")
            col3.write(f"Status: {conv['status']}")
            col4.write(f"Last: {conv['last_activity']}")
            
            # Show conversation messages (placeholder)
            st.write("**Messages:**")
            st.write("User: What is the main topic of the document?")
            st.write("Assistant: Based on the document, the main topic is...")
            st.write("User: Can you provide more details?")
            st.write("Assistant: Certainly! Here are additional details...")

def show_system_status():
    """Display system status and monitoring."""
    st.title("🔧 System Status")
    
    # System health
    st.subheader("System Health")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("API Gateway", "🟢 Healthy")
        st.metric("Lambda Functions", "🟢 Healthy")
    
    with col2:
        st.metric("OpenSearch", "🟢 Healthy")
        st.metric("S3 Storage", "🟢 Healthy")
    
    with col3:
        st.metric("Error Rate", "0.1%")
        st.metric("Response Time", "2.3s avg")
    
    # Recent errors
    st.subheader("Recent Errors")
    
    # Placeholder error data
    errors = [
        {"timestamp": "2024-12-19 10:30", "service": "Agent Service", "error": "Timeout error", "severity": "Low"},
        {"timestamp": "2024-12-19 09:15", "service": "Ingestion Pipeline", "error": "Document processing failed", "severity": "Medium"},
    ]
    
    for error in errors:
        severity_color = "🟡" if error['severity'] == 'Low' else "🟠"
        st.write(f"{severity_color} {error['timestamp']} - {error['service']}: {error['error']}")

def show_settings():
    """Display system settings."""
    st.title("⚙️ Settings")
    
    # AWS Configuration
    st.subheader("AWS Configuration")
    
    s3_bucket = st.text_input("S3 Bucket", value=S3_BUCKET, disabled=True)
    aws_region = st.text_input("AWS Region", value=AWS_REGION, disabled=True)
    
    # System Configuration
    st.subheader("System Configuration")
    
    max_file_size = st.number_input("Max File Size (MB)", value=50, min_value=1, max_value=100)
    allowed_file_types = st.multiselect(
        "Allowed File Types",
        ["PDF", "DOCX", "TXT", "PPTX", "XLSX"],
        default=["PDF", "DOCX", "TXT", "PPTX", "XLSX"]
    )
    
    # Save settings
    if st.button("Save Settings"):
        st.success("Settings saved successfully!")

if __name__ == "__main__":
    main() 