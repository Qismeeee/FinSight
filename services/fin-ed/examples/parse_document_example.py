"""
Example: Using the unified document parsing system.

This example demonstrates how to parse different document types
with intelligent page classification and OCR.
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.parsing.pipeline import DocumentParser
from app.parsing.models import PageClassification


def example_basic_parsing():
    """Example 1: Basic document parsing"""
    print("\n" + "="*60)
    print("EXAMPLE 1: Basic Document Parsing")
    print("="*60)
    
    # Initialize parser with OCR enabled
    parser = DocumentParser(ocr_enabled=True)
    
    # Parse a document (any format)
    file_path = "path/to/document.pdf"  # Change to your file
    
    try:
        result = parser.parse_document(file_path)
        
        # Access results
        print(f"\n✅ Parsed successfully!")
        print(f"   File type: {result.file_type}")
        print(f"   Total pages: {result.total_pages}")
        print(f"   Processing time: {result.processing_time:.2f}s")
        print(f"   OCR applied to: {result.ocr_pages_count} pages")
        
        # Classification summary
        print(f"\n📊 Page Classifications:")
        for classification, count in result.classification_summary.items():
            print(f"   {classification.value}: {count} pages")
        
        # Access full text
        print(f"\n📄 Full text length: {len(result.full_text)} characters")
        print(f"   First 200 chars: {result.full_text[:200]}...")
        
    except Exception as e:
        print(f"❌ Error: {e}")


def example_parse_and_chunk():
    """Example 2: Parse and create chunks (compatible with ingestion)"""
    print("\n" + "="*60)
    print("EXAMPLE 2: Parse and Chunk")
    print("="*60)
    
    parser = DocumentParser(
        ocr_enabled=True,
        chunk_size=400,
        chunk_overlap=60
    )
    
    file_path = "path/to/document.docx"
    
    try:
        # Parse and chunk
        doc_metadata, chunks = parser.parse_and_chunk(file_path)
        
        print(f"\n✅ Document: {doc_metadata['title']}")
        print(f"   File type: {doc_metadata['file_type']}")
        print(f"   Total pages: {doc_metadata['total_pages']}")
        print(f"   Total chunks: {len(chunks)}")
        
        # Examine first chunk
        if chunks:
            chunk_text, chunk_meta = chunks[0]
            print(f"\n📦 First chunk:")
            print(f"   Index: {chunk_meta['chunk_index']}")
            print(f"   Tokens: {chunk_meta['token_count']}")
            print(f"   Chars: {chunk_meta['char_count']}")
            print(f"   Text preview: {chunk_text[:150]}...")
        
    except Exception as e:
        print(f"❌ Error: {e}")


def example_custom_config():
    """Example 3: Custom classification configuration"""
    print("\n" + "="*60)
    print("EXAMPLE 3: Custom Configuration")
    print("="*60)
    
    from app.parsing.models import PageClassifierConfig
    
    # Custom thresholds
    config = PageClassifierConfig(
        image_coverage_scan_threshold=0.85,  # 85% images = scan
        accent_ratio_min=3.0,                # 3% Vietnamese accents
        dict_hit_ratio_min=20.0,             # 20% dictionary words
        quality_score_good=65.0              # Higher quality threshold
    )
    
    parser = DocumentParser(
        config=config,
        ocr_enabled=True,
        vietnamese_dict_path="data/vietnamese_dict.txt"
    )
    
    print(f"✅ Parser configured with custom thresholds:")
    print(f"   Image coverage threshold: {config.image_coverage_scan_threshold}")
    print(f"   Accent ratio min: {config.accent_ratio_min}%")
    print(f"   Dict hit ratio min: {config.dict_hit_ratio_min}%")


def example_multi_format():
    """Example 4: Parse multiple formats"""
    print("\n" + "="*60)
    print("EXAMPLE 4: Multi-Format Parsing")
    print("="*60)
    
    parser = DocumentParser(ocr_enabled=False)  # Disable OCR for speed
    
    files = [
        ("document.pdf", "pdf"),
        ("report.docx", "docx"),
        ("data.csv", "csv"),
        ("spreadsheet.xlsx", "xlsx"),
        ("notes.txt", "txt")
    ]
    
    print("\n📁 Processing multiple formats:")
    
    for filename, expected_type in files:
        try:
            # Detect file type
            detected = parser._detect_file_type(filename)
            status = "✅" if detected == expected_type else "❌"
            print(f"   {status} {filename}: {detected}")
        except Exception as e:
            print(f"   ❌ {filename}: {e}")


def example_page_details():
    """Example 5: Access per-page details"""
    print("\n" + "="*60)
    print("EXAMPLE 5: Per-Page Analysis")
    print("="*60)
    
    parser = DocumentParser(ocr_enabled=True)
    
    file_path = "path/to/document.pdf"
    
    try:
        result = parser.parse_document(file_path)
        
        print(f"\n📄 Analyzing {len(result.pages)} pages:")
        
        for page in result.pages[:5]:  # First 5 pages
            print(f"\n   Page {page.page_number}:")
            print(f"      Classification: {page.classification.value if page.classification else 'None'}")
            print(f"      Image coverage: {page.image_coverage*100:.1f}%")
            print(f"      Text layer: {'Yes' if page.has_text_layer else 'No'}")
            print(f"      OCR applied: {'Yes' if page.ocr_applied else 'No'}")
            
            if page.ocr_applied and page.ocr_confidence:
                print(f"      OCR confidence: {page.ocr_confidence:.1f}%")
            
            if page.metrics:
                print(f"      Vietnamese quality: {page.metrics.quality_score:.1f}")
        
    except Exception as e:
        print(f"❌ Error: {e}")


def example_vietnamese_quality():
    """Example 6: Analyze Vietnamese text quality"""
    print("\n" + "="*60)
    print("EXAMPLE 6: Vietnamese Text Quality")
    print("="*60)
    
    from app.parsing.vietnamese_quality import (
        compute_vietnamese_metrics,
        eval_text_layer_quality
    )
    
    # Sample Vietnamese text
    texts = [
        ("Good", "Báo cáo tài chính doanh nghiệp năm 2024 cho thấy tăng trưởng tốt."),
        ("Poor", "abc123 xyz random text without vietnamese"),
        ("Mixed", "The company có doanh thu 1,000,000 VND trong quý này.")
    ]
    
    print("\n🔍 Analyzing text quality:")
    
    for label, text in texts:
        metrics = compute_vietnamese_metrics(text)
        _, is_good = eval_text_layer_quality(text)
        
        print(f"\n   {label} text:")
        print(f"      Accent ratio: {metrics.accent_ratio:.1f}%")
        print(f"      Dict hits: {metrics.dict_hit_ratio:.1f}%")
        print(f"      Weird chars: {metrics.weird_ratio:.1f}%")
        print(f"      Quality score: {metrics.quality_score:.1f}")
        print(f"      Assessment: {'GOOD ✅' if is_good else 'POOR ❌'}")


def example_celery_integration():
    """Example 7: Using with Celery tasks"""
    print("\n" + "="*60)
    print("EXAMPLE 7: Celery Integration")
    print("="*60)
    
    print("""
    # Import the updated task
    from app.core.tasks.ingestion import ingest_single_pdf
    
    # Ingest any document type (not just PDF anymore)
    result = ingest_single_pdf.delay("document.pdf")
    result = ingest_single_pdf.delay("report.docx")
    result = ingest_single_pdf.delay("data.xlsx")
    
    # Wait for result
    task_result = result.get(timeout=300)
    
    print(f"Status: {task_result['status']}")
    print(f"Document ID: {task_result['document_id']}")
    print(f"Chunks inserted: {task_result['chunks_inserted']}")
    print(f"OCR pages: {task_result.get('ocr_pages', 0)}")
    
    # Batch processing
    from app.core.tasks.ingestion import ingest_pdfs
    
    result = ingest_pdfs.delay([
        "file1.pdf",
        "file2.docx",
        "file3.xlsx"
    ])
    
    batch_result = result.get(timeout=600)
    print(f"Successful: {batch_result['successful_files']}")
    print(f"Failed: {batch_result['failed_files']}")
    """)


def main():
    """Run all examples"""
    print("\n" + "="*60)
    print("DOCUMENT PARSING SYSTEM - EXAMPLES")
    print("="*60)
    print("\nThese examples demonstrate the unified document parsing system.")
    print("Update file paths to your actual documents to run examples.")
    
    # Run examples
    example_basic_parsing()
    example_parse_and_chunk()
    example_custom_config()
    example_multi_format()
    example_page_details()
    example_vietnamese_quality()
    example_celery_integration()
    
    print("\n" + "="*60)
    print("EXAMPLES COMPLETE")
    print("="*60)
    print("\nFor more information, see:")
    print("  - PARSING_QUICK_REFERENCE.md")
    print("  - DOCUMENT_PARSING_IMPLEMENTATION.md")
    print("  - DOCUMENT_PARSING_COMPLETE.md")
    print()


if __name__ == "__main__":
    main()
