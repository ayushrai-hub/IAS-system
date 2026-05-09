# Intelligent Audit System (IAS)

An AI-powered audit system for Indian court judgments and police case files, designed to identify compliance gaps and potential acquittal risks.

## Features

- **OCR Processing**: Extracts text from PDF documents using PyMuPDF and Mistral AI OCR
- **Judgment Analysis**: Analyzes court judgments for legal compliance and potential issues
- **SOP Compliance**: Checks against Standard Operating Procedures for police investigations
- **AI-Powered Insights**: Uses DeepSeek AI for intelligent analysis and recommendations
- **Bilingual Support**: Hindi and English language support
- **Audit Trail**: Complete audit history with folder-based storage

## Project Structure

```
IAS system/
├── main.py              # FastAPI application and API endpoints
├── ocr.py               # OCR processing with PyMuPDF and Mistral AI
├── samiksha.py          # Judgment analysis and failure detection
├── ai_pass.py           # AI-powered analysis pipeline
├── graph.py             # LangGraph workflow orchestration
├── report.py            # Report generation and scoring
├── db.py                # Database operations and logging
├── models.py            # SQLAlchemy ORM models
├── config.py            # Configuration and API keys
├── structure.py         # SOP data structures
├── sop_engine.py        # SOP matching engine
├── frontend/
│   └── index.html       # Web interface
├── sop_db/
│   └── sop_checks.json  # SOP checks database
├── storage/             # Runtime storage (gitignored)
│   ├── audits/
│   ├── uploads/
│   ├── ocr_raw/
│   ├── ocr_clean/
│   ├── ai_analysis/
│   ├── sop_matches/
│   └── reports/
└── .env                 # Environment variables (gitignored)
```

## Setup Instructions

### Prerequisites

- Python 3.12+
- SQLite3
- API Keys (DeepSeek, Mistral)

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd IAS system
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your API keys
```

5. Initialize the database:
```bash
python -c "from db import init_db; init_db()"
```

### Running the Application

Start the FastAPI server:
```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Access the web interface at: `http://127.0.0.1:8000`

## API Endpoints

- `POST /api/audit` - Upload and audit a PDF file
- `POST /api/samiksha` - Analyze a court judgment
- `GET /api/cases` - List audit cases
- `GET /api/cases/{id}` - Get case details
- `GET /api/samiksha` - List samiksha reports
- `GET /api/health` - Health check

## Configuration

Required environment variables in `.env`:
- `DEEPSEEK_API_KEY` - DeepSeek AI API key
- `DEEPSEEK_BASE_URL` - DeepSeek API base URL
- `DEEPSEEK_MODEL` - DeepSeek model name
- `MISTRAL_API_KEY` - Mistral AI API key
- `MISTRAL_OCR_MODEL` - Mistral OCR model name

## Safety & Security

- **API Keys**: Stored in `.env` file (never commit to git)
- **User Data**: Stored in `storage/` directory (gitignored)
- **Database**: SQLite database file (gitignored)
- **Logs**: Application logs stored separately (gitignored)

## OCR Quality Handling

The system uses intelligent OCR quality detection:
- **Good**: Reliable extraction
- **Moderate**: Partial OCR, analysis continues
- **Poor**: Limited confidence, partial analysis generated
- **Critical**: Fallback to alternative OCR method

Low-quality OCR does not fail the analysis - it generates a warning and continues with partial results.

## License

Proprietary - MP Police

## Support

For issues and support, contact the development team.
