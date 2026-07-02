from __future__ import annotations

import json
import uuid
from datetime import date, datetime
from typing import Any

import pandas as pd


PRIORITY_TIER_ROWS = [
    ("hang", "夯", 100, 1, "极高价值，强相关、高可信、当天必须看", "pre_market_watch"),
    ("top", "顶级", 80, 2, "高价值，有明确参考意义", "research"),
    ("elite", "人上人", 60, 3, "有价值但不一定紧急", "monitor"),
    ("npc", "NPC", 35, 4, "低价值，参考意义弱", "archive"),
    ("bad", "拉完了", 10, 5, "噪音或误导，默认忽略", "ignore"),
]

RATING_OPTIONS = [row[1] for row in PRIORITY_TIER_ROWS]
INFORMATION_SOURCE_TYPE_OPTIONS = ["self", "blogger", "big_v", "friend", "institution", "media", "ai", "research", "other"]
ITEM_CATEGORY_OPTIONS = ["fact", "opinion", "rumor", "self_judgment", "environment", "operation_rule", "trade_idea", "knowledge"]
TARGET_TYPE_OPTIONS = ["market", "company", "strategy", "trade", "position", "account", "self", "other"]
EVIDENCE_LEVEL_OPTIONS = ["official", "public_verified", "public_unverified", "private", "unknown"]
RELIABILITY_LEVEL_OPTIONS = ["A", "B", "C", "D", "E", "unknown"]
URGENCY_OPTIONS = ["today", "this_week", "later", "archive"]
ACTIONABILITY_OPTIONS = ["actionable", "watch", "verify", "archive", "ignore"]
VERIFICATION_STATUS_OPTIONS = ["unverified", "partially_verified", "verified", "disproved", "expired"]
KNOWLEDGE_DOMAIN_OPTIONS = ["操作", "市场环境", "仓位", "研究", "打板", "情绪", "风控", "交易心理"]
KNOWLEDGE_CARD_TYPE_OPTIONS = ["rule", "model", "checklist", "lesson", "mistake", "thesis"]
SOURCE_TYPE_OPTIONS = ["自己", "朋友", "博主", "大V", "机构", "媒体", "AI", "公司公告", "券商研报", "财报", "社群", "其他"]
INFO_CATEGORY_OPTIONS = ["信息", "知识", "操作规则", "环境判断", "自己判断", "他人建议", "交易复盘", "研究结论", "盘前候选"]
USEFULNESS_OPTIONS = ["有用", "噪音", "待验证", "反向指标", "过期"]
PRIORITY_OPTIONS = ["P0", "P1", "P2", "P3", "P4"]
MATERIALITY_OPTIONS = ["high", "medium", "low", "unknown"]
ACTION_OPTIONS = ["ignore", "monitor", "verify", "research", "pre_market_watch", "premarket_review", "rule_update", "archive"]
FEEDBACK_OUTCOME_OPTIONS = ["验证有效", "部分有效", "验证失败", "噪音", "反向指标", "过期", "无法判断"]
KNOWLEDGE_CATEGORY_OPTIONS = ["操作规则", "环境判断", "研究框架", "交易纪律", "信息过滤", "风险控制", "复盘结论", "其他"]

RATING_ROWS = [(tier_name, score, sort_order, description) for _, tier_name, score, sort_order, description, _ in PRIORITY_TIER_ROWS]
RATING_SCORE = {row[0]: row[1] for row in RATING_ROWS}
PRIORITY_SCORE = {"P0": 100, "P1": 80, "P2": 60, "P3": 35, "P4": 10}
MATERIALITY_SCORE = {"high": 20, "medium": 10, "low": 0, "unknown": 0}
URGENCY_SCORE = {"today": 15, "this_week": 8, "later": 0, "archive": -20}
ACTIONABILITY_SCORE = {"actionable": 12, "watch": 4, "verify": 2, "archive": -10, "ignore": -25}
EVIDENCE_SCORE = {"official": 10, "public_verified": 6, "public_unverified": 0, "private": -2, "unknown": 0}
RELIABILITY_SCORE = {"A": 10, "B": 6, "C": 2, "D": -5, "E": -15, "unknown": 0}
USEFULNESS_SCORE = {"有用": 15, "待验证": 0, "噪音": -35, "反向指标": -10, "过期": -25}
MVP_RELIABILITY_SCORE = {"A": 100, "B": 80, "C": 60, "D": 35, "E": 10, "unknown": 30}
MVP_MATERIALITY_SCORE = {"high": 100, "medium": 70, "low": 40, "unknown": 50}
MVP_URGENCY_SCORE = {"today": 100, "this_week": 70, "later": 40, "archive": 20}
MVP_ACTIONABILITY_SCORE = {"actionable": 100, "watch": 70, "verify": 50, "archive": 25, "ignore": 0}
SOURCE_RATING_CRITERIA_ROWS = [
    ("历史准确性", "historical_accuracy", 0.25, "positive", "过去观点或线索被验证的比例"),
    ("信息增量", "information_edge", 0.20, "positive", "是否提供我原本不知道的新信息"),
    ("交易研究帮助", "decision_helpfulness", 0.20, "positive", "是否真正帮助研究、避坑、执行或仓位管理"),
    ("可验证性", "verifiability", 0.15, "positive", "是否能用公告、数据、成交、后续结果验证"),
    ("噪音风险", "noise_risk", 0.10, "negative", "是否制造焦虑、冲动、FOMO 或大量无效信息"),
    ("及时性", "timeliness", 0.05, "positive", "是否足够早，而不是事后解释"),
    ("纪律友好度", "discipline_friendliness", 0.05, "positive", "是否帮助我遵守盘前计划和风控纪律"),
]

DEFAULT_INFORMATION_SOURCES = [
    {
        "source_name": "自己",
        "source_type": "self",
        "platform": "自己",
        "default_tier": "top",
        "main_topics": "自我判断, 交易复盘, 操作规则",
        "strengths": "最了解自身仓位、约束和执行背景",
        "weaknesses": "容易受情绪、近期盈亏和持仓偏见影响",
    },
    {
        "source_name": "Codex",
        "source_type": "ai",
        "platform": "Codex",
        "default_tier": "elite",
        "main_topics": "代码实现, 数据整理, 本地规则检查",
        "strengths": "执行稳定、可复查、适合做结构化整理和本地自动化",
        "weaknesses": "不应替代真实市场验证和最终交易判断",
    },
    {
        "source_name": "GPT",
        "source_type": "ai",
        "platform": "GPT",
        "default_tier": "elite",
        "main_topics": "信息整理, 研究辅助, 观点拆解",
        "strengths": "适合总结、归纳和提出检查清单",
        "weaknesses": "可能产生不准确推断，必须保留人工验证",
    }
]


