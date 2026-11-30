from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.core.plans import PAY_PER_CHECK_MAX


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Nama tidak boleh kosong.")
        return v

    @field_validator("password")
    @classmethod
    def _password_bytes(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Kata sandi terlalu panjang.")
        return v


class ProfileUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=50)

    _clean_name = field_validator("name")(RegisterIn._clean_name.__func__)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=8, max_length=72)

    _password_bytes = field_validator("new_password")(RegisterIn._password_bytes.__func__)


class AccountDelete(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class VerifyIn(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")


class ResendIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8, max_length=72)

    _password_bytes = field_validator("new_password")(RegisterIn._password_bytes.__func__)


class RegistrationStarted(BaseModel):
    email: str
    expires_in: int
    resend_after: int


class LoginIn(BaseModel):
    email: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    tier: str = Field(validation_alias="access_tier")
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class DimensionOut(BaseModel):
    key: str
    label: str
    percent: float
    paragraphs: int
    threshold: float


class RatingOut(BaseModel):
    rating: str
    age_range: str
    dimensions: list[DimensionOut]
    reasons: list[str]
    note: str


class DocumentOut(BaseModel):
    id: int
    title: str
    page_count: int
    status: str
    read_pages: int = 0
    progress: int | None = None
    failure_reason: str | None = None
    rating: str | None
    pct_profanity: float | None
    pct_sexual: float | None
    pct_violence: float | None
    dominant_emotion: str | None
    pct_adult: float | None
    heaviness: float | None
    heaviness_note: str | None
    age_range: str | None
    estimated_seconds: int | None
    created_at: datetime
    analyzed_at: datetime | None
    has_cover: bool = False
    collection_id: int | None = None
    language: str | None = None

    model_config = {"from_attributes": True}


Threshold = Annotated[float, Field(ge=0.1, le=0.95)]


class SensitivityIn(BaseModel):
    """Ambang per jenis konten; null berarti jenis itu tidak disamarkan."""
    profanity: Threshold | None
    sexual: Threshold | None
    violence: Threshold | None


class SensitivityOut(BaseModel):
    editable: bool                      # hanya High Tier yang boleh mengubah
    personal: bool                      # True bila profil buatan pengguna yang sedang dipakai
    thresholds: dict[str, float | None]
    standard: dict[str, float | None]


class CheckoutIn(BaseModel):
    kind: Literal["upgrade", "pay_per_check"]
    plan: Literal["middle", "high"] | None = None          # wajib untuk upgrade
    quantity: int = Field(1, ge=1, le=PAY_PER_CHECK_MAX)   # hanya untuk pay-per-check
    bank: Literal["bca", "bni", "bri", "permata"] | None = None    # kosong = metode dipilih di dalam halaman (Snap, R30)

    @model_validator(mode="after")
    def _check_plan(self):
        if self.kind == "upgrade" and self.plan is None:
            raise ValueError("Pilih paket yang ingin dibeli.")
        return self


class TransactionOut(BaseModel):
    order_id: str
    kind: str
    plan: str | None
    quantity: int
    amount: int
    bank: str | None = None
    va_number: str | None = None
    snap_token: str | None = None
    payment_method: str | None = None
    provider: str
    status: str
    created_at: datetime
    expires_at: datetime
    paid_at: datetime | None

    model_config = {"from_attributes": True}


class SimulatePayIn(BaseModel):
    method: Literal["bca", "bni", "bri", "permata", "qris", "gopay"] | None = None


class InvoiceItemOut(BaseModel):
    no: int
    name: str
    unit_price: int
    quantity: int
    total: int


class InvoiceOut(BaseModel):
    number: str
    status: str
    issued_at: datetime
    due_at: datetime
    paid_at: datetime
    customer_name: str
    customer_email: str
    method: str
    items: list[InvoiceItemOut]
    subtotal: int
    total: int


class UsageOut(BaseModel):
    used: int
    monthly_limit: int | None
    extra_checks: int
    active_books: int
    max_active: int | None
    max_pages: int | None
    resets_at: datetime


class BillingOverview(BaseModel):
    tier: str                         # tingkatan yang berlaku sekarang (bisa terbuka karena mode pengembangan)
    paid_tier: str                    # tingkatan hasil pembelian
    tier_expires_at: datetime | None
    usage: UsageOut
    upgrade_prices: dict[str, int]
    period_days: int
    pay_per_check_price: int
    pay_per_check_max: int
    banks: list[str]
    provider: str                     # simulated | midtrans | unavailable
    snap_client_key: str | None = None
    snap_script_url: str | None = None


class DocumentRename(BaseModel):
    title: str = Field(min_length=1, max_length=255)

    @field_validator("title")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Judul tidak boleh kosong.")
        return v


class CollectionIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    document_ids: list[int] = Field(min_length=2, max_length=50)    # berurutan: urutan baca

    @field_validator("name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Nama koleksi tidak boleh kosong.")
        return v


class CollectionOut(BaseModel):
    id: int
    name: str
    document_ids: list[int]
    rating: str | None = None
    age_range: str | None = None


class WholePartOut(BaseModel):
    id: int
    position: int
    title: str
    page_count: int
    paragraph_count: int
    status: str
    rating: str | None = None
    age_range: str | None = None
    adult_percent: float | None = None
    heaviness: float | None = None


class WholeSummaryPartOut(BaseModel):
    id: int
    position: int
    title: str
    status: str
    has_summary: bool


class WholeSummaryOut(BaseModel):
    status: str | None = None
    overall: str | None = None
    at: datetime | None = None
    outdated: bool
    ready: bool
    parts: list[WholeSummaryPartOut]


class WholeCharactersMergeOut(BaseModel):
    status: str | None = None
    at: datetime | None = None
    merged: int
    applied: bool
    outdated: bool
    ready: bool
    available: bool


class UploadCheckOut(BaseModel):
    kind: str
    page_count: int
    ocr_pages: int
    estimated_minutes: int
    level: str
    message: str


class RelevanceIn(BaseModel):
    document_ids: list[int]
    anchor_id: int | None = None


class RelevanceFlagOut(BaseModel):
    id: int
    title: str
    reason: str


class RelevanceOut(BaseModel):
    checked: bool
    flagged: list[RelevanceFlagOut]


class WholeBookOut(RatingOut):
    id: int
    name: str
    part_count: int
    page_count: int
    chapter_count: int
    paragraph_count: int
    adult_percent: float
    heaviness: float | None = None
    parts: list[WholePartOut]


class ChapterOut(BaseModel):
    number: int
    title: str

    model_config = {"from_attributes": True}


class ParagraphOut(BaseModel):
    idx: int
    chapter_no: int
    text: str
    markdown: str | None = None
    kind: str = "p"
    profanity: float | None
    sexual: float | None
    violence: float | None
    emotion: str | None

    model_config = {"from_attributes": True}


class CharacterOut(BaseModel):
    id: int
    name: str
    biodata: str | None
    mention_count: int
    aliases: str | None = None
    has_photo: bool = False

    model_config = {"from_attributes": True}


class RelationOut(BaseModel):
    chapter: int
    a: int
    b: int
    type: str
    weight: int


class CharactersOut(BaseModel):
    status: str | None
    progress: int | None = None
    characters: list[CharacterOut]
    relations: list[RelationOut]


class ChapterSummaryOut(BaseModel):
    number: int
    title: str
    summary: str | None
    summary_source: str | None = None

    model_config = {"from_attributes": True}


class SummaryOut(BaseModel):
    status: str | None
    progress: int | None = None
    done_chapters: int
    total_chapters: int
    overall: str | None
    chapters: list[ChapterSummaryOut]

class DayCount(BaseModel):
    date: str
    count: int


class DayAmount(BaseModel):
    date: str
    amount: int


class AdminUsers(BaseModel):
    total: int
    inactive: int
    per_tier: dict[str, int]
    deleted: int = 0
    registered: int = 0
    signups: list[DayCount]


class PlanRevenue(BaseModel):
    count: int
    amount: int


class AdminRevenue(BaseModel):
    paid_total: int
    paid_this_month: int
    paid_in_period: int = 0
    by_status: dict[str, int]
    by_plan: dict[str, PlanRevenue]
    per_day: list[DayAmount]
    needs_check: int = 0


class FailureReason(BaseModel):
    reason: str
    count: int


class AdminDocuments(BaseModel):
    total: int
    by_status: dict[str, int]
    uploads: list[DayCount]
    failure_reasons: list[FailureReason]
    summary: dict[str, int]
    characters: dict[str, int]


class AdminQuota(BaseModel):
    at_limit: int | None


class GatewaySide(BaseModel):
    checked: bool
    status: str | None
    raw_status: str | None
    amount: int | None
    method: str | None


class PaymentEventOut(BaseModel):
    at: datetime
    source: str
    gateway_status: str | None
    amount: int | None
    method: str | None
    note: str
    by_admin: bool


class AdminPaymentRow(BaseModel):
    order_id: str
    kind: str
    plan: str | None
    quantity: int
    amount: int
    status: str
    method: str | None
    provider: str
    created_at: datetime
    expires_at: datetime
    paid_at: datetime | None
    waiting_minutes: int | None
    overdue: bool
    buyer_name: str
    buyer_email: str
    buyer_deleted_at: datetime | None = None


class AdminPaymentList(BaseModel):
    total: int
    items: list[AdminPaymentRow]


class PaymentCheckOut(BaseModel):
    buyer_name: str
    buyer_email: str
    buyer_deleted_at: datetime | None = None
    events: list[PaymentEventOut]
    order_id: str
    provider: str
    kind: str
    plan: str | None
    quantity: int
    local_status: str
    local_amount: int
    local_method: str | None
    created_at: datetime
    expires_at: datetime
    paid_at: datetime | None
    gateway: GatewaySide
    can_sync: bool
    applied: bool
    message: str


class AdminPeriod(BaseModel):
    mode: str
    year: int | None
    month: int | None
    label: str
    granularity: str
    tables_label: str
    available_years: list[int]


class AdminOverviewOut(BaseModel):
    users: AdminUsers
    revenue: AdminRevenue
    documents: AdminDocuments
    quota: AdminQuota
    period: AdminPeriod
    generated_at: datetime


def _clean_reason(value: str, minimum: int) -> str:
    value = value.strip()
    if len(value) < minimum:
        raise ValueError(f"Alasan minimal {minimum} karakter." if minimum else "Alasan tidak valid.")
    if len(value) > 255:
        raise ValueError("Alasan maksimal 255 karakter.")
    return value


class AccountLookupIn(BaseModel):
    email: str = Field(min_length=1, max_length=255)


class SuspendIn(BaseModel):
    reason: str = Field(max_length=2000)

    @field_validator("reason")
    @classmethod
    def _reason(cls, value: str) -> str:
        return _clean_reason(value, 5)


class ReactivateIn(BaseModel):
    reason: str = Field(default="", max_length=2000)

    @field_validator("reason")
    @classmethod
    def _reason(cls, value: str) -> str:
        return _clean_reason(value, 0)


class LastActionOut(BaseModel):
    action: str
    reason: str
    at: datetime


class AccountOut(BaseModel):
    id: int
    masked_email: str
    masked_name: str
    tier: str
    role: str
    created_at: datetime
    status: str
    last_action: LastActionOut | None


class AccountStatusOut(BaseModel):
    id: int
    status: str


class AuditEntryOut(BaseModel):
    action: str
    reason: str
    at: datetime
    admin_name: str
    masked_email: str
