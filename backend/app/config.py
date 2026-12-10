"""Runtime configuration. Everything comes from environment variables (see .env.example)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent

TICKERS: dict[str, dict[str, str]] = {
    "RELIANCE": {"name": "Reliance Industries", "sector": "Energy", "yf": "RELIANCE.NS"},
    "HDFCBANK": {"name": "HDFC Bank", "sector": "Banking", "yf": "HDFCBANK.NS"},
    "INFY": {"name": "Infosys", "sector": "IT", "yf": "INFY.NS"},
    "TCS": {"name": "Tata Consultancy Services", "sector": "IT", "yf": "TCS.NS"},
    "ICICIBANK": {"name": "ICICI Bank", "sector": "Banking", "yf": "ICICIBANK.NS"},
    "BHARTIARTL": {"name": "Bharti Airtel", "sector": "Telecom", "yf": "BHARTIARTL.NS"},
    "ITC": {"name": "ITC", "sector": "FMCG", "yf": "ITC.NS"},
    "SUNPHARMA": {"name": "Sun Pharmaceutical", "sector": "Pharma", "yf": "SUNPHARMA.NS"},
    "LT": {"name": "Larsen & Toubro", "sector": "Industrials", "yf": "LT.NS"},
    "SBIN": {"name": "State Bank of India", "sector": "Banking", "yf": "SBIN.NS"},
}
INDEX_YF = "^NSEI"
DEFAULT_TICKER = "HDFCBANK"

DISCLAIMER_EN = (
    "Education and research only. Not investment advice. Paper trades only. Markets carry risk and you can lose money."
)
DISCLAIMER_HI = "केवल शिक्षा और शोध के लिए। यह निवेश सलाह नहीं है। केवल पेपर ट्रेड। बाज़ार में जोखिम होता है और आप पैसे खो सकते हैं।"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(BACKEND_DIR / ".env"), extra="ignore")

    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'signaldesk.db').as_posix()}"
    cors_origins: str = "http://localhost:5173"
    rate_limit_per_min: int = 600

    llm_provider: str = "anthropic"
    llm_model: str = "claude-haiku-5-5"
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_timeout_s: float = 40.0
    llm_max_rpm: int = 0  # 0 = unlimited. Set ~10 for free tiers (e.g. Gemini) so calls are paced, not rejected
    llm_price_in_per_m: float = 0.10
    llm_price_out_per_m: float = 0.50
    # Gnani.ai Vachana text-to-speech (sponsor). Optional: without a key the app uses the browser's own voice.
    gnani_api_key: str = ""
    gnani_model: str = "timbre-v3.0"
    gnani_voice: str = "Shivani"
    tts_cache_dir: str = str(BACKEND_DIR / "data" / "tts_cache")
    llm_cache_dir: str = str(BACKEND_DIR / "data" / "llm_cache")

    # Risk limits (CLAUDE.md rule 4). Enforced only in app/risk, never by an LLM.
    max_position: float = 0.10
    max_sector: float = 0.30
    min_cash: float = 0.05
    max_drawdown: float = 0.12
    paper_capital: float = 1_000_000.0
    evidence_lookback_days: int = 14


@lru_cache
def get_settings() -> Settings:
    return Settings()
