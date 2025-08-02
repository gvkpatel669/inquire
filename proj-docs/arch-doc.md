Architecture Document: Project Inquire
1. High-Level Architecture
Technical Summary
Project Inquire will be built using a serverless, event-driven architecture hosted on a major cloud provider. The system's core is a data processing pipeline that transforms uploaded documents into a Knowledge HyperGraph, stored in a specialized vector database. User interaction is handled via a simple web interface that communicates with a set of serverless functions through an API Gateway. This architecture is designed to be highly scalable, cost-effective, and resilient, directly supporting the PRD goals of creating an intelligent and reliable knowledge agent. The entire project will be managed in a monorepo to simplify dependency management and deployment.

High-Level Overview
Architectural Style: Serverless, Event-Driven.

Repository Structure: Monorepo.

Service Architecture: A collection of serverless functions responsible for distinct tasks: document ingestion, graph construction, user query processing, and answer synthesis.

Primary Data Flow:

An Administrator uploads a document via the Admin UI.

The document is saved to a secure cloud storage bucket, which triggers an event.

The Ingestion & Graph Construction pipeline (a series of serverless functions) is initiated by this event, processing the document and populating the Vector Database.

A User asks a question in the Chat UI.

The query is sent to the Query & Synthesis function, which performs multi-turn retrieval from the Vector Database and generates a constructive answer.

High-Level Project Diagram
graph TD
    subgraph User Interaction
        U[User] --> UI[Chat UI]
    end

    subgraph Administration
        A[Administrator] --> AUI[Admin Upload UI]
    end

    UI --> APIG[API Gateway]
    AUI --> APIG

    subgraph "Backend Services (Serverless)"
        APIG -- User Query --> QSF[Query & Synthesis Function]
        APIG -- Document Upload --> S3[Cloud Storage Bucket]

        S3 -- Event Trigger --> IGF[Ingestion & Graph Function]

        IGF --> VDB[(Vector Database)]
        QSF <--> VDB
        QSF -- Synthesized Answer --> APIG
    end

    APIG --> UI

    style VDB fill:#D6EAF8

Architectural and Design Patterns
Serverless Architecture: The core logic will be implemented as serverless functions (e.g., AWS Lambda).

Rationale: This aligns with the PRD's technical assumption and provides immense scalability and cost-efficiency, as we only pay for compute time when the agent is actively processing a request.

Event-Driven Architecture: The data ingestion pipeline will be triggered by storage events (e.g., a new file uploaded to a bucket).

Rationale: This decouples the upload process from the complex processing logic, creating a highly resilient and scalable pipeline.

RAG Pattern (Graph-R1 Variant): This is the central pattern for the agent's intelligence.

Rationale: Mandated by the PRD to achieve the goal of high-accuracy, synthesized answers from complex and interconnected project documents.

Repository Pattern: The interaction between our serverless functions and the vector database will be abstracted through a repository layer.

Rationale: This makes our core logic independent of the specific vector database provider, simplifies testing by allowing for mocks, and improves maintainability.

2. Tech Stack
Cloud Infrastructure
Provider: Amazon Web Services (AWS)

Rationale: AWS offers a mature and comprehensive suite of serverless and AI/ML services that are ideal for building and scaling a RAG application.

Key Services:

AWS Lambda: For running our serverless functions (ingestion, query processing).

Amazon S3: For secure, event-driven storage of uploaded documents.

Amazon API Gateway: To create and manage the API endpoints for the UI.

Amazon OpenSearch Service (with k-NN): To serve as our vector database for the Knowledge HyperGraph.

Deployment Regions: us-east-1 (N. Virginia) is recommended as a default starting region due to its broad service availability.

Technology Stack Table
Category

Technology

Version

Purpose

Rationale

Language

Python

3.11

Primary language for all backend logic.

Industry standard for AI/ML, with extensive libraries for data processing and RAG (e.g., LangChain, Hugging Face).

Serverless Framework

AWS SAM / Serverless Fwk

Latest

To define and deploy our serverless application.

Simplifies Infrastructure as Code (IaC) for serverless applications, managing Lambda, API Gateway, and S3 event configurations.

RAG Library

LangChain

Latest

To orchestrate the RAG pipeline.

Provides pre-built components for document loading, chunking, graph construction, and agentic chains, accelerating development.

Vector Database

Amazon OpenSearch

2.x

Storing and querying the Knowledge HyperGraph.

Native, fully-managed AWS service with powerful k-NN search capabilities, ensuring tight integration and scalability.

Admin UI Framework

Streamlit

Latest

To build the simple admin upload interface.

A Python-native framework that allows us to build a simple web UI without needing a separate frontend language, reducing complexity for the MVP.

3. Data Models
This section defines the core data entities required for the application to function.

Document
Purpose: To track the metadata and status of each knowledge source ingested into the system.

Key Attributes:

document_id: (String) - Unique identifier for the document.

filename: (String) - The original name of the uploaded file.

file_type: (String) - The document's format (e.g., 'pdf', 'docx', 'txt').

s3_path: (String) - The path to the raw file in the S3 bucket.

status: (String) - The current state of the document (e.g., 'UPLOADED', 'PROCESSING', 'COMPLETED', 'FAILED').

