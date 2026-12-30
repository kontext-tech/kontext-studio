-- Canonical P0 schema for the synthetic banking test dataset.
-- Types follow the plan: dates/timestamps are temporal, money is integer cents,
-- and rates/ratios are integer basis points.

CREATE TABLE geo_sa3 (
    sa3_code VARCHAR PRIMARY KEY,
    sa3_name VARCHAR NOT NULL,
    state_code VARCHAR NOT NULL,
    state_name VARCHAR NOT NULL,
    population_erp BIGINT,
    erp_year INTEGER,
    erp_source_edition VARCHAR,
    geo_edition VARCHAR NOT NULL
);

CREATE TABLE geo_sa2 (
    sa2_code VARCHAR PRIMARY KEY,
    sa2_name VARCHAR NOT NULL,
    sa3_code VARCHAR NOT NULL REFERENCES geo_sa3(sa3_code),
    geo_edition VARCHAR NOT NULL
);

CREATE TABLE geo_sa1 (
    sa1_code VARCHAR PRIMARY KEY,
    sa1_name VARCHAR,
    sa2_code VARCHAR NOT NULL REFERENCES geo_sa2(sa2_code),
    area_sqkm DOUBLE,
    population BIGINT,
    geo_edition VARCHAR NOT NULL
);

CREATE TABLE geo_postcode_sa1 (
    postcode VARCHAR NOT NULL,
    sa1_code VARCHAR NOT NULL REFERENCES geo_sa1(sa1_code),
    ratio_bps INTEGER NOT NULL CHECK (ratio_bps > 0 AND ratio_bps <= 10000),
    quality_flag VARCHAR,
    geo_edition VARCHAR NOT NULL,
    PRIMARY KEY (postcode, sa1_code)
);

