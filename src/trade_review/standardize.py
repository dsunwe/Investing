from __future__ import annotations

import hashlib
import json
import re
from typing import Any

import pandas as pd


STANDARD_FIELDS: dict[str, str] = {
    "date": "日期",
    "time": "时间",
    "security_code": "证券代码",
    "security_name": "证券名称",
    "account_id": "账户",
    "side": "买卖方向",
    "price": "成交价格",
    "quantity": "成交数量",
    "amount": "成交金额",
    "commission": "佣金",
    "handling_fee": "手续费",
    "stamp_tax": "印花税",
    "transfer_fee": "过户费",
    "other_fee": "其他费用",
    "total_fee": "总费用",
    "net_cash_flow": "净现金流",
    "net_amount": "净额（兼容旧字段）",
    "order_id": "订单号",
    "execution_id": "成交编号",
    "category": "资金流水分类",
    "note": "备注",
    "total_assets": "账户总资产",
    "cash": "现金",
    "stock_market_value": "股票市值",
    "margin_debt": "融资负债",
    "external_flow": "转入转出",
    "source": "来源",
    "market_value": "持仓市值",
    "cost_basis": "成本",
    "unrealized_pnl": "浮动盈亏",
    "open": "开盘价",
    "high": "最高价",
    "low": "最低价",
    "close": "收盘价",
    "prev_close": "前收盘价",
    "volume": "成交量",
    "up_limit": "涨停价",
    "down_limit": "跌停价",
    "suspended": "是否停牌",
}

DOCUMENT_REQUIRED_FIELDS = {
    "成交明细": ["date", "security_code", "side", "price", "quantity"],
    "交割单": ["date", "security_code", "side", "price", "quantity"],
    "资金流水": ["date", "category", "amount"],
    "持仓资产": ["date", "security_code", "quantity"],
    "账户快照": ["date", "total_assets"],
    "行情日线": ["date", "security_code", "close"],
}


ALIASES: dict[str, list[str]] = {
    "date": ["日期", "成交日期", "发生日期", "交易日期", "业务日期", "清算日期", "持仓日期", "估值日期"],
    "time": ["时间", "成交时间", "发生时间", "委托时间"],
    "security_code": ["证券代码", "股票代码", "代码", "标的代码", "证券编号"],
    "security_name": ["证券名称", "股票名称", "名称", "标的名称"],
    "account_id": ["账户", "账户号", "资金账号", "account_id"],
    "side": ["买卖方向", "买卖标志", "操作", "业务名称", "委托类别", "成交类别", "方向"],
    "price": ["成交价格", "成交价", "价格", "均价", "成交均价"],
    "quantity": ["成交数量", "数量", "发生数量", "成交股数", "股份余额", "持仓数量", "当前数量"],
    "amount": ["成交金额", "发生金额", "金额", "成交额", "清算金额"],
    "commission": ["佣金", "交易佣金", "券商佣金"],
    "handling_fee": ["手续费", "经手费", "规费"],
    "stamp_tax": ["印花税"],
    "transfer_fee": ["过户费"],
    "other_fee": ["其他费用", "其他费", "杂费"],
    "total_fee": ["总费用", "费用合计", "交易费用"],
    "net_cash_flow": ["净现金流", "现金影响", "成交净现金流"],
    "net_amount": ["净额", "清算净额", "资金发生额", "净发生金额"],
    "order_id": ["订单号", "委托编号", "合同编号", "委托合同号"],
    "execution_id": ["成交编号", "成交序号", "流水号"],
    "category": ["分类", "资金流水分类", "业务类型", "发生类型", "摘要", "业务名称"],
    "note": ["备注", "说明", "摘要"],
    "total_assets": ["总资产", "账户总资产", "资产总值", "总市值"],
    "cash": ["现金", "可用资金", "资金余额", "可取资金"],
    "stock_market_value": ["股票市值", "证券市值", "持仓市值", "市值"],
    "margin_debt": ["融资负债", "负债", "融资余额"],
    "external_flow": ["转入转出", "外部资金流", "净转入", "出入金"],
    "source": ["来源", "source"],
    "market_value": ["市值", "持仓市值", "证券市值"],
    "cost_basis": ["成本", "成本价", "成本金额", "持仓成本"],
    "unrealized_pnl": ["浮动盈亏", "参考盈亏", "盈亏"],
    "open": ["开盘价", "开盘", "open"],
    "high": ["最高价", "最高", "high"],
    "low": ["最低价", "最低", "low"],
    "close": ["收盘价", "收盘", "最新价", "close"],
    "prev_close": ["前收盘价", "昨收", "prev_close"],
    "volume": ["成交量", "volume"],
    "up_limit": ["涨停价", "涨停", "up_limit"],
    "down_limit": ["跌停价", "跌停", "down_limit"],
    "suspended": ["是否停牌", "停牌", "suspended"],
}

ALIAS_LOOKUP = {
    re.sub(r"[\s_:\-（）()]+", "", alias).lower(): field
    for field, aliases in ALIASES.items()
    for alias in aliases
}


