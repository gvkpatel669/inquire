# Inquire Admin UI Service

A secure Streamlit-based web interface for managing documents in the Inquire knowledge base system.

## Features

- **Secure Document Upload**: Upload PDF, DOCX, TXT, PPTX, and XLSX files with validation
- **S3 Integration**: Secure file storage with AWS S3 and proper access controls
- **Progress Tracking**: Real-time upload progress with detailed status updates
- **Document Management**: View and manage uploaded documents with metadata
- **Accessibility**: WCAG 2.1 AA compliant interface with keyboard navigation
- **Error Handling**: Comprehensive error handling and user-friendly messages

## Requirements

- Python 3.11+
- AWS credentials configured
- S3 bucket for document storage

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Configure AWS credentials:
```bash
export AWS_ACCESS_KEY_ID=your_access_key
export AWS_SECRET_ACCESS_KEY=your_secret_key
export AWS_DEFAULT_REGION=us-east-1
export S3_BUCKET_NAME=your-bucket-name
```

## Usage

### Running the Application

```bash
streamlit run app.py
```

The application will be available at `http://localhost:8501`

### Running Tests

```bash
# Run all tests
python run_tests.py

# Run with coverage
python run_tests.py --coverage

# Run specific test file
python run_tests.py --test-file tests/test_app.py

# Verbose output
python run_tests.py --verbose
```

## Architecture

### File Structure
```
admin-ui/
├── app.py                 # Main Streamlit application
├── requirements.txt       # Python dependencies
├── run_tests.py          # Test runner script
├── README.md             # This file
└── tests/
    ├── conftest.py       # Pytest configuration and fixtures
    └── test_app.py       # Unit tests
```

### Key Components

1. **File Validation** (`validate_file`):
   - Validates file types and sizes
   - Checks for malicious filenames
   - Verifies MIME types

2. **S3 Upload** (`upload_file_to_s3`):
   - Secure file upload to S3
   - Progress tracking
   - Metadata storage

3. **Document Management** (`get_document_list`):
   - Retrieves document list from S3
   - Displays metadata and status

4. **UI Components**:
   - Dashboard with metrics
   - Document upload interface
   - Document library view
   - System status monitoring

## Security Features

- **File Type Validation**: Only allows supported document formats
- **Size Limits**: Maximum 50MB per file
- **Malicious Filename Detection**: Prevents path traversal attacks
- **S3 Security**: Encrypted storage with proper access controls
- **Input Sanitization**: Validates all user inputs

## Accessibility Features

- **WCAG 2.1 AA Compliance**: Meets accessibility standards
- **Keyboard Navigation**: Full keyboard support
- **Screen Reader Support**: Proper ARIA labels and descriptions
- **High Contrast Mode**: Enhanced visibility options
- **Focus Indicators**: Clear focus management

## Testing

### Test Coverage

The test suite covers:
- File validation logic
- S3 upload functionality
- Error handling scenarios
- UI component behavior
- Security validations

### Running Tests

```bash
# Install test dependencies
pip install pytest pytest-mock pytest-cov

# Run tests
pytest tests/

# Run with coverage
pytest --cov=app --cov-report=html tests/
```

## Configuration

### Environment Variables

- `S3_BUCKET_NAME`: S3 bucket for document storage
- `AWS_DEFAULT_REGION`: AWS region
- `AWS_ACCESS_KEY_ID`: AWS access key
- `AWS_SECRET_ACCESS_KEY`: AWS secret key

### File Limits

- Maximum file size: 50MB
- Supported formats: PDF, DOCX, TXT, PPTX, XLSX

## Error Handling

The application includes comprehensive error handling for:
- Network connectivity issues
- S3 upload failures
- File validation errors
- AWS credential problems
- Invalid file formats

## Monitoring

The interface includes:
- Upload progress tracking
- System status monitoring
- Error logging and display
- Performance metrics

## Development

### Adding New Features

1. Create feature branch
2. Implement functionality
3. Add tests
4. Update documentation
5. Submit pull request

### Code Style

- Follow PEP 8 guidelines
- Use type hints
- Add docstrings to functions
- Include error handling

## Troubleshooting

### Common Issues

1. **AWS Credentials Not Found**:
   - Verify AWS credentials are set
   - Check IAM permissions

2. **S3 Upload Failures**:
   - Verify bucket exists and is accessible
   - Check network connectivity

3. **File Validation Errors**:
   - Ensure file format is supported
   - Check file size limits

### Debug Mode

Enable debug logging:
```bash
export LOG_LEVEL=DEBUG
streamlit run app.py
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

This project is part of the Inquire system and follows the same licensing terms. 