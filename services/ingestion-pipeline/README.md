# Inquire Graph-R1 Ingestion Pipeline

A serverless document processing pipeline that implements Graph-R1 methodology for building knowledge hypergraphs from uploaded documents.

## Overview

The ingestion pipeline automatically processes documents uploaded to S3 and transforms them into queryable knowledge using the Graph-R1 methodology. It extracts n-ary relational facts using LLM-based extractors and stores them in OpenSearch with semantic embeddings for dual-path retrieval.

## Features

- **Multi-format Document Support**: PDF, DOCX, TXT, PPTX, XLSX
- **Graph-R1 Methodology**: Implements n-ary relational fact extraction
- **LLM-based Extraction**: Uses Google Gemini 2.0 Flash for entity and relation extraction (πext)
- **Semantic Embeddings**: Generates embeddings for entities and relations
- **OpenSearch Integration**: Dual-path retrieval support with k-NN search
- **Performance Optimized**: Targets 5.69s per 1K tokens, $2.81 per 1M tokens
- **Serverless Architecture**: AWS Lambda with S3 event triggers

## Architecture

### Graph-R1 Implementation

The pipeline implements the Graph-R1 methodology with the following components:

1. **Document Parser**: Extracts text from various document formats
2. **Text Segmentation**: Breaks documents into manageable chunks
3. **Entity Extractor (πext)**: LLM-based entity extraction using Gemini 2.0 Flash
4. **Relation Extractor (πext)**: LLM-based n-ary relation extraction using Gemini 2.0 Flash
5. **Semantic Embeddings**: Generates embeddings using sentence transformers
6. **Hypergraph Construction**: Builds GH = (V, EH, φ) structure
7. **OpenSearch Storage**: Indexes with dual-path retrieval support

### Data Flow

```
S3 Upload → Lambda Trigger → Document Parser → Text Segmentation → 
LLM Extraction → Embedding Generation → Hypergraph Construction → 
OpenSearch Indexing → Processing Complete
```

## Components

### Document Parser (`document_parser.py`)

Handles document parsing for multiple formats:

- **PDF**: Uses PyPDF2 for text extraction
- **DOCX**: Uses python-docx for Word documents
- **TXT**: Supports multiple encodings (UTF-8, Latin-1, CP1252)
- **PPTX**: Extracts text from slides and shapes
- **XLSX**: Processes worksheets and cell data

### Graph-R1 Builder (`graph_r1_builder.py`)

Implements the core Graph-R1 methodology:

- **Text Segmentation**: Breaks documents into 1000-character segments
- **Entity Extraction**: Uses Gemini 2.0 Flash for entity identification
- **Relation Extraction**: Extracts n-ary relations between entities
- **Embedding Generation**: Creates semantic embeddings for entities and relations
- **Hypergraph Construction**: Builds GH = (V, EH, φ) structure

### OpenSearch Client (`opensearch_client.py`)

Manages OpenSearch integration:

- **Index Management**: Creates and manages indices with proper mappings
- **k-NN Search**: Implements semantic similarity search
- **Dual-path Retrieval**: Supports both entity-based and hyperedge-based retrieval
- **Data Storage**: Indexes entities, hyperedges, and document metadata

## Configuration

### Environment Variables

```bash
# AWS Configuration
AWS_DEFAULT_REGION=us-east-1
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key

# OpenSearch Configuration
OPENSEARCH_DOMAIN=your-opensearch-domain.amazonaws.com
OPENSEARCH_USERNAME=admin
OPENSEARCH_PASSWORD=your_password

# Google Gemini Configuration
GEMINI_API_KEY=your_gemini_api_key

# S3 Configuration
DOCUMENTS_BUCKET=inquire-documents-dev
```

### OpenSearch Indices

The pipeline creates three indices:

1. **inquire-entities**: Stores entity vertices with embeddings
2. **inquire-hyperedges**: Stores relation hyperedges with embeddings
3. **inquire-documents**: Stores document metadata and statistics

## Performance Targets

- **Processing Speed**: 5.69 seconds per 1K tokens
- **Cost Efficiency**: $2.81 per 1M tokens
- **Memory Usage**: Optimized for Lambda constraints
- **Concurrency**: Supports parallel processing

## Usage

### Automatic Processing

Documents are automatically processed when uploaded to the configured S3 bucket:

1. Upload document to S3 bucket
2. S3 event triggers Lambda function
3. Document is parsed and text extracted
4. Graph-R1 processing creates knowledge hypergraph
5. Results stored in OpenSearch
6. Processing status updated

### Manual Processing

For testing or manual processing:

```python
from src.handler import lambda_handler

# Create S3 event
event = {
    'Records': [{
        's3': {
            'bucket': {'name': 'your-bucket'},
            'object': {'key': 'uploads/document.pdf'}
        }
    }]
}

# Process document
result = lambda_handler(event, None)
print(result)
```

## Testing

### Running Tests

```bash
# Install dependencies
pip install -r requirements.txt

# Run all tests
pytest tests/

# Run with coverage
pytest --cov=src tests/

# Run specific test file
pytest tests/test_pipeline.py -v
```

### Test Coverage

The test suite covers:

- Document parsing for all supported formats
- Graph-R1 methodology implementation
- LLM-based extraction (mocked)
- OpenSearch integration
- Error handling and edge cases
- Performance metrics

## Deployment

### AWS SAM Deployment

```bash
# Build and deploy
sam build
sam deploy --guided

# Deploy to specific environment
sam deploy --config-env prod
```

### Infrastructure Requirements

- S3 bucket for document storage
- OpenSearch domain with k-NN plugin
- Lambda function with sufficient memory/timeout
- IAM roles with appropriate permissions

## Monitoring

### CloudWatch Metrics

- Processing time per document
- Success/failure rates
- Token processing speed
- Cost per million tokens
- OpenSearch indexing performance

### Logging

Comprehensive logging for:

- Document processing steps
- Entity and relation extraction
- Embedding generation
- OpenSearch operations
- Error handling and debugging

## Troubleshooting

### Common Issues

1. **Document Parsing Failures**:
   - Check document format support
   - Verify file integrity
   - Review parsing logs

2. **LLM Extraction Errors**:
   - Verify OpenAI API key
   - Check API rate limits
   - Review extraction prompts

3. **OpenSearch Connection Issues**:
   - Verify domain endpoint
   - Check authentication credentials
   - Review network connectivity

4. **Performance Issues**:
   - Monitor Lambda memory usage
   - Check processing time metrics
   - Review token processing rates

### Debug Mode

Enable detailed logging:

```bash
export LOG_LEVEL=DEBUG
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Implement changes with tests
4. Update documentation
5. Submit pull request

## License

This project is part of the Inquire system and follows the same licensing terms. 