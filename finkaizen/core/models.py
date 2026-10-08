"""Relational schema. `application_id` (e.g. FKZ-APP-2026-001234) is the business key that ties the journey together."""
from datetime import date, datetime
from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


def now():
    return datetime.utcnow()


# ---------- identity & access ----------
class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    label: Mapped[str] = mapped_column(String(60))


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    full_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(30), index=True)  # roles.code
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(30), unique=True, index=True)  # FKZ-CUST-000123
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(120))
    mobile: Mapped[str] = mapped_column(String(15))
    pan: Mapped[str] = mapped_column(String(10), index=True)
    dob: Mapped[date] = mapped_column(Date)
    annual_income: Mapped[float] = mapped_column(Float)
    income_range: Mapped[str] = mapped_column(String(30))
    employment_type: Mapped[str] = mapped_column(String(30))
    profession: Mapped[str] = mapped_column(String(80))
    mobile_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Application(Base):
    __tablename__ = "applications"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), unique=True, index=True)  # FKZ-APP-2026-001234
    customer_pk: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    stage: Mapped[str] = mapped_column(String(40), default="ACCOUNT_CREATED")
    status: Mapped[str] = mapped_column(String(30), default="IN_PROGRESS")  # IN_PROGRESS/SUBMITTED/APPROVED/MANUAL_REVIEW/REJECTED/DISBURSED
    product_id: Mapped[int | None] = mapped_column(ForeignKey("loan_products.id"))
    requested_amount: Mapped[float | None] = mapped_column(Float)
    requested_tenure: Mapped[int | None] = mapped_column(Integer)
    purpose: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)
    customer: Mapped[Customer] = relationship()


# ---------- verification & consent ----------
class OtpVerification(Base):
    __tablename__ = "otp_verifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    channel: Mapped[str] = mapped_column(String(10))  # MOBILE / EMAIL
    target: Mapped[str] = mapped_column(String(120))
    otp_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Consent(Base):
    __tablename__ = "consents"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    consent_status: Mapped[str] = mapped_column(String(15))  # GIVEN / REVOKED
    consent_timestamp: Mapped[datetime] = mapped_column(DateTime, default=now)
    consent_version: Mapped[str] = mapped_column(String(20))
    scopes: Mapped[list] = mapped_column(JSON)
    ip_address: Mapped[str | None] = mapped_column(String(45))


# ---------- credit bureau ----------
class BureauReport(Base):
    __tablename__ = "bureau_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    provider: Mapped[str] = mapped_column(String(40), default="MOCK_BUREAU")
    credit_score: Mapped[int] = mapped_column(Integer)
    active_loans: Mapped[int] = mapped_column(Integer)
    total_outstanding: Mapped[float] = mapped_column(Float)
    repayment_history_pct: Mapped[float] = mapped_column(Float)
    dpd: Mapped[int] = mapped_column(Integer)
    credit_utilization_pct: Mapped[float] = mapped_column(Float)
    recent_enquiries: Mapped[int] = mapped_column(Integer)
    write_offs: Mapped[int] = mapped_column(Integer, default=0)
    settlements: Mapped[int] = mapped_column(Integer, default=0)
    overdue_amount: Mapped[float] = mapped_column(Float, default=0)
    monthly_obligation: Mapped[float] = mapped_column(Float, default=0)
    credit_history_years: Mapped[float] = mapped_column(Float, default=0)
    raw_response: Mapped[dict] = mapped_column(JSON)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class CreditScore(Base):
    """Output of the bureau scorecard service (risk score: higher = riskier)."""
    __tablename__ = "credit_scores"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    model_name: Mapped[str] = mapped_column(String(60))
    bureau_score: Mapped[int] = mapped_column(Integer)
    risk_score: Mapped[float] = mapped_column(Float)
    risk_category: Mapped[str] = mapped_column(String(10))
    breakdown: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


# ---------- banking ----------
class BankAccount(Base):
    __tablename__ = "bank_accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    bank_name: Mapped[str] = mapped_column(String(40))
    account_number_masked: Mapped[str] = mapped_column(String(20))
    ifsc: Mapped[str] = mapped_column(String(15))
    holder_name: Mapped[str] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(20))  # ACCOUNT_AGGREGATOR / MANUAL_UPLOAD


