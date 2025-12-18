from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any, Union
from datetime import datetime, date
from enum import Enum
import uuid


class GroupingPreference(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"


class ChartType(str, Enum):
    BAR = "bar"
    LINE = "line"
    PIE = "pie"
    SCATTER = "scatter"
    AREA = "area"
    HISTOGRAM = "histogram"


class AxisType(str, Enum):
    CATEGORICAL = "categorical"
    NUMERICAL = "numerical"
    TEMPORAL = "temporal"


class Aggregation(str, Enum):
    SUM = "sum"
    AVG = "avg"
    COUNT = "count"
    MAX = "max"
    MIN = "min"


class ReportType(str, Enum):
    SPENDING_ANALYSIS = "spending_analysis"
    GOAL_PROGRESS = "goal_progress"
    BUDGET_SUMMARY = "budget_summary"
    INVESTMENT_REVIEW = "investment_review"
    CUSTOM = "custom"


class ExportFormat(str, Enum):
    PDF = "pdf"
    CSV = "csv"
    JSON = "json"
    XLSX = "xlsx"


class ColorScheme(str, Enum):
    DEFAULT = "default"
    COLORBLIND_FRIENDLY = "colorblind_friendly"
    MONOCHROME = "monochrome"
    CUSTOM = "custom"


# Request schemas
class NL2SQLRequest(BaseModel):
    query: str = Field(..., min_length=5, max_length=500, description="Natural language query")
    time_range: Optional[Dict[str, Any]] = None
    context: Optional[Dict[str, Any]] = None

    @validator('context')
    def validate_context(cls, v):
        if v is None:
            return v
        # Validate context structure
        allowed_keys = {'preferred_currency', 'grouping_preference'}
        if not all(key in allowed_keys for key in v.keys()):
            raise ValueError("Invalid context keys")
        return v


class ExecuteQueryRequest(BaseModel):
    execution_token: str = Field(..., description="Token from NL2SQL response")
    confirmed: bool = Field(..., description="User confirmation to execute the query")
    report_title: Optional[str] = Field(None, max_length=200, description="Custom title for the report")
    include_chart: bool = Field(True, description="Include chart in report")
    chart_customization: Optional['ChartCustomization'] = None


class TemplateParameters(BaseModel):
    """Dynamic parameters based on template requirements"""
    class Config:
        extra = "allow"  # Allow additional fields


# Response schemas
class ChartAxis(BaseModel):
    field: str
    label: str
    type: AxisType


class ChartSeries(BaseModel):
    field: str
    label: str
    color: Optional[str] = None


class ChartSpecification(BaseModel):
    type: ChartType
    title: Optional[str] = None
    x_axis: Optional[ChartAxis] = None
    y_axis: Optional[ChartAxis] = None
    series: Optional[List[ChartSeries]] = None
    aggregation: Optional[Aggregation] = None


class ChartCustomization(BaseModel):
    chart_type: Optional[ChartType] = None
    title: Optional[str] = None
    color_scheme: Optional[ColorScheme] = ColorScheme.DEFAULT
    custom_colors: Optional[List[str]] = None

    @validator('custom_colors')
    def validate_colors(cls, v):
        if v is None:
            return v
        # Validate hex color format
        import re
        hex_pattern = re.compile(r'^#[A-Fa-f0-9]{6}$')
        for color in v:
            if not hex_pattern.match(color):
                raise ValueError(f"Invalid hex color format: {color}")
        return v


class SecurityAnalysis(BaseModel):
    is_safe: bool
    constraints_applied: List[str] = []
    warnings: List[str] = []


class NL2SQLResponse(BaseModel):
    interpreted_query: str
    sql_query: str
    preview_data: List[Dict[str, Any]]
    estimated_rows: int
    chart_recommendation: Optional[ChartSpecification] = None
    security_analysis: SecurityAnalysis
    execution_token: str


class DataTimeframe(BaseModel):
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class ReportSummary(BaseModel):
    total_rows: int
    key_insights: List[str] = []
    data_timeframe: Optional[DataTimeframe] = None


class ReportResponse(BaseModel):
    report_id: str
    title: str
    data: List[Dict[str, Any]]
    summary: Optional[ReportSummary] = None
    chart: Optional[ChartSpecification] = None
    generated_at: datetime
    expires_at: Optional[datetime] = None


class ReportSummaryItem(BaseModel):
    id: str
    title: str
    report_type: ReportType
    generated_at: datetime
    data_timeframe: Optional[DataTimeframe] = None
    row_count: int


class ReportListResponse(BaseModel):
    reports: List[ReportSummaryItem]
    total: int
    has_more: bool


class ReportDetail(BaseModel):
    id: str
    title: str
    report_type: ReportType
    generated_at: datetime
    data_timeframe: Optional[DataTimeframe] = None
    row_count: int
    data: List[Dict[str, Any]]
    summary: Optional[ReportSummary] = None
    chart: Optional[ChartSpecification] = None
    sql_query: str


class TemplateParameter(BaseModel):
    name: str
    type: str
    required: bool
    default_value: Optional[str] = None


class ReportTemplate(BaseModel):
    id: str
    name: str
    description: str
    category: str
    parameters: List[TemplateParameter]


class ErrorResponse(BaseModel):
    error: str
    message: str
    details: Optional[Dict[str, Any]] = None
    query_issues: Optional[List[Dict[str, Any]]] = None


# Update forward references
ExecuteQueryRequest.model_rebuild()
ChartCustomization.model_rebuild()