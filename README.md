# DocFlow

**Confidence-Routed Invoice & Receipt Extraction with Human-in-the-Loop Review**

## Overview

DocFlow is an intelligent document extraction system designed to process scanned invoices and receipts and convert them into structured, validated data.

It combines Optical Character Recognition (OCR), rule-based information extraction, financial validation and confidence-aware routing to identify unreliable results and support human review.

## Core Objectives

- Extract structured information from invoices and receipts.
- Preserve OCR evidence and extraction provenance.
- Validate extracted fields and financial consistency.
- Evaluate field-level extraction accuracy.
- Estimate and calibrate extraction confidence.
- Route uncertain or invalid results for human review.
- Build a foundation for learning from reviewer corrections.

## Implemented Features

- **Document Processing:** Image and single-page PDF loading.
- **Image Preprocessing:** OpenCV-based grayscale conversion, denoising and thresholding.
- **OCR Engine:** Tesseract-based text extraction with word-level confidence and coordinates.
- **Information Extraction:** Rule-based invoice header and line-item extraction.
- **Evidence Preservation:** Extracted values retain supporting OCR evidence and provenance.
- **Structured Data Models:** Pydantic-based models with field status and metadata.
- **Validation Engine:** Implemented validation rules V1, V3, V4, V5, V6, V9, V11 and V13.
- **Financial Validation:** Checks for invalid quantities and negative line-item amounts.
- **Document Routing:** Supports AUTO_ACCEPT, HUMAN_REVIEW and ESCALATE decisions based on validation outcomes and confidence availability.
- **Automated Testing:** Pytest-based unit and regression tests.

## Current Processing Pipeline

1. Document ingestion.
2. Image preprocessing.
3. OCR text extraction.
4. Invoice information extraction.
5. Structured data validation.
6. Confidence-based routing.
7. Human review when required.

## Technology Stack

| Category             | Technologies 

| Programming Language | Python 
| Image Processing     | OpenCV, NumPy 
| OCR                  | Tesseract      
| PDF Processing       | PyMuPDF 
| Data Validation      | Pydantic 
| Testing              | Pytest 
| Development          | VS Code, Git, GitHub 

## Project Status

**Current Stage: Core Extraction and Validation Development**

Completed:
- Environment and project setup.
- OCR and image preprocessing.
- Rule-based invoice extraction.
- Structured data models.
- Validation rules V1, V3, V4, V5, V6, V9, V11 and V13.
- Initial document routing and processing pipeline.
- Automated unit and regression tests.

In Progress / Planned:
- Currency-aware financial validation.
- V7: Line-item quantity × unit-price consistency.
- V8: Line-item sum and subtotal consistency.
- Improved confidence estimation and calibration.
- Human-in-the-loop review interface.
- Reviewer correction and feedback workflow.
- API development and deployment.
- ML-based extraction and reproducible model evaluation.

## Project Constraints

- **Budget:** Strictly $0.
- **Development Approach:** Free tools and open-source technologies.
- **Environment:** Local development and free cloud resources where required.

## Project Vision

DocFlow aims to evolve into a reliable document intelligence platform that combines OCR, machine learning, financial validation and human feedback to produce accurate and explainable invoice and receipt extraction results.
