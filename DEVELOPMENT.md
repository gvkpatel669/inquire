# Development Setup Guide

This guide will help you set up the Inquire project for local development.

## Prerequisites

- Python 3.11+
- Node.js 18+
- AWS CLI configured
- AWS SAM CLI
- Git

## Initial Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd Inquire
   ```

2. **Install root dependencies**
   ```bash
   npm install
   ```

3. **Set up Python virtual environments**
   ```bash
   # Ingestion Pipeline
   cd services/ingestion-pipeline
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   deactivate
   
   # Agent Service
   cd ../agent-service
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   deactivate
   
   # Admin UI
   cd ../admin-ui
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   deactivate
   
   cd ../..
   ```

## Local Development

### Running Tests

```bash
# Run all tests
npm test

# Run tests for specific service
npm run test:ingestion
npm run test:agent
npm run test:admin
```

### Code Quality

```bash
# Run linting
npm run lint

# Format code
npm run format
```

### Local SAM Development

```bash
# Build the SAM application
sam build

# Start API locally
sam local start-api

# Invoke functions locally
sam local invoke IngestionFunction --event events/ingestion-event.json
sam local invoke AgentFunction --event events/agent-event.json
```

### Running the Admin UI

```bash
cd services/admin-ui
source venv/bin/activate
streamlit run app.py
```

## Environment Configuration

### AWS Configuration

1. Configure AWS CLI with your credentials:
   ```bash
   aws configure
   ```

2. Set up SAM configuration:
   ```bash
   sam config
   ```

### Environment Variables

Create `.env` files in each service directory with the following variables:

**services/ingestion-pipeline/.env:**
```
DOCUMENTS_BUCKET=your-s3-bucket-name
OPENSEARCH_DOMAIN=your-opensearch-endpoint
ENVIRONMENT=dev
```

**services/agent-service/.env:**
```
OPENSEARCH_DOMAIN=your-opensearch-endpoint
ENVIRONMENT=dev
```

## Deployment

### Development Environment

```bash
# Deploy to development
sam deploy --config-env dev
```

### Staging Environment

```bash
# Deploy to staging
sam deploy --config-env staging
```

### Production Environment

```bash
# Deploy to production
sam deploy --config-env prod
```

## Testing

### Unit Tests

Each service has its own test suite:

```bash
# Ingestion Pipeline
cd services/ingestion-pipeline
source venv/bin/activate
pytest

# Agent Service
cd services/agent-service
source venv/bin/activate
pytest

# Admin UI
cd services/admin-ui
source venv/bin/activate
pytest
```

### Integration Tests

```bash
# Run integration tests
npm run test:integration
```

### Load Testing

```bash
# Run load tests
npm run test:load
```

## Troubleshooting

### Common Issues

1. **SAM build fails**
   - Ensure you have the correct Python version (3.11)
   - Check that all dependencies are installed
   - Verify the template.yaml file is valid

2. **Lambda function timeout**
   - Increase the timeout in the SAM template
   - Check for infinite loops or blocking operations

3. **OpenSearch connection issues**
   - Verify the domain endpoint is correct
   - Check IAM permissions
   - Ensure the domain is accessible from your VPC

### Getting Help

- Check the logs in CloudWatch
- Review the SAM template for configuration issues
- Consult the AWS documentation for specific services

## Contributing

1. Create a feature branch from `main`
2. Make your changes
3. Add tests for new functionality
4. Run the test suite
5. Submit a pull request

## Code Standards

- Follow PEP 8 for Python code
- Use meaningful variable and function names
- Add docstrings to all functions and classes
- Write tests for all new functionality
- Keep functions small and focused 