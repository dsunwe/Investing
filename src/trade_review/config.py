import os
from pathlib import Path


APP_ROOT = Path(__file__).resolve().parents[2]


def _configured_path(env_name: str, default: Path) -> Path:
    raw = os.environ.get(env_name)
    if raw:
        return Path(raw).expanduser()
    return default


DATA_DIR = _configured_path("TRADE_REVIEW_DATA_DIR", APP_ROOT / "data")
EXPORT_DIR = APP_ROOT / "exports"
BACKUP_DIR = DATA_DIR / "backups"
LEGACY_DB_PATH = DATA_DIR / "trade_review.duckdb"
PORTABLE_DB_PATH = DATA_DIR / "db" / "trade_review.duckdb"
DEFAULT_DB_PATH = _configured_path(
    "TRADE_REVIEW_DB_PATH",
    LEGACY_DB_PATH if LEGACY_DB_PATH.exists() else PORTABLE_DB_PATH,
)

DOCUMENT_TYPES = [
    "成交明细",
    "交割单",
    "资金流水",
    "持仓资产",
    "账户快照",
    "行情日线",
]

TRADE_DOCUMENT_TYPES = {"成交明细", "交割单"}
CASH_DOCUMENT_TYPES = {"资金流水"}
HOLDING_DOCUMENT_TYPES = {"持仓资产"}
ACCOUNT_DOCUMENT_TYPES = {"账户快照"}
PRICE_DOCUMENT_TYPES = {"行情日线"}

BROKER_DEFAULT = "银河证券"


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "db").mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "research").mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
