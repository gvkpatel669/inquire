# Inquire - Intelligent Document Query System

## Overview

Inquire is a serverless document query system that enables users to ask questions about their documents and receive intelligent, context-aware answers. The system uses advanced RAG (Retrieval-Augmented Generation) techniques with knowledge graph construction to provide accurate and relevant responses.

## Architecture

The system is built on AWS serverless infrastructure with the following components:

- **Ingestion Pipeline**: Processes and indexes documents into a knowledge graph
- **Agent Service**: Handles user queries and provides intelligent responses
- **Admin UI**: Streamlit-based interface for document management
- **Vector Database**: OpenSearch for efficient similarity search
- **Document Storage**: S3 for secure document storage

## Tech Stack

- **Backend**: Python 3.11, AWS Lambda
- **Infrastructure**: AWS SAM, Serverless Framework
- **AI/ML**: LangChain, RAG pipeline
- **Database**: Amazon OpenSearch Service
- **Storage**: Amazon S3
- **API**: Amazon API Gateway
- **UI**: Streamlit
- **CI/CD**: GitHub Actions

## Quick Start

### Prerequisites

- Python 3.11+
- AWS CLI configured
- AWS SAM CLI
- Node.js (for package management)

### Development Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd Inquire
   ```

2. **Install dependencies**
   ```bash
   # Install root dependencies
   npm install
   
   # Set up Python virtual environments for each service
   cd services/ingestion-pipeline
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   
   cd ../agent-service
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   
   cd ../admin-ui
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Deploy to development environment**
   ```bash
   # Deploy infrastructure
   sam build
   sam deploy --guided
   ```

4. **Start the admin UI**
   ```bash
   cd services/admin-ui
   streamlit run app.py
   ```

## Project Structure

```
Inquire/
├── services/
│   ├── ingestion-pipeline/     # Document processing and indexing
│   ├── agent-service/          # Query processing and response generation
│   └── admin-ui/              # Streamlit admin interface
├── infrastructure/            # AWS SAM templates and IaC
├── docs/                     # Project documentation
├── proj-docs/               # Project requirements and architecture
└── .github/workflows/       # CI/CD pipelines
```

## Development

### Adding New Features

1. Create a feature branch from `main`
2. Implement your changes following the established patterns
3. Add tests for new functionality
4. Update documentation as needed
5. Submit a pull request

### Testing

Run tests for each service:

```bash
# Ingestion pipeline tests
cd services/ingestion-pipeline
python -m pytest

# Agent service tests
cd services/agent-service
python -m pytest

# Admin UI tests
cd services/admin-ui
python -m pytest
```

### Deployment

The project uses GitHub Actions for automated deployment:

- **Development**: Automatic deployment on push to `develop` branch
- **Staging**: Manual deployment from GitHub Actions
- **Production**: Manual deployment from GitHub Actions

## Contributing

Please read our contributing guidelines before submitting pull requests.

## License

[License information to be added]

## Support

For support and questions, please create an issue in the repository. 