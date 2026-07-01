from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
PACKAGE = SRC / "trade_review"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

if not PACKAGE.exists():
    raise RuntimeError(
        f"缺少后端包目录：{PACKAGE}。请确认项目上传/复制时包含 src/trade_review/。"
    )