CREATE TABLE address (
    address_id VARCHAR PRIMARY KEY,
    line1 VARCHAR NOT NULL,
    line2 VARCHAR,
    locality VARCHAR NOT NULL,
    state_code VARCHAR NOT NULL,
    postcode VARCHAR,
    country_code VARCHAR NOT NULL DEFAULT 'AU',
    sa1_code VARCHAR REFERENCES geo_sa1(sa1_code),
    geo_edition VARCHAR,
    geo_source VARCHAR,
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE branch (
    branch_id VARCHAR PRIMARY KEY,
    branch_name VARCHAR NOT NULL,
    state_code VARCHAR,
    postcode VARCHAR,
    sa3_code VARCHAR REFERENCES geo_sa3(sa3_code),
    geo_edition VARCHAR NOT NULL
);

CREATE TABLE product (
    product_id VARCHAR PRIMARY KEY,
    product_code VARCHAR NOT NULL UNIQUE,
    name VARCHAR NOT NULL,
    domain VARCHAR NOT NULL CHECK (domain IN ('BANKING', 'INSURANCE')),
    category VARCHAR NOT NULL,
    subcategory VARCHAR,
    brand VARCHAR,
    currency VARCHAR NOT NULL DEFAULT 'AUD',
    status VARCHAR NOT NULL,
    launch_date DATE,
    discontinued_date DATE
);

CREATE TABLE product_rate (
    rate_id VARCHAR PRIMARY KEY,
    product_id VARCHAR NOT NULL REFERENCES product(product_id),
    rate_type VARCHAR NOT NULL,
    loan_purpose VARCHAR,
    repayment_type VARCHAR,
    annual_rate_bps INTEGER NOT NULL,
    comparison_rate_bps INTEGER,
    effective_from DATE NOT NULL,
    effective_to DATE,
    tier_min_cents BIGINT,
    tier_max_cents BIGINT
);

CREATE TABLE product_fee (
    fee_id VARCHAR PRIMARY KEY,
    product_id VARCHAR NOT NULL REFERENCES product(product_id),
    fee_code VARCHAR NOT NULL,
    name VARCHAR NOT NULL,
    fee_type VARCHAR NOT NULL,
    amount_cents BIGINT,
    rate_bps INTEGER,
    frequency VARCHAR,
    effective_from DATE NOT NULL,
    effective_to DATE
);

CREATE TABLE product_feature (
    product_id VARCHAR NOT NULL REFERENCES product(product_id),
    feature_code VARCHAR NOT NULL,
    effective_from DATE NOT NULL,
    name VARCHAR NOT NULL,
    is_included BOOLEAN NOT NULL,
    effective_to DATE,
    PRIMARY KEY (product_id, feature_code, effective_from)
);

CREATE TABLE product_eligibility (
    eligibility_id VARCHAR PRIMARY KEY,
    product_id VARCHAR NOT NULL REFERENCES product(product_id),
    eligibility_type VARCHAR NOT NULL,
    value VARCHAR,
    additional_info VARCHAR
);

CREATE TABLE party (
    party_id VARCHAR PRIMARY KEY,
    party_type VARCHAR NOT NULL CHECK (party_type IN ('PERSON', 'ORGANISATION')),
    legal_name VARCHAR NOT NULL,
    display_name VARCHAR,
    created_at TIMESTAMP NOT NULL,
    status VARCHAR NOT NULL
);

CREATE TABLE person (
    party_id VARCHAR PRIMARY KEY REFERENCES party(party_id),
    given_name VARCHAR NOT NULL,
    family_name VARCHAR NOT NULL,
    date_of_birth DATE,
    gender VARCHAR,
    occupation_anzsco VARCHAR,
    residency_status VARCHAR
);

CREATE TABLE organisation (
    party_id VARCHAR PRIMARY KEY REFERENCES party(party_id),
    legal_name VARCHAR NOT NULL,
    trading_name VARCHAR,
    abn VARCHAR,
    acn VARCHAR,
    anzsic_code VARCHAR,
    organisation_type VARCHAR,
    incorporation_date DATE,
    employee_count_band VARCHAR,
    annual_turnover_band VARCHAR
);

CREATE TABLE customer (
    customer_id VARCHAR PRIMARY KEY,
    party_id VARCHAR NOT NULL UNIQUE REFERENCES party(party_id),
    customer_number VARCHAR NOT NULL UNIQUE,
    customer_since DATE NOT NULL,
    segment VARCHAR NOT NULL,
    status VARCHAR NOT NULL,
    acquisition_channel VARCHAR
);

CREATE TABLE party_address (
    party_id VARCHAR NOT NULL REFERENCES party(party_id),
    address_id VARCHAR NOT NULL REFERENCES address(address_id),
    purpose VARCHAR NOT NULL,
    valid_from DATE NOT NULL,
    is_primary BOOLEAN NOT NULL,
    valid_to DATE,
    PRIMARY KEY (party_id, address_id, purpose, valid_from)
);

CREATE TABLE party_contact (
    contact_id VARCHAR PRIMARY KEY,
    party_id VARCHAR NOT NULL REFERENCES party(party_id),
    contact_type VARCHAR NOT NULL,
    value VARCHAR NOT NULL,
    purpose VARCHAR,
    is_primary BOOLEAN NOT NULL
);

CREATE TABLE party_relationship (
    relationship_id VARCHAR PRIMARY KEY,
    from_party_id VARCHAR NOT NULL REFERENCES party(party_id),
    to_party_id VARCHAR NOT NULL REFERENCES party(party_id),
    relationship_type VARCHAR NOT NULL,
    ownership_bps INTEGER,
    valid_from DATE,
    valid_to DATE,
    CHECK (from_party_id <> to_party_id)
);

CREATE TABLE account (
    account_id VARCHAR PRIMARY KEY,
    account_number_masked VARCHAR NOT NULL,
    bsb VARCHAR NOT NULL,
    product_id VARCHAR NOT NULL REFERENCES product(product_id),
    display_name VARCHAR NOT NULL,
    nickname VARCHAR,
    open_date DATE NOT NULL,
    close_date DATE,
    status VARCHAR NOT NULL,
    currency VARCHAR NOT NULL DEFAULT 'AUD',
    ownership_type VARCHAR NOT NULL,
    branch_id VARCHAR REFERENCES branch(branch_id),
    opened_channel VARCHAR,
    opened_by_application_id VARCHAR
);

CREATE TABLE account_party_role (
    account_id VARCHAR NOT NULL REFERENCES account(account_id),
    party_id VARCHAR NOT NULL REFERENCES party(party_id),
    role VARCHAR NOT NULL,
    valid_from DATE NOT NULL,
    is_primary BOOLEAN NOT NULL,
    ownership_bps INTEGER,
    authority_level VARCHAR,
    valid_to DATE,
    PRIMARY KEY (account_id, party_id, role, valid_from)
);

CREATE TABLE deposit_account (
    account_id VARCHAR PRIMARY KEY REFERENCES account(account_id),
    interest_payment_frequency VARCHAR
);

CREATE TABLE term_deposit (
    account_id VARCHAR PRIMARY KEY REFERENCES account(account_id),
    principal_cents BIGINT NOT NULL,
    term_months INTEGER NOT NULL,
    interest_rate_bps INTEGER NOT NULL,
    start_date DATE NOT NULL,
    maturity_date DATE NOT NULL,
    interest_payment_frequency VARCHAR,
    maturity_instruction VARCHAR
);

CREATE TABLE loan_account (
    account_id VARCHAR PRIMARY KEY REFERENCES account(account_id),
    loan_purpose VARCHAR NOT NULL,
    original_principal_cents BIGINT NOT NULL,
    term_months INTEGER NOT NULL,
    repayment_frequency VARCHAR NOT NULL,
    repayment_type VARCHAR NOT NULL,
    interest_only_end_date DATE,
    maturity_date DATE NOT NULL,
    offset_enabled BOOLEAN NOT NULL
);

CREATE TABLE credit_card_account (
    account_id VARCHAR PRIMARY KEY REFERENCES account(account_id),
    interest_free_days INTEGER NOT NULL,
    minimum_payment_pct_bps INTEGER NOT NULL,
    payment_due_day INTEGER NOT NULL,
    rewards_program VARCHAR
);

CREATE TABLE account_rate_history (
    rate_change_id VARCHAR PRIMARY KEY,
    account_id VARCHAR NOT NULL REFERENCES account(account_id),
    effective_from DATE NOT NULL,
    effective_to DATE,
    rate_type VARCHAR NOT NULL,
    annual_rate_bps INTEGER NOT NULL,
    margin_bps INTEGER,
    fixed_until DATE
);

CREATE TABLE account_limit_history (
    limit_change_id VARCHAR PRIMARY KEY,
    account_id VARCHAR NOT NULL REFERENCES account(account_id),
    application_id VARCHAR,
    limit_type VARCHAR NOT NULL,
    effective_from DATE NOT NULL,
    effective_to DATE,
    credit_limit_cents BIGINT NOT NULL,
    reason VARCHAR
);

CREATE TABLE offset_link (
    loan_account_id VARCHAR NOT NULL REFERENCES loan_account(account_id),
    offset_account_id VARCHAR NOT NULL REFERENCES account(account_id),
    linked_from DATE NOT NULL,
    linked_to DATE,
    PRIMARY KEY (loan_account_id, offset_account_id, linked_from),
    CHECK (loan_account_id <> offset_account_id)
);

CREATE TABLE card (
    card_id VARCHAR PRIMARY KEY,
    account_id VARCHAR NOT NULL REFERENCES account(account_id),
    holder_party_id VARCHAR NOT NULL REFERENCES party(party_id),
    card_type VARCHAR NOT NULL,
    scheme VARCHAR NOT NULL,
    masked_pan VARCHAR NOT NULL,
    expiry_date DATE NOT NULL,
    status VARCHAR NOT NULL,
    issued_at DATE NOT NULL,
    cancelled_at DATE,
    is_virtual BOOLEAN NOT NULL
);

CREATE TABLE loan_repayment_schedule (
    schedule_id VARCHAR PRIMARY KEY,
    account_id VARCHAR NOT NULL REFERENCES loan_account(account_id),
    payment_number INTEGER NOT NULL,
    due_date DATE NOT NULL,
    opening_balance_cents BIGINT NOT NULL,
    scheduled_instalment_cents BIGINT NOT NULL,
    fees_due_cents BIGINT NOT NULL,
    total_due_cents BIGINT NOT NULL,
    hardship_arrangement_id VARCHAR,
    status VARCHAR NOT NULL,
    UNIQUE (account_id, payment_number)
);

CREATE TABLE card_statement (
    statement_id VARCHAR PRIMARY KEY,
    account_id VARCHAR NOT NULL REFERENCES credit_card_account(account_id),
    statement_start DATE NOT NULL,
    statement_end DATE NOT NULL,
    closing_balance_cents BIGINT NOT NULL,
    minimum_payment_cents BIGINT NOT NULL,
    payment_due_date DATE NOT NULL,
    paid_at DATE,
    interest_charged_cents BIGINT NOT NULL,
    fees_cents BIGINT NOT NULL
);

CREATE TABLE account_balance_daily (
    account_id VARCHAR NOT NULL REFERENCES account(account_id),
    balance_date DATE NOT NULL,
    opening_balance_cents BIGINT NOT NULL,
    closing_balance_cents BIGINT NOT NULL,
    available_balance_cents BIGINT NOT NULL,
    credit_limit_cents BIGINT NOT NULL,
    redraw_available_cents BIGINT NOT NULL,
    pending_hold_cents BIGINT NOT NULL,
    accrued_interest_cents BIGINT NOT NULL,
    arrears_amount_cents BIGINT NOT NULL,
    days_past_due INTEGER NOT NULL,
    is_overdrawn BOOLEAN NOT NULL,
    is_over_limit BOOLEAN NOT NULL,
    PRIMARY KEY (account_id, balance_date)
);

CREATE TABLE account_balance_monthly (
    account_id VARCHAR NOT NULL REFERENCES account(account_id),
    month_end_date DATE NOT NULL,
    closing_balance_cents BIGINT NOT NULL,
    average_daily_balance_cents BIGINT NOT NULL,
    total_credits_cents BIGINT NOT NULL,
    total_debits_cents BIGINT NOT NULL,
    interest_charged_cents BIGINT NOT NULL,
    interest_paid_cents BIGINT NOT NULL,
    fees_cents BIGINT NOT NULL,
    minimum_payment_cents BIGINT NOT NULL,
    days_past_due INTEGER NOT NULL,
    limit_utilization_bps INTEGER,
    PRIMARY KEY (account_id, month_end_date)
);

CREATE TABLE merchant (
    merchant_id VARCHAR PRIMARY KEY,
    merchant_name VARCHAR NOT NULL,
    mcc VARCHAR NOT NULL,
    category_code VARCHAR NOT NULL,
    category_name VARCHAR NOT NULL,
    country_code VARCHAR NOT NULL DEFAULT 'AU'
);

CREATE TABLE payee (
    payee_id VARCHAR PRIMARY KEY,
    owner_party_id VARCHAR NOT NULL REFERENCES party(party_id),
    payee_type VARCHAR NOT NULL,
    nickname VARCHAR,
    payee_name VARCHAR NOT NULL,
    bsb VARCHAR,
    account_number_masked VARCHAR,
    biller_code VARCHAR,
    crn VARCHAR,
    status VARCHAR NOT NULL,
    created_at DATE NOT NULL
);

CREATE TABLE scheduled_payment (
    schedule_id VARCHAR PRIMARY KEY,
    party_id VARCHAR NOT NULL REFERENCES party(party_id),
    from_account_id VARCHAR NOT NULL REFERENCES account(account_id),
    payment_type VARCHAR NOT NULL,
    recurrence_type VARCHAR NOT NULL,
    interval_count INTEGER,
    day_of_month INTEGER,
    start_date DATE NOT NULL,
    end_date DATE,
    next_payment_date DATE,
    remaining_payments INTEGER,
    non_business_day_treatment VARCHAR,
    status VARCHAR NOT NULL
);

CREATE TABLE scheduled_payment_leg (
    schedule_id VARCHAR NOT NULL REFERENCES scheduled_payment(schedule_id),
    leg_number INTEGER NOT NULL,
    payee_id VARCHAR REFERENCES payee(payee_id),
    to_account_id VARCHAR REFERENCES account(account_id),
    amount_cents BIGINT NOT NULL,
    is_amount_calculated BOOLEAN NOT NULL,
    PRIMARY KEY (schedule_id, leg_number),
    CHECK (
        (payee_id IS NOT NULL AND to_account_id IS NULL)
        OR (payee_id IS NULL AND to_account_id IS NOT NULL)
    )
);

CREATE TABLE direct_debit_mandate (
    mandate_id VARCHAR PRIMARY KEY,
    account_id VARCHAR NOT NULL REFERENCES account(account_id),
    authorised_entity_name VARCHAR NOT NULL,
    authorised_entity_abn VARCHAR,
    last_debit_at TIMESTAMP,
    last_debit_amount_cents BIGINT,
    status VARCHAR NOT NULL,
    created_at DATE NOT NULL,
    cancelled_at DATE
);

CREATE TABLE payment (
    payment_id VARCHAR PRIMARY KEY,
    initiator_party_id VARCHAR REFERENCES party(party_id),
    from_account_id VARCHAR REFERENCES account(account_id),
    to_account_id VARCHAR REFERENCES account(account_id),
    payee_id VARCHAR REFERENCES payee(payee_id),
    counterparty_name VARCHAR,
    mandate_id VARCHAR REFERENCES direct_debit_mandate(mandate_id),
    schedule_id VARCHAR REFERENCES scheduled_payment(schedule_id),
    schedule_leg_number INTEGER,
    hardship_arrangement_id VARCHAR,
    payment_type VARCHAR NOT NULL,
    amount_cents BIGINT NOT NULL CHECK (amount_cents > 0),
    currency VARCHAR NOT NULL DEFAULT 'AUD',
    channel VARCHAR,
    status VARCHAR NOT NULL,
    scheduled_date DATE,
    executed_at TIMESTAMP,
    completed_at TIMESTAMP,
    reference VARCHAR,
    failure_code VARCHAR,
    failure_reason VARCHAR,
    CHECK (
        (to_account_id IS NOT NULL AND payee_id IS NULL)
        OR (to_account_id IS NULL AND payee_id IS NOT NULL)
    )
);

CREATE TABLE transaction_type (
    type_code VARCHAR PRIMARY KEY,
    name VARCHAR NOT NULL,
    cdr_type VARCHAR NOT NULL,
    direction VARCHAR NOT NULL
);

CREATE TABLE transaction (
    transaction_id VARCHAR PRIMARY KEY,
    account_id VARCHAR NOT NULL REFERENCES account(account_id),
    type_code VARCHAR NOT NULL REFERENCES transaction_type(type_code),
    status VARCHAR NOT NULL,
    amount_cents BIGINT NOT NULL,
    currency VARCHAR NOT NULL DEFAULT 'AUD',
    description VARCHAR NOT NULL,
    reference VARCHAR,
    posting_date DATE NOT NULL,
    value_date DATE,
    execution_at TIMESTAMP,
    merchant_id VARCHAR REFERENCES merchant(merchant_id),
    payee_id VARCHAR REFERENCES payee(payee_id),
    counterparty_account_id VARCHAR REFERENCES account(account_id),
    card_id VARCHAR REFERENCES card(card_id),
    payment_id VARCHAR REFERENCES payment(payment_id),
    instalment_plan_id VARCHAR,
    channel VARCHAR,
    category_code VARCHAR,
    fee_id VARCHAR REFERENCES product_fee(fee_id),
    biller_code VARCHAR,
    crn VARCHAR,
    end_to_end_id VARCHAR,
    purpose_code VARCHAR,
    npp_service VARCHAR,
    reversal_of_transaction_id VARCHAR,
    CHECK (amount_cents <> 0)
);

CREATE TABLE transaction_component (
    component_id VARCHAR PRIMARY KEY,
    transaction_id VARCHAR NOT NULL REFERENCES transaction(transaction_id),
    component_type VARCHAR NOT NULL,
    amount_cents BIGINT NOT NULL
);

CREATE TABLE loan_repayment_allocation (
    allocation_id VARCHAR PRIMARY KEY,
    schedule_id VARCHAR NOT NULL REFERENCES loan_repayment_schedule(schedule_id),
    payment_id VARCHAR REFERENCES payment(payment_id),
    transaction_id VARCHAR NOT NULL REFERENCES transaction(transaction_id),
    paid_at DATE NOT NULL,
    principal_cents BIGINT NOT NULL,
    interest_cents BIGINT NOT NULL,
    fees_cents BIGINT NOT NULL,
    extra_cents BIGINT NOT NULL,
    total_cents BIGINT NOT NULL
);

CREATE TABLE dataset_metadata (
    key VARCHAR PRIMARY KEY,
    value VARCHAR NOT NULL
);

-- Phase 2: origination, security, hardship, and insurance.

CREATE TABLE application (
    application_id VARCHAR PRIMARY KEY,
    application_type VARCHAR NOT NULL,
    product_id VARCHAR NOT NULL REFERENCES product(product_id),
    requested_amount_cents BIGINT,
    requested_term_months INTEGER,
    channel VARCHAR,
    submitted_at TIMESTAMP NOT NULL,
    status VARCHAR NOT NULL,
    decision_at TIMESTAMP,
    approved_amount_cents BIGINT,
    approved_term_months INTEGER,
    approved_rate_bps INTEGER,
    resulting_account_id VARCHAR REFERENCES account(account_id),
    replaces_account_id VARCHAR REFERENCES account(account_id),
    source_campaign VARCHAR
);

CREATE TABLE application_party (
    application_id VARCHAR NOT NULL REFERENCES application(application_id),
    party_id VARCHAR NOT NULL REFERENCES party(party_id),
    role VARCHAR NOT NULL,
    annual_income_cents BIGINT,
    other_income_cents BIGINT,
    assets_cents BIGINT,
    liabilities_cents BIGINT,
    dependents_count INTEGER,
    credit_score INTEGER,
    is_primary BOOLEAN NOT NULL,
    PRIMARY KEY (application_id, party_id, role)
);

CREATE TABLE application_assessment (
    assessment_id VARCHAR PRIMARY KEY,
    application_id VARCHAR NOT NULL REFERENCES application(application_id),
    assessed_at TIMESTAMP NOT NULL,
    assessment_type VARCHAR NOT NULL,
    total_income_cents BIGINT NOT NULL,
    total_expenses_cents BIGINT NOT NULL,
    existing_debt_cents BIGINT NOT NULL,
    net_assets_cents BIGINT NOT NULL,
    serviceability_rate_bps INTEGER,
    assessed_repayment_cents BIGINT,
    max_borrowing_cents BIGINT,
    assessed_lvr_bps INTEGER,
    dti_bps INTEGER,
    risk_grade VARCHAR,
    assessment_outcome VARCHAR NOT NULL,
    conditions VARCHAR
);

CREATE TABLE home_loan_application (
    application_id VARCHAR PRIMARY KEY REFERENCES application(application_id),
    property_purchase_price_cents BIGINT,
    deposit_cents BIGINT,
    loan_purpose VARCHAR,
    repayment_type VARCHAR,
    fixed_rate_term_months INTEGER,
    offset_requested BOOLEAN,
    stated_lvr_bps INTEGER
);

CREATE TABLE personal_loan_application (
    application_id VARCHAR PRIMARY KEY REFERENCES application(application_id),
    loan_purpose VARCHAR,
    is_secured BOOLEAN,
    vehicle_purchase_price_cents BIGINT
);

CREATE TABLE credit_card_application (
    application_id VARCHAR PRIMARY KEY REFERENCES application(application_id),
    requested_limit_cents BIGINT,
    card_type VARCHAR,
    rewards_program VARCHAR
);

CREATE TABLE business_loan_application (
    application_id VARCHAR PRIMARY KEY REFERENCES application(application_id),
    business_turnover_cents BIGINT,
    employee_count INTEGER,
    loan_purpose VARCHAR,
    is_secured BOOLEAN
);

CREATE TABLE application_offer (
    offer_id VARCHAR PRIMARY KEY,
    application_id VARCHAR NOT NULL REFERENCES application(application_id),
    offered_amount_cents BIGINT,
    offered_term_months INTEGER,
    interest_rate_bps INTEGER,
    comparison_rate_bps INTEGER,
    fees_cents BIGINT,
    expires_at DATE,
    accepted_at DATE,
    status VARCHAR NOT NULL
);

CREATE TABLE application_event (
    event_id VARCHAR PRIMARY KEY,
    application_id VARCHAR NOT NULL REFERENCES application(application_id),
    event_at TIMESTAMP NOT NULL,
    event_type VARCHAR NOT NULL,
    actor_type VARCHAR NOT NULL,
    notes VARCHAR
);

CREATE TABLE collateral (
    collateral_id VARCHAR PRIMARY KEY,
    collateral_type VARCHAR NOT NULL,
    property_type VARCHAR,
    address_id VARCHAR REFERENCES address(address_id),
    description VARCHAR,
    purchase_date DATE,
    purchase_price_cents BIGINT
);

CREATE TABLE collateral_valuation (
    valuation_id VARCHAR PRIMARY KEY,
    collateral_id VARCHAR NOT NULL REFERENCES collateral(collateral_id),
    valued_at DATE NOT NULL,
    value_cents BIGINT NOT NULL,
    valuation_type VARCHAR NOT NULL
);

CREATE TABLE security_interest (
    security_id VARCHAR PRIMARY KEY,
    collateral_id VARCHAR NOT NULL REFERENCES collateral(collateral_id),
    application_id VARCHAR REFERENCES application(application_id),
    account_id VARCHAR REFERENCES account(account_id),
    valuation_id VARCHAR REFERENCES collateral_valuation(valuation_id),
    security_position VARCHAR NOT NULL,
    status VARCHAR NOT NULL,
    created_at DATE NOT NULL,
    released_at DATE,
    CHECK (application_id IS NOT NULL OR account_id IS NOT NULL)
);

CREATE TABLE guarantee (
    guarantee_id VARCHAR PRIMARY KEY,
    account_id VARCHAR REFERENCES account(account_id),
    application_id VARCHAR REFERENCES application(application_id),
    guarantor_party_id VARCHAR NOT NULL REFERENCES party(party_id),
    guaranteed_amount_cents BIGINT NOT NULL,
    guarantee_type VARCHAR NOT NULL,
    status VARCHAR NOT NULL,
    created_at DATE NOT NULL,
    released_at DATE,
    CHECK (account_id IS NOT NULL OR application_id IS NOT NULL)
);

CREATE TABLE hardship_case (
    case_id VARCHAR PRIMARY KEY,
    customer_id VARCHAR NOT NULL REFERENCES customer(customer_id),
    opened_at TIMESTAMP NOT NULL,
    closed_at TIMESTAMP,
    status VARCHAR NOT NULL,
    trigger_reason VARCHAR NOT NULL,
    channel VARCHAR,
    outcome VARCHAR,
    assessment_due_at DATE
);

CREATE TABLE hardship_account (
    case_id VARCHAR NOT NULL REFERENCES hardship_case(case_id),
    account_id VARCHAR NOT NULL REFERENCES account(account_id),
    arrears_at_open_cents BIGINT NOT NULL,
    outstanding_at_open_cents BIGINT NOT NULL,
    is_primary BOOLEAN NOT NULL,
    outcome VARCHAR,
    PRIMARY KEY (case_id, account_id)
);

CREATE TABLE hardship_assessment (
    assessment_id VARCHAR PRIMARY KEY,
    case_id VARCHAR NOT NULL REFERENCES hardship_case(case_id),
    assessed_at TIMESTAMP NOT NULL,
    verified_income_cents BIGINT NOT NULL,
    verified_expenses_cents BIGINT NOT NULL,
    available_surplus_cents BIGINT NOT NULL,
    recommended_action VARCHAR,
    outcome VARCHAR,
    reason VARCHAR
);

CREATE TABLE hardship_arrangement (
    arrangement_id VARCHAR PRIMARY KEY,
    case_id VARCHAR NOT NULL REFERENCES hardship_case(case_id),
    account_id VARCHAR NOT NULL REFERENCES account(account_id),
    arrangement_type VARCHAR NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE,
    reduced_payment_cents BIGINT,
    deferred_amount_cents BIGINT,
    waived_amount_cents BIGINT,
    new_term_months INTEGER,
    override_rate_bps INTEGER,
    status VARCHAR NOT NULL,
    created_at TIMESTAMP NOT NULL,
    ended_at TIMESTAMP,
    broken_reason VARCHAR
);

CREATE TABLE hardship_event (
    event_id VARCHAR PRIMARY KEY,
    case_id VARCHAR NOT NULL REFERENCES hardship_case(case_id),
    event_at TIMESTAMP NOT NULL,
    event_type VARCHAR NOT NULL,
    notes VARCHAR
);

CREATE TABLE insurance_policy (
    policy_id VARCHAR PRIMARY KEY,
    policy_number VARCHAR NOT NULL,
    policyholder_party_id VARCHAR NOT NULL REFERENCES party(party_id),
    product_id VARCHAR NOT NULL REFERENCES product(product_id),
    policy_type VARCHAR NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    premium_cents BIGINT NOT NULL,
    premium_frequency VARCHAR NOT NULL,
    sum_insured_cents BIGINT NOT NULL,
    excess_cents BIGINT NOT NULL,
    status VARCHAR NOT NULL,
    premium_account_id VARCHAR REFERENCES account(account_id),
    premium_schedule_id VARCHAR REFERENCES scheduled_payment(schedule_id)
);

CREATE TABLE policy_covered_party (
    policy_id VARCHAR NOT NULL REFERENCES insurance_policy(policy_id),
    party_id VARCHAR NOT NULL REFERENCES party(party_id),
    role VARCHAR NOT NULL,
    cover_amount_cents BIGINT,
    PRIMARY KEY (policy_id, party_id, role)
);

CREATE TABLE insurance_claim (
    claim_id VARCHAR PRIMARY KEY,
    policy_id VARCHAR NOT NULL REFERENCES insurance_policy(policy_id),
    claim_type VARCHAR NOT NULL,
    event_date DATE NOT NULL,
    lodged_at DATE NOT NULL,
    settled_at DATE,
    status VARCHAR NOT NULL,
    claimed_amount_cents BIGINT NOT NULL,
    approved_amount_cents BIGINT,
    excess_cents BIGINT
);

-- Phase 3: complaints, transaction disputes, consents, and instalments.

CREATE TABLE complaint (
    complaint_id VARCHAR PRIMARY KEY,
    customer_id VARCHAR NOT NULL REFERENCES customer(customer_id),
    account_id VARCHAR REFERENCES account(account_id),
    product_category VARCHAR,
    received_at TIMESTAMP NOT NULL,
    closed_at TIMESTAMP,
    channel VARCHAR,
    status VARCHAR NOT NULL,
    issue_code VARCHAR,
    issue_category VARCHAR,
    outcome_code VARCHAR,
    compensation_cents BIGINT,
    hardship_case_id VARCHAR REFERENCES hardship_case(case_id)
);

CREATE TABLE transaction_dispute (
    dispute_id VARCHAR PRIMARY KEY,
    transaction_id VARCHAR NOT NULL REFERENCES transaction(transaction_id),
    raised_at DATE NOT NULL,
    reason_code VARCHAR,
    status VARCHAR NOT NULL,
    provisional_credit_cents BIGINT,
    resolved_at DATE,
    outcome_code VARCHAR,
    complaint_id VARCHAR REFERENCES complaint(complaint_id)
);

CREATE TABLE consent (
    consent_id VARCHAR PRIMARY KEY,
    customer_id VARCHAR NOT NULL REFERENCES customer(customer_id),
    recipient_name VARCHAR NOT NULL,
    recipient_type VARCHAR NOT NULL,
    purpose VARCHAR,
    scopes VARCHAR,
    status VARCHAR NOT NULL,
    arrangement_id VARCHAR NOT NULL,
    granted_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP,
    revoked_at TIMESTAMP
);

CREATE TABLE consent_account (
    consent_id VARCHAR NOT NULL REFERENCES consent(consent_id),
    account_id VARCHAR NOT NULL REFERENCES account(account_id),
    shared_from DATE NOT NULL,
    shared_to DATE,
    external_account_ref VARCHAR NOT NULL,
    PRIMARY KEY (consent_id, account_id)
);

CREATE TABLE instalment_plan (
    plan_id VARCHAR PRIMARY KEY,
    account_id VARCHAR NOT NULL REFERENCES account(account_id),
    merchant_id VARCHAR NOT NULL REFERENCES merchant(merchant_id),
    plan_reference VARCHAR NOT NULL,
    principal_cents BIGINT NOT NULL,
    plan_charge_cents BIGINT NOT NULL,
    plan_rate_bps INTEGER NOT NULL,
    instalment_count INTEGER NOT NULL,
    instalment_interval_days INTEGER NOT NULL,
    start_date DATE NOT NULL,
    status VARCHAR NOT NULL
);

CREATE TABLE instalment_schedule (
    plan_id VARCHAR NOT NULL REFERENCES instalment_plan(plan_id),
    instalment_number INTEGER NOT NULL,
    due_date DATE NOT NULL,
    amount_due_cents BIGINT NOT NULL,
    paid_at DATE,
    transaction_id VARCHAR REFERENCES transaction(transaction_id),
    status VARCHAR NOT NULL,
    PRIMARY KEY (plan_id, instalment_number)
);
