from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./narative.db"
    secret_key: str = "dev-secret-ganti-di-production-minimal-32-karakter"
    access_token_minutes: int = 60 * 24 * 7
    analysis_workers: int = 2
    upload_dir: str = "uploads"
    cors_origins: str = "http://localhost:5173"
    frontend_url: str = "http://localhost:5173"
    document_parser: str = "auto"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_fallback_model: str = ""
    gemini_character_model: str = ""
    gemini_min_interval: float = 6.0
    # 9router (kompatibel OpenAI): penyedia LLM utama bila ketiganya terisi, Gemini menjadi cadangan
    router_base_url: str = ""
    router_api_key: str = ""
    router_model: str = ""
    router_timeout: float = 300.0
    # OpenAI: cadangan pertama bila 9router gagal (R58); aktif bila kunci dan model terisi, Gemini menjadi cadangan terakhir
    openai_base_url: str = "https://api.openai.com/v1"
    openai_api_key: str = ""
    openai_model: str = ""
    openai_timeout: float = 300.0
    openai_min_output_tokens: int = 16000
    character_parallel: int = 3
    analyzer_chunk_chars: int = 20000
    max_upload_mb: int = 10
    ocr_enabled: bool = True
    ocr_languages: str = "ind+eng"
    ocr_dpi: int = 200
    tessdata_dir: str = ""
    document_type_check: bool = True
    document_type_timeout: float = 20.0
    ocr_engine: str = "auto"
    ocr_timeout: float = 120.0
    ocr_threads: int = 1
    ocr_nice: int = 10
    ocr_workers: int = 1
    ocr_max_pages: int = 500
    ocr_confirm_pages: int = 50
    ocr_split_pages: int = 100
    ocr_seconds_per_page: float = 1.8
    vision_batch_pages: int = 8
    vision_batch_mb: float = 6.0
    vision_max_pages: int = 60
    seconds_per_paragraph: float = 0.3
    # Khusus pengembangan: perlakukan semua akun sebagai High Tier agar semua fitur bisa dites tanpa pembayaran
    dev_unlock_all_tiers: bool = False

    # Pembayaran: tanpa kunci Midtrans, pembayaran berjalan dalam mode simulasi (tanpa uang sungguhan)
    midtrans_server_key: str = ""
    midtrans_client_key: str = ""
    midtrans_is_production: bool = False
    # Invoice via email: tanpa smtp_host, invoice hanya dicatat di log server
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "NARAtive <no-reply@narative.local>"
    cron_secret: str = ""
    scheduler_enabled: bool = False
    scheduler_interval_minutes: int = 60


settings = Settings()
