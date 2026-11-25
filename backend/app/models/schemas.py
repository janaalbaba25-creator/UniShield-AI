from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, HttpUrl

Severity = Literal['Critical', 'High', 'Medium', 'Low', 'Informational']

class ScanRequest(BaseModel):
    target: HttpUrl
    authorization_confirmed: bool = False

class LocalTestScanRequest(BaseModel):
    scenario: Literal['https_tls', 'headers', 'headers_missing', 'cookies_missing', 'cookies_secure', 'redirect_to_https', 'redirect_loop']

class LocalTestTargetScanRequest(BaseModel):
    target: str = Field(min_length=1, max_length=2048)

class Finding(BaseModel):
    id: str
    title: str
    category: str
    description: str
    evidence: str
    severity: Severity
    why: str
    remediation: str
    confidence: str

class ScanResponse(BaseModel):
    id: str
    target: str
    score: int
    status: str
    createdAt: datetime
    findings: list[Finding] = Field(default_factory=list)
    assessmentType: Literal['public', 'local-fixture', 'local-test-target'] = 'public'