class BankStatement(Base):
    __tablename__ = "bank_statements"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    bank_account_id: Mapped[int] = mapped_column(ForeignKey("bank_accounts.id"))
    source: Mapped[str] = mapped_column(String(20))  # ACCOUNT_AGGREGATOR / PDF / CSV
    file_name: Mapped[str | None] = mapped_column(String(200))
    period_from: Mapped[date | None] = mapped_column(Date)
    period_to: Mapped[date | None] = mapped_column(Date)
    transaction_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Transaction(Base):
    """COMMON TRANSACTION FORMAT — identical regardless of AA / PDF / CSV origin."""
    __tablename__ = "transactions"
    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[str] = mapped_column(String(40), index=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    statement_id: Mapped[int] = mapped_column(ForeignKey("bank_statements.id"))
    transaction_date: Mapped[date] = mapped_column(Date)
    description: Mapped[str] = mapped_column(String(300))
    transaction_type: Mapped[str] = mapped_column(String(6))  # CREDIT / DEBIT
    amount: Mapped[float] = mapped_column(Float)
    balance: Mapped[float] = mapped_column(Float)
    category: Mapped[str] = mapped_column(String(25))
    merchant: Mapped[str | None] = mapped_column(String(80))
    reference_number: Mapped[str | None] = mapped_column(String(40))


class BankingScore(Base):
    __tablename__ = "banking_scores"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    model_name: Mapped[str] = mapped_column(String(60))
    score: Mapped[float] = mapped_column(Float)
    financial_health: Mapped[str] = mapped_column(String(10))
    banking_risk: Mapped[str] = mapped_column(String(10))
    metrics: Mapped[dict] = mapped_column(JSON)
    monthly: Mapped[list] = mapped_column(JSON)
    breakdown: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


# ---------- products & eligibility ----------
class LoanProduct(Base):
    __tablename__ = "loan_products"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(String(300), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    purposes: Mapped[list] = mapped_column(JSON, default=list)
    min_amount: Mapped[float] = mapped_column(Float)
    max_amount: Mapped[float] = mapped_column(Float)
    min_tenure: Mapped[int] = mapped_column(Integer)
    max_tenure: Mapped[int] = mapped_column(Integer)
    roi_min: Mapped[float] = mapped_column(Float)
    roi_max: Mapped[float] = mapped_column(Float)
    risk_pricing: Mapped[dict] = mapped_column(JSON)  # {"LOW": 12.5, "MEDIUM": 15, "HIGH": 18}
    processing_fee_pct: Mapped[float] = mapped_column(Float, default=2.0)
    criteria: Mapped["LoanCriteria"] = relationship(back_populates="product", uselist=False)


class LoanCriteria(Base):
    __tablename__ = "loan_criteria"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("loan_products.id"), unique=True)
    min_age: Mapped[int] = mapped_column(Integer)
    max_age: Mapped[int] = mapped_column(Integer)
    min_monthly_income: Mapped[float] = mapped_column(Float)
    employment_types: Mapped[list] = mapped_column(JSON)
    min_credit_score: Mapped[int] = mapped_column(Integer)
    min_banking_score: Mapped[float] = mapped_column(Float)
    max_dti_pct: Mapped[float] = mapped_column(Float)
    max_risk_category: Mapped[str] = mapped_column(String(10), default="MEDIUM")
    required_documents: Mapped[list] = mapped_column(JSON)
    review_credit_buffer: Mapped[int] = mapped_column(Integer, default=30)  # score within min+buffer → "borderline"
    product: Mapped[LoanProduct] = relationship(back_populates="criteria")


class LoanEligibility(Base):
    __tablename__ = "loan_eligibility"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("loan_products.id"))
    status: Mapped[str] = mapped_column(String(25))  # ELIGIBLE / CONDITIONALLY_ELIGIBLE / NOT_ELIGIBLE
    requested_amount: Mapped[float] = mapped_column(Float)
    requested_tenure: Mapped[int] = mapped_column(Integer)
    max_eligible_amount: Mapped[float] = mapped_column(Float)
    offered_roi: Mapped[float] = mapped_column(Float)
    estimated_emi: Mapped[float] = mapped_column(Float)
    dti_pct: Mapped[float] = mapped_column(Float)
    checks: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


# ---------- documents ----------
class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    doc_type: Mapped[str] = mapped_column(String(30))
    file_name: Mapped[str] = mapped_column(String(200))
    file_path: Mapped[str] = mapped_column(String(300))
    file_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(15), default="UPLOADED")  # UPLOADED/PROCESSING/VERIFIED/REJECTED
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class DocumentVerification(Base):
    __tablename__ = "document_verifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    name_match: Mapped[bool] = mapped_column(Boolean)
    dob_match: Mapped[bool] = mapped_column(Boolean)
    document_number_valid: Mapped[bool] = mapped_column(Boolean)
    validity_ok: Mapped[bool] = mapped_column(Boolean)
    readable: Mapped[bool] = mapped_column(Boolean)
    duplicate: Mapped[bool] = mapped_column(Boolean)
    result: Mapped[str] = mapped_column(String(10))  # VERIFIED / REJECTED
    remarks: Mapped[str] = mapped_column(String(300), default="")
    verified_at: Mapped[datetime] = mapped_column(DateTime, default=now)


