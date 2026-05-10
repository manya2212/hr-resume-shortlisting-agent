import os
import fitz  # PyMuPDF — faster and more accurate than pdfplumber for most resumes
from docx import Document
from pathlib import Path

def load_resume_text(file_path: str) -> str:
    """
    Reads a PDF or DOCX resume and returns its raw text.
    We deliberately keep this separate from LangChain's loaders
    so we can mask PII before sending to the cloud LLM.
    """
    path = Path(file_path)
    extension = path.suffix.lower()

    if extension == ".pdf":
        return _load_pdf(file_path)
    elif extension in [".docx", ".doc"]:
        return _load_docx(file_path)
    else:
        raise ValueError(f"Unsupported file format: {extension}. Use PDF or DOCX.")

def _load_pdf(file_path: str) -> str:
    """
    Uses PyMuPDF (fitz) to extract text from each page.
    PyMuPDF handles scanned PDFs better than pdfplumber for structured resumes.
    """
    doc = fitz.open(file_path)
    full_text = ""
    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        full_text += page.get_text("text")  # "text" mode preserves whitespace structure
    doc.close()
    return full_text.strip()

def _load_docx(file_path: str) -> str:
    """
    Uses python-docx to extract paragraphs from a Word document.
    """
    doc = Document(file_path)
    # Join paragraphs with newlines; skip truly empty lines
    full_text = "\n".join(
        para.text for para in doc.paragraphs if para.text.strip()
    )
    return full_text.strip()

def load_all_resumes(folder_path: str) -> dict[str, str]:
    """
    Scans a directory and returns {filename: text} for all resumes found.
    This is what main.py calls — it batches all resumes at once.
    """
    resumes = {}
    supported = {".pdf", ".docx", ".doc"}
    
    for file in Path(folder_path).iterdir():
        if file.suffix.lower() in supported:
            print(f"  📄 Loading: {file.name}")
            resumes[file.name] = load_resume_text(str(file))
    
    return resumes