def normalize_header(value: Any) -> str:
    text = "" if value is None else str(value)
    return re.sub(r"[\s_:\-（）()]+", "", text).lower()


def infer_mapping(columns: list[str] | pd.Index, document_type: str | None = None) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for column in columns:
        field = ALIAS_LOOKUP.get(normalize_header(column))
        if field:
            mapping[str(column)] = field
    return mapping


def apply_mapping(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    selected = {}
    for source, target in mapping.items():
        if source in df.columns and target:
            selected[target] = df[source]
    return pd.DataFrame(selected)


def row_hash(row: dict[str, Any], broker: str, document_type: str) -> str:
    payload = {
        "broker": broker,
        "document_type": document_type,
        "row": {str(k): "" if pd.isna(v) else str(v).strip() for k, v in row.items()},
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def parse_date(value: Any):
    if pd.isna(value) or str(value).strip() == "":
        return pd.NaT
    return pd.to_datetime(value, errors="coerce").date()


def parse_number(value: Any, default: float | None = 0.0) -> float | None:
    if pd.isna(value) or str(value).strip() == "":
        return default
    text = str(value).strip().replace(",", "").replace("，", "")
    text = text.replace("￥", "").replace("元", "").replace("%", "")
    if text.startswith("(") and text.endswith(")"):
        text = "-" + text[1:-1]
    try:
        return float(text)
    except ValueError:
        return default


def parse_bool(value: Any) -> bool:
    if pd.isna(value):
        return False
    text = str(value).strip().lower()
    return text in {"1", "true", "yes", "y", "是", "停牌"}


def normalize_side(value: Any) -> str:
    text = "" if pd.isna(value) else str(value).strip()
    if any(k in text for k in ["买", "申购", "担保品买入"]):
        return "买入"
    if any(k in text for k in ["卖", "赎回", "担保品卖出"]):
        return "卖出"
    return text


def normalize_cash_category(value: Any) -> str:
    text = "" if pd.isna(value) else str(value).strip()
    rules = [
        ("转入", ["转入", "入金", "银证转入", "存入"]),
        ("转出", ["转出", "出金", "银证转出", "取出"]),
        ("分红", ["分红", "红利", "股息"]),
        ("利息", ["利息", "结息"]),
        ("费用", ["费用", "佣金", "手续费"]),
        ("税费", ["印花税", "税"]),
        ("调整", ["调整", "更正"]),
    ]
    for category, keys in rules:
        if any(k in text for k in keys):
            return category
    return text or "其他"


def require_fields(df: pd.DataFrame, document_type: str) -> list[str]:
    required = DOCUMENT_REQUIRED_FIELDS.get(document_type, [])
    return [field for field in required if field not in df.columns]


def validate_dataframe(df: pd.DataFrame, mapping: dict[str, str], document_type: str) -> pd.DataFrame:
    mapped = apply_mapping(df, mapping)
    errors: list[dict[str, Any]] = []
    missing = require_fields(mapped, document_type)
    if missing:
        errors.append({"row_number": None, "field": ",".join(missing), "error": "缺少必要字段"})
        return pd.DataFrame(errors)

    for idx, row in mapped.iterrows():
        row_number = int(idx) + 1
        date_value = row.get("date")
        if "date" in mapped.columns and pd.isna(parse_date(date_value)):
            errors.append({"row_number": row_number, "field": "date", "error": "日期无法解析"})
        if document_type in {"成交明细", "交割单"}:
            if normalize_side(row.get("side")) not in {"买入", "卖出"}:
                errors.append({"row_number": row_number, "field": "side", "error": "买卖方向无法识别"})
            for field in ["price", "quantity"]:
                if parse_number(row.get(field), None) is None:
                    errors.append({"row_number": row_number, "field": field, "error": "数值无法解析"})
        if document_type in {"资金流水"} and parse_number(row.get("amount"), None) is None:
            errors.append({"row_number": row_number, "field": "amount", "error": "金额无法解析"})
        if document_type in {"账户快照"} and parse_number(row.get("total_assets"), None) is None:
            errors.append({"row_number": row_number, "field": "total_assets", "error": "总资产无法解析"})
        if document_type in {"行情日线"} and parse_number(row.get("close"), None) is None:
            errors.append({"row_number": row_number, "field": "close", "error": "收盘价无法解析"})
    return pd.DataFrame(errors)


def standardize_trades(df: pd.DataFrame, broker: str, batch_id: str, hashes: list[str]) -> pd.DataFrame:
    out = pd.DataFrame()
    out["trade_date"] = df.get("date", pd.Series(dtype=object)).map(parse_date)
    out["trade_time"] = df.get("time", "").astype(str) if "time" in df else ""
    out["security_code"] = df.get("security_code", "").astype(str).str.strip()
    out["security_name"] = df.get("security_name", "").astype(str).str.strip() if "security_name" in df else ""
    out["side"] = df.get("side", "").map(normalize_side)
    out["price"] = df.get("price", 0).map(parse_number)
    out["quantity"] = df.get("quantity", 0).map(parse_number)
    out["amount"] = df.get("amount", pd.Series([None] * len(df))).map(lambda v: parse_number(v, None))
    for field in ["price", "quantity", "amount"]:
        out[field] = pd.to_numeric(out[field], errors="coerce")
    calculated_amount = out["price"] * out["quantity"]
    out["amount"] = out["amount"].where(out["amount"].notna(), calculated_amount)
    for field in ["commission", "handling_fee", "stamp_tax", "transfer_fee", "other_fee", "total_fee", "net_cash_flow", "net_amount"]:
        out[field] = df.get(field, 0).map(parse_number) if field in df else 0.0
        out[field] = pd.to_numeric(out[field], errors="coerce").fillna(0.0)
    out["total_fee"] = out["total_fee"].where(
        out["total_fee"].fillna(0) != 0,
        out[["commission", "handling_fee", "stamp_tax", "transfer_fee", "other_fee"]].sum(axis=1),
    )
    sign = out["side"].map(lambda side: 1 if side == "卖出" else -1)
    calculated_net = sign * out["amount"] - out["total_fee"]
    imported_cash_flow = out["net_cash_flow"].where(out["net_cash_flow"].fillna(0) != 0, out["net_amount"])
    out["net_cash_flow"] = imported_cash_flow.where(imported_cash_flow.fillna(0) != 0, calculated_net)
    out["net_amount"] = out["net_cash_flow"]
    out["realized_pnl"] = 0.0
    out["order_id"] = df.get("order_id", "").astype(str) if "order_id" in df else ""
    out["execution_id"] = df.get("execution_id", "").astype(str) if "execution_id" in df else ""
    out["broker"] = broker
    out["account_id"] = df.get("account_id", broker).astype(str) if "account_id" in df else broker
    out["batch_id"] = batch_id
    out["source_row_hash"] = hashes
    return out


def standardize_cash_flows(df: pd.DataFrame, broker: str, batch_id: str, hashes: list[str]) -> pd.DataFrame:
    out = pd.DataFrame()
    out["flow_date"] = df.get("date", pd.Series(dtype=object)).map(parse_date)
    out["flow_time"] = df.get("time", "").astype(str) if "time" in df else ""
    out["category"] = df.get("category", "").map(normalize_cash_category)
    out["amount"] = df.get("amount", 0).map(parse_number)
    out.loc[out["category"].eq("转出") & out["amount"].gt(0), "amount"] *= -1
    out["fee"] = df.get("total_fee", df.get("fee", 0)).map(parse_number) if ("total_fee" in df or "fee" in df) else 0.0
    out["note"] = df.get("note", "").astype(str) if "note" in df else ""
    out["account_id"] = df.get("account_id", broker).astype(str) if "account_id" in df else broker
    out["broker"] = broker
    out["batch_id"] = batch_id
    out["source_row_hash"] = hashes
    return out


def standardize_account_snapshots(df: pd.DataFrame, broker: str, batch_id: str, hashes: list[str]) -> pd.DataFrame:
    out = pd.DataFrame()
    out["snapshot_date"] = df.get("date", pd.Series(dtype=object)).map(parse_date)
    for field in ["total_assets", "cash", "stock_market_value", "margin_debt", "external_flow"]:
        out[field] = df.get(field, 0).map(parse_number) if field in df else 0.0
    out["account_id"] = df.get("account_id", "").astype(str) if "account_id" in df else ""
    out["source"] = df.get("source", "").astype(str) if "source" in df else "import"
    out["note"] = df.get("note", "").astype(str) if "note" in df else ""
    out["broker"] = broker
    out["batch_id"] = batch_id
    out["source_row_hash"] = hashes
    return out


def standardize_holdings(df: pd.DataFrame, broker: str, batch_id: str, hashes: list[str]) -> pd.DataFrame:
    out = pd.DataFrame()
    out["snapshot_date"] = df.get("date", pd.Series(dtype=object)).map(parse_date)
    out["security_code"] = df.get("security_code", "").astype(str).str.strip()
    out["security_name"] = df.get("security_name", "").astype(str).str.strip() if "security_name" in df else ""
    for field in ["quantity", "market_value", "cost_basis", "unrealized_pnl"]:
        out[field] = df.get(field, 0).map(parse_number) if field in df else 0.0
    out["account_id"] = df.get("account_id", broker).astype(str) if "account_id" in df else broker
    out["broker"] = broker
    out["batch_id"] = batch_id
    out["source_row_hash"] = hashes
    return out


def standardize_prices(df: pd.DataFrame, batch_id: str, hashes: list[str]) -> pd.DataFrame:
    out = pd.DataFrame()
    out["price_date"] = df.get("date", pd.Series(dtype=object)).map(parse_date)
    out["security_code"] = df.get("security_code", "").astype(str).str.strip()
    out["security_name"] = df.get("security_name", "").astype(str).str.strip() if "security_name" in df else ""
    for field in ["open", "high", "low", "close", "prev_close", "volume", "amount", "up_limit", "down_limit"]:
        out[field] = df.get(field, 0).map(parse_number) if field in df else 0.0
    out["suspended"] = df.get("suspended", False).map(parse_bool) if "suspended" in df else False
    out["batch_id"] = batch_id
    out["source_row_hash"] = hashes
    return out
