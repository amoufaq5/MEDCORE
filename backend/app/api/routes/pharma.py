"""Pharma QA endpoints — document upload and GMP compliance analysis."""

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel

from backend.app.api.middleware.auth import get_current_user
from backend.app.data.database import get_mongo_db
from backend.app.data.models.patient import User
from backend.app.modules.pharma_qa import analyze_gmp_document

router = APIRouter(prefix="/v1/pharma", tags=["pharma"])


# ── Schemas ────────────────────────────────────────────────────────────────


class AnalysisResponse(BaseModel):
    analysis_id: str
    status: str
    compliance_score: float | None = None
    findings: list[dict[str, Any]] = []
    critical_count: int = 0
    major_count: int = 0
    minor_count: int = 0


class AnalysisSummary(BaseModel):
    analysis_id: str
    filename: str
    document_type: str
    status: str
    compliance_score: float | None = None
    created_at: str


# ── Routes ─────────────────────────────────────────────────────────────────


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_document(
    file: UploadFile = File(...),
    document_type: str = Form(...),
    facility_name: str = Form(None),
    facility_location: str = Form(None),
    user: User = Depends(get_current_user),
):
    """Upload and analyze a GMP document for compliance."""
    if file.content_type not in (
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only PDF and DOCX files are supported")

    # Read file content
    content = await file.read()
    if len(content) > 50 * 1024 * 1024:  # 50MB limit
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File too large (max 50MB)")

    # Extract text
    extracted_text = _extract_text(content, file.content_type)

    # Run analysis
    analysis_id = str(uuid.uuid4())
    analysis_result = analyze_gmp_document(extracted_text, document_type)

    # Save to MongoDB
    db = get_mongo_db()
    doc = {
        "document_id": analysis_id,
        "user_id": user.id,
        "filename": file.filename,
        "document_type": document_type,
        "facility_name": facility_name,
        "facility_location": facility_location,
        "file_size_bytes": len(content),
        "extracted_text": extracted_text[:10000],  # Store first 10k chars
        "analysis_result": analysis_result,
        "compliance_score": analysis_result.get("compliance_score"),
        "findings": analysis_result.get("findings", []),
        "status": "completed",
        "created_at": datetime.utcnow(),
        "completed_at": datetime.utcnow(),
    }
    await db.pharma_documents.insert_one(doc)

    findings = analysis_result.get("findings", [])
    return AnalysisResponse(
        analysis_id=analysis_id,
        status="completed",
        compliance_score=analysis_result.get("compliance_score"),
        findings=findings,
        critical_count=sum(1 for f in findings if f.get("severity") == "critical"),
        major_count=sum(1 for f in findings if f.get("severity") == "major"),
        minor_count=sum(1 for f in findings if f.get("severity") == "minor"),
    )


@router.get("/analyses", response_model=list[AnalysisSummary])
async def list_analyses(user: User = Depends(get_current_user)):
    """List all analyses for authenticated user."""
    db = get_mongo_db()
    cursor = db.pharma_documents.find(
        {"user_id": user.id},
        {"document_id": 1, "filename": 1, "document_type": 1, "status": 1, "compliance_score": 1, "created_at": 1},
    ).sort("created_at", -1)

    results = []
    async for doc in cursor:
        results.append(
            AnalysisSummary(
                analysis_id=doc["document_id"],
                filename=doc.get("filename", ""),
                document_type=doc.get("document_type", ""),
                status=doc.get("status", ""),
                compliance_score=doc.get("compliance_score"),
                created_at=doc.get("created_at", datetime.utcnow()).isoformat(),
            )
        )
    return results


@router.get("/analyses/{analysis_id}")
async def get_analysis(analysis_id: str, user: User = Depends(get_current_user)):
    """Get specific analysis details."""
    db = get_mongo_db()
    doc = await db.pharma_documents.find_one({"document_id": analysis_id, "user_id": user.id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")

    doc.pop("_id", None)
    doc.pop("extracted_text", None)  # Don't return full text
    return doc


@router.get("/analyses/{analysis_id}/report")
async def download_report(analysis_id: str, user: User = Depends(get_current_user)):
    """Download formatted analysis report."""
    db = get_mongo_db()
    doc = await db.pharma_documents.find_one({"document_id": analysis_id, "user_id": user.id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")

    # Generate a simple text report (PDF generation would require reportlab in production)
    report = _generate_text_report(doc)
    from fastapi.responses import PlainTextResponse

    return PlainTextResponse(content=report, media_type="text/plain", headers={"Content-Disposition": f"attachment; filename=report-{analysis_id}.txt"})


# ── Helpers ────────────────────────────────────────────────────────────────


def _extract_text(content: bytes, content_type: str) -> str:
    """Extract text from PDF or DOCX file."""
    if content_type == "application/pdf":
        try:
            from PyPDF2 import PdfReader
            import io

            reader = PdfReader(io.BytesIO(content))
            text_parts = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
            return "\n".join(text_parts)
        except Exception as e:
            return f"[PDF extraction error: {e}]"
    elif "wordprocessingml" in content_type:
        try:
            from docx import Document
            import io

            doc = Document(io.BytesIO(content))
            return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        except Exception as e:
            return f"[DOCX extraction error: {e}]"
    return ""


def _generate_text_report(doc: dict) -> str:
    """Generate a plain text compliance report."""
    lines = [
        "=" * 60,
        "MedCore AI — GMP Compliance Analysis Report",
        "=" * 60,
        f"Analysis ID: {doc.get('document_id')}",
        f"Document: {doc.get('filename')}",
        f"Type: {doc.get('document_type')}",
        f"Facility: {doc.get('facility_name', 'N/A')}",
        f"Date: {doc.get('created_at', '')}",
        "",
        f"COMPLIANCE SCORE: {doc.get('compliance_score', 'N/A')}%",
        "",
        "-" * 60,
        "FINDINGS:",
        "-" * 60,
    ]

    for i, finding in enumerate(doc.get("findings", []), 1):
        lines.extend([
            f"\n{i}. [{finding.get('severity', 'info').upper()}] {finding.get('title', 'Finding')}",
            f"   Regulation: {finding.get('regulation', 'N/A')}",
            f"   Description: {finding.get('description', 'N/A')}",
            f"   Corrective Action: {finding.get('corrective_action', 'N/A')}",
        ])

    lines.extend(["", "=" * 60, "End of Report", "=" * 60])
    return "\n".join(lines)
