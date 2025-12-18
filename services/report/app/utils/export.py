import io
import csv
import json
from typing import List, Dict, Any, Optional
from datetime import datetime
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
import pandas as pd

from app.schemas.report import ExportFormat


class ReportExporter:
    """Service for exporting reports in various formats"""
    
    def __init__(self):
        pass
    
    def export_report(
        self,
        report_data: List[Dict[str, Any]],
        format: ExportFormat,
        report_title: str = "Financial Report",
        metadata: Optional[Dict[str, Any]] = None
    ) -> StreamingResponse:
        """Export report data in specified format"""
        
        if format == ExportFormat.CSV:
            return self._export_csv(report_data, report_title)
        elif format == ExportFormat.JSON:
            return self._export_json(report_data, report_title, metadata)
        elif format == ExportFormat.XLSX:
            return self._export_xlsx(report_data, report_title, metadata)
        elif format == ExportFormat.PDF:
            return self._export_pdf(report_data, report_title, metadata)
        else:
            raise HTTPException(status_code=400, detail="Unsupported export format")
    
    def _export_csv(
        self, 
        data: List[Dict[str, Any]], 
        title: str
    ) -> StreamingResponse:
        """Export data as CSV"""
        
        if not data:
            # Return empty CSV with headers
            output = io.StringIO()
            output.write("No data available\n")
            output.seek(0)
            
            return StreamingResponse(
                io.BytesIO(output.getvalue().encode('utf-8')),
                media_type="text/csv",
                headers={"Content-Disposition": f"attachment; filename={title.replace(' ', '_')}.csv"}
            )
        
        # Create CSV content
        output = io.StringIO()
        fieldnames = list(data[0].keys())
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        
        writer.writeheader()
        for row in data:
            # Convert any non-string values to strings
            clean_row = {}
            for key, value in row.items():
                if isinstance(value, (int, float)):
                    clean_row[key] = value
                elif isinstance(value, datetime):
                    clean_row[key] = value.isoformat()
                else:
                    clean_row[key] = str(value) if value is not None else ""
            writer.writerow(clean_row)
        
        output.seek(0)
        
        return StreamingResponse(
            io.BytesIO(output.getvalue().encode('utf-8')),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={title.replace(' ', '_')}.csv"}
        )
    
    def _export_json(
        self, 
        data: List[Dict[str, Any]], 
        title: str, 
        metadata: Optional[Dict[str, Any]] = None
    ) -> StreamingResponse:
        """Export data as JSON"""
        
        # Prepare JSON structure
        export_data = {
            "report_title": title,
            "generated_at": datetime.utcnow().isoformat(),
            "metadata": metadata or {},
            "data": data,
            "row_count": len(data)
        }
        
        # Convert to JSON string
        json_str = json.dumps(export_data, indent=2, default=str)
        
        return StreamingResponse(
            io.BytesIO(json_str.encode('utf-8')),
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename={title.replace(' ', '_')}.json"}
        )
    
    def _export_xlsx(
        self, 
        data: List[Dict[str, Any]], 
        title: str, 
        metadata: Optional[Dict[str, Any]] = None
    ) -> StreamingResponse:
        """Export data as Excel file"""
        
        try:
            # Create Excel file in memory
            output = io.BytesIO()
            
            # Convert data to DataFrame
            if data:
                df = pd.DataFrame(data)
                
                # Create Excel writer
                with pd.ExcelWriter(output, engine='openpyxl') as writer:
                    # Write main data
                    df.to_excel(writer, sheet_name='Data', index=False)
                    
                    # Write metadata if available
                    if metadata:
                        metadata_df = pd.DataFrame([metadata])
                        metadata_df.to_excel(writer, sheet_name='Metadata', index=False)
            else:
                # Create empty Excel file
                with pd.ExcelWriter(output, engine='openpyxl') as writer:
                    empty_df = pd.DataFrame({"Message": ["No data available"]})
                    empty_df.to_excel(writer, sheet_name='Data', index=False)
            
            output.seek(0)
            
            return StreamingResponse(
                io.BytesIO(output.getvalue()),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f"attachment; filename={title.replace(' ', '_')}.xlsx"}
            )
            
        except ImportError:
            # Fallback to CSV if pandas/openpyxl not available
            raise HTTPException(
                status_code=500, 
                detail="Excel export not available. Please use CSV format."
            )
    
    def _export_pdf(
        self, 
        data: List[Dict[str, Any]], 
        title: str, 
        metadata: Optional[Dict[str, Any]] = None
    ) -> StreamingResponse:
        """Export data as PDF"""
        
        try:
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib import colors
            from reportlab.lib.units import inch
            
            # Create PDF in memory
            output = io.BytesIO()
            doc = SimpleDocTemplate(output, pagesize=A4)
            styles = getSampleStyleSheet()
            
            # Content elements
            elements = []
            
            # Title
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=18,
                spaceAfter=30,
                textColor=colors.darkblue
            )
            elements.append(Paragraph(title, title_style))
            
            # Generated date
            date_text = f"Generated on: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC"
            elements.append(Paragraph(date_text, styles['Normal']))
            elements.append(Spacer(1, 20))
            
            # Metadata section
            if metadata:
                elements.append(Paragraph("Report Summary", styles['Heading2']))
                for key, value in metadata.items():
                    if key != 'data':  # Skip data field
                        elements.append(Paragraph(f"{key}: {value}", styles['Normal']))
                elements.append(Spacer(1, 20))
            
            # Data table
            if data:
                elements.append(Paragraph("Data", styles['Heading2']))
                
                # Prepare table data
                headers = list(data[0].keys())
                table_data = [headers]
                
                for row in data[:50]:  # Limit to first 50 rows for PDF
                    row_data = []
                    for header in headers:
                        value = row.get(header, "")
                        if isinstance(value, (int, float)):
                            row_data.append(str(value))
                        elif isinstance(value, datetime):
                            row_data.append(value.strftime('%Y-%m-%d'))
                        else:
                            row_data.append(str(value)[:50])  # Truncate long strings
                    table_data.append(row_data)
                
                # Create table
                table = Table(table_data)
                table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                    ('FONTSIZE', (0, 1), (-1, -1), 8),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black)
                ]))
                
                elements.append(table)
                
                if len(data) > 50:
                    elements.append(Spacer(1, 20))
                    elements.append(Paragraph(
                        f"Note: Only first 50 rows shown. Total rows: {len(data)}", 
                        styles['Italic']
                    ))
            else:
                elements.append(Paragraph("No data available", styles['Normal']))
            
            # Build PDF
            doc.build(elements)
            output.seek(0)
            
            return StreamingResponse(
                io.BytesIO(output.getvalue()),
                media_type="application/pdf",
                headers={"Content-Disposition": f"attachment; filename={title.replace(' ', '_')}.pdf"}
            )
            
        except ImportError:
            raise HTTPException(
                status_code=500,
                detail="PDF export not available. Please install reportlab or use another format."
            )