# ---------- risk & decision ----------
class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    bureau_risk: Mapped[float] = mapped_column(Float)
    banking_risk: Mapped[float] = mapped_column(Float)
    dti_risk: Mapped[float] = mapped_column(Float)
    combined_risk_score: Mapped[float] = mapped_column(Float)
    risk_category: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class LoanDecision(Base):
    __tablename__ = "loan_decisions"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    decision: Mapped[str] = mapped_column(String(15))  # APPROVED / MANUAL_REVIEW / REJECTED
    decided_by: Mapped[str] = mapped_column(String(60), default="DECISION_ENGINE")
    risk_category: Mapped[str] = mapped_column(String(10))
    approved_amount: Mapped[float | None] = mapped_column(Float)
    roi: Mapped[float | None] = mapped_column(Float)
    tenure: Mapped[int | None] = mapped_column(Integer)
    emi: Mapped[float | None] = mapped_column(Float)
    reasons: Mapped[list] = mapped_column(JSON)
    remarks: Mapped[str | None] = mapped_column(String(300))
    is_final: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


# ---------- loan servicing ----------
class LoanAccount(Base):
    __tablename__ = "loan_accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    loan_account_number: Mapped[str] = mapped_column(String(30), unique=True)  # FKZ-LAN-2026-000123
    application_id: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    principal: Mapped[float] = mapped_column(Float)
    roi: Mapped[float] = mapped_column(Float)
    tenure: Mapped[int] = mapped_column(Integer)
    emi: Mapped[float] = mapped_column(Float)
    processing_fee: Mapped[float] = mapped_column(Float, default=0)
    total_interest: Mapped[float] = mapped_column(Float)
    total_repayment: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20), default="OFFER_ACCEPTED")  # OFFER_ACCEPTED/ACTIVE/CLOSED
    disbursed_amount: Mapped[float | None] = mapped_column(Float)
    disbursed_on: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class NachMandate(Base):
    __tablename__ = "nach_mandates"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    umrn: Mapped[str | None] = mapped_column(String(30))
    bank_name: Mapped[str] = mapped_column(String(40))
    account_number_masked: Mapped[str] = mapped_column(String(20))
    ifsc: Mapped[str] = mapped_column(String(15))
    max_amount: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(12), default="PENDING")  # PENDING/SUBMITTED/ACTIVE/FAILED/CANCELLED
    failure_reason: Mapped[str | None] = mapped_column(String(200))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)


class EmiSchedule(Base):
    __tablename__ = "emi_schedules"
    id: Mapped[int] = mapped_column(primary_key=True)
    loan_account_id: Mapped[int] = mapped_column(ForeignKey("loan_accounts.id"), index=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    installment_no: Mapped[int] = mapped_column(Integer)
    due_date: Mapped[date] = mapped_column(Date)
    opening_principal: Mapped[float] = mapped_column(Float)
    principal_component: Mapped[float] = mapped_column(Float)
    interest_component: Mapped[float] = mapped_column(Float)
    emi_amount: Mapped[float] = mapped_column(Float)
    closing_principal: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(12), default="PENDING")  # PENDING/PAID/BOUNCE
    paid_on: Mapped[date | None] = mapped_column(Date)


class Repayment(Base):
    __tablename__ = "repayments"
    id: Mapped[int] = mapped_column(primary_key=True)
    loan_account_id: Mapped[int] = mapped_column(ForeignKey("loan_accounts.id"), index=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    emi_id: Mapped[int | None] = mapped_column(ForeignKey("emi_schedules.id"))
    amount: Mapped[float] = mapped_column(Float)
    mode: Mapped[str] = mapped_column(String(15))  # NACH / UPI / MANUAL
    status: Mapped[str] = mapped_column(String(10))  # SUCCESS / BOUNCED
    reference: Mapped[str | None] = mapped_column(String(40))
    paid_on: Mapped[date] = mapped_column(Date)
    remarks: Mapped[str | None] = mapped_column(String(200))


class CollectionCase(Base):
    __tablename__ = "collection_cases"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str] = mapped_column(String(30), index=True)
    loan_account_id: Mapped[int] = mapped_column(ForeignKey("loan_accounts.id"), unique=True)
    dpd: Mapped[int] = mapped_column(Integer, default=0)
    bucket: Mapped[str] = mapped_column(String(10), default="CURRENT")  # CURRENT/1-30/31-60/60+
    overdue_amount: Mapped[float] = mapped_column(Float, default=0)
    bounce_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(15), default="OPEN")  # OPEN/PTP/RESOLVED
    notes: Mapped[list] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[str | None] = mapped_column(String(30), index=True)
    actor: Mapped[str] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(60), index=True)  # STAGE:<x>, API:<name>, EVENT:<x>
    detail: Mapped[dict | None] = mapped_column(JSON)
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    response_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