PRIORITY_TIERS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS priority_tiers (
    tier_code VARCHAR PRIMARY KEY,
    tier_name VARCHAR,
    score INTEGER,
    sort_order INTEGER,
    description TEXT,
    default_action TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


INFORMATION_SOURCES_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS information_sources (
    source_id VARCHAR PRIMARY KEY,

    source_name VARCHAR,
    source_type VARCHAR,
    platform VARCHAR,
    handle VARCHAR,
    homepage_url TEXT,

    default_tier VARCHAR,
    current_score DOUBLE,
    current_tier VARCHAR,

    manual_score DOUBLE,
    manual_tier VARCHAR,
    manual_rating_reason TEXT,

    historical_accuracy_score INTEGER,
    information_edge_score INTEGER,
    decision_helpfulness_score INTEGER,
    verifiability_score INTEGER,
    timeliness_score INTEGER,
    discipline_friendliness_score INTEGER,

    main_topics TEXT,
    strengths TEXT,
    weaknesses TEXT,

    noise_risk_score INTEGER,
    usefulness_score INTEGER,
    verification_score INTEGER,
    independence_score INTEGER,

    typical_use TEXT,
    avoid_use TEXT,
    premarket_visibility VARCHAR,
    attention_policy VARCHAR,

    last_manual_rating_date DATE,
    next_review_date DATE,
    rating_updated_at TIMESTAMP,

    active BOOLEAN,
    mute BOOLEAN,

    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


PRIORITY_RATING_DICTIONARY_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS priority_rating_dictionary (
    rating_label VARCHAR PRIMARY KEY,
    rating_score DOUBLE,
    rating_order INTEGER,
    description TEXT,
    active BOOLEAN,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


PRIORITY_SOURCES_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS priority_sources (
    source_id VARCHAR PRIMARY KEY,
    source_name VARCHAR,
    source_type VARCHAR,
    platform VARCHAR,
    handle VARCHAR,
    homepage_url TEXT,

    source_rating VARCHAR,
    source_score DOUBLE,
    active BOOLEAN,

    source_from VARCHAR,
    source_ref VARCHAR,
    notes TEXT,

    sample_count INTEGER,
    useful_count INTEGER,
    noise_count INTEGER,
    feedback_count INTEGER,
    hit_rate DOUBLE,
    noise_rate DOUBLE,
    avg_item_score DOUBLE,

    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


PRIORITY_ITEMS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS priority_items (
    item_id VARCHAR PRIMARY KEY,
    item_date DATE,

    source_id VARCHAR,
    source_name VARCHAR,
    source_type VARCHAR,

    item_title TEXT,
    raw_text TEXT,
    summary TEXT,

    item_category VARCHAR,
    target_type VARCHAR,
    target_id VARCHAR,
    security_code VARCHAR,
    company_name VARCHAR,

    topic_tags TEXT,
    strategy_tags TEXT,

    evidence_level VARCHAR,
    reliability_level VARCHAR,
    materiality VARCHAR,
    urgency VARCHAR,
    actionability VARCHAR,

    source_tier VARCHAR,
    item_tier VARCHAR,
    priority_score DOUBLE,

    is_rumor BOOLEAN,
    is_noise BOOLEAN,
    is_self_judgment BOOLEAN,

    selected_for_research BOOLEAN,
    selected_for_premarket BOOLEAN,
    blocked_for_trading BOOLEAN,
    block_reason TEXT,

    verification_status VARCHAR,
    suggested_action VARCHAR,

    linked_document_id VARCHAR,
    linked_snowball_item_id VARCHAR,
    linked_plan_id VARCHAR,
    linked_trade_id VARCHAR,

    human_note TEXT,

    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


PRIORITY_KNOWLEDGE_CARDS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS priority_knowledge_cards (
    card_id VARCHAR PRIMARY KEY,
    card_date DATE,
    card_category VARCHAR,
    title TEXT,
    content TEXT,
    rule_text TEXT,

    source_id VARCHAR,
    source_name VARCHAR,
    source_rating VARCHAR,
    card_rating VARCHAR,
    priority_level VARCHAR,
    priority_score DOUBLE,

    tags TEXT,
    related_table VARCHAR,
    related_id VARCHAR,
    active BOOLEAN,
    review_status VARCHAR,
    human_note TEXT,

    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


KNOWLEDGE_CARDS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS knowledge_cards (
    knowledge_id VARCHAR PRIMARY KEY,

    title TEXT,
    domain VARCHAR,
    card_type VARCHAR,

    content TEXT,
    when_to_use TEXT,
    when_not_to_use TEXT,
    examples TEXT,
    counter_examples TEXT,

    tier VARCHAR,
    priority_score DOUBLE,

    evidence TEXT,
    linked_item_ids TEXT,
    linked_trade_ids TEXT,

    active BOOLEAN,
    last_review_date DATE,

    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


PRIORITY_FEEDBACK_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS priority_feedback (
    feedback_id VARCHAR PRIMARY KEY,

    item_id VARCHAR,
    source_id VARCHAR,

    feedback_date DATE,

    outcome VARCHAR,
    helpfulness_score INTEGER,
    noise_score INTEGER,
    pnl_impact DOUBLE,
    decision_impact VARCHAR,

    used_in_research BOOLEAN,
    used_in_premarket BOOLEAN,
    used_in_trade BOOLEAN,

    final_tier VARCHAR,
    lesson TEXT,

    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


SOURCE_SCORE_SNAPSHOTS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS source_score_snapshots (
    snapshot_id VARCHAR PRIMARY KEY,
    source_id VARCHAR,
    snapshot_date DATE,

    item_count INTEGER,
    feedback_count INTEGER,

    avg_helpfulness DOUBLE,
    avg_noise DOUBLE,
    correct_count INTEGER,
    wrong_count INTEGER,
    harmful_count INTEGER,

    score DOUBLE,
    tier VARCHAR,

    created_at TIMESTAMP
)
"""


SOURCE_RATING_STANDARDS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS source_rating_standards (
    standard_id VARCHAR PRIMARY KEY,
    tier_code VARCHAR,
    tier_name VARCHAR,
    score INTEGER,
    sort_order INTEGER,
    criteria TEXT,
    positive_examples TEXT,
    negative_examples TEXT,
    default_action VARCHAR,
    active BOOLEAN,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


SOURCE_RATING_CRITERIA_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS source_rating_criteria (
    criterion_id VARCHAR PRIMARY KEY,

    criterion_name VARCHAR,
    criterion_code VARCHAR,
    weight DOUBLE,

    direction VARCHAR,
    description TEXT,
    scoring_guide TEXT,

    active BOOLEAN,
    sort_order INTEGER,

    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


SOURCE_MANUAL_RATINGS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS source_manual_ratings (
    rating_id VARCHAR PRIMARY KEY,

    source_id VARCHAR,
    rating_date DATE,

    manual_tier VARCHAR,
    manual_score DOUBLE,

    historical_accuracy_score INTEGER,
    information_edge_score INTEGER,
    decision_helpfulness_score INTEGER,
    verifiability_score INTEGER,
    noise_risk_score INTEGER,
    timeliness_score INTEGER,
    discipline_friendliness_score INTEGER,

    rating_reason TEXT,
    typical_use TEXT,
    avoid_use TEXT,

    premarket_visibility VARCHAR,
    attention_policy VARCHAR,

    reviewer VARCHAR,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


DAILY_ATTENTION_BOARDS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS daily_attention_boards (
    board_id VARCHAR PRIMARY KEY,

    board_date DATE,

    focus_items TEXT,
    verify_only_items TEXT,
    filter_items TEXT,

    focus_source_ids TEXT,
    filter_source_ids TEXT,

    generated_from VARCHAR,
    human_note TEXT,

    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
"""


SOURCE_COLUMNS = [
    "source_id",
    "source_name",
    "source_type",
    "platform",
    "handle",
    "homepage_url",
    "source_rating",
    "source_score",
    "active",
    "source_from",
    "source_ref",
    "notes",
    "sample_count",
    "useful_count",
    "noise_count",
    "feedback_count",
    "hit_rate",
    "noise_rate",
    "avg_item_score",
    "created_at",
    "updated_at",
]

INFORMATION_SOURCE_COLUMNS = [
    "source_id",
    "source_name",
    "source_type",
    "platform",
    "handle",
    "homepage_url",
    "default_tier",
    "current_score",
    "current_tier",
    "manual_score",
    "manual_tier",
    "manual_rating_reason",
    "historical_accuracy_score",
    "information_edge_score",
    "decision_helpfulness_score",
    "verifiability_score",
    "noise_risk_score",
    "timeliness_score",
    "discipline_friendliness_score",
    "main_topics",
    "strengths",
    "weaknesses",
    "usefulness_score",
    "verification_score",
    "independence_score",
    "typical_use",
    "avoid_use",
    "premarket_visibility",
    "attention_policy",
    "last_manual_rating_date",
    "next_review_date",
    "rating_updated_at",
    "active",
    "mute",
    "created_at",
    "updated_at",
]

INFORMATION_SOURCE_COLUMN_TYPES = {
    "source_id": "VARCHAR",
    "source_name": "VARCHAR",
    "source_type": "VARCHAR",
    "platform": "VARCHAR",
    "handle": "VARCHAR",
    "homepage_url": "TEXT",
    "default_tier": "VARCHAR",
    "current_score": "DOUBLE",
    "current_tier": "VARCHAR",
    "manual_score": "DOUBLE",
    "manual_tier": "VARCHAR",
    "manual_rating_reason": "TEXT",
    "historical_accuracy_score": "INTEGER",
    "information_edge_score": "INTEGER",
    "decision_helpfulness_score": "INTEGER",
    "verifiability_score": "INTEGER",
    "noise_risk_score": "INTEGER",
    "timeliness_score": "INTEGER",
    "discipline_friendliness_score": "INTEGER",
    "main_topics": "TEXT",
    "strengths": "TEXT",
    "weaknesses": "TEXT",
    "usefulness_score": "INTEGER",
    "verification_score": "INTEGER",
    "independence_score": "INTEGER",
    "typical_use": "TEXT",
    "avoid_use": "TEXT",
    "premarket_visibility": "VARCHAR",
    "attention_policy": "VARCHAR",
    "last_manual_rating_date": "DATE",
    "next_review_date": "DATE",
    "rating_updated_at": "TIMESTAMP",
    "active": "BOOLEAN",
    "mute": "BOOLEAN",
    "created_at": "TIMESTAMP",
    "updated_at": "TIMESTAMP",
}

SOURCE_RATING_STANDARD_COLUMNS = [
    "standard_id",
    "tier_code",
    "tier_name",
    "score",
    "sort_order",
    "criteria",
    "positive_examples",
    "negative_examples",
    "default_action",
    "active",
    "created_at",
    "updated_at",
]

SOURCE_RATING_CRITERIA_COLUMNS = [
    "criterion_id",
    "criterion_name",
    "criterion_code",
    "weight",
    "direction",
    "description",
    "scoring_guide",
    "active",
    "sort_order",
    "created_at",
    "updated_at",
]

SOURCE_MANUAL_RATING_COLUMNS = [
    "rating_id",
    "source_id",
    "rating_date",
    "manual_tier",
    "manual_score",
    "historical_accuracy_score",
    "information_edge_score",
    "decision_helpfulness_score",
    "verifiability_score",
    "noise_risk_score",
    "timeliness_score",
    "discipline_friendliness_score",
    "rating_reason",
    "typical_use",
    "avoid_use",
    "premarket_visibility",
    "attention_policy",
    "reviewer",
    "created_at",
    "updated_at",
]

SOURCE_MANUAL_RATING_COLUMN_TYPES = {
    "rating_id": "VARCHAR",
    "source_id": "VARCHAR",
    "rating_date": "DATE",
    "manual_tier": "VARCHAR",
    "manual_score": "DOUBLE",
    "historical_accuracy_score": "INTEGER",
    "information_edge_score": "INTEGER",
    "decision_helpfulness_score": "INTEGER",
    "verifiability_score": "INTEGER",
    "noise_risk_score": "INTEGER",
    "timeliness_score": "INTEGER",
    "discipline_friendliness_score": "INTEGER",
    "rating_reason": "TEXT",
    "typical_use": "TEXT",
    "avoid_use": "TEXT",
    "premarket_visibility": "VARCHAR",
    "attention_policy": "VARCHAR",
    "reviewer": "VARCHAR",
    "created_at": "TIMESTAMP",
    "updated_at": "TIMESTAMP",
}

SOURCE_MANUAL_RATING_COMPAT_COLUMNS = {
    "source_name": "VARCHAR",
    "source_type": "VARCHAR",
    "platform": "VARCHAR",
    "handle": "VARCHAR",
    "tier": "VARCHAR",
    "score": "DOUBLE",
    "reason": "TEXT",
    "strengths": "TEXT",
    "weaknesses": "TEXT",
    "usefulness_score": "INTEGER",
    "verification_score": "INTEGER",
    "independence_score": "INTEGER",
    "mute": "BOOLEAN",
    "active": "BOOLEAN",
}

DAILY_ATTENTION_BOARD_COLUMNS = [
    "board_id",
    "board_date",
    "focus_items",
    "verify_only_items",
    "filter_items",
    "focus_source_ids",
    "filter_source_ids",
    "generated_from",
    "human_note",
    "created_at",
    "updated_at",
]

DAILY_ATTENTION_BOARD_COLUMN_TYPES = {
    "board_id": "VARCHAR",
    "board_date": "DATE",
    "focus_items": "TEXT",
    "verify_only_items": "TEXT",
    "filter_items": "TEXT",
    "focus_source_ids": "TEXT",
    "filter_source_ids": "TEXT",
    "generated_from": "VARCHAR",
    "human_note": "TEXT",
    "created_at": "TIMESTAMP",
    "updated_at": "TIMESTAMP",
}

ITEM_COLUMNS = [
    "item_id",
    "item_date",
    "source_id",
    "source_name",
    "source_type",
    "item_title",
    "raw_text",
    "summary",
    "item_category",
    "target_type",
    "target_id",
    "security_code",
    "company_name",
    "topic_tags",
    "strategy_tags",
    "evidence_level",
    "reliability_level",
    "materiality",
    "urgency",
    "actionability",
    "source_tier",
    "item_tier",
    "priority_score",
    "is_rumor",
    "is_noise",
    "is_self_judgment",
    "selected_for_research",
    "selected_for_premarket",
    "blocked_for_trading",
    "block_reason",
    "verification_status",
    "suggested_action",
    "linked_document_id",
    "linked_snowball_item_id",
    "linked_plan_id",
    "linked_trade_id",
    "human_note",
    "created_at",
    "updated_at",
]

ITEM_COMPAT_COLUMNS = [
    "info_category",
    "title",
    "source_rating",
    "item_rating",
    "item_score",
    "priority_level",
    "usefulness",
    "confidence_level",
    "action_suggestion",
    "is_actionable",
    "related_table",
    "related_id",
    "upstream_url",
    "review_status",
    "feedback_status",
]

PRIORITY_ITEM_COLUMN_TYPES = {
    "item_id": "VARCHAR",
    "item_date": "DATE",
    "source_id": "VARCHAR",
    "source_name": "VARCHAR",
    "source_type": "VARCHAR",
    "item_title": "TEXT",
    "raw_text": "TEXT",
    "summary": "TEXT",
    "item_category": "VARCHAR",
    "target_type": "VARCHAR",
    "target_id": "VARCHAR",
    "security_code": "VARCHAR",
    "company_name": "VARCHAR",
    "topic_tags": "TEXT",
    "strategy_tags": "TEXT",
    "evidence_level": "VARCHAR",
    "reliability_level": "VARCHAR",
    "materiality": "VARCHAR",
    "urgency": "VARCHAR",
    "actionability": "VARCHAR",
    "source_tier": "VARCHAR",
    "item_tier": "VARCHAR",
    "priority_score": "DOUBLE",
    "is_rumor": "BOOLEAN",
    "is_noise": "BOOLEAN",
    "is_self_judgment": "BOOLEAN",
    "selected_for_research": "BOOLEAN",
    "selected_for_premarket": "BOOLEAN",
    "blocked_for_trading": "BOOLEAN",
    "block_reason": "TEXT",
    "verification_status": "VARCHAR",
    "suggested_action": "VARCHAR",
    "linked_document_id": "VARCHAR",
    "linked_snowball_item_id": "VARCHAR",
    "linked_plan_id": "VARCHAR",
    "linked_trade_id": "VARCHAR",
    "human_note": "TEXT",
    "created_at": "TIMESTAMP",
    "updated_at": "TIMESTAMP",
}

PRIORITY_FEEDBACK_COLUMN_TYPES = {
    "feedback_id": "VARCHAR",
    "item_id": "VARCHAR",
    "source_id": "VARCHAR",
    "feedback_date": "DATE",
    "outcome": "VARCHAR",
    "helpfulness_score": "INTEGER",
    "noise_score": "INTEGER",
    "pnl_impact": "DOUBLE",
    "decision_impact": "VARCHAR",
    "used_in_research": "BOOLEAN",
    "used_in_premarket": "BOOLEAN",
    "used_in_trade": "BOOLEAN",
    "final_tier": "VARCHAR",
    "lesson": "TEXT",
    "created_at": "TIMESTAMP",
    "updated_at": "TIMESTAMP",
}

KNOWLEDGE_CARD_COLUMNS = [
    "card_id",
    "card_date",
    "card_category",
    "title",
    "content",
    "rule_text",
    "source_id",
    "source_name",
    "source_rating",
    "card_rating",
    "priority_level",
    "priority_score",
    "tags",
    "related_table",
    "related_id",
    "active",
    "review_status",
    "human_note",
    "created_at",
    "updated_at",
]

KNOWLEDGE_CARD_STORAGE_COLUMNS = [
    "knowledge_id",
    "title",
    "domain",
    "card_type",
    "content",
    "when_to_use",
    "when_not_to_use",
    "examples",
    "counter_examples",
    "tier",
    "priority_score",
    "evidence",
    "linked_item_ids",
    "linked_trade_ids",
    "active",
    "last_review_date",
    "created_at",
    "updated_at",
]

FEEDBACK_COLUMNS = [
    "feedback_id",
    "item_id",
    "source_id",
    "feedback_date",
    "outcome",
    "helpfulness_score",
    "noise_score",
    "pnl_impact",
    "decision_impact",
    "used_in_research",
    "used_in_premarket",
    "used_in_trade",
    "final_tier",
    "lesson",
    "created_at",
    "updated_at",
]

FEEDBACK_COMPAT_COLUMNS = [
    "card_id",
    "rating_after",
    "usefulness_after",
    "priority_after",
    "was_useful",
    "was_noise",
    "result_note",
]


def ensure_priority_schema(con) -> None:
    con.execute(PRIORITY_TIERS_SCHEMA_SQL)
    con.execute(INFORMATION_SOURCES_SCHEMA_SQL)
    con.execute(PRIORITY_RATING_DICTIONARY_SCHEMA_SQL)
    con.execute(PRIORITY_SOURCES_SCHEMA_SQL)
    con.execute(PRIORITY_ITEMS_SCHEMA_SQL)
    con.execute(KNOWLEDGE_CARDS_SCHEMA_SQL)
    con.execute(PRIORITY_KNOWLEDGE_CARDS_SCHEMA_SQL)
    con.execute(PRIORITY_FEEDBACK_SCHEMA_SQL)
    con.execute(SOURCE_SCORE_SNAPSHOTS_SCHEMA_SQL)
    con.execute(SOURCE_RATING_STANDARDS_SCHEMA_SQL)
    con.execute(SOURCE_RATING_CRITERIA_SCHEMA_SQL)
    con.execute(SOURCE_MANUAL_RATINGS_SCHEMA_SQL)
    con.execute(DAILY_ATTENTION_BOARDS_SCHEMA_SQL)
    migrate_information_sources_schema(con)
    migrate_source_manual_ratings_schema(con)
    migrate_daily_attention_boards_schema(con)
    migrate_priority_items_schema(con)
    migrate_knowledge_cards_schema(con)
    migrate_priority_feedback_schema(con)
    init_priority_tiers(con)
    init_source_rating_criteria(con)
    init_source_rating_standards(con)
    init_information_sources(con)
    init_rating_dictionary(con)
    con.execute("UPDATE information_sources SET active = COALESCE(active, TRUE) WHERE active IS NULL")
    con.execute("UPDATE information_sources SET mute = COALESCE(mute, FALSE) WHERE mute IS NULL")
    con.execute("UPDATE information_sources SET default_tier = COALESCE(default_tier, 'npc') WHERE default_tier IS NULL")
    con.execute("UPDATE information_sources SET current_tier = COALESCE(current_tier, default_tier, 'npc') WHERE current_tier IS NULL")
    con.execute("UPDATE information_sources SET current_score = COALESCE(current_score, 35) WHERE current_score IS NULL")
    con.execute("UPDATE information_sources SET noise_risk_score = COALESCE(noise_risk_score, 50) WHERE noise_risk_score IS NULL")
    con.execute("UPDATE information_sources SET usefulness_score = COALESCE(usefulness_score, 50) WHERE usefulness_score IS NULL")
    con.execute("UPDATE information_sources SET verification_score = COALESCE(verification_score, 50) WHERE verification_score IS NULL")
    con.execute("UPDATE information_sources SET independence_score = COALESCE(independence_score, 50) WHERE independence_score IS NULL")
    con.execute("UPDATE information_sources SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE information_sources SET updated_at = COALESCE(updated_at, created_at) WHERE updated_at IS NULL")
    con.execute("UPDATE priority_sources SET source_rating = COALESCE(source_rating, 'NPC') WHERE source_rating IS NULL")
    con.execute("UPDATE priority_sources SET active = COALESCE(active, TRUE) WHERE active IS NULL")
    con.execute("UPDATE priority_sources SET source_score = COALESCE(source_score, 35) WHERE source_score IS NULL")
    con.execute("UPDATE priority_sources SET sample_count = COALESCE(sample_count, 0) WHERE sample_count IS NULL")
    con.execute("UPDATE priority_sources SET useful_count = COALESCE(useful_count, 0) WHERE useful_count IS NULL")
    con.execute("UPDATE priority_sources SET noise_count = COALESCE(noise_count, 0) WHERE noise_count IS NULL")
    con.execute("UPDATE priority_sources SET feedback_count = COALESCE(feedback_count, 0) WHERE feedback_count IS NULL")
    con.execute("UPDATE priority_sources SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE priority_sources SET updated_at = COALESCE(updated_at, created_at) WHERE updated_at IS NULL")
    con.execute("UPDATE priority_items SET item_tier = COALESCE(item_tier, 'npc') WHERE item_tier IS NULL")
    con.execute("UPDATE priority_items SET source_tier = COALESCE(source_tier, 'npc') WHERE source_tier IS NULL")
    con.execute("UPDATE priority_items SET item_category = COALESCE(item_category, 'fact') WHERE item_category IS NULL")
    con.execute("UPDATE priority_items SET target_type = COALESCE(target_type, 'other') WHERE target_type IS NULL")
    con.execute("UPDATE priority_items SET evidence_level = COALESCE(evidence_level, 'unknown') WHERE evidence_level IS NULL")
    con.execute("UPDATE priority_items SET reliability_level = COALESCE(reliability_level, 'unknown') WHERE reliability_level IS NULL")
    con.execute("UPDATE priority_items SET materiality = COALESCE(materiality, 'unknown') WHERE materiality IS NULL")
    con.execute("UPDATE priority_items SET urgency = COALESCE(urgency, 'later') WHERE urgency IS NULL")
    con.execute("UPDATE priority_items SET actionability = COALESCE(actionability, 'watch') WHERE actionability IS NULL")
    con.execute("UPDATE priority_items SET verification_status = COALESCE(verification_status, 'unverified') WHERE verification_status IS NULL")
    con.execute("UPDATE priority_items SET suggested_action = COALESCE(suggested_action, 'monitor') WHERE suggested_action IS NULL")
    con.execute("UPDATE priority_items SET is_rumor = COALESCE(is_rumor, FALSE) WHERE is_rumor IS NULL")
    con.execute("UPDATE priority_items SET is_noise = COALESCE(is_noise, FALSE) WHERE is_noise IS NULL")
    con.execute("UPDATE priority_items SET is_self_judgment = COALESCE(is_self_judgment, FALSE) WHERE is_self_judgment IS NULL")
    con.execute("UPDATE priority_items SET selected_for_research = COALESCE(selected_for_research, FALSE) WHERE selected_for_research IS NULL")
    con.execute("UPDATE priority_items SET selected_for_premarket = COALESCE(selected_for_premarket, FALSE) WHERE selected_for_premarket IS NULL")
    con.execute("UPDATE priority_items SET blocked_for_trading = COALESCE(blocked_for_trading, FALSE) WHERE blocked_for_trading IS NULL")
    con.execute("UPDATE priority_items SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE priority_items SET updated_at = COALESCE(updated_at, created_at) WHERE updated_at IS NULL")
    con.execute("UPDATE priority_knowledge_cards SET card_rating = COALESCE(card_rating, 'NPC') WHERE card_rating IS NULL")
    con.execute("UPDATE priority_knowledge_cards SET priority_level = COALESCE(priority_level, 'P2') WHERE priority_level IS NULL")
    con.execute("UPDATE priority_knowledge_cards SET active = COALESCE(active, TRUE) WHERE active IS NULL")
    con.execute("UPDATE priority_knowledge_cards SET review_status = COALESCE(review_status, '有效') WHERE review_status IS NULL")
    con.execute("UPDATE priority_knowledge_cards SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE priority_knowledge_cards SET updated_at = COALESCE(updated_at, created_at) WHERE updated_at IS NULL")
    con.execute("UPDATE knowledge_cards SET active = COALESCE(active, TRUE) WHERE active IS NULL")
    con.execute("UPDATE knowledge_cards SET tier = COALESCE(tier, 'npc') WHERE tier IS NULL")
    con.execute("UPDATE knowledge_cards SET priority_score = COALESCE(priority_score, 35) WHERE priority_score IS NULL")
    con.execute("UPDATE knowledge_cards SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE knowledge_cards SET updated_at = COALESCE(updated_at, created_at) WHERE updated_at IS NULL")
    con.execute("UPDATE priority_feedback SET outcome = COALESCE(outcome, 'unverifiable') WHERE outcome IS NULL")
    con.execute("UPDATE priority_feedback SET helpfulness_score = COALESCE(helpfulness_score, 0) WHERE helpfulness_score IS NULL")
    con.execute("UPDATE priority_feedback SET noise_score = COALESCE(noise_score, 0) WHERE noise_score IS NULL")
    con.execute("UPDATE priority_feedback SET decision_impact = COALESCE(decision_impact, 'neutral') WHERE decision_impact IS NULL")
    con.execute("UPDATE priority_feedback SET used_in_research = COALESCE(used_in_research, FALSE) WHERE used_in_research IS NULL")
    con.execute("UPDATE priority_feedback SET used_in_premarket = COALESCE(used_in_premarket, FALSE) WHERE used_in_premarket IS NULL")
    con.execute("UPDATE priority_feedback SET used_in_trade = COALESCE(used_in_trade, FALSE) WHERE used_in_trade IS NULL")
    con.execute("UPDATE priority_feedback SET final_tier = COALESCE(final_tier, 'npc') WHERE final_tier IS NULL")
    con.execute("UPDATE priority_feedback SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE priority_feedback SET updated_at = COALESCE(updated_at, created_at) WHERE updated_at IS NULL")
    con.execute("UPDATE source_rating_standards SET active = COALESCE(active, TRUE) WHERE active IS NULL")
    con.execute("UPDATE source_rating_standards SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE source_rating_standards SET updated_at = COALESCE(updated_at, created_at) WHERE updated_at IS NULL")
    con.execute("UPDATE source_rating_criteria SET active = COALESCE(active, TRUE) WHERE active IS NULL")
    con.execute("UPDATE source_rating_criteria SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE source_rating_criteria SET updated_at = COALESCE(updated_at, created_at) WHERE updated_at IS NULL")
    con.execute("UPDATE source_manual_ratings SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE source_manual_ratings SET updated_at = COALESCE(updated_at, created_at) WHERE updated_at IS NULL")
    con.execute("CREATE INDEX IF NOT EXISTS idx_priority_sources_name ON priority_sources(source_name)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_information_sources_name ON information_sources(source_name)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_information_sources_platform_handle ON information_sources(platform, handle)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_information_sources_platform_name ON information_sources(platform, source_name)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_priority_items_source ON priority_items(source_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_priority_items_snowball ON priority_items(linked_snowball_item_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_priority_items_document ON priority_items(linked_document_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_priority_items_plan ON priority_items(linked_plan_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_priority_items_score ON priority_items(priority_score)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_priority_cards_source ON priority_knowledge_cards(source_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_knowledge_cards_domain ON knowledge_cards(domain)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_knowledge_cards_score ON knowledge_cards(priority_score)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_priority_feedback_item ON priority_feedback(item_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_priority_feedback_source ON priority_feedback(source_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_source_score_snapshots_source_date ON source_score_snapshots(source_id, snapshot_date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_source_rating_standards_tier ON source_rating_standards(tier_code)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_source_rating_criteria_code ON source_rating_criteria(criterion_code)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_source_manual_ratings_source ON source_manual_ratings(source_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_source_manual_ratings_date ON source_manual_ratings(rating_date)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_daily_attention_boards_date ON daily_attention_boards(board_date)")
    refresh_source_scores(con)


def init_rating_dictionary(con) -> None:
    con.execute(PRIORITY_RATING_DICTIONARY_SCHEMA_SQL)
    for label, score, order, description in RATING_ROWS:
        exists = con.execute(
            "SELECT COUNT(*) FROM priority_rating_dictionary WHERE rating_label = ?",
            [label],
        ).fetchone()[0]
        if exists:
            con.execute(
                """
                UPDATE priority_rating_dictionary
                SET rating_score = ?, rating_order = ?, description = ?, active = TRUE,
                    updated_at = current_timestamp
                WHERE rating_label = ?
                """,
                [score, order, description, label],
            )
        else:
            con.execute(
                """
                INSERT INTO priority_rating_dictionary (
                    rating_label, rating_score, rating_order, description, active, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, TRUE, current_timestamp, current_timestamp)
                """,
                [label, score, order, description],
    )


def init_priority_tiers(con) -> None:
    con.execute(PRIORITY_TIERS_SCHEMA_SQL)
    for tier_code, tier_name, score, sort_order, description, default_action in PRIORITY_TIER_ROWS:
        exists = con.execute(
            "SELECT COUNT(*) FROM priority_tiers WHERE tier_code = ?",
            [tier_code],
        ).fetchone()[0]
        if exists:
            con.execute(
                """
                UPDATE priority_tiers
                SET tier_name = ?,
                    score = ?,
                    sort_order = ?,
                    description = COALESCE(description, ?),
                    default_action = COALESCE(default_action, ?),
                    updated_at = current_timestamp
                WHERE tier_code = ?
                """,
                [tier_name, score, sort_order, description, default_action, tier_code],
            )
        else:
            con.execute(
                """
                INSERT INTO priority_tiers (
                    tier_code, tier_name, score, sort_order, description,
                    default_action, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, current_timestamp, current_timestamp)
                """,
                [tier_code, tier_name, score, sort_order, description, default_action],
            )


def list_priority_tiers(con) -> pd.DataFrame:
    ensure_priority_schema_no_refresh(con)
    init_priority_tiers(con)
    return con.execute(
        """
        SELECT *
        FROM priority_tiers
        ORDER BY sort_order
        """
    ).df()


def init_source_rating_criteria(con) -> None:
    con.execute(SOURCE_RATING_CRITERIA_SCHEMA_SQL)
    for sort_order, (criterion_name, criterion_code, weight, direction, description) in enumerate(SOURCE_RATING_CRITERIA_ROWS, start=1):
        existing = con.execute(
            "SELECT criterion_id FROM source_rating_criteria WHERE criterion_code = ? LIMIT 1",
            [criterion_code],
        ).fetchone()
        if existing:
            con.execute(
                """
                UPDATE source_rating_criteria
                SET criterion_name = ?,
                    direction = ?,
                    description = COALESCE(description, ?),
                    weight = COALESCE(weight, ?),
                    sort_order = COALESCE(sort_order, ?),
                    active = COALESCE(active, TRUE),
                    updated_at = current_timestamp
                WHERE criterion_id = ?
                """,
                [criterion_name, direction, description, weight, sort_order, existing[0]],
            )
        else:
            con.execute(
                """
                INSERT INTO source_rating_criteria (
                    criterion_id, criterion_name, criterion_code, weight, direction,
                    description, scoring_guide, active, sort_order, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, NULL, TRUE, ?, current_timestamp, current_timestamp)
                """,
                [str(uuid.uuid4()), criterion_name, criterion_code, weight, direction, description, sort_order],
            )


def list_source_rating_criteria(con, active_only: bool = False) -> pd.DataFrame:
    ensure_priority_schema_no_refresh(con)
    init_source_rating_criteria(con)
    where = "WHERE COALESCE(active, TRUE)" if active_only else ""
    return _ensure_columns(
        con.execute(
            f"""
            SELECT *
            FROM source_rating_criteria
            {where}
            ORDER BY sort_order, criterion_name
            """
        ).df(),
        SOURCE_RATING_CRITERIA_COLUMNS,
    )


def upsert_source_rating_criterion(con, data: dict[str, Any]) -> str:
    ensure_priority_schema_no_refresh(con)
    criterion_id = _text(data.get("criterion_id"))
    criterion_code = _none_if_empty(data.get("criterion_code"))
    if not criterion_id and criterion_code:
        existing = con.execute(
            "SELECT criterion_id FROM source_rating_criteria WHERE criterion_code = ? LIMIT 1",
            [criterion_code],
        ).fetchone()
        criterion_id = existing[0] if existing else ""
    criterion_id = criterion_id or str(uuid.uuid4())
    criterion_name = _none_if_empty(data.get("criterion_name")) or criterion_code or "未命名标准"
    criterion_code = criterion_code or criterion_name
    direction = _text(data.get("direction")).lower()
    direction = direction if direction in {"positive", "negative"} else "positive"
    values = {
        "criterion_id": criterion_id,
        "criterion_name": criterion_name,
        "criterion_code": criterion_code,
        "weight": _float_or(data.get("weight"), 0),
        "direction": direction,
        "description": _none_if_empty(data.get("description")),
        "scoring_guide": _none_if_empty(data.get("scoring_guide")),
        "active": _bool(data.get("active"), True),
        "sort_order": _clamp_int(data.get("sort_order"), 99, 1, 999),
    }
    exists = con.execute(
        "SELECT COUNT(*) FROM source_rating_criteria WHERE criterion_id = ?",
        [criterion_id],
    ).fetchone()[0] > 0
    if exists:
        con.execute(
            """
            UPDATE source_rating_criteria
            SET criterion_name = ?, criterion_code = ?, weight = ?, direction = ?,
                description = ?, scoring_guide = ?, active = ?, sort_order = ?,
                updated_at = current_timestamp
            WHERE criterion_id = ?
            """,
            [
                values["criterion_name"], values["criterion_code"], values["weight"], values["direction"],
                values["description"], values["scoring_guide"], values["active"], values["sort_order"],
                criterion_id,
            ],
        )
    else:
        columns = [column for column in SOURCE_RATING_CRITERIA_COLUMNS if column not in {"created_at", "updated_at"}]
        params = [values[column] for column in columns]
        con.execute(
            f"INSERT INTO source_rating_criteria ({', '.join(columns)}, created_at, updated_at) VALUES ({', '.join(['?'] * len(columns))}, current_timestamp, current_timestamp)",
            params,
        )
    return criterion_id


def init_source_rating_standards(con) -> None:
    con.execute(SOURCE_RATING_STANDARDS_SCHEMA_SQL)
    for tier_code, tier_name, score, sort_order, description, default_action in PRIORITY_TIER_ROWS:
        existing = con.execute(
            "SELECT standard_id FROM source_rating_standards WHERE tier_code = ? LIMIT 1",
            [tier_code],
        ).fetchone()
        if existing:
            con.execute(
                """
                UPDATE source_rating_standards
                SET tier_name = ?,
                    score = ?,
                    sort_order = ?,
                    criteria = COALESCE(criteria, ?),
                    default_action = COALESCE(default_action, ?),
                    active = COALESCE(active, TRUE),
                    updated_at = current_timestamp
                WHERE standard_id = ?
                """,
                [tier_name, score, sort_order, description, default_action, existing[0]],
            )
        else:
            con.execute(
                """
                INSERT INTO source_rating_standards (
                    standard_id, tier_code, tier_name, score, sort_order, criteria,
                    positive_examples, negative_examples, default_action, active,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, NULL, NULL, ?, TRUE, current_timestamp, current_timestamp)
                """,
                [str(uuid.uuid4()), tier_code, tier_name, score, sort_order, description, default_action],
            )


def list_source_rating_standards(con, active_only: bool = False) -> pd.DataFrame:
    ensure_priority_schema_no_refresh(con)
    init_source_rating_standards(con)
    where = "WHERE COALESCE(active, TRUE)" if active_only else ""
    return _ensure_columns(
        con.execute(
            f"""
            SELECT *
            FROM source_rating_standards
            {where}
            ORDER BY sort_order
            """
        ).df(),
        SOURCE_RATING_STANDARD_COLUMNS,
    )


def upsert_source_rating_standard(con, data: dict[str, Any]) -> str:
    ensure_priority_schema_no_refresh(con)
    standard_id = _text(data.get("standard_id"))
    tier_code = normalize_tier_code(data.get("tier_code") or data.get("tier_name") or data.get("tier"))
    row = None
    if not standard_id:
        row = con.execute(
            "SELECT standard_id FROM source_rating_standards WHERE tier_code = ? LIMIT 1",
            [tier_code],
        ).fetchone()
        standard_id = row[0] if row else str(uuid.uuid4())
    tier_name = tier_name_from_code(tier_code)
    values = {
        "standard_id": standard_id,
        "tier_code": tier_code,
        "tier_name": tier_name,
        "score": _clamp_int(data.get("score"), tier_score(tier_code)),
        "sort_order": _clamp_int(data.get("sort_order"), priority_level_sort_order(tier_code), 1, 99),
        "criteria": _none_if_empty(data.get("criteria") or data.get("description")),
        "positive_examples": _none_if_empty(data.get("positive_examples")),
        "negative_examples": _none_if_empty(data.get("negative_examples")),
        "default_action": normalize_standard_action(data.get("default_action")),
        "active": _bool(data.get("active"), True),
    }
    exists = con.execute(
        "SELECT COUNT(*) FROM source_rating_standards WHERE standard_id = ?",
        [standard_id],
    ).fetchone()[0] > 0
    if exists:
        con.execute(
            """
            UPDATE source_rating_standards
            SET tier_code = ?, tier_name = ?, score = ?, sort_order = ?, criteria = ?,
                positive_examples = ?, negative_examples = ?, default_action = ?, active = ?,
                updated_at = current_timestamp
            WHERE standard_id = ?
            """,
            [
                values["tier_code"], values["tier_name"], values["score"], values["sort_order"],
                values["criteria"], values["positive_examples"], values["negative_examples"],
                values["default_action"], values["active"], standard_id,
            ],
        )
    else:
        columns = [column for column in SOURCE_RATING_STANDARD_COLUMNS if column not in {"created_at", "updated_at"}]
        params = [values[column] for column in columns]
        con.execute(
            f"INSERT INTO source_rating_standards ({', '.join(columns)}, created_at, updated_at) VALUES ({', '.join(['?'] * len(columns))}, current_timestamp, current_timestamp)",
            params,
        )
    return standard_id


def migrate_information_sources_schema(con) -> None:
    con.execute(INFORMATION_SOURCES_SCHEMA_SQL)
    for column, column_type in INFORMATION_SOURCE_COLUMN_TYPES.items():
        con.execute(f"ALTER TABLE information_sources ADD COLUMN IF NOT EXISTS {column} {column_type}")

    con.execute("UPDATE information_sources SET active = COALESCE(active, TRUE) WHERE active IS NULL")
    con.execute("UPDATE information_sources SET mute = COALESCE(mute, FALSE) WHERE mute IS NULL")
    con.execute("UPDATE information_sources SET default_tier = COALESCE(default_tier, 'npc') WHERE default_tier IS NULL")
    con.execute("UPDATE information_sources SET current_tier = COALESCE(current_tier, manual_tier, default_tier, 'npc') WHERE current_tier IS NULL")
    con.execute("UPDATE information_sources SET current_score = COALESCE(current_score, manual_score, 35) WHERE current_score IS NULL")
    con.execute("UPDATE information_sources SET manual_tier = COALESCE(manual_tier, current_tier, default_tier, 'npc') WHERE manual_tier IS NULL")
    con.execute("UPDATE information_sources SET manual_score = COALESCE(manual_score, current_score, 35) WHERE manual_score IS NULL")
    con.execute("UPDATE information_sources SET historical_accuracy_score = COALESCE(historical_accuracy_score, 50) WHERE historical_accuracy_score IS NULL")
    con.execute("UPDATE information_sources SET information_edge_score = COALESCE(information_edge_score, 50) WHERE information_edge_score IS NULL")
    con.execute("UPDATE information_sources SET decision_helpfulness_score = COALESCE(decision_helpfulness_score, 50) WHERE decision_helpfulness_score IS NULL")
    con.execute("UPDATE information_sources SET verifiability_score = COALESCE(verifiability_score, 50) WHERE verifiability_score IS NULL")
    con.execute("UPDATE information_sources SET noise_risk_score = COALESCE(noise_risk_score, 50) WHERE noise_risk_score IS NULL")
    con.execute("UPDATE information_sources SET timeliness_score = COALESCE(timeliness_score, 50) WHERE timeliness_score IS NULL")
    con.execute("UPDATE information_sources SET discipline_friendliness_score = COALESCE(discipline_friendliness_score, 50) WHERE discipline_friendliness_score IS NULL")
    con.execute("UPDATE information_sources SET usefulness_score = COALESCE(usefulness_score, decision_helpfulness_score, 50) WHERE usefulness_score IS NULL")
    con.execute("UPDATE information_sources SET verification_score = COALESCE(verification_score, verifiability_score, 50) WHERE verification_score IS NULL")
    con.execute("UPDATE information_sources SET independence_score = COALESCE(independence_score, information_edge_score, 50) WHERE independence_score IS NULL")
    con.execute(
        """
        UPDATE information_sources
        SET premarket_visibility = COALESCE(
            premarket_visibility,
            CASE WHEN COALESCE(mute, FALSE) THEN 'muted' ELSE 'only_high_priority' END
        )
        WHERE premarket_visibility IS NULL
        """
    )
    con.execute(
        """
        UPDATE information_sources
        SET attention_policy = COALESCE(
            attention_policy,
            CASE WHEN COALESCE(mute, FALSE) THEN 'mute' ELSE 'normal' END
        )
        WHERE attention_policy IS NULL
        """
    )
    con.execute("UPDATE information_sources SET rating_updated_at = COALESCE(rating_updated_at, updated_at, current_timestamp) WHERE rating_updated_at IS NULL")
    con.execute("UPDATE information_sources SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE information_sources SET updated_at = COALESCE(updated_at, created_at) WHERE updated_at IS NULL")


def migrate_source_manual_ratings_schema(con) -> None:
    con.execute(SOURCE_MANUAL_RATINGS_SCHEMA_SQL)
    for column, column_type in SOURCE_MANUAL_RATING_COLUMN_TYPES.items():
        con.execute(f"ALTER TABLE source_manual_ratings ADD COLUMN IF NOT EXISTS {column} {column_type}")
    for column, column_type in SOURCE_MANUAL_RATING_COMPAT_COLUMNS.items():
        con.execute(f"ALTER TABLE source_manual_ratings ADD COLUMN IF NOT EXISTS {column} {column_type}")
    if _has_column(con, "source_manual_ratings", "tier"):
        con.execute("UPDATE source_manual_ratings SET manual_tier = COALESCE(manual_tier, tier) WHERE manual_tier IS NULL")
    if _has_column(con, "source_manual_ratings", "score"):
        con.execute("UPDATE source_manual_ratings SET manual_score = COALESCE(manual_score, score) WHERE manual_score IS NULL")
    if _has_column(con, "source_manual_ratings", "reason"):
        con.execute("UPDATE source_manual_ratings SET rating_reason = COALESCE(rating_reason, reason) WHERE rating_reason IS NULL")
    if _has_column(con, "source_manual_ratings", "usefulness_score"):
        con.execute("UPDATE source_manual_ratings SET decision_helpfulness_score = COALESCE(decision_helpfulness_score, usefulness_score) WHERE decision_helpfulness_score IS NULL")
    if _has_column(con, "source_manual_ratings", "verification_score"):
        con.execute("UPDATE source_manual_ratings SET verifiability_score = COALESCE(verifiability_score, verification_score) WHERE verifiability_score IS NULL")
    con.execute("UPDATE source_manual_ratings SET manual_tier = COALESCE(manual_tier, 'npc') WHERE manual_tier IS NULL")
    con.execute("UPDATE source_manual_ratings SET manual_score = COALESCE(manual_score, 35) WHERE manual_score IS NULL")
    con.execute("UPDATE source_manual_ratings SET historical_accuracy_score = COALESCE(historical_accuracy_score, 50) WHERE historical_accuracy_score IS NULL")
    con.execute("UPDATE source_manual_ratings SET information_edge_score = COALESCE(information_edge_score, 50) WHERE information_edge_score IS NULL")
    con.execute("UPDATE source_manual_ratings SET decision_helpfulness_score = COALESCE(decision_helpfulness_score, 50) WHERE decision_helpfulness_score IS NULL")
    con.execute("UPDATE source_manual_ratings SET verifiability_score = COALESCE(verifiability_score, 50) WHERE verifiability_score IS NULL")
    con.execute("UPDATE source_manual_ratings SET noise_risk_score = COALESCE(noise_risk_score, 50) WHERE noise_risk_score IS NULL")
    con.execute("UPDATE source_manual_ratings SET timeliness_score = COALESCE(timeliness_score, 50) WHERE timeliness_score IS NULL")
    con.execute("UPDATE source_manual_ratings SET discipline_friendliness_score = COALESCE(discipline_friendliness_score, 50) WHERE discipline_friendliness_score IS NULL")
    con.execute("UPDATE source_manual_ratings SET premarket_visibility = COALESCE(premarket_visibility, 'only_high_priority') WHERE premarket_visibility IS NULL")
    con.execute("UPDATE source_manual_ratings SET attention_policy = COALESCE(attention_policy, 'normal') WHERE attention_policy IS NULL")
    con.execute("UPDATE source_manual_ratings SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE source_manual_ratings SET updated_at = COALESCE(updated_at, created_at) WHERE updated_at IS NULL")


def migrate_daily_attention_boards_schema(con) -> None:
    con.execute(DAILY_ATTENTION_BOARDS_SCHEMA_SQL)
    for column, column_type in DAILY_ATTENTION_BOARD_COLUMN_TYPES.items():
        con.execute(f"ALTER TABLE daily_attention_boards ADD COLUMN IF NOT EXISTS {column} {column_type}")
    con.execute("UPDATE daily_attention_boards SET generated_from = COALESCE(generated_from, 'manual') WHERE generated_from IS NULL")
    con.execute("UPDATE daily_attention_boards SET created_at = COALESCE(created_at, current_timestamp) WHERE created_at IS NULL")
    con.execute("UPDATE daily_attention_boards SET updated_at = COALESCE(updated_at, created_at) WHERE updated_at IS NULL")


def migrate_priority_items_schema(con) -> None:
    con.execute(PRIORITY_ITEMS_SCHEMA_SQL)
    for column, column_type in PRIORITY_ITEM_COLUMN_TYPES.items():
        con.execute(f"ALTER TABLE priority_items ADD COLUMN IF NOT EXISTS {column} {column_type}")
    if _has_column(con, "priority_items", "title"):
        con.execute("UPDATE priority_items SET item_title = COALESCE(item_title, title) WHERE item_title IS NULL")
    if _has_column(con, "priority_items", "info_category"):
        con.execute(
            """
            UPDATE priority_items
            SET item_category = COALESCE(
                item_category,
                CASE
                    WHEN info_category = '信息' THEN 'fact'
                    WHEN info_category = '知识' THEN 'knowledge'
                    WHEN info_category = '操作规则' THEN 'operation_rule'
                    WHEN info_category = '环境判断' THEN 'environment'
                    WHEN info_category = '自己判断' THEN 'self_judgment'
                    WHEN info_category = '他人建议' THEN 'opinion'
                    WHEN info_category = '交易复盘' THEN 'trade_idea'
                    WHEN info_category = '研究结论' THEN 'knowledge'
                    WHEN info_category = '盘前候选' THEN 'trade_idea'
                    WHEN lower(info_category) IN ('fact', 'opinion', 'rumor', 'self_judgment', 'environment', 'operation_rule', 'trade_idea', 'knowledge') THEN lower(info_category)
                    ELSE 'fact'
                END
            )
            WHERE item_category IS NULL
            """
        )
    if _has_column(con, "priority_items", "source_rating"):
        con.execute(
            """
            UPDATE priority_items
            SET source_tier = COALESCE(
                source_tier,
                CASE
                    WHEN source_rating = '夯' THEN 'hang'
                    WHEN source_rating = '顶级' THEN 'top'
                    WHEN source_rating = '人上人' THEN 'elite'
                    WHEN source_rating = 'NPC' THEN 'npc'
                    WHEN source_rating = '拉完了' THEN 'bad'
                    WHEN lower(source_rating) IN ('hang', 'top', 'elite', 'npc', 'bad') THEN lower(source_rating)
                    ELSE 'npc'
                END
            )
            WHERE source_tier IS NULL
            """
        )
    if _has_column(con, "priority_items", "item_rating"):
        con.execute(
            """
            UPDATE priority_items
            SET item_tier = COALESCE(
                item_tier,
                CASE
                    WHEN item_rating = '夯' THEN 'hang'
                    WHEN item_rating = '顶级' THEN 'top'
                    WHEN item_rating = '人上人' THEN 'elite'
                    WHEN item_rating = 'NPC' THEN 'npc'
                    WHEN item_rating = '拉完了' THEN 'bad'
                    WHEN lower(item_rating) IN ('hang', 'top', 'elite', 'npc', 'bad') THEN lower(item_rating)
                    ELSE 'npc'
                END
            )
            WHERE item_tier IS NULL
            """
        )
    if _has_column(con, "priority_items", "priority_level"):
        con.execute(
            """
            UPDATE priority_items
            SET item_tier = COALESCE(
                item_tier,
                CASE
                    WHEN priority_level = 'P0' THEN 'hang'
                    WHEN priority_level = 'P1' THEN 'top'
                    WHEN priority_level = 'P2' THEN 'elite'
                    WHEN priority_level = 'P3' THEN 'npc'
                    WHEN priority_level = 'P4' THEN 'bad'
                    ELSE 'npc'
                END
            )
            WHERE item_tier IS NULL
            """
        )
    if _has_column(con, "priority_items", "action_suggestion"):
        con.execute("UPDATE priority_items SET suggested_action = COALESCE(suggested_action, action_suggestion) WHERE suggested_action IS NULL")
    if _has_column(con, "priority_items", "is_actionable"):
        con.execute(
            """
            UPDATE priority_items
            SET actionability = COALESCE(actionability, CASE WHEN COALESCE(is_actionable, FALSE) THEN 'actionable' ELSE 'watch' END)
            WHERE actionability IS NULL
            """
        )
    if _has_column(con, "priority_items", "usefulness"):
        con.execute("UPDATE priority_items SET is_noise = COALESCE(is_noise, usefulness = '噪音') WHERE is_noise IS NULL")
        con.execute(
            """
            UPDATE priority_items
            SET verification_status = COALESCE(
                verification_status,
                CASE
                    WHEN usefulness = '有用' THEN 'verified'
                    WHEN usefulness = '噪音' THEN 'disproved'
                    WHEN usefulness = '过期' THEN 'expired'
                    ELSE 'unverified'
                END
            )
            WHERE verification_status IS NULL
            """
        )
    if _has_column(con, "priority_items", "review_status"):
        con.execute(
            """
            UPDATE priority_items
            SET verification_status = COALESCE(
                verification_status,
                CASE
                    WHEN review_status IN ('verified', 'partially_verified', 'unverified', 'disproved', 'expired') THEN review_status
                    WHEN review_status = '有效' THEN 'verified'
                    WHEN review_status = '已反馈' THEN 'partially_verified'
                    WHEN review_status = '无效' THEN 'disproved'
                    ELSE 'unverified'
                END
            )
            WHERE verification_status IS NULL
            """
        )
    if _has_column(con, "priority_items", "related_table") and _has_column(con, "priority_items", "related_id"):
        con.execute("UPDATE priority_items SET linked_snowball_item_id = related_id WHERE linked_snowball_item_id IS NULL AND related_table = 'snowball_digest_items'")
        con.execute("UPDATE priority_items SET linked_document_id = related_id WHERE linked_document_id IS NULL AND related_table IN ('research_documents', 'research_summaries')")
        con.execute("UPDATE priority_items SET linked_plan_id = related_id WHERE linked_plan_id IS NULL AND related_table = 'pre_trade_candidates'")
        con.execute("UPDATE priority_items SET linked_trade_id = related_id WHERE linked_trade_id IS NULL AND related_table IN ('trades', 'trade_annotations')")
        con.execute("UPDATE priority_items SET target_id = COALESCE(target_id, related_id) WHERE target_id IS NULL")


def migrate_knowledge_cards_schema(con) -> None:
    con.execute(KNOWLEDGE_CARDS_SCHEMA_SQL)
    if not _table_exists(con, "priority_knowledge_cards"):
        return
    con.execute(
        """
        INSERT INTO knowledge_cards (
            knowledge_id, title, domain, card_type, content, when_to_use,
            tier, priority_score, evidence, linked_item_ids, linked_trade_ids,
            active, last_review_date, created_at, updated_at
        )
        SELECT
            p.card_id,
            COALESCE(p.title, '未命名知识卡片'),
            CASE
                WHEN p.card_category IN ('操作', '市场环境', '仓位', '研究', '打板', '情绪', '风控', '交易心理') THEN p.card_category
                WHEN p.card_category = '操作规则' THEN '操作'
                WHEN p.card_category = '环境判断' THEN '市场环境'
                WHEN p.card_category = '研究框架' THEN '研究'
                WHEN p.card_category = '交易纪律' THEN '风控'
                WHEN p.card_category = '信息过滤' THEN '研究'
                WHEN p.card_category = '风险控制' THEN '风控'
                WHEN p.card_category = '复盘结论' THEN '交易心理'
                ELSE '研究'
            END,
            CASE WHEN COALESCE(p.rule_text, '') <> '' THEN 'rule' ELSE 'lesson' END,
            p.content,
            p.rule_text,
            CASE
                WHEN p.card_rating = '夯' THEN 'hang'
                WHEN p.card_rating = '顶级' THEN 'top'
                WHEN p.card_rating = '人上人' THEN 'elite'
                WHEN p.card_rating = 'NPC' THEN 'npc'
                WHEN p.card_rating = '拉完了' THEN 'bad'
                WHEN p.priority_level = 'P0' THEN 'hang'
                WHEN p.priority_level = 'P1' THEN 'top'
                WHEN p.priority_level = 'P2' THEN 'elite'
                WHEN p.priority_level = 'P3' THEN 'npc'
                WHEN p.priority_level = 'P4' THEN 'bad'
                ELSE 'npc'
            END,
            p.priority_score,
            p.human_note,
            CASE WHEN p.related_table = 'priority_items' THEN p.related_id ELSE NULL END,
            CASE WHEN p.related_table IN ('trades', 'trade_annotations') THEN p.related_id ELSE NULL END,
            COALESCE(p.active, TRUE),
            p.card_date,
            COALESCE(p.created_at, current_timestamp),
            COALESCE(p.updated_at, p.created_at, current_timestamp)
        FROM priority_knowledge_cards p
        WHERE NOT EXISTS (
            SELECT 1 FROM knowledge_cards k WHERE k.knowledge_id = p.card_id
        )
        """
    )


def migrate_priority_feedback_schema(con) -> None:
    con.execute(PRIORITY_FEEDBACK_SCHEMA_SQL)
    for column, column_type in PRIORITY_FEEDBACK_COLUMN_TYPES.items():
        con.execute(f"ALTER TABLE priority_feedback ADD COLUMN IF NOT EXISTS {column} {column_type}")
    con.execute(
        """
        UPDATE priority_feedback
        SET outcome = CASE
            WHEN outcome IN ('correct', 'partially_correct', 'wrong', 'unverifiable', 'harmful', 'useful_but_late') THEN outcome
            WHEN outcome = '验证有效' THEN 'correct'
            WHEN outcome = '部分有效' THEN 'partially_correct'
            WHEN outcome = '验证失败' THEN 'wrong'
            WHEN outcome = '噪音' THEN 'harmful'
            WHEN outcome = '反向指标' THEN 'harmful'
            WHEN outcome = '过期' THEN 'useful_but_late'
            WHEN outcome = '无法判断' THEN 'unverifiable'
            ELSE 'unverifiable'
        END
        WHERE outcome IS NULL
           OR outcome NOT IN ('correct', 'partially_correct', 'wrong', 'unverifiable', 'harmful', 'useful_but_late')
        """
    )
    if _has_column(con, "priority_feedback", "was_useful"):
        con.execute(
            """
            UPDATE priority_feedback
            SET helpfulness_score = COALESCE(helpfulness_score, CASE WHEN COALESCE(was_useful, FALSE) THEN 80 ELSE 0 END)
            WHERE helpfulness_score IS NULL
            """
        )
    if _has_column(con, "priority_feedback", "was_noise"):
        con.execute(
            """
            UPDATE priority_feedback
            SET noise_score = COALESCE(noise_score, CASE WHEN COALESCE(was_noise, FALSE) THEN 80 ELSE 0 END)
            WHERE noise_score IS NULL
            """
        )
    if _has_column(con, "priority_feedback", "rating_after"):
        con.execute(
            """
            UPDATE priority_feedback
            SET final_tier = COALESCE(
                final_tier,
                CASE
                    WHEN rating_after = '夯' THEN 'hang'
                    WHEN rating_after = '顶级' THEN 'top'
                    WHEN rating_after = '人上人' THEN 'elite'
                    WHEN rating_after = 'NPC' THEN 'npc'
                    WHEN rating_after = '拉完了' THEN 'bad'
                    WHEN lower(rating_after) IN ('hang', 'top', 'elite', 'npc', 'bad') THEN lower(rating_after)
                    ELSE 'npc'
                END
            )
            WHERE final_tier IS NULL
            """
        )
    if _has_column(con, "priority_feedback", "priority_after"):
        con.execute(
            """
            UPDATE priority_feedback
            SET final_tier = COALESCE(
                final_tier,
                CASE
                    WHEN priority_after = 'P0' THEN 'hang'
                    WHEN priority_after = 'P1' THEN 'top'
                    WHEN priority_after = 'P2' THEN 'elite'
                    WHEN priority_after = 'P3' THEN 'npc'
                    WHEN priority_after = 'P4' THEN 'bad'
                    ELSE NULL
                END
            )
            WHERE final_tier IS NULL
            """
        )
    if _has_column(con, "priority_feedback", "result_note"):
        con.execute("UPDATE priority_feedback SET lesson = COALESCE(lesson, result_note) WHERE lesson IS NULL")


def init_information_sources(con) -> None:
    con.execute(INFORMATION_SOURCES_SCHEMA_SQL)
    for source in DEFAULT_INFORMATION_SOURCES:
        save_information_source(con, source)


def save_information_source(con, data: dict[str, Any]) -> str:
    ensure_priority_schema_no_refresh(con)
    source_name = _none_if_empty(data.get("source_name"))
    if not source_name:
        raise ValueError("source_name is required")

    source_id = _text(data.get("source_id"))
    source_type = normalize_information_source_type(data.get("source_type"))
    platform = _none_if_empty(data.get("platform")) or "其他"
    handle = _none_if_empty(data.get("handle"))
    default_tier = normalize_tier_code(data.get("default_tier") or data.get("source_rating"))
    current_tier = normalize_tier_code(data.get("current_tier") or data.get("source_rating") or default_tier)
    duplicate_id = find_duplicate_information_source(con, source_id, source_name, platform, handle)
    source_id = duplicate_id or source_id or str(uuid.uuid4())
    mute = _bool(data.get("mute"), False)
    manual_score = None if data.get("manual_score") is None or _text(data.get("manual_score")) == "" else _float_or(data.get("manual_score"), tier_score(current_tier))
    explicit_manual_tier = data.get("manual_tier") is not None and _text(data.get("manual_tier")) != ""
    manual_tier = normalize_tier_code(data.get("manual_tier")) if explicit_manual_tier else None
    premarket_visibility = _text(data.get("premarket_visibility")) or ("muted" if mute else "only_high_priority")
    if premarket_visibility not in {"always", "only_high_priority", "hidden", "muted"}:
        premarket_visibility = "only_high_priority"
    attention_policy = _text(data.get("attention_policy")) or ("mute" if mute else "normal")
    if attention_policy not in {"must_watch", "normal", "filter", "mute"}:
        attention_policy = "normal"
    criteria_input_fields = [
        "historical_accuracy_score",
        "information_edge_score",
        "decision_helpfulness_score",
        "verifiability_score",
        "timeliness_score",
        "discipline_friendliness_score",
    ]
    criteria_override = any(
        data.get(field) is not None
        and _text(data.get(field)) != ""
        and _clamp_int(data.get(field), 50) != 50
        for field in criteria_input_fields
    )

    values = {
        "source_id": source_id,
        "source_name": source_name,
        "source_type": source_type,
        "platform": platform,
        "handle": handle,
        "homepage_url": _none_if_empty(data.get("homepage_url")),
        "default_tier": default_tier,
        "current_score": _float_or(data.get("current_score"), _float_or(data.get("source_score"), tier_score(current_tier))),
        "current_tier": current_tier,
        "manual_score": manual_score,
        "manual_tier": manual_tier,
        "manual_rating_reason": _none_if_empty(data.get("manual_rating_reason") or data.get("reason")),
        "historical_accuracy_score": _clamp_int(data.get("historical_accuracy_score"), 50),
        "information_edge_score": _clamp_int(data.get("information_edge_score"), 50),
        "decision_helpfulness_score": _clamp_int(data.get("decision_helpfulness_score"), 50),
        "verifiability_score": _clamp_int(data.get("verifiability_score"), 50),
        "timeliness_score": _clamp_int(data.get("timeliness_score"), 50),
        "discipline_friendliness_score": _clamp_int(data.get("discipline_friendliness_score"), 50),
        "main_topics": _none_if_empty(data.get("main_topics")),
        "strengths": _none_if_empty(data.get("strengths")),
        "weaknesses": _none_if_empty(data.get("weaknesses")),
        "noise_risk_score": _clamp_int(data.get("noise_risk_score"), 50),
        "usefulness_score": _clamp_int(data.get("usefulness_score"), 50),
        "verification_score": _clamp_int(data.get("verification_score"), 50),
        "independence_score": _clamp_int(data.get("independence_score"), 50),
        "typical_use": _none_if_empty(data.get("typical_use")),
        "avoid_use": _none_if_empty(data.get("avoid_use")),
        "premarket_visibility": premarket_visibility,
        "attention_policy": attention_policy,
        "last_manual_rating_date": _as_date(data.get("last_manual_rating_date")),
        "next_review_date": _as_date(data.get("next_review_date")),
        "rating_updated_at": data.get("rating_updated_at") if _text(data.get("rating_updated_at")) else None,
        "active": _bool(data.get("active"), True),
        "mute": mute,
        "_manual_override": manual_score is not None or manual_tier is not None,
        "_criteria_override": criteria_override,
    }
    score_result = calculate_source_score(values)
    values["current_score"] = score_result["score"]
    values["current_tier"] = normalize_tier_code(score_result["tier"])
    if values["manual_score"] is not None or values["manual_tier"] is not None:
        values["manual_score"] = _float_or(values["manual_score"], values["current_score"])
        values["manual_tier"] = normalize_tier_code(values["manual_tier"] or values["current_tier"])
        values["last_manual_rating_date"] = values["last_manual_rating_date"] or date.today()
        values["rating_updated_at"] = values["rating_updated_at"] or datetime.now()
    exists = con.execute(
        "SELECT COUNT(*) FROM information_sources WHERE source_id = ?",
        [source_id],
    ).fetchone()[0] > 0
    if exists:
        columns = [column for column in INFORMATION_SOURCE_COLUMNS if column not in {"source_id", "created_at", "updated_at"}]
        assignments = [f"{column} = ?" for column in columns]
        params = [values[column] for column in columns]
        params.append(source_id)
        con.execute(
            f"UPDATE information_sources SET {', '.join(assignments)}, updated_at = current_timestamp WHERE source_id = ?",
            params,
        )
    else:
        columns = [column for column in INFORMATION_SOURCE_COLUMNS if column not in {"created_at", "updated_at"}]
        params = [values[column] for column in columns]
        con.execute(
            f"INSERT INTO information_sources ({', '.join(columns)}, created_at, updated_at) VALUES ({', '.join(['?'] * len(columns))}, current_timestamp, current_timestamp)",
            params,
        )
    legacy_rating = tier_name_from_code(values["current_tier"])
    legacy_values = {
        "source_id": source_id,
        "source_name": values["source_name"],
        "source_type": values["source_type"],
        "platform": values["platform"],
        "handle": values["handle"],
        "homepage_url": values["homepage_url"],
        "source_rating": legacy_rating,
        "source_score": values["current_score"],
        "active": values["active"],
        "source_from": _none_if_empty(data.get("source_from")) or "manual",
        "source_ref": _none_if_empty(data.get("source_ref")),
        "notes": _none_if_empty(data.get("notes") or values["main_topics"]),
    }
    legacy_exists = con.execute(
        "SELECT COUNT(*) FROM priority_sources WHERE source_id = ?",
        [source_id],
    ).fetchone()[0] > 0
    if legacy_exists:
        con.execute(
            """
            UPDATE priority_sources
            SET source_name = ?, source_type = ?, platform = ?, handle = ?, homepage_url = ?,
                source_rating = ?, source_score = ?, active = ?, source_from = ?, source_ref = ?,
                notes = ?, updated_at = current_timestamp
            WHERE source_id = ?
            """,
            [
                legacy_values["source_name"], legacy_values["source_type"], legacy_values["platform"],
                legacy_values["handle"], legacy_values["homepage_url"], legacy_values["source_rating"],
                legacy_values["source_score"], legacy_values["active"], legacy_values["source_from"],
                legacy_values["source_ref"], legacy_values["notes"], source_id,
            ],
        )
    else:
        con.execute(
            """
            INSERT INTO priority_sources (
                source_id, source_name, source_type, platform, handle, homepage_url,
                source_rating, source_score, active, source_from, source_ref, notes,
                sample_count, useful_count, noise_count, feedback_count, hit_rate, noise_rate,
                avg_item_score, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, 0, 0, 0, NULL, current_timestamp, current_timestamp)
            """,
            [
                legacy_values["source_id"], legacy_values["source_name"], legacy_values["source_type"],
                legacy_values["platform"], legacy_values["handle"], legacy_values["homepage_url"],
                legacy_values["source_rating"], legacy_values["source_score"], legacy_values["active"],
                legacy_values["source_from"], legacy_values["source_ref"], legacy_values["notes"],
            ],
        )
    return source_id


def upsert_information_source(con, data: dict[str, Any]) -> str:
    return save_information_source(con, data)


def calculate_manual_source_rating(data: dict[str, Any], criteria_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if criteria_df is None or criteria_df.empty:
        criteria_rows = [
            {
                "criterion_code": code,
                "weight": weight,
                "direction": direction,
                "active": True,
            }
            for _name, code, weight, direction, _description in SOURCE_RATING_CRITERIA_ROWS
        ]
    else:
        criteria_rows = criteria_df.to_dict(orient="records")
    total_weight = 0.0
    weighted_score = 0.0
    for criterion in criteria_rows:
        if not _bool(criterion.get("active"), True):
            continue
        code = _text(criterion.get("criterion_code"))
        if not code:
            continue
        field = f"{code}_score"
        raw_score = _clamp_int(data.get(field), 50)
        score = 100 - raw_score if _text(criterion.get("direction")) == "negative" else raw_score
        weight = _float_or(criterion.get("weight"), 0)
        total_weight += weight
        weighted_score += weight * score
    manual_score = weighted_score / total_weight if total_weight else 35.0
    manual_score = float(max(0, min(100, manual_score)))
    return {
        "manual_score": round(manual_score, 2),
        "manual_tier": tier_from_score(manual_score),
    }


def save_source_manual_rating(con, source_id: str, data: dict[str, Any]) -> str:
    ensure_priority_schema_no_refresh(con)
    normalized_source_id = _text(source_id)
    source_name = _none_if_empty(data.get("source_name"))
    source = get_information_source(con, normalized_source_id) if normalized_source_id else None
    if not source:
        if not source_name:
            raise ValueError("source_name is required")
        normalized_source_id = upsert_information_source(
            con,
            {
                "source_name": source_name,
                "source_type": data.get("source_type"),
                "platform": data.get("platform"),
                "handle": data.get("handle"),
                "homepage_url": data.get("homepage_url"),
                "default_tier": data.get("manual_tier") or data.get("tier") or data.get("default_tier") or "npc",
                "main_topics": data.get("main_topics"),
                "strengths": data.get("strengths"),
                "weaknesses": data.get("weaknesses"),
                "active": data.get("active"),
                "mute": data.get("mute"),
            },
        )
        source = get_information_source(con, normalized_source_id) or {}
    criteria_df = list_source_rating_criteria(con)
    rating_result = calculate_manual_source_rating(data, criteria_df)
    manual_score = _float_or(data.get("manual_score") if data.get("manual_score") is not None else data.get("score"), rating_result["manual_score"])
    manual_tier = normalize_tier_code(data.get("manual_tier") or data.get("tier") or rating_result["manual_tier"])
    rating_date = _as_date(data.get("rating_date")) or date.today()
    values = {
        "rating_id": _text(data.get("rating_id")) or str(uuid.uuid4()),
        "source_id": normalized_source_id,
        "rating_date": rating_date,
        "manual_tier": manual_tier,
        "manual_score": manual_score,
        "historical_accuracy_score": _clamp_int(data.get("historical_accuracy_score"), int(source.get("historical_accuracy_score") or 50)),
        "information_edge_score": _clamp_int(data.get("information_edge_score"), int(source.get("information_edge_score") or 50)),
        "decision_helpfulness_score": _clamp_int(data.get("decision_helpfulness_score"), int(source.get("decision_helpfulness_score") or 50)),
        "verifiability_score": _clamp_int(data.get("verifiability_score"), int(source.get("verifiability_score") or 50)),
        "noise_risk_score": _clamp_int(data.get("noise_risk_score"), int(source.get("noise_risk_score") or 50)),
        "timeliness_score": _clamp_int(data.get("timeliness_score"), int(source.get("timeliness_score") or 50)),
        "discipline_friendliness_score": _clamp_int(data.get("discipline_friendliness_score"), int(source.get("discipline_friendliness_score") or 50)),
        "rating_reason": _none_if_empty(data.get("rating_reason") or data.get("reason") or data.get("manual_rating_reason")),
        "typical_use": _none_if_empty(data.get("typical_use")) or source.get("typical_use"),
        "avoid_use": _none_if_empty(data.get("avoid_use")) or source.get("avoid_use"),
        "premarket_visibility": _none_if_empty(data.get("premarket_visibility")) or source.get("premarket_visibility") or "only_high_priority",
        "attention_policy": _none_if_empty(data.get("attention_policy")) or source.get("attention_policy") or "normal",
        "reviewer": _none_if_empty(data.get("reviewer")) or "self",
    }
    columns = [column for column in SOURCE_MANUAL_RATING_COLUMNS if column not in {"created_at", "updated_at"}]
    params = [values[column] for column in columns]
    con.execute(
        f"INSERT INTO source_manual_ratings ({', '.join(columns)}, created_at, updated_at) VALUES ({', '.join(['?'] * len(columns))}, current_timestamp, current_timestamp)",
        params,
    )

    update_payload = {
        "source_id": normalized_source_id,
        "source_name": source_name or source.get("source_name"),
        "source_type": data.get("source_type") or source.get("source_type"),
        "platform": data.get("platform") or source.get("platform"),
        "handle": data.get("handle") or source.get("handle"),
        "homepage_url": data.get("homepage_url") or source.get("homepage_url"),
        "default_tier": source.get("default_tier") or manual_tier,
        "current_tier": manual_tier,
        "current_score": manual_score,
        "manual_tier": manual_tier,
        "manual_score": manual_score,
        "manual_rating_reason": values["rating_reason"],
        "historical_accuracy_score": values["historical_accuracy_score"],
        "information_edge_score": values["information_edge_score"],
        "decision_helpfulness_score": values["decision_helpfulness_score"],
        "verifiability_score": values["verifiability_score"],
        "noise_risk_score": values["noise_risk_score"],
        "timeliness_score": values["timeliness_score"],
        "discipline_friendliness_score": values["discipline_friendliness_score"],
        "main_topics": source.get("main_topics"),
        "strengths": _none_if_empty(data.get("strengths")) or source.get("strengths"),
        "weaknesses": _none_if_empty(data.get("weaknesses")) or source.get("weaknesses"),
        "usefulness_score": values["decision_helpfulness_score"],
        "verification_score": values["verifiability_score"],
        "independence_score": values["information_edge_score"],
        "typical_use": values["typical_use"],
        "avoid_use": values["avoid_use"],
        "premarket_visibility": values["premarket_visibility"],
        "attention_policy": values["attention_policy"],
        "last_manual_rating_date": values["rating_date"],
        "next_review_date": _as_date(data.get("next_review_date")) or _as_date(source.get("next_review_date")),
        "rating_updated_at": datetime.now(),
        "active": _bool(data.get("active"), _bool(source.get("active"), True)),
        "mute": _bool(data.get("mute"), _bool(source.get("mute"), False)),
    }
    upsert_information_source(con, update_payload)
    con.execute(
        """
        UPDATE priority_sources
        SET source_rating = ?, source_score = ?, updated_at = current_timestamp
        WHERE source_id = ?
        """,
        [tier_name_from_code(manual_tier), manual_score, normalized_source_id],
    )
    return values["rating_id"]


def upsert_source_manual_rating(con, data: dict[str, Any]) -> str:
    return save_source_manual_rating(con, _text(data.get("source_id")), data)


def list_source_manual_ratings(con, source_id: str | None = None, limit: int = 500) -> pd.DataFrame:
    ensure_priority_schema_no_refresh(con)
    where = []
    params: list[Any] = []
    if _text(source_id):
        where.append("source_id = ?")
        params.append(_text(source_id))
    sql = "SELECT * FROM source_manual_ratings"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY rating_date DESC NULLS LAST, created_at DESC NULLS LAST LIMIT ?"
    params.append(int(limit))
    return _ensure_columns(con.execute(sql, params).df(), SOURCE_MANUAL_RATING_COLUMNS)


def list_information_sources(con, active_only: bool = False, search_text: str = "") -> pd.DataFrame:
    ensure_priority_schema(con)
    where = []
    params: list[Any] = []
    if active_only:
        where.append("COALESCE(active, TRUE)")
    search = _text(search_text).lower()
    if search:
        where.append(
            """
            lower(
                COALESCE(source_name, '') || ' ' ||
                COALESCE(source_type, '') || ' ' ||
                COALESCE(platform, '') || ' ' ||
                COALESCE(handle, '') || ' ' ||
                COALESCE(main_topics, '')
            ) LIKE ?
            """
        )
        params.append(f"%{search}%")
    sql = "SELECT * FROM information_sources"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY COALESCE(current_score, 0) DESC, source_name"
    return _ensure_columns(con.execute(sql, params).df(), INFORMATION_SOURCE_COLUMNS)


def get_information_source(con, source_id: str) -> dict[str, Any] | None:
    ensure_priority_schema_no_refresh(con)
    if not _text(source_id):
        return None
    df = con.execute("SELECT * FROM information_sources WHERE source_id = ? LIMIT 1", [_text(source_id)]).df()
    return None if df.empty else _row_to_dict(df.iloc[0].to_dict())


def delete_information_source(con, source_id: str) -> None:
    ensure_priority_schema_no_refresh(con)
    if not _text(source_id):
        return
    con.execute("UPDATE information_sources SET active = FALSE, updated_at = current_timestamp WHERE source_id = ?", [_text(source_id)])


def find_duplicate_information_source(
    con,
    source_id: str | None,
    source_name: str,
    platform: str,
    handle: str | None,
) -> str | None:
    ensure_priority_schema_no_refresh(con)
    normalized_source_id = _text(source_id)
    if _text(handle):
        df = con.execute(
            """
            SELECT source_id
            FROM information_sources
            WHERE lower(COALESCE(platform, '')) = lower(?)
              AND lower(COALESCE(handle, '')) = lower(?)
              AND (? = '' OR source_id <> ?)
            LIMIT 1
            """,
            [_text(platform), _text(handle), normalized_source_id, normalized_source_id],
        ).df()
    else:
        df = con.execute(
            """
            SELECT source_id
            FROM information_sources
            WHERE lower(COALESCE(source_name, '')) = lower(?)
              AND lower(COALESCE(platform, '')) = lower(?)
              AND COALESCE(handle, '') = ''
              AND (? = '' OR source_id <> ?)
            LIMIT 1
            """,
            [_text(source_name), _text(platform), normalized_source_id, normalized_source_id],
        ).df()
    return None if df.empty else _text(df.iloc[0]["source_id"])


def list_rating_dictionary(con) -> pd.DataFrame:
    ensure_priority_schema_no_refresh(con)
    init_rating_dictionary(con)
    return con.execute(
        """
        SELECT *
        FROM priority_rating_dictionary
        ORDER BY rating_order
        """
    ).df()


def save_priority_source(con, data: dict[str, Any]) -> str:
    ensure_priority_schema_no_refresh(con)
    source_id = _text(data.get("source_id")) or str(uuid.uuid4())
    rating = normalize_rating(data.get("source_rating"))
    values = {
        "source_id": source_id,
        "source_name": _none_if_empty(data.get("source_name")) or "未命名来源",
        "source_type": normalize_source_type(data.get("source_type")),
        "platform": _none_if_empty(data.get("platform")),
        "handle": _none_if_empty(data.get("handle")),
        "homepage_url": _none_if_empty(data.get("homepage_url")),
        "source_rating": rating,
        "source_score": float(data.get("source_score") or rating_to_score(rating)),
        "active": _bool(data.get("active"), True),
        "source_from": _none_if_empty(data.get("source_from")) or "manual",
        "source_ref": _none_if_empty(data.get("source_ref")),
        "notes": _none_if_empty(data.get("notes")),
    }
    exists = con.execute("SELECT COUNT(*) FROM priority_sources WHERE source_id = ?", [source_id]).fetchone()[0] > 0
    if exists:
        con.execute(
            """
            UPDATE priority_sources
            SET source_name = ?, source_type = ?, platform = ?, handle = ?, homepage_url = ?,
                source_rating = ?, source_score = ?, active = ?, source_from = ?, source_ref = ?,
                notes = ?, updated_at = current_timestamp
            WHERE source_id = ?
            """,
            [
                values["source_name"], values["source_type"], values["platform"], values["handle"],
                values["homepage_url"], values["source_rating"], values["source_score"], values["active"],
                values["source_from"], values["source_ref"], values["notes"], source_id,
            ],
        )
    else:
        con.execute(
            """
            INSERT INTO priority_sources (
                source_id, source_name, source_type, platform, handle, homepage_url,
                source_rating, source_score, active, source_from, source_ref, notes,
                sample_count, useful_count, noise_count, feedback_count, hit_rate, noise_rate,
                avg_item_score, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, 0, 0, 0, NULL, current_timestamp, current_timestamp)
            """,
            [
                values["source_id"], values["source_name"], values["source_type"], values["platform"],
                values["handle"], values["homepage_url"], values["source_rating"], values["source_score"],
                values["active"], values["source_from"], values["source_ref"], values["notes"],
            ],
        )
    save_information_source(
        con,
        {
            "source_id": source_id,
            "source_name": values["source_name"],
            "source_type": values["source_type"],
            "platform": values["platform"],
            "handle": values["handle"],
            "homepage_url": values["homepage_url"],
            "default_tier": tier_code_from_rating(values["source_rating"]),
            "current_tier": tier_code_from_rating(values["source_rating"]),
            "current_score": values["source_score"],
            "main_topics": values["notes"],
            "active": values["active"],
        },
    )
    refresh_source_scores(con)
    return source_id


def list_priority_sources(con, active_only: bool = False, search_text: str = "") -> pd.DataFrame:
    ensure_priority_schema(con)
    where = []
    params: list[Any] = []
    if active_only:
        where.append("COALESCE(active, TRUE)")
    search = _text(search_text).lower()
    if search:
        where.append(
            """
            lower(
                COALESCE(source_name, '') || ' ' ||
                COALESCE(source_type, '') || ' ' ||
                COALESCE(platform, '') || ' ' ||
                COALESCE(handle, '') || ' ' ||
                COALESCE(notes, '')
            ) LIKE ?
            """
        )
        params.append(f"%{search}%")
    sql = "SELECT * FROM priority_sources"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY COALESCE(source_score, 0) DESC, source_name"
    return _ensure_columns(con.execute(sql, params).df(), SOURCE_COLUMNS)


def get_priority_source(con, source_id: str) -> dict[str, Any] | None:
    ensure_priority_schema_no_refresh(con)
    if not _text(source_id):
        return None
    df = con.execute("SELECT * FROM priority_sources WHERE source_id = ? LIMIT 1", [_text(source_id)]).df()
    return None if df.empty else _row_to_dict(df.iloc[0].to_dict())


def delete_priority_source(con, source_id: str) -> None:
    ensure_priority_schema_no_refresh(con)
    if not _text(source_id):
        return
    con.execute("UPDATE priority_sources SET active = FALSE, updated_at = current_timestamp WHERE source_id = ?", [_text(source_id)])
    con.execute("UPDATE information_sources SET active = FALSE, updated_at = current_timestamp WHERE source_id = ?", [_text(source_id)])


def save_priority_item(con, data: dict[str, Any]) -> str:
    ensure_priority_schema_no_refresh(con)
    related_table = _text(data.get("related_table"))
    related_id = _text(data.get("related_id"))
    linked_document_id = _none_if_empty(data.get("linked_document_id"))
    linked_snowball_item_id = _none_if_empty(data.get("linked_snowball_item_id"))
    linked_plan_id = _none_if_empty(data.get("linked_plan_id"))
    linked_trade_id = _none_if_empty(data.get("linked_trade_id"))
    if related_table == "snowball_digest_items" and related_id:
        linked_snowball_item_id = linked_snowball_item_id or related_id
    elif related_table in {"research_documents", "research_summaries"} and related_id:
        linked_document_id = linked_document_id or related_id
    elif related_table == "pre_trade_candidates" and related_id:
        linked_plan_id = linked_plan_id or related_id
    elif related_table in {"trades", "trade_annotations"} and related_id:
        linked_trade_id = linked_trade_id or related_id

    item_id = _text(data.get("item_id"))
    if not item_id:
        for column, value in [
            ("linked_snowball_item_id", linked_snowball_item_id),
            ("linked_document_id", linked_document_id),
            ("linked_plan_id", linked_plan_id),
            ("linked_trade_id", linked_trade_id),
        ]:
            if value:
                row = con.execute(f"SELECT item_id FROM priority_items WHERE {column} = ? LIMIT 1", [value]).fetchone()
                if row:
                    item_id = row[0]
                    break
    item_id = item_id or str(uuid.uuid4())
    source_id = _text(data.get("source_id"))
    if not source_id and _text(data.get("source_name")):
        source_id = find_or_create_source(con, data)
    source = (get_information_source(con, source_id) or get_priority_source(con, source_id)) if source_id else {}
    source_tier = normalize_tier_code(
        data.get("source_tier")
        or data.get("source_rating")
        or (source or {}).get("current_tier")
        or (source or {}).get("default_tier")
        or (source or {}).get("source_rating")
    )
    item_tier = normalize_tier_code(data.get("item_tier") or data.get("item_rating") or tier_code_from_priority(data.get("priority_level")) or source_tier)
    usefulness = normalize_usefulness(data.get("usefulness"))
    is_noise = _bool(data.get("is_noise"), usefulness == "噪音")
    item_category = normalize_item_category(data.get("item_category") or data.get("info_category"))
    target_type = normalize_target_type(data.get("target_type") or ("company" if _text(data.get("security_code") or data.get("company_name")) else "other"))
    actionability = normalize_actionability(data.get("actionability") or data.get("action_suggestion"))
    suggested_action = normalize_suggested_action(data.get("suggested_action") or data.get("action_suggestion"))
    priority_result = calculate_item_priority(
        {
            **data,
            "source_tier": source_tier,
            "item_tier": item_tier,
            "usefulness": usefulness,
            "is_noise": is_noise,
            "actionability": actionability,
            "suggested_action": suggested_action,
        },
        source,
    )
    item_tier = normalize_tier_code(data.get("item_tier") or data.get("item_rating") or priority_result["item_tier"])
    priority_score = _float_or(data.get("priority_score"), priority_result["priority_score"])
    blocked_for_trading = priority_result["blocked_for_trading"] or _bool(data.get("blocked_for_trading"), False)
    block_reason = _none_if_empty(data.get("block_reason")) or priority_result["block_reason"] or None
    if priority_result["blocked_for_trading"] or normalize_tier_code(priority_result["item_tier"]) in {"npc", "bad"}:
        suggested_action = normalize_suggested_action(priority_result["suggested_action"])
    else:
        suggested_action = normalize_suggested_action(data.get("suggested_action") or data.get("action_suggestion") or priority_result["suggested_action"])
    values = {
        "item_id": item_id,
        "item_date": _as_date(data.get("item_date")),
        "source_id": source_id or None,
        "source_name": _none_if_empty(data.get("source_name")) or (source or {}).get("source_name"),
        "source_type": normalize_information_source_type(data.get("source_type") or (source or {}).get("source_type")),
        "item_title": _none_if_empty(data.get("item_title") or data.get("title")) or _compact(data.get("summary"), 60) or "未命名信息",
        "raw_text": _none_if_empty(data.get("raw_text")),
        "summary": _none_if_empty(data.get("summary")),
        "item_category": item_category,
        "target_type": target_type,
        "target_id": _none_if_empty(data.get("target_id")) or related_id or None,
        "security_code": _none_if_empty(data.get("security_code")),
        "company_name": _none_if_empty(data.get("company_name")),
        "topic_tags": _none_if_empty(data.get("topic_tags")),
        "strategy_tags": _none_if_empty(data.get("strategy_tags")),
        "evidence_level": normalize_evidence_level(data.get("evidence_level") or data.get("confidence_level")),
        "reliability_level": normalize_reliability_level(data.get("reliability_level")),
        "materiality": normalize_materiality(data.get("materiality")),
        "urgency": normalize_urgency(data.get("urgency")),
        "actionability": actionability,
        "source_tier": source_tier,
        "item_tier": item_tier,
        "priority_score": priority_score,
        "is_rumor": _bool(data.get("is_rumor"), item_category == "rumor"),
        "is_noise": is_noise,
        "is_self_judgment": _bool(data.get("is_self_judgment"), item_category == "self_judgment"),
        "selected_for_research": _bool(data.get("selected_for_research"), False),
        "selected_for_premarket": _bool(data.get("selected_for_premarket"), False),
        "blocked_for_trading": blocked_for_trading,
        "block_reason": block_reason,
        "verification_status": normalize_verification_status(data.get("verification_status") or data.get("review_status")),
        "suggested_action": suggested_action,
        "linked_document_id": linked_document_id,
        "linked_snowball_item_id": linked_snowball_item_id,
        "linked_plan_id": linked_plan_id,
        "linked_trade_id": linked_trade_id,
        "human_note": _none_if_empty(data.get("human_note")),
    }
    exists = con.execute("SELECT COUNT(*) FROM priority_items WHERE item_id = ?", [item_id]).fetchone()[0] > 0
    if exists:
        assignments = [f"{column} = ?" for column in ITEM_COLUMNS if column not in {"item_id", "created_at", "updated_at"}]
        params = [values[column] for column in ITEM_COLUMNS if column not in {"item_id", "created_at", "updated_at"}]
        params.append(item_id)
        con.execute(f"UPDATE priority_items SET {', '.join(assignments)}, updated_at = current_timestamp WHERE item_id = ?", params)
    else:
        columns = [column for column in ITEM_COLUMNS if column not in {"created_at", "updated_at"}]
        params = [values[column] for column in columns]
        con.execute(
            f"INSERT INTO priority_items ({', '.join(columns)}, created_at, updated_at) VALUES ({', '.join(['?'] * len(columns))}, current_timestamp, current_timestamp)",
            params,
        )
    refresh_source_scores(con)
    return item_id


def upsert_priority_item(con, data: dict[str, Any]) -> str:
    return save_priority_item(con, data)


def list_priority_items(
    con,
    item_date: date | str | None = None,
    source_id: str | None = None,
    item_tier: str | None = None,
    selected_for_research: bool | None = None,
    selected_for_premarket: bool | None = None,
    limit: int = 500,
    usefulness: str | None = None,
    priority_level: str | None = None,
    search_text: str = "",
) -> pd.DataFrame:
    ensure_priority_schema(con)
    where = []
    params: list[Any] = []
    if item_date is not None:
        where.append("item_date = ?")
        params.append(_as_date(item_date))
    if _text(source_id):
        where.append("source_id = ?")
        params.append(_text(source_id))
    if _text(item_tier):
        where.append("item_tier = ?")
        params.append(normalize_tier_code(item_tier))
    if selected_for_research is not None:
        where.append("COALESCE(selected_for_research, FALSE) = ?")
        params.append(bool(selected_for_research))
    if selected_for_premarket is not None:
        where.append("COALESCE(selected_for_premarket, FALSE) = ?")
        params.append(bool(selected_for_premarket))
    if _text(usefulness) and usefulness != "全部":
        if usefulness == "噪音":
            where.append("COALESCE(is_noise, FALSE)")
        elif usefulness == "有用":
            where.append("NOT COALESCE(is_noise, FALSE) AND verification_status IN ('verified', 'partially_verified')")
        elif usefulness == "过期":
            where.append("verification_status = 'expired'")
        else:
            where.append("verification_status = 'unverified'")
    if _text(priority_level) and priority_level != "全部":
        where.append("item_tier = ?")
        params.append(tier_code_from_priority(priority_level))
    search = _text(search_text).lower()
    if search:
        where.append(
            """
            lower(
                COALESCE(source_name, '') || ' ' || COALESCE(item_category, '') || ' ' ||
                COALESCE(item_title, '') || ' ' || COALESCE(summary, '') || ' ' ||
                COALESCE(raw_text, '') || ' ' || COALESCE(security_code, '') || ' ' ||
                COALESCE(company_name, '') || ' ' || COALESCE(topic_tags, '') || ' ' ||
                COALESCE(strategy_tags, '')
            ) LIKE ?
            """
        )
        params.append(f"%{search}%")
    sql = "SELECT * FROM priority_items"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY COALESCE(priority_score, 0) DESC, item_date DESC NULLS LAST, updated_at DESC NULLS LAST LIMIT ?"
    params.append(int(limit))
    return _with_priority_item_aliases(_ensure_columns(con.execute(sql, params).df(), ITEM_COLUMNS))


def get_priority_item(con, item_id: str) -> dict[str, Any] | None:
    ensure_priority_schema_no_refresh(con)
    if not _text(item_id):
        return None
    df = con.execute("SELECT * FROM priority_items WHERE item_id = ? LIMIT 1", [_text(item_id)]).df()
    if df.empty:
        return None
    return _row_to_dict(_with_priority_item_aliases(_ensure_columns(df, ITEM_COLUMNS)).iloc[0].to_dict())


def delete_priority_item(con, item_id: str) -> None:
    ensure_priority_schema_no_refresh(con)
    if not _text(item_id):
        return
    con.execute("DELETE FROM priority_feedback WHERE item_id = ?", [_text(item_id)])
    con.execute("DELETE FROM priority_items WHERE item_id = ?", [_text(item_id)])
    refresh_source_scores(con)


def save_knowledge_card(con, data: dict[str, Any]) -> str:
    ensure_priority_schema_no_refresh(con)
    knowledge_id = _text(data.get("knowledge_id") or data.get("card_id")) or str(uuid.uuid4())
    domain = normalize_knowledge_domain(data.get("domain") or data.get("card_category"))
    card_type = normalize_knowledge_card_type(data.get("card_type") or ("rule" if _text(data.get("rule_text")) else "lesson"))
    tier = normalize_tier_code(data.get("tier") or data.get("card_rating") or tier_code_from_priority(data.get("priority_level")))
    linked_item_ids = _none_if_empty(data.get("linked_item_ids"))
    linked_trade_ids = _none_if_empty(data.get("linked_trade_ids"))
    related_table = _text(data.get("related_table"))
    related_id = _none_if_empty(data.get("related_id"))
    if related_table in {"priority_items", "information_items"} and related_id:
        linked_item_ids = linked_item_ids or related_id
    if related_table in {"trades", "trade_annotations"} and related_id:
        linked_trade_ids = linked_trade_ids or related_id

    values = {
        "knowledge_id": knowledge_id,
        "title": _none_if_empty(data.get("title")) or "未命名知识卡片",
        "domain": domain,
        "card_type": card_type,
        "content": _none_if_empty(data.get("content")),
        "when_to_use": _none_if_empty(data.get("when_to_use") or data.get("rule_text")),
        "when_not_to_use": _none_if_empty(data.get("when_not_to_use")),
        "examples": _none_if_empty(data.get("examples")),
        "counter_examples": _none_if_empty(data.get("counter_examples")),
        "tier": tier,
        "priority_score": _float_or(data.get("priority_score"), tier_score(tier)),
        "evidence": _none_if_empty(data.get("evidence") or data.get("human_note")),
        "linked_item_ids": linked_item_ids,
        "linked_trade_ids": linked_trade_ids,
        "active": _bool(data.get("active"), True),
        "last_review_date": _as_date(data.get("last_review_date") or data.get("card_date")),
    }
    exists = con.execute("SELECT COUNT(*) FROM knowledge_cards WHERE knowledge_id = ?", [knowledge_id]).fetchone()[0] > 0
    if exists:
        assignments = [f"{column} = ?" for column in KNOWLEDGE_CARD_STORAGE_COLUMNS if column not in {"knowledge_id", "created_at", "updated_at"}]
        params = [values[column] for column in KNOWLEDGE_CARD_STORAGE_COLUMNS if column not in {"knowledge_id", "created_at", "updated_at"}]
        params.append(knowledge_id)
        con.execute(f"UPDATE knowledge_cards SET {', '.join(assignments)}, updated_at = current_timestamp WHERE knowledge_id = ?", params)
    else:
        columns = [column for column in KNOWLEDGE_CARD_STORAGE_COLUMNS if column not in {"created_at", "updated_at"}]
        params = [values[column] for column in columns]
        con.execute(
            f"INSERT INTO knowledge_cards ({', '.join(columns)}, created_at, updated_at) VALUES ({', '.join(['?'] * len(columns))}, current_timestamp, current_timestamp)",
            params,
        )

    mirror_values = _knowledge_storage_to_legacy_values({**values, "created_at": None, "updated_at": None}, data)
    mirror_exists = con.execute("SELECT COUNT(*) FROM priority_knowledge_cards WHERE card_id = ?", [knowledge_id]).fetchone()[0] > 0
    if mirror_exists:
        assignments = [f"{column} = ?" for column in KNOWLEDGE_CARD_COLUMNS if column not in {"card_id", "created_at", "updated_at"}]
        params = [mirror_values[column] for column in KNOWLEDGE_CARD_COLUMNS if column not in {"card_id", "created_at", "updated_at"}]
        params.append(knowledge_id)
        con.execute(f"UPDATE priority_knowledge_cards SET {', '.join(assignments)}, updated_at = current_timestamp WHERE card_id = ?", params)
    else:
        columns = [column for column in KNOWLEDGE_CARD_COLUMNS if column not in {"created_at", "updated_at"}]
        params = [mirror_values[column] for column in columns]
        con.execute(
            f"INSERT INTO priority_knowledge_cards ({', '.join(columns)}, created_at, updated_at) VALUES ({', '.join(['?'] * len(columns))}, current_timestamp, current_timestamp)",
            params,
        )
    return knowledge_id


def upsert_knowledge_card(con, data: dict[str, Any]) -> str:
    return save_knowledge_card(con, data)


def list_knowledge_cards(
    con,
    tier: str | None = None,
    domain: str | None = None,
    active_only: bool = True,
    search_text: str = "",
    limit: int = 500,
) -> pd.DataFrame:
    ensure_priority_schema(con)
    if isinstance(tier, bool):
        legacy_active_only = tier
        legacy_search_text = _text(domain)
        legacy_limit = active_only if type(active_only) is int else limit
        tier = None
        domain = None
        active_only = legacy_active_only
        search_text = legacy_search_text
        limit = legacy_limit
    where = []
    params: list[Any] = []
    if active_only:
        where.append("COALESCE(active, TRUE)")
    if _text(tier):
        where.append("tier = ?")
        params.append(normalize_tier_code(tier))
    if _text(domain):
        where.append("domain = ?")
        params.append(_text(domain))
    search = _text(search_text).lower()
    if search:
        where.append(
            """
            lower(
                COALESCE(title, '') || ' ' || COALESCE(content, '') || ' ' ||
                COALESCE(when_to_use, '') || ' ' || COALESCE(when_not_to_use, '') || ' ' ||
                COALESCE(examples, '') || ' ' || COALESCE(counter_examples, '') || ' ' ||
                COALESCE(domain, '') || ' ' || COALESCE(card_type, '') || ' ' ||
                COALESCE(evidence, '')
            ) LIKE ?
            """
        )
        params.append(f"%{search}%")
    sql = "SELECT * FROM knowledge_cards"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY COALESCE(priority_score, 0) DESC, last_review_date DESC NULLS LAST, updated_at DESC NULLS LAST LIMIT ?"
    params.append(int(limit))
    return _with_knowledge_card_aliases(_ensure_columns(con.execute(sql, params).df(), KNOWLEDGE_CARD_STORAGE_COLUMNS))


def get_knowledge_card(con, card_id: str) -> dict[str, Any] | None:
    ensure_priority_schema_no_refresh(con)
    if not _text(card_id):
        return None
    df = con.execute("SELECT * FROM knowledge_cards WHERE knowledge_id = ? LIMIT 1", [_text(card_id)]).df()
    if df.empty:
        return None
    return _row_to_dict(_with_knowledge_card_aliases(_ensure_columns(df, KNOWLEDGE_CARD_STORAGE_COLUMNS)).iloc[0].to_dict())


def delete_knowledge_card(con, card_id: str) -> None:
    ensure_priority_schema_no_refresh(con)
    if not _text(card_id):
        return
    if _has_column(con, "priority_feedback", "card_id"):
        con.execute("DELETE FROM priority_feedback WHERE card_id = ?", [_text(card_id)])
    con.execute("DELETE FROM knowledge_cards WHERE knowledge_id = ?", [_text(card_id)])
    con.execute("DELETE FROM priority_knowledge_cards WHERE card_id = ?", [_text(card_id)])


def save_priority_feedback(con, data: dict[str, Any]) -> str:
    ensure_priority_schema_no_refresh(con)
    feedback_id = _text(data.get("feedback_id")) or str(uuid.uuid4())
    item_id = _none_if_empty(data.get("item_id"))
    card_id = _none_if_empty(data.get("card_id"))
    source_id = _none_if_empty(data.get("source_id"))
    if not source_id and item_id:
        item = get_priority_item(con, item_id)
        source_id = (item or {}).get("source_id")
    if not source_id and card_id:
        card = get_knowledge_card(con, card_id)
        source_id = (card or {}).get("source_id")
    outcome = normalize_feedback_outcome(data.get("outcome"))
    was_useful = _bool(data.get("was_useful"), outcome in {"correct", "partially_correct"})
    was_noise = _bool(data.get("was_noise"), outcome in {"wrong", "harmful"})
    helpfulness_score = _clamp_int(data.get("helpfulness_score"), 80 if was_useful else 0)
    noise_score = _clamp_int(data.get("noise_score"), 80 if was_noise else 0)
    final_tier = normalize_tier_code(data.get("final_tier") or data.get("rating_after") or data.get("item_rating_after") or tier_code_from_priority(data.get("priority_after")))
    con.execute(
        """
        INSERT INTO priority_feedback (
            feedback_id, item_id, source_id, feedback_date, outcome,
            helpfulness_score, noise_score, pnl_impact, decision_impact,
            used_in_research, used_in_premarket, used_in_trade,
            final_tier, lesson, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, current_timestamp, current_timestamp)
        """,
        [
            feedback_id,
            item_id,
            source_id,
            _as_date(data.get("feedback_date")) or date.today(),
            outcome,
            helpfulness_score,
            noise_score,
            _float_or(data.get("pnl_impact"), 0),
            normalize_decision_impact(data.get("decision_impact")),
            _bool(data.get("used_in_research"), False),
            _bool(data.get("used_in_premarket"), False),
            _bool(data.get("used_in_trade"), False),
            final_tier,
            _none_if_empty(data.get("lesson") or data.get("result_note")),
        ],
    )
    if item_id:
        new_item_tier = final_tier
        new_verification_status = verification_status_from_feedback(outcome)
        current_item = get_priority_item(con, item_id) or {}
        new_priority_score = calculate_item_priority(
            {
                "item_tier": new_item_tier,
                "source_tier": current_item.get("source_tier"),
                "materiality": current_item.get("materiality"),
                "is_noise": was_noise,
            }
        )["priority_score"]
        con.execute(
            """
            UPDATE priority_items
            SET item_tier = ?, verification_status = ?, priority_score = ?,
                is_noise = ?, updated_at = current_timestamp
            WHERE item_id = ?
            """,
            [
                new_item_tier,
                new_verification_status,
                new_priority_score,
                was_noise or normalize_usefulness(data.get("usefulness_after")) == "噪音",
                item_id,
            ],
        )
    if card_id:
        new_tier = final_tier
        new_card_score = tier_score(new_tier)
        con.execute(
            """
            UPDATE priority_knowledge_cards
            SET card_rating = ?, priority_level = ?, priority_score = ?, updated_at = current_timestamp
            WHERE card_id = ?
            """,
            [
                tier_name_from_code(new_tier),
                priority_level_from_tier(new_tier),
                new_card_score,
                card_id,
            ],
        )
        con.execute(
            """
            UPDATE knowledge_cards
            SET tier = ?, priority_score = ?, updated_at = current_timestamp
            WHERE knowledge_id = ?
            """,
            [new_tier, new_card_score, card_id],
        )
    refresh_source_scores(con)
    return feedback_id


def list_priority_feedback(con, item_id: str | None = None, card_id: str | None = None, source_id: str | None = None) -> pd.DataFrame:
    ensure_priority_schema(con)
    where = []
    params: list[Any] = []
    if _text(item_id):
        where.append("item_id = ?")
        params.append(_text(item_id))
    if _text(card_id):
        if _has_column(con, "priority_feedback", "card_id"):
            where.append("card_id = ?")
            params.append(_text(card_id))
        else:
            return _with_feedback_aliases(pd.DataFrame(columns=FEEDBACK_COLUMNS))
    if _text(source_id):
        where.append("source_id = ?")
        params.append(_text(source_id))
    sql = "SELECT * FROM priority_feedback"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY feedback_date DESC NULLS LAST, created_at DESC"
    return _with_feedback_aliases(_ensure_columns(con.execute(sql, params).df(), FEEDBACK_COLUMNS))


def sync_from_snowball_digest_items(con, digest_id: str | None = None) -> int:
    ensure_priority_schema(con)
    if not _table_exists(con, "snowball_digest_items"):
        return 0
    where = [
        """
        NOT EXISTS (
            SELECT 1 FROM priority_items p
            WHERE p.linked_snowball_item_id = s.item_id
        )
        """
    ]
    params: list[Any] = []
    if digest_id and _has_column(con, "snowball_digest_items", "digest_id"):
        where.append("s.digest_id = ?")
        params.append(digest_id)
    sql = "SELECT * FROM snowball_digest_items s WHERE " + " AND ".join(where)
    sql += " ORDER BY s.digest_date DESC NULLS LAST, s.created_at DESC NULLS LAST"
    rows = con.execute(sql, params).df()
    count = 0
    for row in rows.to_dict(orient="records"):
        snowball_item_id = _none_if_empty(row.get("item_id"))
        if not snowball_item_id:
            continue
        author_name = _none_if_empty(row.get("author_name")) or "雪球作者"
        author_slug = _none_if_empty(row.get("author_slug") or row.get("slug"))
        homepage_url = _none_if_empty(row.get("homepage_url"))
        if not homepage_url and author_slug:
            homepage_url = f"https://xueqiu.com/{author_slug}"
        source_id = upsert_information_source(
            con,
            {
                "source_name": author_name,
                "source_type": "big_v",
                "platform": "雪球",
                "handle": author_slug,
                "homepage_url": homepage_url,
                "default_tier": "npc",
                "main_topics": _none_if_empty(row.get("topic_tags") or row.get("tag")),
                "active": True,
                "mute": False,
            },
        )
        upsert_priority_item(
            con,
            {
                "item_date": row.get("digest_date") or row.get("post_date") or row.get("created_at"),
                "source_id": source_id,
                "source_name": author_name,
                "source_type": "big_v",
                "item_category": normalize_item_category(row.get("item_type")),
                "item_title": row.get("item_title") or row.get("title"),
                "summary": row.get("summary"),
                "raw_text": row.get("raw_text") or row.get("content"),
                "security_code": row.get("mentioned_symbols") or row.get("security_code"),
                "company_name": row.get("mentioned_companies") or row.get("company_name"),
                "topic_tags": row.get("topic_tags"),
                "reliability_level": row.get("reliability_level"),
                "materiality": row.get("materiality"),
                "actionability": row.get("actionability") or row.get("action_suggestion"),
                "suggested_action": row.get("action_suggestion"),
                "is_rumor": row.get("is_rumor"),
                "selected_for_research": row.get("selected_for_research"),
                "selected_for_premarket": row.get("selected_for_premarket"),
                "linked_snowball_item_id": snowball_item_id,
            },
        )
        count += 1
    return count


def sync_from_research_summaries(con) -> int:
    ensure_priority_schema(con)
    if not _table_exists(con, "research_summaries"):
        return 0
    summaries = con.execute("SELECT * FROM research_summaries ORDER BY created_at DESC NULLS LAST").df()
    count = 0
    for row in summaries.to_dict(orient="records"):
        thesis_changed = _bool(row.get("thesis_changed"), False)
        impact_score = _float_or(row.get("impact_score"), 0)
        if not thesis_changed and abs(impact_score) < 3:
            continue
        document_id = _none_if_empty(row.get("document_id"))
        summary_id = _none_if_empty(row.get("summary_id")) or f"research_summary:{document_id}:{_text(row.get('one_line_summary'))[:80]}"
        doc: dict[str, Any] = {}
        if document_id and _table_exists(con, "research_documents"):
            doc_df = con.execute("SELECT * FROM research_documents WHERE document_id = ? LIMIT 1", [document_id]).df()
            if not doc_df.empty:
                doc = _row_to_dict(doc_df.iloc[0].to_dict())
        title = _none_if_empty(row.get("one_line_summary") or row.get("title")) or _compact(row.get("key_points"), 60) or "研究摘要"
        duplicate = con.execute(
            """
            SELECT item_id
            FROM priority_items
            WHERE target_id = ?
               OR (linked_document_id = ? AND item_title = ?)
            LIMIT 1
            """,
            [summary_id, document_id, title],
        ).fetchone()
        if duplicate:
            continue
        source_name = _none_if_empty(doc.get("source_name") or row.get("created_by")) or "公司研究"
        source_id = upsert_information_source(
            con,
            {
                "source_name": source_name,
                "source_type": "research",
                "platform": "Investing Dashboard",
                "homepage_url": doc.get("source_url"),
                "default_tier": "elite",
                "main_topics": "公司研究",
                "active": True,
                "mute": False,
            },
        )
        abs_impact = abs(impact_score)
        materiality = "high" if abs_impact >= 5 else "medium" if abs_impact >= 3 else "low"
        raw_text = "\n".join(
            _text(row.get(field))
            for field in [
                "one_line_summary",
                "key_points",
                "business_impact",
                "financial_impact",
                "risk_impact",
                "catalyst_impact",
                "questions_to_verify",
            ]
            if _text(row.get(field))
        )
        upsert_priority_item(
            con,
            {
                "item_date": row.get("summary_date") or doc.get("doc_date") or row.get("created_at"),
                "source_id": source_id,
                "source_name": source_name,
                "source_type": "research",
                "item_category": "opinion" if thesis_changed else "fact",
                "target_type": "company" if _text(doc.get("security_code") or doc.get("company_name")) else "strategy",
                "target_id": summary_id,
                "security_code": doc.get("security_code"),
                "company_name": doc.get("company_name"),
                "item_title": title,
                "summary": row.get("key_points") or row.get("one_line_summary"),
                "raw_text": raw_text,
                "materiality": materiality,
                "reliability_level": "B",
                "actionability": "research",
                "suggested_action": "research",
                "selected_for_research": True,
                "linked_document_id": document_id,
            },
        )
        count += 1
    return count


def generate_priority_board_markdown(con, board_date: date | str | None) -> str:
    ensure_priority_schema(con)
    day = _as_date(board_date) or date.today()
    items = con.execute(
        """
        SELECT *
        FROM priority_items
        WHERE item_date = ? OR item_date IS NULL
        ORDER BY COALESCE(priority_score, 0) DESC, updated_at DESC NULLS LAST
        """,
        [day],
    ).df()
    items = _with_priority_item_aliases(_ensure_columns(items, ITEM_COLUMNS))
    lines = [f"# {day.isoformat()} 信息优先级看板", ""]
    for tier_code, tier_name, *_ in PRIORITY_TIER_ROWS:
        lines.extend([f"## {tier_name}", ""])
        tier_items = items[items["item_tier"].map(normalize_tier_code) == tier_code] if not items.empty else pd.DataFrame()
        if tier_items.empty:
            lines.extend(["- 暂无", ""])
            continue
        for row in tier_items.to_dict(orient="records"):
            company_bits = [value for value in [_text(row.get("company_name")), _text(row.get("security_code"))] if value]
            lines.append(f"- 来源：{_text(row.get('source_name')) or '-'}")
            lines.append(f"  标题：{_text(row.get('item_title')) or '-'}")
            lines.append(f"  摘要：{_compact(row.get('summary') or row.get('raw_text'), 180) or '-'}")
            lines.append(f"  公司/代码：{' / '.join(company_bits) if company_bits else '-'}")
            lines.append(f"  可信度：{_text(row.get('reliability_level')) or 'unknown'}")
            lines.append(f"  重要性：{_text(row.get('materiality')) or 'unknown'}")
            lines.append(f"  是否传闻：{'是' if _bool(row.get('is_rumor'), False) else '否'}")
            lines.append(f"  建议动作：{_text(row.get('suggested_action')) or '-'}")
            lines.append(f"  阻断原因：{_text(row.get('block_reason')) or '-'}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def get_premarket_priority_briefing(con, target_date: date | str | None = None, limit: int = 200) -> dict[str, pd.DataFrame]:
    ensure_priority_schema(con)
    day = _as_date(target_date) or date.today()
    items = con.execute(
        """
        SELECT
            p.*,
            COALESCE(s.mute, FALSE) AS source_muted,
            COALESCE(s.noise_risk_score, 50) AS source_noise_risk_score,
            COALESCE(s.current_tier, p.source_tier, 'npc') AS effective_source_tier,
            COALESCE(s.premarket_visibility, 'only_high_priority') AS premarket_visibility,
            COALESCE(s.attention_policy, 'normal') AS attention_policy
        FROM priority_items p
        LEFT JOIN information_sources s ON s.source_id = p.source_id
        WHERE p.item_date = ? OR p.item_date IS NULL
        ORDER BY COALESCE(p.priority_score, 0) DESC, p.updated_at DESC NULLS LAST
        LIMIT ?
        """,
        [day, int(limit)],
    ).df()
    storage = _ensure_columns(
        items,
        ITEM_COLUMNS + [
            "source_muted",
            "source_noise_risk_score",
            "effective_source_tier",
            "premarket_visibility",
            "attention_policy",
        ],
    )
    items = _with_priority_item_aliases(storage[ITEM_COLUMNS])
    for column in ["source_muted", "source_noise_risk_score", "effective_source_tier", "premarket_visibility", "attention_policy"]:
        items[column] = storage[column]
    if items.empty:
        empty = pd.DataFrame(columns=items.columns)
        return {"must_watch": empty, "verify_only": empty, "filtered": empty}

    low_reliability_rumor = items["is_rumor"].fillna(False).astype(bool) & items["reliability_level"].fillna("unknown").isin(["D", "E", "unknown"])
    muted_or_noise = (
        items["source_muted"].fillna(False).astype(bool)
        | items["is_noise"].fillna(False).astype(bool)
        | items["actionability"].fillna("").isin(["ignore", "archive"])
        | items["suggested_action"].fillna("").isin(["ignore", "archive"])
        | items["effective_source_tier"].fillna("").map(normalize_tier_code).eq("bad")
        | items["premarket_visibility"].fillna("").isin(["hidden", "muted"])
        | items["attention_policy"].fillna("").isin(["filter", "mute"])
    )
    verify_only_mask = (
        items["blocked_for_trading"].fillna(False).astype(bool)
        | low_reliability_rumor
        | items["actionability"].fillna("").eq("verify")
        | items["suggested_action"].fillna("").eq("verify")
    ) & ~muted_or_noise
    must_watch_mask = (
        (
            items["item_tier"].fillna("").map(normalize_tier_code).isin(["hang", "top"])
            | items["attention_policy"].fillna("").eq("must_watch")
            | items["premarket_visibility"].fillna("").eq("always")
        )
        & ~items["blocked_for_trading"].fillna(False).astype(bool)
        & ~muted_or_noise
    )
    filtered_mask = muted_or_noise

    return {
        "must_watch": items[must_watch_mask].copy(),
        "verify_only": items[verify_only_mask].copy(),
        "filtered": items[filtered_mask].copy(),
    }


def list_sources_for_premarket(con) -> pd.DataFrame:
    ensure_priority_schema(con)
    return _ensure_columns(con.execute("SELECT * FROM information_sources WHERE COALESCE(active, TRUE) AND NOT COALESCE(mute, FALSE) ORDER BY COALESCE(current_score, 0) DESC, source_name").df(), INFORMATION_SOURCE_COLUMNS)


def get_daily_attention_board(con, board_date: date | str | None = None) -> dict[str, Any]:
    ensure_priority_schema(con)
    day = _as_date(board_date) or date.today()
    item_rows = con.execute(
        """
        SELECT
            p.*,
            COALESCE(s.current_tier, p.source_tier, 'npc') AS current_tier,
            COALESCE(s.current_score, 35) AS current_score,
            COALESCE(s.mute, FALSE) AS source_muted,
            COALESCE(s.premarket_visibility, 'only_high_priority') AS premarket_visibility,
            COALESCE(s.attention_policy, 'normal') AS attention_policy,
            s.typical_use AS source_typical_use,
            s.avoid_use AS source_avoid_use
        FROM priority_items p
        LEFT JOIN information_sources s ON s.source_id = p.source_id
        WHERE p.item_date = ? OR p.item_date IS NULL
        ORDER BY COALESCE(p.priority_score, 0) DESC, p.updated_at DESC NULLS LAST
        """,
        [day],
    ).df()
    extra_columns = [
        "current_tier",
        "current_score",
        "source_muted",
        "premarket_visibility",
        "attention_policy",
        "source_typical_use",
        "source_avoid_use",
        "filter_reason",
        "attention_reason",
    ]
    storage = _ensure_columns(item_rows, ITEM_COLUMNS + extra_columns)
    items = _with_priority_item_aliases(storage[ITEM_COLUMNS])
    for column in extra_columns:
        items[column] = storage[column]

    sources = _ensure_columns(
        con.execute(
            """
            SELECT *
            FROM information_sources
            WHERE COALESCE(active, TRUE)
            """
        ).df(),
        INFORMATION_SOURCE_COLUMNS,
    )
    source_records = []
    for source in sources.to_dict(orient="records"):
        tier = normalize_tier_code(source.get("current_tier") or source.get("manual_tier") or source.get("default_tier"))
        muted = _bool(source.get("mute"), False)
        policy = _text(source.get("attention_policy")) or ("mute" if muted else "normal")
        visibility = _text(source.get("premarket_visibility")) or ("muted" if muted else "only_high_priority")
        if tier in {"hang", "top"} and not muted and visibility in {"always", "only_high_priority"}:
            reason = "high_source"
        elif muted or (tier in {"npc", "bad"} and policy in {"filter", "mute"}):
            reason = "source_filter"
        else:
            continue
        source_records.append(
            {
                "item_id": f"source:{source.get('source_id')}",
                "item_date": day,
                "source_id": source.get("source_id"),
                "source_name": source.get("source_name"),
                "source_type": source.get("source_type"),
                "item_title": "来源关注" if reason == "high_source" else "来源过滤",
                "title": "来源关注" if reason == "high_source" else "来源过滤",
                "summary": source.get("typical_use") if reason == "high_source" else source.get("avoid_use"),
                "item_tier": tier,
                "item_rating": tier_name_from_code(tier),
                "priority_level": priority_level_from_tier(tier),
                "priority_score": source.get("current_score"),
                "reliability_level": "unknown",
                "materiality": "unknown",
                "urgency": "today",
                "actionability": "watch" if reason == "high_source" else "ignore",
                "suggested_action": "pre_market_watch" if reason == "high_source" else "ignore",
                "is_rumor": False,
                "is_noise": False,
                "selected_for_premarket": reason == "high_source",
                "blocked_for_trading": False,
                "current_tier": tier,
                "current_score": source.get("current_score"),
                "source_muted": muted,
                "premarket_visibility": visibility,
                "attention_policy": policy,
                "filter_reason": "muted source" if muted else "low tier source policy",
                "attention_reason": reason,
            }
        )
    if source_records:
        source_df = _ensure_columns(pd.DataFrame(source_records), list(dict.fromkeys(items.columns)))
        items = pd.concat([items, source_df], ignore_index=True, sort=False)
    if items.empty:
        empty = pd.DataFrame(columns=list(items.columns) + ["filter_reason", "attention_reason"])
        return {"focus": empty, "verify_only": empty, "filter": empty, "summary": {"focus_count": 0, "verify_only_count": 0, "filter_count": 0}}

    item_tier = items["item_tier"].fillna("").map(normalize_tier_code)
    source_tier = items["current_tier"].fillna("").map(normalize_tier_code)
    source_muted = items["source_muted"].fillna(False).astype(bool)
    selected_for_premarket = items["selected_for_premarket"].fillna(False).astype(bool)
    blocked = items["blocked_for_trading"].fillna(False).astype(bool)
    is_noise = items["is_noise"].fillna(False).astype(bool)
    low_reliability_rumor = items["is_rumor"].fillna(False).astype(bool) & items["reliability_level"].fillna("unknown").isin(["D", "E", "unknown"])
    verify_candidate = (
        low_reliability_rumor
        | blocked
        | items["suggested_action"].fillna("").eq("verify")
    )
    policy = items["attention_policy"].fillna("normal")
    visibility = items["premarket_visibility"].fillna("only_high_priority")

    filter_mask = (
        source_muted
        | is_noise
        | (source_tier.isin(["npc", "bad"]) & policy.isin(["filter", "mute"]))
        | (item_tier.isin(["npc", "bad"]) & ~selected_for_premarket & ~verify_candidate)
    )
    verify_mask = verify_candidate & ~filter_mask
    focus_mask = (
        (
            item_tier.isin(["hang", "top"])
            | selected_for_premarket
            | (source_tier.isin(["hang", "top"]) & visibility.isin(["always", "only_high_priority"]))
        )
        & ~source_muted
        & ~blocked
        & ~verify_mask
        & ~filter_mask
    )

    filtered = items[filter_mask].copy()
    filtered["filter_reason"] = filtered.apply(_attention_filter_reason, axis=1)
    verify_only = items[verify_mask].copy()
    focus = items[focus_mask].copy()
    return {
        "focus": focus,
        "verify_only": verify_only,
        "filter": filtered,
        "summary": {
            "focus_count": int(len(focus)),
            "verify_only_count": int(len(verify_only)),
            "filter_count": int(len(filtered)),
        },
    }


def generate_daily_attention_markdown(con, board_date: date | str | None = None) -> str:
    day = _as_date(board_date) or date.today()
    board = get_daily_attention_board(con, day)
    lines = [f"# {day.isoformat()} 盘前信息优先级提醒", ""]

    lines.extend(["## 今日必须关注", "", "| 来源 | 评级 | 标题 | 摘要 | 公司/代码 | 建议动作 |", "|---|---|---|---|---|---|"])
    focus = board["focus"]
    if focus.empty:
        lines.append("| - | - | 今日没有高优先级外部信息 | 盘前计划应以账户风险、市场状态和已有持仓为主 | - | - |")
    else:
        for row in focus.to_dict(orient="records"):
            lines.append(
                "| "
                + " | ".join(
                    [
                        _md_cell(row.get("source_name")),
                        _md_cell(tier_name_from_code(row.get("current_tier") or row.get("item_tier"))),
                        _md_cell(row.get("item_title") or row.get("title")),
                        _md_cell(_compact(row.get("summary"), 80)),
                        _md_cell(" / ".join(part for part in [_text(row.get("company_name")), _text(row.get("security_code"))] if part)),
                        _md_cell(row.get("suggested_action")),
                    ]
                )
                + " |"
            )

    lines.extend(["", "## 今日只核验不交易", "", "| 来源 | 可信度 | 传闻 | 阻断原因 | 核验动作 |", "|---|---|---|---|---|"])
    verify_only = board["verify_only"]
    if verify_only.empty:
        lines.append("| - | - | - | 暂无 | - |")
    else:
        for row in verify_only.to_dict(orient="records"):
            lines.append(
                "| "
                + " | ".join(
                    [
                        _md_cell(row.get("source_name")),
                        _md_cell(row.get("reliability_level")),
                        _md_cell("是" if _bool(row.get("is_rumor"), False) else "否"),
                        _md_cell(row.get("block_reason") or "只核验，不直接交易"),
                        _md_cell(row.get("suggested_action") or "verify"),
                    ]
                )
                + " |"
            )

    lines.extend(["", "## 今日过滤 / 静音", "", "| 来源 | 评级 | 原因 | 过滤策略 |", "|---|---|---|---|"])
    filtered = board["filter"]
    if filtered.empty:
        lines.append("| - | - | 暂无 | - |")
    else:
        for row in filtered.to_dict(orient="records"):
            lines.append(
                "| "
                + " | ".join(
                    [
                        _md_cell(row.get("source_name")),
                        _md_cell(tier_name_from_code(row.get("current_tier") or row.get("item_tier"))),
                        _md_cell(row.get("filter_reason") or row.get("block_reason") or row.get("summary")),
                        _md_cell(row.get("attention_policy")),
                    ]
                )
                + " |"
            )

    lines.extend(
        [
            "",
            "## 今日纪律",
            "- 低可信传闻不进入交易依据",
            "- NPC / 拉完了 默认不看，除非涉及持仓且可验证",
            "- 盘中新增信息必须先进入 verify，不直接买入",
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


def save_daily_attention_board(con, board_date: date | str | None, data: dict[str, Any]) -> str:
    ensure_priority_schema_no_refresh(con)
    day = _as_date(board_date) or date.today()
    existing = con.execute(
        "SELECT board_id FROM daily_attention_boards WHERE board_date = ? LIMIT 1",
        [day],
    ).fetchone()
    board_id = _text(data.get("board_id")) or (existing[0] if existing else str(uuid.uuid4()))
    values = {
        "board_id": board_id,
        "board_date": day,
        "focus_items": _serialize_board_value(data.get("focus_items") or data.get("focus")),
        "verify_only_items": _serialize_board_value(data.get("verify_only_items") or data.get("verify_only")),
        "filter_items": _serialize_board_value(data.get("filter_items") or data.get("filter")),
        "focus_source_ids": _serialize_board_value(data.get("focus_source_ids")),
        "filter_source_ids": _serialize_board_value(data.get("filter_source_ids")),
        "generated_from": _none_if_empty(data.get("generated_from")) or "manual",
        "human_note": _none_if_empty(data.get("human_note")),
    }
    if existing:
        con.execute(
            """
            UPDATE daily_attention_boards
            SET focus_items = ?, verify_only_items = ?, filter_items = ?,
                focus_source_ids = ?, filter_source_ids = ?, generated_from = ?,
                human_note = ?, updated_at = current_timestamp
            WHERE board_id = ?
            """,
            [
                values["focus_items"], values["verify_only_items"], values["filter_items"],
                values["focus_source_ids"], values["filter_source_ids"], values["generated_from"],
                values["human_note"], board_id,
            ],
        )
    else:
        columns = [column for column in DAILY_ATTENTION_BOARD_COLUMNS if column not in {"created_at", "updated_at"}]
        params = [values[column] for column in columns]
        con.execute(
            f"INSERT INTO daily_attention_boards ({', '.join(columns)}, created_at, updated_at) VALUES ({', '.join(['?'] * len(columns))}, current_timestamp, current_timestamp)",
            params,
        )
    return board_id


def sync_snowball_digest_items_to_priority(con, limit: int = 500) -> int:
    ensure_priority_schema(con)
    if not _table_exists(con, "snowball_digest_items"):
        return 0
    rows = con.execute(
        """
        SELECT *
        FROM snowball_digest_items s
        WHERE NOT EXISTS (
            SELECT 1 FROM priority_items p
            WHERE p.linked_snowball_item_id = s.item_id
        )
        ORDER BY s.digest_date DESC NULLS LAST, s.created_at DESC NULLS LAST
        LIMIT ?
        """,
        [int(limit)],
    ).df()
    count = 0
    for row in rows.to_dict(orient="records"):
        source_id = find_or_create_source(
            con,
            {
                "source_name": row.get("author_name"),
                "source_type": "博主",
                "platform": "雪球",
                "handle": row.get("author_slug"),
                "source_from": "snowball_digest_items",
                "source_ref": row.get("author_slug"),
            },
        )
        save_priority_item(
            con,
            {
                "item_date": row.get("digest_date"),
                "source_id": source_id,
                "source_name": row.get("author_name"),
                "source_type": "博主",
                "item_category": row.get("item_type") or "fact",
                "item_title": row.get("item_title"),
                "summary": row.get("summary"),
                "raw_text": row.get("raw_text"),
                "security_code": row.get("mentioned_symbols"),
                "company_name": row.get("mentioned_companies"),
                "topic_tags": row.get("topic_tags"),
                "materiality": row.get("materiality"),
                "suggested_action": row.get("action_suggestion") or "monitor",
                "linked_snowball_item_id": row.get("item_id"),
                "is_rumor": row.get("is_rumor"),
                "selected_for_research": row.get("selected_for_research"),
                "selected_for_premarket": row.get("selected_for_premarket"),
            },
        )
        count += 1
    return count


def sync_research_to_priority(con, limit: int = 500) -> int:
    ensure_priority_schema(con)
    count = 0
    if _table_exists(con, "research_documents"):
        docs = con.execute(
            """
            SELECT *
            FROM research_documents d
            WHERE NOT EXISTS (
                SELECT 1 FROM priority_items p
                WHERE p.linked_document_id = d.document_id
            )
            ORDER BY d.doc_date DESC NULLS LAST, d.imported_at DESC NULLS LAST
            LIMIT ?
            """,
            [int(limit)],
        ).df()
        for row in docs.to_dict(orient="records"):
            source_id = find_or_create_source(
                con,
                {
                    "source_name": row.get("source_name") or row.get("source_type") or "研究资料",
                    "source_type": row.get("source_type"),
                    "homepage_url": row.get("source_url"),
                    "source_from": "research_documents",
                    "source_ref": row.get("document_id"),
                },
            )
            save_priority_item(
                con,
                {
                    "item_date": row.get("doc_date"),
                    "source_id": source_id,
                    "source_name": row.get("source_name") or row.get("source_type"),
                    "source_type": row.get("source_type"),
                    "item_category": "knowledge",
                    "item_title": row.get("title"),
                    "summary": _compact(row.get("raw_text"), 500),
                    "raw_text": row.get("raw_text"),
                    "security_code": row.get("security_code"),
                    "company_name": row.get("company_name"),
                    "materiality": row.get("materiality"),
                    "suggested_action": "research",
                    "linked_document_id": row.get("document_id"),
                },
            )
            count += 1
    if _table_exists(con, "research_summaries"):
        summaries = con.execute(
            """
            SELECT s.*, d.security_code, d.company_name, d.source_name, d.source_type, d.source_url, d.doc_date
            FROM research_summaries s
            LEFT JOIN research_documents d ON d.document_id = s.document_id
            WHERE NOT EXISTS (
                SELECT 1 FROM priority_items p
                WHERE p.target_id = s.summary_id
            )
            ORDER BY s.created_at DESC NULLS LAST
            LIMIT ?
            """,
            [int(limit)],
        ).df()
        for row in summaries.to_dict(orient="records"):
            source_id = find_or_create_source(
                con,
                {
                    "source_name": row.get("source_name") or row.get("created_by") or "研究摘要",
                    "source_type": row.get("source_type") or row.get("created_by") or "自己",
                    "homepage_url": row.get("source_url"),
                    "source_from": "research_summaries",
                    "source_ref": row.get("summary_id"),
                },
            )
            save_priority_item(
                con,
                {
                    "item_date": row.get("doc_date") or row.get("created_at"),
                    "source_id": source_id,
                    "source_name": row.get("source_name") or row.get("created_by"),
                    "source_type": row.get("source_type") or row.get("created_by"),
                    "item_category": "knowledge",
                    "item_title": row.get("one_line_summary"),
                    "summary": row.get("key_points") or row.get("one_line_summary"),
                    "raw_text": "\n".join(
                        _text(row.get(field))
                        for field in ["one_line_summary", "key_points", "business_impact", "financial_impact", "risk_impact", "catalyst_impact", "questions_to_verify"]
                        if _text(row.get(field))
                    ),
                    "security_code": row.get("security_code"),
                    "company_name": row.get("company_name"),
                    "materiality": "high" if _float_or(row.get("impact_score"), 0) >= 80 else "medium",
                    "suggested_action": "research",
                    "target_type": "company",
                    "target_id": row.get("summary_id"),
                },
            )
            count += 1
    return count


def generate_daily_priority_markdown(con, target_date: date | str | None = None, limit: int = 30) -> str:
    ensure_priority_schema(con)
    day = _as_date(target_date) or date.today()
    items = con.execute(
        """
        SELECT *
        FROM priority_items
        WHERE item_date IS NULL OR item_date <= ?
        ORDER BY COALESCE(priority_score, 0) DESC, item_date DESC NULLS LAST, updated_at DESC NULLS LAST
        LIMIT ?
        """,
        [day, int(limit)],
    ).df()
    cards = con.execute(
        """
        SELECT *
        FROM knowledge_cards
        WHERE COALESCE(active, TRUE)
        ORDER BY COALESCE(priority_score, 0) DESC, last_review_date DESC NULLS LAST
        LIMIT 10
        """
    ).df()
    lines = [
        f"# {day.isoformat()} 信息优先级日报",
        "",
        "说明：本报告由本地规则生成，不调用外部 AI，不自动生成交易候选。",
        "",
        "## 最高优先级信息",
    ]
    if items.empty:
        lines.append("- 暂无信息条目。")
    else:
        for row in items.to_dict(orient="records"):
            lines.append(
                f"- **{_text(row.get('priority_level')) or 'P2'} / {_text(row.get('item_rating')) or 'NPC'}** "
                f"{_text(row.get('item_title')) or _compact(row.get('summary'), 50)}"
            )
            lines.append(
                f"  来源：{_text(row.get('source_name')) or '-'}；"
                f"验证：{_text(row.get('verification_status')) or '-'}；"
                f"动作：{_text(row.get('suggested_action')) or '-'}。"
            )
            if _text(row.get("summary")):
                lines.append(f"  摘要：{_compact(row.get('summary'), 180)}")
    lines.extend(["", "## 高权重知识卡片"])
    if cards.empty:
        lines.append("- 暂无知识卡片。")
    else:
        for row in cards.to_dict(orient="records"):
            lines.append(
                f"- **{priority_level_from_tier(row.get('tier'))} / {tier_name_from_code(row.get('tier'))}** "
                f"{_text(row.get('title'))}"
            )
            if _text(row.get("when_to_use")):
                lines.append(f"  适用：{_compact(row.get('when_to_use'), 160)}")
    return "\n".join(lines) + "\n"


def summarize_priority(con) -> dict[str, Any]:
    ensure_priority_schema(con)
    source_count = con.execute("SELECT COUNT(*) FROM priority_sources WHERE COALESCE(active, TRUE)").fetchone()[0] or 0
    item_count = con.execute("SELECT COUNT(*) FROM priority_items").fetchone()[0] or 0
    card_count = con.execute("SELECT COUNT(*) FROM knowledge_cards WHERE COALESCE(active, TRUE)").fetchone()[0] or 0
    useful_count = con.execute("SELECT COUNT(*) FROM priority_items WHERE NOT COALESCE(is_noise, FALSE) AND verification_status IN ('verified', 'partially_verified')").fetchone()[0] or 0
    noise_count = con.execute("SELECT COUNT(*) FROM priority_items WHERE COALESCE(is_noise, FALSE)").fetchone()[0] or 0
    feedback_count = con.execute("SELECT COUNT(*) FROM priority_feedback").fetchone()[0] or 0
    p0_count = con.execute("SELECT COUNT(*) FROM priority_items WHERE item_tier = 'hang' OR priority_score >= 90").fetchone()[0] or 0
    return {
        "source_count": int(source_count),
        "item_count": int(item_count),
        "card_count": int(card_count),
        "useful_count": int(useful_count),
        "noise_count": int(noise_count),
        "feedback_count": int(feedback_count),
        "p0_count": int(p0_count),
    }


def calculate_source_score(data: dict[str, Any]) -> dict[str, Any]:
    if data.get("_manual_override") or _as_date(data.get("last_manual_rating_date")) is not None or _text(data.get("manual_rating_reason")):
        manual_score = data.get("manual_score")
        manual_tier = normalize_tier_code(data.get("manual_tier") or data.get("current_tier") or data.get("default_tier"))
        if manual_score is None or _text(manual_score) == "":
            score = float(tier_score(manual_tier))
        else:
            score = _float_or(manual_score, tier_score(manual_tier))
        score = float(max(0, min(100, score)))
        return {"score": round(score, 2), "tier": tier_name_from_code(manual_tier)}

    criteria_fields = [
        "historical_accuracy_score",
        "information_edge_score",
        "decision_helpfulness_score",
        "verifiability_score",
        "timeliness_score",
        "discipline_friendliness_score",
    ]
    criteria_values_are_meaningful = any(
        field in data
        and data.get(field) is not None
        and _text(data.get(field)) != ""
        and _clamp_int(data.get(field), 50) != 50
        for field in criteria_fields
    )
    if data.get("_criteria_override") or criteria_values_are_meaningful:
        score = (
            0.25 * _clamp_int(data.get("historical_accuracy_score"), 50)
            + 0.20 * _clamp_int(data.get("information_edge_score"), 50)
            + 0.20 * _clamp_int(data.get("decision_helpfulness_score"), 50)
            + 0.15 * _clamp_int(data.get("verifiability_score"), 50)
            + 0.10 * (100 - _clamp_int(data.get("noise_risk_score"), 50))
            + 0.05 * _clamp_int(data.get("timeliness_score"), 50)
            + 0.05 * _clamp_int(data.get("discipline_friendliness_score"), 50)
        )
        score = float(max(0, min(100, score)))
        return {"score": round(score, 2), "tier": tier_from_score(score)}

    default_tier_score = tier_score(data.get("default_tier") or data.get("current_tier") or data.get("source_rating"))
    score = (
        0.30 * _clamp_int(data.get("usefulness_score"), 50)
        + 0.20 * _clamp_int(data.get("verification_score"), 50)
        + 0.20 * _clamp_int(data.get("independence_score"), 50)
        + 0.20 * (100 - _clamp_int(data.get("noise_risk_score"), 50))
        + 0.10 * default_tier_score
    )
    score = float(max(0, min(100, score)))
    return {"score": round(score, 2), "tier": tier_from_score(score)}


def calculate_item_priority(data: dict[str, Any], source: dict[str, Any] | None = None) -> dict[str, Any]:
    source = source or {}
    source_score = data.get("source_score")
    if source_score is None:
        source_score = source.get("current_score")
    if source_score is None:
        source_score = source.get("source_score")
    if source_score is None:
        source_score = tier_score(
            data.get("source_tier")
            or data.get("source_rating")
            or source.get("current_tier")
            or source.get("default_tier")
            or source.get("source_rating")
        )
    source_score = max(0, min(100, _float_or(source_score, 35)))

    reliability_level = normalize_reliability_level(data.get("reliability_level"))
    materiality = normalize_materiality(data.get("materiality"))
    urgency = normalize_urgency(data.get("urgency"))
    actionability = normalize_actionability(data.get("actionability") or data.get("suggested_action") or data.get("action_suggestion"))

    reliability_score = MVP_RELIABILITY_SCORE.get(reliability_level, 30)
    materiality_score = MVP_MATERIALITY_SCORE.get(materiality, 50)
    urgency_score = MVP_URGENCY_SCORE.get(urgency, 40)
    actionability_score = MVP_ACTIONABILITY_SCORE.get(actionability, 70)

    is_rumor = _bool(data.get("is_rumor"), normalize_item_category(data.get("item_category") or data.get("info_category")) == "rumor")
    is_noise = _bool(data.get("is_noise"), False)
    penalty = 0
    blocked_for_trading = False
    block_reason = ""
    if is_rumor and reliability_level in {"D", "E", "unknown"}:
        penalty += 25
        blocked_for_trading = True
        block_reason = "低可信传闻，不应作为直接交易依据"
    if is_noise:
        penalty += 30

    priority_score = (
        0.25 * source_score
        + 0.25 * reliability_score
        + 0.20 * materiality_score
        + 0.15 * urgency_score
        + 0.15 * actionability_score
        - penalty
    )
    priority_score = float(max(0, min(100, priority_score)))
    item_tier = tier_from_score(priority_score)
    item_tier_code = normalize_tier_code(item_tier)

    if blocked_for_trading:
        suggested_action = "verify"
    elif item_tier_code in {"npc", "bad"}:
        suggested_action = "ignore"
    elif _text(data.get("suggested_action") or data.get("action_suggestion")):
        suggested_action = normalize_suggested_action(data.get("suggested_action") or data.get("action_suggestion"))
    elif item_tier_code in {"hang", "top"} and actionability == "actionable":
        suggested_action = "pre_market_watch"
    elif actionability == "verify":
        suggested_action = "verify"
    elif actionability == "archive":
        suggested_action = "ignore"
    elif actionability == "ignore":
        suggested_action = "ignore"
    else:
        suggested_action = "monitor"

    return {
        "priority_score": round(priority_score, 2),
        "item_tier": item_tier,
        "blocked_for_trading": blocked_for_trading,
        "block_reason": block_reason,
        "suggested_action": suggested_action,
    }


def recalculate_source_score_from_feedback(con, source_id: str) -> dict[str, Any]:
    ensure_priority_schema_no_refresh(con)
    source = get_information_source(con, source_id) or get_priority_source(con, source_id)
    if not source:
        return {"score": 0.0, "tier": "拉完了", "feedback_count": 0}
    item_stats = con.execute(
        """
        SELECT
            COUNT(*) AS sample_count,
            SUM(CASE WHEN NOT COALESCE(is_noise, FALSE) AND verification_status IN ('verified', 'partially_verified') THEN 1 ELSE 0 END) AS useful_count,
            SUM(CASE WHEN COALESCE(is_noise, FALSE) THEN 1 ELSE 0 END) AS noise_count,
            AVG(priority_score) AS avg_item_score
        FROM priority_items
        WHERE source_id = ?
        """,
        [source_id],
    ).fetchone()
    feedback_stats = con.execute(
        """
        SELECT
            COUNT(*) AS feedback_count,
            SUM(CASE WHEN outcome IN ('correct', 'partially_correct') OR COALESCE(helpfulness_score, 0) >= 60 THEN 1 ELSE 0 END) AS useful_feedback,
            SUM(CASE WHEN outcome IN ('wrong', 'harmful') OR COALESCE(noise_score, 0) >= 60 THEN 1 ELSE 0 END) AS noise_feedback,
            AVG(helpfulness_score) AS avg_helpfulness,
            AVG(noise_score) AS avg_noise,
            SUM(CASE WHEN outcome = 'correct' THEN 1 ELSE 0 END) AS correct_count,
            SUM(CASE WHEN outcome = 'wrong' THEN 1 ELSE 0 END) AS wrong_count,
            SUM(CASE WHEN outcome = 'harmful' THEN 1 ELSE 0 END) AS harmful_count
        FROM priority_feedback
        WHERE source_id = ?
        """,
        [source_id],
    ).fetchone()
    sample_count = int(item_stats[0] or 0)
    useful_count = int((item_stats[1] or 0) + (feedback_stats[1] or 0))
    noise_count = int((item_stats[2] or 0) + (feedback_stats[2] or 0))
    feedback_count = int(feedback_stats[0] or 0)
    avg_item_score = item_stats[3]
    hit_rate = useful_count / feedback_count if feedback_count else 0
    noise_rate = noise_count / max(sample_count + feedback_count, 1)
    manual_rating = con.execute(
        """
        SELECT manual_score, manual_tier
        FROM source_manual_ratings
        WHERE source_id = ?
        ORDER BY rating_date DESC NULLS LAST, created_at DESC NULLS LAST
        LIMIT 1
        """,
        [source_id],
    ).fetchone()
    if manual_rating:
        base = _float_or(manual_rating[0], tier_score(manual_rating[1]))
    else:
        base = calculate_source_score(source)["score"]
    avg_helpfulness = _float_or(feedback_stats[3], base)
    avg_noise = _float_or(feedback_stats[4], 50)
    harmful_count = int(feedback_stats[7] or 0)
    if feedback_count:
        score = base * 0.40 + avg_helpfulness * 0.35 + (100 - avg_noise) * 0.20 - harmful_count * 5
        if avg_item_score is not None:
            score += float(avg_item_score) * 0.05
    else:
        score = base
    score = float(max(0, min(100, score)))
    score_tier = tier_code_from_score(score)
    con.execute(
        """
        UPDATE priority_sources
        SET source_rating = ?, sample_count = ?, useful_count = ?, noise_count = ?, feedback_count = ?,
            hit_rate = ?, noise_rate = ?, avg_item_score = ?, source_score = ?,
            updated_at = current_timestamp
        WHERE source_id = ?
        """,
        [
            tier_name_from_code(score_tier), sample_count, useful_count, noise_count,
            feedback_count, hit_rate, noise_rate, avg_item_score, score, source_id,
        ],
    )
    con.execute(
        """
        UPDATE information_sources
        SET current_score = ?, current_tier = ?, updated_at = current_timestamp
        WHERE source_id = ?
        """,
        [score, score_tier, source_id],
    )
    upsert_source_score_snapshot(
        con,
        {
            "source_id": source_id,
            "snapshot_date": date.today(),
            "item_count": sample_count,
            "feedback_count": feedback_count,
            "avg_helpfulness": feedback_stats[3],
            "avg_noise": feedback_stats[4],
            "correct_count": feedback_stats[5],
            "wrong_count": feedback_stats[6],
            "harmful_count": feedback_stats[7],
            "score": score,
            "tier": score_tier,
        },
    )
    return {
        "score": round(score, 2),
        "tier": tier_name_from_code(score_tier),
        "feedback_count": feedback_count,
        "avg_helpfulness": None if feedback_stats[3] is None else round(float(feedback_stats[3]), 2),
        "avg_noise": None if feedback_stats[4] is None else round(float(feedback_stats[4]), 2),
        "harmful_count": harmful_count,
    }


def refresh_source_scores(con) -> None:
    ensure_priority_schema_no_refresh(con)
    rows = con.execute(
        """
        SELECT source_id FROM priority_sources
        UNION
        SELECT source_id FROM information_sources
        """
    ).fetchall()
    for (source_id,) in rows:
        recalculate_source_score_from_feedback(con, source_id)


def upsert_source_score_snapshot(con, data: dict[str, Any]) -> str:
    ensure_priority_schema_no_refresh(con)
    source_id = _none_if_empty(data.get("source_id"))
    if not source_id:
        raise ValueError("source_id is required")
    snapshot_date = _as_date(data.get("snapshot_date")) or date.today()
    existing = con.execute(
        """
        SELECT snapshot_id
        FROM source_score_snapshots
        WHERE source_id = ? AND snapshot_date = ?
        LIMIT 1
        """,
        [source_id, snapshot_date],
    ).fetchone()
    snapshot_id = existing[0] if existing else str(uuid.uuid4())
    values = {
        "snapshot_id": snapshot_id,
        "source_id": source_id,
        "snapshot_date": snapshot_date,
        "item_count": _clamp_int(data.get("item_count"), 0, 0, 1_000_000),
        "feedback_count": _clamp_int(data.get("feedback_count"), 0, 0, 1_000_000),
        "avg_helpfulness": _float_or(data.get("avg_helpfulness"), 0),
        "avg_noise": _float_or(data.get("avg_noise"), 0),
        "correct_count": _clamp_int(data.get("correct_count"), 0, 0, 1_000_000),
        "wrong_count": _clamp_int(data.get("wrong_count"), 0, 0, 1_000_000),
        "harmful_count": _clamp_int(data.get("harmful_count"), 0, 0, 1_000_000),
        "score": _float_or(data.get("score"), 0),
        "tier": normalize_tier_code(data.get("tier")),
    }
    if existing:
        con.execute(
            """
            UPDATE source_score_snapshots
            SET item_count = ?, feedback_count = ?, avg_helpfulness = ?, avg_noise = ?,
                correct_count = ?, wrong_count = ?, harmful_count = ?, score = ?, tier = ?,
                created_at = current_timestamp
            WHERE snapshot_id = ?
            """,
            [
                values["item_count"], values["feedback_count"], values["avg_helpfulness"],
                values["avg_noise"], values["correct_count"], values["wrong_count"],
                values["harmful_count"], values["score"], values["tier"], snapshot_id,
            ],
        )
    else:
        con.execute(
            """
            INSERT INTO source_score_snapshots (
                snapshot_id, source_id, snapshot_date, item_count, feedback_count,
                avg_helpfulness, avg_noise, correct_count, wrong_count, harmful_count,
                score, tier, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, current_timestamp)
            """,
            [
                values["snapshot_id"], values["source_id"], values["snapshot_date"],
                values["item_count"], values["feedback_count"], values["avg_helpfulness"],
                values["avg_noise"], values["correct_count"], values["wrong_count"],
                values["harmful_count"], values["score"], values["tier"],
            ],
        )
    return snapshot_id


def list_source_score_snapshots(con, source_id: str | None = None, limit: int = 500) -> pd.DataFrame:
    ensure_priority_schema_no_refresh(con)
    where = []
    params: list[Any] = []
    if _text(source_id):
        where.append("source_id = ?")
        params.append(_text(source_id))
    sql = "SELECT * FROM source_score_snapshots"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY snapshot_date DESC NULLS LAST, created_at DESC LIMIT ?"
    params.append(int(limit))
    return con.execute(sql, params).df()


def find_or_create_source(con, data: dict[str, Any]) -> str:
    ensure_priority_schema_no_refresh(con)
    name = _none_if_empty(data.get("source_name")) or "未命名来源"
    source_type = normalize_source_type(data.get("source_type"))
    platform = _none_if_empty(data.get("platform")) or ""
    handle = _none_if_empty(data.get("handle")) or ""
    row = con.execute(
        """
        SELECT source_id
        FROM priority_sources
        WHERE COALESCE(source_name, '') = ?
          AND COALESCE(source_type, '') = ?
          AND COALESCE(platform, '') = ?
          AND COALESCE(handle, '') = ?
        LIMIT 1
        """,
        [name, source_type, platform, handle],
    ).fetchone()
    if row:
        return row[0]
    return save_priority_source(
        con,
        {
            **data,
            "source_name": name,
            "source_type": source_type,
            "platform": platform,
            "handle": handle,
            "source_rating": data.get("source_rating") or "NPC",
        },
    )


def ensure_priority_schema_no_refresh(con) -> None:
    con.execute(PRIORITY_TIERS_SCHEMA_SQL)
    con.execute(INFORMATION_SOURCES_SCHEMA_SQL)
    con.execute(PRIORITY_RATING_DICTIONARY_SCHEMA_SQL)
    con.execute(PRIORITY_SOURCES_SCHEMA_SQL)
    con.execute(PRIORITY_ITEMS_SCHEMA_SQL)
    migrate_priority_items_schema(con)
    con.execute(KNOWLEDGE_CARDS_SCHEMA_SQL)
    con.execute(PRIORITY_KNOWLEDGE_CARDS_SCHEMA_SQL)
    migrate_knowledge_cards_schema(con)
    con.execute(PRIORITY_FEEDBACK_SCHEMA_SQL)
    migrate_priority_feedback_schema(con)
    con.execute(SOURCE_SCORE_SNAPSHOTS_SCHEMA_SQL)
    con.execute(SOURCE_RATING_STANDARDS_SCHEMA_SQL)
    con.execute(SOURCE_RATING_CRITERIA_SCHEMA_SQL)
    con.execute(SOURCE_MANUAL_RATINGS_SCHEMA_SQL)
    con.execute(DAILY_ATTENTION_BOARDS_SCHEMA_SQL)
    migrate_information_sources_schema(con)
    migrate_source_manual_ratings_schema(con)
    migrate_daily_attention_boards_schema(con)


def list_snowball_info_candidates(con, limit: int = 200) -> pd.DataFrame:
    ensure_priority_schema(con)
    if not _table_exists(con, "snowball_digest_items"):
        return _empty_candidates()
    df = con.execute(
        """
        SELECT
            'snowball_digest_items' AS related_table,
            s.item_id AS related_id,
            s.digest_date AS item_date,
            COALESCE(s.author_name, '') AS source_name,
            '博主' AS source_type,
            '雪球' AS platform,
            COALESCE(s.author_slug, '') AS handle,
            COALESCE(s.post_url, '') AS upstream_url,
            COALESCE(s.item_type, '信息') AS info_category,
            COALESCE(NULLIF(s.item_title, ''), substr(COALESCE(s.summary, s.raw_text, ''), 1, 60)) AS title,
            COALESCE(NULLIF(s.summary, ''), s.raw_text, '') AS summary,
            COALESCE(s.raw_text, '') AS raw_text,
            COALESCE(s.mentioned_symbols, '') AS security_code,
            COALESCE(s.mentioned_companies, '') AS company_name,
            COALESCE(s.topic_tags, '') AS topic_tags,
            COALESCE(s.materiality, 'unknown') AS materiality,
            COALESCE(s.action_suggestion, 'monitor') AS action_suggestion
        FROM snowball_digest_items s
        LEFT JOIN priority_items i
          ON i.linked_snowball_item_id = s.item_id
        WHERE i.item_id IS NULL
        ORDER BY s.digest_date DESC NULLS LAST, s.created_at DESC NULLS LAST
        LIMIT ?
        """,
        [int(limit)],
    ).df()
    return _normalize_candidates(df)


def list_research_info_candidates(con, limit: int = 200) -> pd.DataFrame:
    ensure_priority_schema(con)
    if not _table_exists(con, "research_documents"):
        return _empty_candidates()
    df = con.execute(
        """
        SELECT
            'research_documents' AS related_table,
            d.document_id AS related_id,
            d.doc_date AS item_date,
            COALESCE(d.source_name, d.source_type, '') AS source_name,
            COALESCE(d.source_type, '研究资料') AS source_type,
            '' AS platform,
            '' AS handle,
            COALESCE(d.source_url, '') AS upstream_url,
            '研究结论' AS info_category,
            COALESCE(NULLIF(d.title, ''), substr(COALESCE(d.raw_text, ''), 1, 60)) AS title,
            substr(COALESCE(d.raw_text, ''), 1, 500) AS summary,
            COALESCE(d.raw_text, '') AS raw_text,
            COALESCE(d.security_code, '') AS security_code,
            COALESCE(d.company_name, '') AS company_name,
            '' AS topic_tags,
            COALESCE(d.materiality, 'unknown') AS materiality,
            'research' AS action_suggestion
        FROM research_documents d
        LEFT JOIN priority_items i
          ON i.linked_document_id = d.document_id
        WHERE i.item_id IS NULL
        ORDER BY d.doc_date DESC NULLS LAST, d.imported_at DESC NULLS LAST
        LIMIT ?
        """,
        [int(limit)],
    ).df()
    return _normalize_candidates(df)


def create_items_from_candidates(con, candidates: pd.DataFrame) -> int:
    ensure_priority_schema(con)
    if candidates is None or candidates.empty:
        return 0
    count = 0
    for row in candidates.to_dict(orient="records"):
        save_priority_item(
            con,
            {
                **row,
                "item_rating": row.get("item_rating") or "NPC",
                "priority_level": row.get("priority_level") or "P2",
                "usefulness": row.get("usefulness") or "待验证",
            },
        )
        count += 1
    return count


def _normalize_candidates(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "related_table", "related_id", "item_date", "source_name", "source_type",
        "platform", "handle", "upstream_url", "info_category", "title", "summary",
        "raw_text", "security_code", "company_name", "topic_tags", "materiality",
        "action_suggestion", "item_rating", "priority_level", "usefulness",
    ]
    out = _ensure_columns(df, columns)
    if out.empty:
        return out
    out["source_type"] = out["source_type"].map(normalize_source_type)
    out["info_category"] = out["info_category"].map(normalize_info_category)
    out["item_rating"] = out["item_rating"].map(lambda value: normalize_rating(value) if _text(value) else "NPC")
    out["priority_level"] = out["priority_level"].map(lambda value: normalize_priority(value) if _text(value) else "P2")
    out["usefulness"] = out["usefulness"].map(lambda value: normalize_usefulness(value) if _text(value) else "待验证")
    return out[columns]


def _empty_candidates() -> pd.DataFrame:
    return _normalize_candidates(pd.DataFrame())


def normalize_rating(value: Any) -> str:
    text = _text(value)
    return text if text in RATING_OPTIONS else "NPC"


def normalize_tier_code(value: Any) -> str:
    text = _text(value)
    if not text:
        return "npc"
    lower = text.lower()
    tier_codes = {row[0] for row in PRIORITY_TIER_ROWS}
    if lower in tier_codes:
        return lower
    for tier_code, tier_name, *_ in PRIORITY_TIER_ROWS:
        if text == tier_name:
            return tier_code
    return "npc"


def tier_name_from_code(value: Any) -> str:
    tier_code = normalize_tier_code(value)
    for code, name, *_ in PRIORITY_TIER_ROWS:
        if code == tier_code:
            return name
    return "NPC"


def tier_score(value: Any) -> int:
    tier_code = normalize_tier_code(value)
    for row in PRIORITY_TIER_ROWS:
        if row[0] == tier_code:
            return int(row[2])
    return 35


def tier_to_score(tier: Any) -> int:
    return tier_score(tier)


def tier_code_from_score(value: Any) -> str:
    score = _float_or(value, 35)
    if score >= 90:
        return "hang"
    if score >= 75:
        return "top"
    if score >= 60:
        return "elite"
    if score >= 35:
        return "npc"
    return "bad"


def tier_from_score(value: Any) -> str:
    return tier_name_from_code(tier_code_from_score(value))


def tier_code_from_rating(value: Any) -> str:
    return normalize_tier_code(value)


def tier_code_from_priority(value: Any) -> str | None:
    text = _text(value).upper()
    mapping = {"P0": "hang", "P1": "top", "P2": "elite", "P3": "npc", "P4": "bad"}
    return mapping.get(text)


def priority_level_from_tier(value: Any) -> str:
    mapping = {"hang": "P0", "top": "P1", "elite": "P2", "npc": "P3", "bad": "P4"}
    return mapping.get(normalize_tier_code(value), "P3")


def priority_level_sort_order(value: Any) -> int:
    mapping = {"hang": 1, "top": 2, "elite": 3, "npc": 4, "bad": 5}
    return mapping.get(normalize_tier_code(value), 4)


def normalize_information_source_type(value: Any) -> str:
    text = _text(value)
    lower = text.lower()
    if lower in INFORMATION_SOURCE_TYPE_OPTIONS:
        return lower
    mapping = {
        "自己": "self",
        "self": "self",
        "朋友": "friend",
        "friend": "friend",
        "博主": "blogger",
        "雪球": "blogger",
        "snowball": "blogger",
        "xueqiu": "blogger",
        "大v": "big_v",
        "大V": "big_v",
        "big_v": "big_v",
        "机构": "institution",
        "券商": "institution",
        "券商研报": "institution",
        "公司公告": "institution",
        "财报": "institution",
        "媒体": "media",
        "media": "media",
        "news": "media",
        "ai": "ai",
        "AI": "ai",
        "codex": "ai",
        "gpt": "ai",
        "社群": "other",
        "其他": "other",
    }
    return mapping.get(text, mapping.get(lower, "other"))


def normalize_item_category(value: Any) -> str:
    text = _text(value)
    lower = text.lower()
    if lower in ITEM_CATEGORY_OPTIONS:
        return lower
    mapping = {
        "信息": "fact",
        "知识": "knowledge",
        "操作规则": "operation_rule",
        "环境判断": "environment",
        "自己判断": "self_judgment",
        "他人建议": "opinion",
        "交易复盘": "trade_idea",
        "研究结论": "knowledge",
        "盘前候选": "trade_idea",
        "fact": "fact",
        "opinion": "opinion",
        "rumor": "rumor",
        "other": "fact",
    }
    return mapping.get(text, mapping.get(lower, "fact"))


def display_info_category(value: Any) -> str:
    mapping = {
        "fact": "信息",
        "opinion": "他人建议",
        "rumor": "信息",
        "self_judgment": "自己判断",
        "environment": "环境判断",
        "operation_rule": "操作规则",
        "trade_idea": "盘前候选",
        "knowledge": "知识",
    }
    return mapping.get(normalize_item_category(value), "信息")


def normalize_target_type(value: Any) -> str:
    text = _text(value).lower()
    return text if text in TARGET_TYPE_OPTIONS else "other"


def normalize_evidence_level(value: Any) -> str:
    text = _text(value).lower()
    return text if text in EVIDENCE_LEVEL_OPTIONS else "unknown"


def normalize_reliability_level(value: Any) -> str:
    text = _text(value).upper()
    return text if text in RELIABILITY_LEVEL_OPTIONS else "unknown"


def normalize_urgency(value: Any) -> str:
    text = _text(value).lower()
    if text in URGENCY_OPTIONS:
        return text
    mapping = {"normal": "later", "high": "today", "low": "archive"}
    return mapping.get(text, "later")


def normalize_actionability(value: Any) -> str:
    text = _text(value).lower()
    if text in ACTIONABILITY_OPTIONS:
        return text
    mapping = {
        "monitor": "watch",
        "research": "actionable",
        "pre_market_watch": "actionable",
        "premarket_review": "actionable",
        "block": "ignore",
        "rule_update": "actionable",
    }
    return mapping.get(text, "watch")


def normalize_verification_status(value: Any) -> str:
    text = _text(value).lower()
    if text in VERIFICATION_STATUS_OPTIONS:
        return text
    mapping = {
        "待处理": "unverified",
        "未反馈": "unverified",
        "已反馈": "partially_verified",
        "有效": "verified",
        "无效": "disproved",
    }
    return mapping.get(_text(value), mapping.get(text, "unverified"))


def normalize_suggested_action(value: Any) -> str:
    text = _text(value)
    lower = text.lower()
    mapping = {
        "premarket_review": "pre_market_watch",
        "monitor": "monitor",
        "verify": "verify",
        "research": "research",
        "pre_market_watch": "pre_market_watch",
        "ignore": "ignore",
        "block": "block",
        "archive": "ignore",
        "rule_update": "monitor",
    }
    return mapping.get(lower, "monitor")


def normalize_standard_action(value: Any) -> str:
    text = _text(value).lower()
    allowed = {"ignore", "monitor", "verify", "research", "pre_market_watch", "block", "archive"}
    return text if text in allowed else "monitor"


def verification_status_from_feedback(outcome: str) -> str:
    mapping = {
        "correct": "verified",
        "partially_correct": "partially_verified",
        "wrong": "disproved",
        "harmful": "disproved",
        "useful_but_late": "expired",
        "unverifiable": "unverified",
        "验证有效": "verified",
        "部分有效": "partially_verified",
        "验证失败": "disproved",
        "噪音": "disproved",
        "反向指标": "disproved",
        "过期": "expired",
    }
    return mapping.get(normalize_feedback_outcome(outcome), mapping.get(_text(outcome), "unverified"))


def normalize_source_type(value: Any) -> str:
    text = _text(value)
    if text in SOURCE_TYPE_OPTIONS:
        return text
    mapping = {
        "snowball": "博主",
        "xueqiu": "博主",
        "news": "媒体",
        "media": "媒体",
        "announcement": "公司公告",
        "research_report": "券商研报",
        "financial_report": "财报",
        "ai": "AI",
        "my_note": "自己",
        "meeting_note": "机构",
        "rumor": "社群",
        "human": "自己",
    }
    return mapping.get(text.lower(), "其他")


def normalize_info_category(value: Any) -> str:
    text = _text(value)
    if text in INFO_CATEGORY_OPTIONS:
        return text
    mapping = {
        "fact": "信息",
        "opinion": "他人建议",
        "rumor": "信息",
        "data": "信息",
        "macro": "环境判断",
        "market_sentiment": "环境判断",
        "other": "信息",
    }
    return mapping.get(text.lower(), "信息")


def normalize_usefulness(value: Any) -> str:
    text = _text(value)
    return text if text in USEFULNESS_OPTIONS else "待验证"


def normalize_priority(value: Any) -> str:
    text = _text(value).upper()
    return text if text in PRIORITY_OPTIONS else "P2"


def normalize_materiality(value: Any) -> str:
    text = _text(value).lower()
    return text if text in MATERIALITY_OPTIONS else "unknown"


def normalize_knowledge_category(value: Any) -> str:
    text = _text(value)
    return text if text in KNOWLEDGE_CATEGORY_OPTIONS else "其他"


def normalize_knowledge_domain(value: Any) -> str:
    text = _text(value)
    if text in KNOWLEDGE_DOMAIN_OPTIONS:
        return text
    mapping = {
        "操作规则": "操作",
        "环境判断": "市场环境",
        "研究框架": "研究",
        "交易纪律": "风控",
        "信息过滤": "研究",
        "风险控制": "风控",
        "复盘结论": "交易心理",
        "其他": "研究",
    }
    return mapping.get(text, "研究")


def legacy_knowledge_category_from_domain(value: Any) -> str:
    domain = normalize_knowledge_domain(value)
    mapping = {
        "操作": "操作规则",
        "市场环境": "环境判断",
        "仓位": "风险控制",
        "研究": "研究框架",
        "打板": "操作规则",
        "情绪": "环境判断",
        "风控": "风险控制",
        "交易心理": "交易纪律",
    }
    return mapping.get(domain, "其他")


def normalize_knowledge_card_type(value: Any) -> str:
    text = _text(value).lower()
    return text if text in KNOWLEDGE_CARD_TYPE_OPTIONS else "lesson"


def normalize_feedback_outcome(value: Any) -> str:
    text = _text(value)
    lower = text.lower()
    if lower in {"correct", "partially_correct", "wrong", "unverifiable", "harmful", "useful_but_late"}:
        return lower
    mapping = {
        "验证有效": "correct",
        "部分有效": "partially_correct",
        "验证失败": "wrong",
        "噪音": "harmful",
        "反向指标": "harmful",
        "过期": "useful_but_late",
        "无法判断": "unverifiable",
    }
    return mapping.get(text, "unverifiable")


def normalize_decision_impact(value: Any) -> str:
    text = _text(value).lower()
    return text if text in {"helped", "hurt", "neutral", "avoided_loss", "caused_trade"} else "neutral"


def rating_to_score(value: Any) -> int:
    return RATING_SCORE.get(normalize_rating(value), 35)


def priority_to_score(value: Any) -> int:
    return PRIORITY_SCORE.get(normalize_priority(value), 60)


def _ensure_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)
    out = df.copy()
    for column in columns:
        if column not in out.columns:
            out[column] = None
    return out[columns].copy()


def _with_priority_item_aliases(df: pd.DataFrame) -> pd.DataFrame:
    out = _ensure_columns(df, ITEM_COLUMNS)
    if out.empty:
        for column in ITEM_COMPAT_COLUMNS:
            out[column] = None
        return out
    out["info_category"] = out["item_category"].map(display_info_category)
    out["title"] = out["item_title"]
    out["source_rating"] = out["source_tier"].map(tier_name_from_code)
    out["item_rating"] = out["item_tier"].map(tier_name_from_code)
    out["item_score"] = out["item_tier"].map(tier_score)
    out["priority_level"] = out["item_tier"].map(priority_level_from_tier)
    out["usefulness"] = out.apply(_priority_item_usefulness, axis=1)
    out["confidence_level"] = out["evidence_level"]
    out["action_suggestion"] = out["suggested_action"]
    out["is_actionable"] = out["actionability"].isin(["actionable", "verify"])
    out["related_table"] = out.apply(_priority_item_related_table, axis=1)
    out["related_id"] = out.apply(_priority_item_related_id, axis=1)
    out["upstream_url"] = None
    out["review_status"] = out["verification_status"]
    out["feedback_status"] = None
    return out


def _with_knowledge_card_aliases(df: pd.DataFrame) -> pd.DataFrame:
    storage = _ensure_columns(df, KNOWLEDGE_CARD_STORAGE_COLUMNS)
    if storage.empty:
        return pd.DataFrame(columns=KNOWLEDGE_CARD_STORAGE_COLUMNS + KNOWLEDGE_CARD_COLUMNS)
    out = storage.copy()
    out["card_id"] = storage["knowledge_id"]
    out["card_date"] = storage["last_review_date"]
    out["card_category"] = storage["domain"].map(legacy_knowledge_category_from_domain)
    out["rule_text"] = storage["when_to_use"]
    out["source_id"] = None
    out["source_name"] = None
    out["source_rating"] = storage["tier"].map(tier_name_from_code)
    out["card_rating"] = storage["tier"].map(tier_name_from_code)
    out["priority_level"] = storage["tier"].map(priority_level_from_tier)
    out["priority_score"] = storage["priority_score"]
    out["tags"] = storage["domain"].fillna("") + "," + storage["card_type"].fillna("")
    out["related_table"] = storage.apply(_knowledge_related_table, axis=1)
    out["related_id"] = storage.apply(_knowledge_related_id, axis=1)
    out["active"] = storage["active"]
    out["review_status"] = storage["last_review_date"].map(lambda value: "已复核" if _text(value) else "待复核")
    out["human_note"] = storage["evidence"]
    for column in KNOWLEDGE_CARD_COLUMNS:
        if column not in out.columns:
            out[column] = None
    return out


def _with_feedback_aliases(df: pd.DataFrame) -> pd.DataFrame:
    original = pd.DataFrame() if df is None else df.copy()
    out = _ensure_columns(df, FEEDBACK_COLUMNS)
    if out.empty:
        for column in FEEDBACK_COMPAT_COLUMNS:
            out[column] = None
        return out
    out["card_id"] = original["card_id"] if "card_id" in original.columns else None
    out["rating_after"] = out["final_tier"].map(tier_name_from_code)
    out["usefulness_after"] = out.apply(_feedback_usefulness_label, axis=1)
    out["priority_after"] = out["final_tier"].map(priority_level_from_tier)
    out["was_useful"] = out["outcome"].isin(["correct", "partially_correct"]) | (out["helpfulness_score"].fillna(0) >= 60)
    out["was_noise"] = out["outcome"].isin(["wrong", "harmful"]) | (out["noise_score"].fillna(0) >= 60)
    out["result_note"] = out["lesson"]
    return out


def _feedback_usefulness_label(row: pd.Series) -> str:
    outcome = normalize_feedback_outcome(row.get("outcome"))
    if outcome in {"correct", "partially_correct"}:
        return "有用"
    if outcome == "useful_but_late":
        return "过期"
    if outcome in {"wrong", "harmful"} or _float_or(row.get("noise_score"), 0) >= 60:
        return "噪音"
    return "待验证"


def _knowledge_storage_to_legacy_values(values: dict[str, Any], original: dict[str, Any] | None = None) -> dict[str, Any]:
    original = original or {}
    tier = normalize_tier_code(values.get("tier"))
    return {
        "card_id": values.get("knowledge_id"),
        "card_date": _as_date(values.get("last_review_date")) or _as_date(original.get("card_date")) or date.today(),
        "card_category": normalize_knowledge_category(original.get("card_category") or legacy_knowledge_category_from_domain(values.get("domain"))),
        "title": _none_if_empty(values.get("title")) or "未命名知识卡片",
        "content": _none_if_empty(values.get("content")),
        "rule_text": _none_if_empty(values.get("when_to_use")),
        "source_id": _none_if_empty(original.get("source_id")),
        "source_name": _none_if_empty(original.get("source_name")),
        "source_rating": tier_name_from_code(original.get("source_rating") or tier),
        "card_rating": tier_name_from_code(original.get("card_rating") or tier),
        "priority_level": _none_if_empty(original.get("priority_level")) or priority_level_from_tier(tier),
        "priority_score": _float_or(values.get("priority_score"), tier_score(tier)),
        "tags": _none_if_empty(original.get("tags") or values.get("domain")),
        "related_table": _none_if_empty(original.get("related_table")),
        "related_id": _none_if_empty(original.get("related_id")),
        "active": _bool(values.get("active"), True),
        "review_status": _none_if_empty(original.get("review_status")) or "有效",
        "human_note": _none_if_empty(original.get("human_note") or values.get("evidence")),
    }


def _knowledge_related_table(row: pd.Series) -> str | None:
    if _text(row.get("linked_item_ids")):
        return "priority_items"
    if _text(row.get("linked_trade_ids")):
        return "trades"
    return None


def _knowledge_related_id(row: pd.Series) -> str | None:
    item_ids = _none_if_empty(row.get("linked_item_ids"))
    if item_ids:
        return item_ids.split(",")[0].strip()
    trade_ids = _none_if_empty(row.get("linked_trade_ids"))
    if trade_ids:
        return trade_ids.split(",")[0].strip()
    return None


def _priority_item_usefulness(row: pd.Series) -> str:
    if _bool(row.get("is_noise"), False):
        return "噪音"
    status = normalize_verification_status(row.get("verification_status"))
    if status in {"verified", "partially_verified"}:
        return "有用"
    if status == "expired":
        return "过期"
    return "待验证"


def _priority_item_related_table(row: pd.Series) -> str | None:
    if _text(row.get("linked_snowball_item_id")):
        return "snowball_digest_items"
    if _text(row.get("linked_document_id")):
        return "research_documents"
    if _text(row.get("linked_plan_id")):
        return "pre_trade_candidates"
    if _text(row.get("linked_trade_id")):
        return "trades"
    return None


def _priority_item_related_id(row: pd.Series) -> str | None:
    for column in ["linked_snowball_item_id", "linked_document_id", "linked_plan_id", "linked_trade_id", "target_id"]:
        value = _none_if_empty(row.get(column))
        if value:
            return value
    return None


def _attention_filter_reason(row: pd.Series) -> str:
    if _bool(row.get("source_muted") or row.get("mute"), False):
        return "source muted"
    if _bool(row.get("is_noise"), False):
        return "noise item"
    source_tier = normalize_tier_code(row.get("current_tier"))
    item_tier = normalize_tier_code(row.get("item_tier"))
    if source_tier in {"npc", "bad"} and _text(row.get("attention_policy")) in {"filter", "mute"}:
        return "low source rating with filter policy"
    if item_tier in {"npc", "bad"} and not _bool(row.get("selected_for_premarket"), False):
        return "low item rating"
    return _text(row.get("filter_reason")) or "filtered by rule"


def _md_cell(value: Any) -> str:
    text = _compact(value, 120).replace("|", "\\|").replace("\n", " ")
    return text or "-"


def _serialize_board_value(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, pd.DataFrame):
        value = value.to_dict(orient="records")
    if isinstance(value, (list, tuple, dict)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return _text(value) or None


def _table_exists(con, table_name: str) -> bool:
    try:
        row = con.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_schema = 'main' AND table_name = ?
            """,
            [_text(table_name)],
        ).fetchone()
        return bool(row and row[0])
    except Exception:
        return False


def _has_column(con, table_name: str, column_name: str) -> bool:
    try:
        row = con.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.columns
            WHERE table_schema = 'main' AND table_name = ? AND column_name = ?
            """,
            [_text(table_name), _text(column_name)],
        ).fetchone()
        return bool(row and row[0])
    except Exception:
        return False


def _as_date(value: Any) -> date | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = _text(value)
    if not text:
        return None
    parsed = pd.to_datetime(text, errors="coerce")
    return None if pd.isna(parsed) else parsed.date()


def list_premarket_info_candidates(con, limit: int = 200) -> pd.DataFrame:
    ensure_priority_schema(con)
    if not _table_exists(con, "pre_trade_candidates"):
        return _empty_candidates()
    df = con.execute(
        """
        SELECT
            'pre_trade_candidates' AS related_table,
            c.candidate_id AS related_id,
            c.plan_date AS item_date,
            COALESCE(NULLIF(c.information_source, ''), '盘前计划') AS source_name,
            '盘前计划' AS source_type,
            '' AS platform,
            '' AS handle,
            '' AS upstream_url,
            '盘前候选' AS info_category,
            COALESCE(c.security_code, '') || ' ' || COALESCE(c.security_name, '') || ' ' || COALESCE(c.trade_direction, '') AS title,
            COALESCE(c.thesis, '') AS summary,
            COALESCE(c.thesis, '') || '\n' || COALESCE(c.trigger_condition, '') || '\n' || COALESCE(c.notes, '') AS raw_text,
            COALESCE(c.security_code, '') AS security_code,
            COALESCE(c.security_name, '') AS company_name,
            COALESCE(c.theme, '') AS topic_tags,
            'unknown' AS materiality,
            'premarket_review' AS action_suggestion
        FROM pre_trade_candidates c
        LEFT JOIN priority_items i
          ON i.linked_plan_id = c.candidate_id
        WHERE i.item_id IS NULL
        ORDER BY c.plan_date DESC NULLS LAST, c.created_at DESC NULLS LAST
        LIMIT ?
        """,
        [int(limit)],
    ).df()
    return _normalize_candidates(df)


def sync_sources_from_snowball_authors(con) -> int:
    ensure_priority_schema(con)
    if not _table_exists(con, "snowball_author_sources"):
        return 0
    rows = con.execute(
        """
        SELECT author_name, author_slug, homepage_url, tag, active
        FROM snowball_author_sources
        WHERE COALESCE(author_name, '') <> '' OR COALESCE(author_slug, '') <> ''
        """
    ).df()
    count = 0
    for row in rows.to_dict(orient="records"):
        name = _none_if_empty(row.get("author_name")) or _none_if_empty(row.get("author_slug"))
        payload = {
            "source_name": name,
            "source_type": "博主",
            "platform": "雪球",
            "handle": row.get("author_slug"),
            "homepage_url": row.get("homepage_url"),
            "source_from": "snowball_author_sources",
            "source_ref": row.get("author_slug"),
            "active": _bool(row.get("active"), True),
            "notes": row.get("tag"),
        }
        source_id = find_or_create_source(con, payload)
        existing = get_priority_source(con, source_id) or {}
        save_priority_source(con, {**existing, **payload, "source_id": source_id})
        count += 1
    refresh_source_scores(con)
    return count


def _text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _none_if_empty(value: Any) -> str | None:
    text = _text(value)
    return text or None


def _bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except (TypeError, ValueError):
        pass
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "是"}:
        return True
    if text in {"0", "false", "no", "n", "否"}:
        return False
    return default


def _float_or(value: Any, default: float) -> float:
    try:
        if value is None or pd.isna(value):
            return float(default)
    except (TypeError, ValueError):
        pass
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _clamp_int(value: Any, default: int = 50, minimum: int = 0, maximum: int = 100) -> int:
    try:
        if value is None or pd.isna(value):
            number = int(default)
        else:
            number = int(float(value))
    except (TypeError, ValueError):
        number = int(default)
    return max(minimum, min(maximum, number))


def _compact(value: Any, limit: int = 120) -> str:
    text = " ".join(_text(value).split())
    return text[:limit].rstrip()


def _row_to_dict(row: dict[str, Any]) -> dict[str, Any]:
    result = {}
    for key, value in row.items():
        if isinstance(value, pd.Timestamp):
            result[key] = value.to_pydatetime()
        else:
            result[key] = None if _text(value) == "" else value
    return result


# Short aliases used by the Streamlit page.
list_info_sources = list_priority_sources
get_info_source = get_priority_source
save_info_source = save_priority_source
delete_info_source = delete_priority_source
list_info_items = list_priority_items
get_info_item = get_priority_item
save_info_item = save_priority_item
delete_info_item = delete_priority_item
list_info_feedback = list_priority_feedback
save_info_feedback = save_priority_feedback