ingestion_date: (Timestamp) - When the document was uploaded.

ConversationThread
Purpose: To store the history of a single conversation, as required by the PRD.

Key Attributes:

thread_id: (String) - Unique identifier for the conversation.

user_id: (String) - Identifier for the user (can be an anonymous session ID for the MVP).

start_time: (Timestamp) - When the thread was initiated.

title: (String) - An auto-generated title for the conversation (e.g., the first user query).

ChatMessage
Purpose: To store an individual message within a ConversationThread.

Relationships: Many-to-one relationship with ConversationThread.

Key Attributes:

message_id: (String) - Unique identifier for the message.

thread_id: (String) - Foreign key linking to the parent ConversationThread.

role: (String) - The author of the message ('user' or 'agent').

content: (Text) - The text content of the message.

timestamp: (Timestamp) - When the message was created.

source_citations: (Array of Strings) - An array of document_ids that the agent used to generate its response.

4. Components
Component List
1. Admin UI

Responsibility: Provides a simple and secure web interface for administrators to upload and manage knowledge documents.

Technology: Streamlit, Python.

2. API Gateway

Responsibility: Acts as the single, secure entry point for all frontend requests, routing traffic to the appropriate backend services.

Technology: Amazon API Gateway.

3. Ingestion Pipeline

Responsibility: An event-driven, serverless workflow that processes uploaded documents, constructs the Knowledge HyperGraph, and loads the data into the Knowledge Service.

Technology: AWS Lambda, Python, LangChain.

4. Agent Service

Responsibility: The core "brain" of the application. Receives user queries, manages conversational context, executes retrieval logic, and synthesizes the final answer.

Technology: AWS Lambda, Python, LangChain.

5. Knowledge Service (Vector DB)

Responsibility: Securely stores the indexed Knowledge HyperGraph and provides low-latency vector search capabilities.

Technology: Amazon OpenSearch Service.

5. REST API Spec
openapi: 3.0.0
info:
  title: "Project Inquire API"
  version: "1.0.0"
  description: "API for the Project Inquire knowledge agent, handling document management and user conversations."
servers:
  - url: "/api/v1"
    description: "API Version 1"

paths:
  /documents:
    post:
      summary: "Upload a new document"
      responses:
        '202': { description: "Accepted for processing." }
    get:
      summary: "List all documents"
      responses:
        '200': { description: "A list of documents." }

  /documents/{documentId}:
    delete:
      summary: "Delete a document"
      responses:
        '204': { description: "Document successfully deleted." }

  /threads:
    post:
      summary: "Start a new conversation thread"
      responses:
        '201': { description: "Created." }
    get:
      summary: "Get conversation history"
      responses:
        '200': { description: "A list of conversation threads." }

  /threads/{threadId}/messages:
    post:
      summary: "Post a new message (ask a question)"
      responses:
        '201': { description: "Created. Returns the agent's response." }

6. Database Schema
The following schemas define the structure of the JSON documents that will be stored in our Amazon OpenSearch indices.

documents Index
{
  "mappings": {
    "properties": {
      "document_id": { "type": "keyword" },
      "filename": { "type": "text" },
      "status": { "type": "keyword" },
      "ingestion_date": { "type": "date" }
    }
  }
}

knowledge_graph Index
{
  "mappings": {
    "properties": {
      "chunk_id": { "type": "keyword" },
      "document_id": { "type": "keyword" },
      "content": { "type": "text" },
      "embedding": {
        "type": "knn_vector",
        "dimension": 768
      },
      "entities": { "type": "keyword" },
      "relationships": { "type": "nested" }
    }
  }
}

conversations Index
{
  "mappings": {
    "properties": {
      "thread_id": { "type": "keyword" },
      "user_id": { "type": "keyword" },
      "title": { "type": "text" },
      "messages": {
        "type": "nested"
      }
    }
  }
}

7. Source Tree
project-inquire-monorepo/
├── README.md
├── package.json
│
├── services/
│   ├── ingestion-pipeline/
│   │   ├── src/
│   │   │   ├── handler.py
│   │   │   └── graph_builder.py
│   │   └── requirements.txt
│   │
│   ├── agent-service/
│   │   ├── src/
│   │   │   ├── handler.py
│   │   │   └── retrieval.py
│   │   └── requirements.txt
│   │
│   └── admin-ui/
│       ├── app.py
│       └── requirements.txt
│
└── infrastructure/
    └── template.yaml

8. Infrastructure and Deployment
Infrastructure as Code (IaC)
Tool: AWS Serverless Application Model (SAM)

Location: infrastructure/template.yaml

Approach: The SAM template will define all AWS resources: S3 bucket, Lambda functions, API Gateway, and IAM roles.

Deployment Strategy
Strategy: Continuous Integration / Continuous Deployment (CI/CD).

CI/CD Platform: GitHub Actions.

Environments
Development (dev): Deployed automatically on every merge to main.

Staging (staging): Manually promoted from main for UAT.

Production (prod): Manually promoted from main after staging validation.

Rollback Strategy
Primary Method: Automated rollback via AWS SAM and CloudFormation on any deployment failure.