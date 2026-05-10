# Pre-Implementation Analysis

## Current Architecture (Understood)

### Pipeline 1: SOP Checker (`/api/audit`)
OCR → Structure → SOP Engine → AI Pass → Score → Report

### Pipeline 2: Samiksha Judgment Analysis (`/api/samiksha`)
OCR → (Metadata + Reasoning + Failure Match + Draft Mail)

### Key Files and Their Roles
| File | Role |
|------|------|
| `ocr.py` | PyMuPDF > Sarvam OCR fallback, basic cleanup |
| `structure.py` | LLM-based metadata/section extraction |
| `sop_engine.py` | Rule-based matching against 42 SOP checks |
| `ai_pass.py` | AI verification for CANNOT_VERIFY checks |
| `samiksha.py` | Judgment analysis with phrase matching |
| `report.py` | Scoring, risk calc |
| `graph.py` | LangGraph orchestration |

## Diagnosed Failure Points

### 1. No Image Preprocessing Before OCR
- **Root Cause**: Raw PDF sent directly to Sarvam OCR
- **Impact**: Scanned/handwritten Hindi PDFs lose clarity
- **Fix**: Add `preprocess.py` with deskew, contrast, binarization

### 2. Weak OCR Confidence Heuristic
- **Root Cause**: `min(1.0, len(text)/2000.0)` as confidence
- **Impact**: Cannot distinguish good vs corrupted output
- **Fix**: Page-level quality metrics + character-level confidence

### 3. Minimal OCR Correction Map
- **Root Cause**: Only 8 correction pairs
- **Impact**: Devanagari matra errors, common OCR corruptions uncorrected
- **Fix**: Expanded 50+ correction map

### 4. Judgment Failure Matching Too Brittle
- **Root Cause**: Substring phrase matching in `classify_failures()`
- **Impact**: Court implies failure indirectly → missed detection
- **Fix**: AI-assisted failure classification with context windows

### 5. No Document Chunking
- **Root Cause**: `MAX_TEXT_FOR_AI=6000` char truncation
- **Impact**: Long judgments lose reasoning in truncation
- **Fix**: Sliding window chunking with overlap

### 6. No PDF Report Generation
- **Root Cause**: JSON output only
- **Impact**: No downloadable Hindi PDF report
- **Fix**: `report_generator.py` with fpdf2 Unicode support

### 7. Missing Handwritten Content Handling
- **Root Cause**: No handwritten text detection
- **Impact**: Handwritten notes treated as low-quality OCR
- **Fix**: Flag handwritten sections, use AI to recover

## Change Plan Summary
- **NEW**: `preprocess.py` - Image preprocessing pipeline
- **NEW**: `judgment_analyzer.py` - Chunked AI judgment analysis with SOP mapping
- **NEW**: `report_generator.py` - Hindi PDF report generation
- **MODIFIED**: `ocr.py` - Enhanced OCR pipeline with preproc hook
- **MODIFIED**: `samiksha.py` - Use judgment_analyzer instead of phrase match
- **MODIFIED**: `config.py` - New constants
- **MODIFIED**: `models.py` - Enhanced models for confidence/analysis
- **MODIFIED**: `graph.py` - Judgment analysis integration
- **MODIFIED**: `main.py` - PDF download endpoint
- **MODIFIED**: `requirements.txt` - Add fpdf2