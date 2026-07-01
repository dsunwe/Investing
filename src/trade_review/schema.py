SCHEMA_SQL = [
    """
    CREATE TABLE IF NOT EXISTS import_batches (
        batch_id TEXT PRIMARY KEY,
        broker TEXT NOT NULL,
        document_type TEXT NOT NULL,
        source_name TEXT,
        imported_at TIMESTAMP DEFAULT current_timestamp,
        row_count INTEGER DEFAULT 0,
        inserted_rows INTEGER DEFAULT 0,
        duplicate_rows INTEGER DEFAULT 0,
        error_rows INTEGER DEFAULT 0,
        status TEXT DEFAULT 'created',
        notes TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_import_rows (
        raw_row_id TEXT PRIMARY KEY,
        batch_id TEXT NOT NULL,
        row_number INTEGER NOT NULL,
        source_row_hash TEXT NOT NULL,
        row_json TEXT NOT NULL,
        standardization_status TEXT DEFAULT 'pending',
        error_message TEXT,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS column_mappings (
        mapping_id TEXT PRIMARY KEY,
        broker TEXT NOT NULL,
        document_type TEXT NOT NULL,
        source_column TEXT NOT NULL,
        standard_field TEXT NOT NULL,
        active BOOLEAN DEFAULT TRUE,
        updated_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS trades (
        trade_id TEXT PRIMARY KEY,
        trade_date DATE,
        trade_time TEXT,
        security_code TEXT,
        security_name TEXT,
        side TEXT,
        price DOUBLE,
        quantity DOUBLE,
        amount DOUBLE,
        commission DOUBLE DEFAULT 0,
        handling_fee DOUBLE DEFAULT 0,
        stamp_tax DOUBLE DEFAULT 0,
        transfer_fee DOUBLE DEFAULT 0,
        other_fee DOUBLE DEFAULT 0,
        total_fee DOUBLE DEFAULT 0,
        net_cash_flow DOUBLE,
        net_amount DOUBLE,
        realized_pnl DOUBLE,
        order_id TEXT,
        execution_id TEXT,
        broker TEXT,
        batch_id TEXT,
        source_row_hash TEXT,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS cash_flows (
        flow_id TEXT PRIMARY KEY,
        flow_date DATE,
        flow_time TEXT,
        account_id TEXT,
        category TEXT,
        amount DOUBLE,
        fee DOUBLE DEFAULT 0,
        note TEXT,
        broker TEXT,
        batch_id TEXT,
        source_row_hash TEXT,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS account_snapshots (
        snapshot_id TEXT PRIMARY KEY,
        snapshot_date DATE,
        total_assets DOUBLE,
        cash DOUBLE,
        stock_market_value DOUBLE,
        margin_debt DOUBLE DEFAULT 0,
        external_flow DOUBLE DEFAULT 0,
        account_id TEXT,
        source TEXT,
        note TEXT,
        broker TEXT,
        batch_id TEXT,
        source_row_hash TEXT,
        created_at TIMESTAMP DEFAULT current_timestamp,
        updated_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS holding_snapshots (
        holding_id TEXT PRIMARY KEY,
        snapshot_date DATE,
        account_id TEXT,
        security_code TEXT,
        security_name TEXT,
        quantity DOUBLE,
        market_value DOUBLE,
        cost_basis DOUBLE,
        unrealized_pnl DOUBLE,
        broker TEXT,
        batch_id TEXT,
        source_row_hash TEXT,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS trade_annotations (
        annotation_id TEXT PRIMARY KEY,
        trade_id TEXT NOT NULL,
        strategy_tag TEXT,
        sub_strategy_tag TEXT,
        planned BOOLEAN,
        buy_reason TEXT,
        sell_reason TEXT,
        market_state TEXT,
        error_type TEXT,
        emotion_state TEXT,
        is_limit_up BOOLEAN,
        theme TEXT,
        review_note TEXT,
        updated_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS strategy_tags (
        tag_id TEXT PRIMARY KEY,
        tag_name TEXT NOT NULL,
        parent_tag TEXT,
        description TEXT,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS market_price_daily (
        price_id TEXT PRIMARY KEY,
        price_date DATE,
        security_code TEXT,
        security_name TEXT,
        open DOUBLE,
        high DOUBLE,
        low DOUBLE,
        close DOUBLE,
        prev_close DOUBLE,
        volume DOUBLE,
        amount DOUBLE,
        up_limit DOUBLE,
        down_limit DOUBLE,
        suspended BOOLEAN DEFAULT FALSE,
        batch_id TEXT,
        source_row_hash TEXT,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS daily_nav (
        account_id TEXT,
        nav_date DATE,
        total_assets DOUBLE,
        cash DOUBLE,
        stock_market_value DOUBLE,
        margin_debt DOUBLE,
        external_cash_flow DOUBLE,
        external_flow DOUBLE,
        fund_units DOUBLE,
        shares DOUBLE,
        unit_nav DOUBLE,
        cumulative_return DOUBLE,
        daily_return DOUBLE,
        max_drawdown DOUBLE,
        current_drawdown DOUBLE,
        drawdown_start DATE,
        drawdown_end DATE,
        position_ratio DOUBLE,
        cash_ratio DOUBLE,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS strategy_daily_pnl (
        nav_date DATE,
        strategy_tag TEXT,
        realized_pnl DOUBLE DEFAULT 0,
        unrealized_pnl_change DOUBLE DEFAULT 0,
        total_pnl DOUBLE DEFAULT 0,
        capital_base DOUBLE DEFAULT 0,
        contribution_return DOUBLE DEFAULT 0,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS backtest_runs (
        run_id TEXT PRIMARY KEY,
        name TEXT,
        strategy_name TEXT,
        params_json TEXT,
        start_date DATE,
        end_date DATE,
        initial_cash DOUBLE,
        fee_config_json TEXT,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS backtest_orders (
        order_id TEXT PRIMARY KEY,
        run_id TEXT,
        order_date DATE,
        security_code TEXT,
        side TEXT,
        price DOUBLE,
        quantity DOUBLE,
        status TEXT,
        reason TEXT,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS backtest_trades (
        trade_id TEXT PRIMARY KEY,
        run_id TEXT,
        trade_date DATE,
        security_code TEXT,
        side TEXT,
        price DOUBLE,
        quantity DOUBLE,
        amount DOUBLE,
        total_fee DOUBLE,
        net_cash_flow DOUBLE,
        net_amount DOUBLE,
        order_id TEXT,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS backtest_positions (
        position_id TEXT PRIMARY KEY,
        run_id TEXT,
        position_date DATE,
        security_code TEXT,
        quantity DOUBLE,
        market_value DOUBLE,
        cost_basis DOUBLE,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS backtest_daily_nav (
        run_id TEXT,
        nav_date DATE,
        total_assets DOUBLE,
        cash DOUBLE,
        stock_market_value DOUBLE,
        unit_nav DOUBLE,
        cumulative_return DOUBLE,
        daily_return DOUBLE,
        max_drawdown DOUBLE,
        current_drawdown DOUBLE,
        position_ratio DOUBLE,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS premarket_plans (
        plan_id TEXT PRIMARY KEY,
        plan_date DATE NOT NULL,
        account_id TEXT DEFAULT '默认账户',
        market_environment TEXT,
        market_summary TEXT,
        index_view TEXT,
        themes_to_watch TEXT,
        risk_level TEXT,
        risk_notes TEXT,
        max_total_position DOUBLE,
        max_single_position DOUBLE,
        max_trades INTEGER,
        max_daily_loss DOUBLE,
        allowed_strategies TEXT,
        forbidden_strategies TEXT,
        personal_energy INTEGER,
        personal_focus INTEGER,
        personal_emotion TEXT,
        personal_state_notes TEXT,
        plan_notes TEXT,
        is_locked BOOLEAN DEFAULT FALSE,
        locked_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT current_timestamp,
        updated_at TIMESTAMP DEFAULT current_timestamp,
        UNIQUE(plan_date, account_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS pre_market_plans (
        plan_id VARCHAR PRIMARY KEY,
        account_id VARCHAR,
        plan_date DATE,
        status VARCHAR,
        market_state VARCHAR,
        market_score INTEGER,
        risk_level VARCHAR,
        index_environment TEXT,
        current_direction TEXT,
        main_themes TEXT,
        key_risks TEXT,
        key_opportunities TEXT,
        current_position_ratio DOUBLE,
        target_position_ratio DOUBLE,
        max_position_ratio DOUBLE,
        max_single_stock_ratio DOUBLE,
        max_theme_ratio DOUBLE,
        max_new_trades INTEGER,
        max_buy_trades INTEGER,
        allowed_strategies TEXT,
        banned_strategies TEXT,
        no_trade_rules TEXT,
        personal_state_score INTEGER,
        personal_state_level VARCHAR,
        trading_permission VARCHAR,
        go_no_go VARCHAR,
        final_plan_summary TEXT,
        human_note TEXT,
        locked_at TIMESTAMP,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS personal_state_checkins (
        checkin_id VARCHAR PRIMARY KEY,
        plan_id VARCHAR,
        account_id VARCHAR,
        checkin_date DATE,
        sleep_hours DOUBLE,
        energy_score INTEGER,
        focus_score INTEGER,
        emotional_stability_score INTEGER,
        anxiety_score INTEGER,
        impulsiveness_score INTEGER,
        fomo_score INTEGER,
        revenge_trading_risk_score INTEGER,
        time_available_score INTEGER,
        personal_state_score INTEGER,
        personal_state_level VARCHAR,
        trading_permission VARCHAR,
        note TEXT,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS daily_risk_controls (
        risk_control_id VARCHAR PRIMARY KEY,
        plan_id VARCHAR,
        account_id VARCHAR,
        plan_date DATE,
        current_drawdown DOUBLE,
        current_position_ratio DOUBLE,
        daily_loss_limit_pct DOUBLE,
        weekly_loss_limit_pct DOUBLE,
        max_allowed_drawdown DOUBLE,
        max_position_ratio DOUBLE,
        max_single_stock_ratio DOUBLE,
        max_theme_ratio DOUBLE,
        max_new_trades INTEGER,
        max_buy_trades INTEGER,
        stop_trading_condition TEXT,
        reduce_position_condition TEXT,
        force_cash_condition TEXT,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS pre_trade_candidates (
        candidate_id VARCHAR PRIMARY KEY,
        plan_id VARCHAR,
        account_id VARCHAR,
        plan_date DATE,
        security_code VARCHAR,
        security_name VARCHAR,
        priority VARCHAR,
        strategy_tag VARCHAR,
        sub_strategy_tag VARCHAR,
        theme VARCHAR,
        setup_type VARCHAR,
        trade_direction VARCHAR,
        information_source VARCHAR,
        information_reliability VARCHAR,
        thesis TEXT,
        trigger_condition TEXT,
        entry_zone_low DOUBLE,
        entry_zone_high DOUBLE,
        invalidation_condition TEXT,
        stop_loss_price DOUBLE,
        target_price DOUBLE,
        max_position_ratio DOUBLE,
        planned_amount DECIMAL(18, 2),
        expected_risk_amount DECIMAL(18, 2),
        is_allowed BOOLEAN,
        block_reason TEXT,
        notes TEXT,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS position_action_plans (
        action_plan_id VARCHAR PRIMARY KEY,
        plan_id VARCHAR,
        account_id VARCHAR,
        plan_date DATE,
        security_code VARCHAR,
        security_name VARCHAR,
        current_quantity INTEGER,
        current_market_value DECIMAL(18, 2),
        current_position_ratio DOUBLE,
        action VARCHAR,
        action_priority VARCHAR,
        add_trigger TEXT,
        reduce_trigger TEXT,
        exit_trigger TEXT,
        stop_loss_level DOUBLE,
        take_profit_level DOUBLE,
        thesis_status VARCHAR,
        risk_note TEXT,
        notes TEXT,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS premarket_candidates (
        candidate_id TEXT PRIMARY KEY,
        plan_id TEXT NOT NULL,
        security_code TEXT,
        security_name TEXT,
        theme TEXT,
        strategy TEXT,
        planned_action TEXT,
        trigger_condition TEXT,
        invalidation_condition TEXT,
        max_position DOUBLE,
        notes TEXT,
        sort_order INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS premarket_holding_plans (
        holding_plan_id TEXT PRIMARY KEY,
        plan_id TEXT NOT NULL,
        security_code TEXT,
        security_name TEXT,
        source_snapshot_date DATE,
        current_quantity DOUBLE,
        current_market_value DOUBLE,
        current_position_ratio DOUBLE,
        plan_action TEXT,
        trigger_condition TEXT,
        stop_loss_price DOUBLE,
        take_profit_price DOUBLE,
        notes TEXT,
        sort_order INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT current_timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS companies (
        company_id VARCHAR PRIMARY KEY,
        security_code VARCHAR,
        company_name VARCHAR,
        short_name VARCHAR,
        exchange VARCHAR,
        industry VARCHAR,
        sector VARCHAR,
        theme_tags TEXT,
        watch_status VARCHAR,
        research_status VARCHAR,
        folder_path TEXT,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS company_aliases (
        alias_id VARCHAR PRIMARY KEY,
        company_id VARCHAR,
        alias VARCHAR,
        alias_type VARCHAR,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS research_documents (
        document_id VARCHAR PRIMARY KEY,
        company_id VARCHAR,
        security_code VARCHAR,
        company_name VARCHAR,
        doc_date DATE,
        imported_at TIMESTAMP,
        source_type VARCHAR,
        source_name VARCHAR,
        source_url TEXT,
        upstream_type VARCHAR,
        upstream_id VARCHAR,
        title TEXT,
        local_path TEXT,
        file_name TEXT,
        file_ext VARCHAR,
        content_hash VARCHAR,
        text_hash VARCHAR,
        raw_text TEXT,
        language VARCHAR,
        is_public BOOLEAN,
        is_rumor BOOLEAN,
        materiality VARCHAR,
        reliability_level VARCHAR,
        processing_status VARCHAR,
        notes TEXT,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS research_summaries (
        summary_id VARCHAR PRIMARY KEY,
        document_id VARCHAR,
        company_id VARCHAR,
        one_line_summary TEXT,
        key_points TEXT,
        business_impact TEXT,
        financial_impact TEXT,
        risk_impact TEXT,
        catalyst_impact TEXT,
        sentiment VARCHAR,
        impact_score INTEGER,
        confidence_score INTEGER,
        thesis_changed BOOLEAN,
        change_summary TEXT,
        questions_to_verify TEXT,
        created_by VARCHAR,
        ai_model VARCHAR,
        prompt_version VARCHAR,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS investment_theses (
        thesis_id VARCHAR PRIMARY KEY,
        company_id VARCHAR,
        security_code VARCHAR,
        company_name VARCHAR,
        thesis_date DATE,
        thesis_version INTEGER,
        bull_case TEXT,
        base_case TEXT,
        bear_case TEXT,
        key_assumptions TEXT,
        key_risks TEXT,
        key_catalysts TEXT,
        valuation_view TEXT,
        rating VARCHAR,
        conviction_score INTEGER,
        time_horizon VARCHAR,
        changed_from_previous BOOLEAN,
        change_reason TEXT,
        source_document_ids TEXT,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS research_document_links (
        link_id VARCHAR PRIMARY KEY,
        document_id VARCHAR,
        linked_type VARCHAR,
        linked_id VARCHAR,
        relation_type VARCHAR,
        note TEXT,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS snowball_digests (
        digest_id VARCHAR PRIMARY KEY,
        digest_date DATE,
        title TEXT,
        source VARCHAR,
        markdown TEXT,
        local_path TEXT,
        content_hash VARCHAR,
        config_path TEXT,
        config_hash VARCHAR,
        state_path TEXT,
        state_last_run TIMESTAMP,
        item_count INTEGER,
        imported_at TIMESTAMP,
        processing_status VARCHAR,
        notes TEXT,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS snowball_digest_items (
        item_id VARCHAR PRIMARY KEY,
        digest_id VARCHAR,
        digest_date DATE,
        author_name VARCHAR,
        author_slug VARCHAR,
        author_tag VARCHAR,
        post_url TEXT,
        post_id VARCHAR,
        published_at TIMESTAMP,
        item_title TEXT,
        raw_text TEXT,
        summary TEXT,
        mentioned_companies TEXT,
        mentioned_symbols TEXT,
        topic_tags TEXT,
        item_type VARCHAR,
        sentiment VARCHAR,
        reliability_level VARCHAR,
        is_rumor BOOLEAN,
        materiality VARCHAR,
        action_suggestion VARCHAR,
        selected_for_research BOOLEAN,
        selected_for_premarket BOOLEAN,
        human_note TEXT,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS snowball_author_sources (
        source_id VARCHAR PRIMARY KEY,
        author_name VARCHAR,
        author_slug VARCHAR,
        homepage_url TEXT,
        tag VARCHAR,
        active BOOLEAN,
        source_from VARCHAR,
        config_hash VARCHAR,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    )
    """,
]
