-- Point-in-time (bitemporal) fundamentals + estimates layer
-- Dialect: generic Postgres-style DDL; map TIMESTAMPTZ/NUMERIC to Delta/Parquet types as needed.
-- Convention: all *_at / known_* columns are UTC. Intervals are half-open [from, to).
-- Two time axes everywhere:
--   valid time  = the period the number describes (period_end, fiscal period, ex_date)
--   knowledge time = when the market could have known it (known_from / known_to)
-- Every backtest/feature query filters on knowledge time only.

------------------------------------------------------------------
-- 0. Lineage
------------------------------------------------------------------
CREATE TABLE ingest_batch (
  batch_id      BIGINT PRIMARY KEY,
  vendor        TEXT        NOT NULL,           -- 'SEC_EDGAR','FMP','IBES','BENZINGA',...
  dataset       TEXT        NOT NULL,
  ingested_at   TIMESTAMPTZ NOT NULL,           -- YOUR clock; the one timestamp you can trust
  raw_uri       TEXT        NOT NULL,           -- immutable raw payload (bronze)
  raw_sha256    CHAR(64)    NOT NULL
);

------------------------------------------------------------------
-- 1. Reference / security master (identifiers are time-varying)
------------------------------------------------------------------
CREATE TABLE issuer (
  issuer_id     BIGINT PRIMARY KEY,
  legal_name    TEXT NOT NULL,
  cik           TEXT,
  country       CHAR(2)
);

CREATE TABLE security (
  security_id      BIGINT PRIMARY KEY,          -- internal, permanent; never reuse
  issuer_id        BIGINT NOT NULL REFERENCES issuer(issuer_id),
  share_class      TEXT,
  listing_ccy      CHAR(3)
);

CREATE TABLE security_identifier (
  security_id   BIGINT NOT NULL REFERENCES security(security_id),
  id_type       TEXT   NOT NULL,                -- TICKER, CUSIP, ISIN, FIGI, VENDOR:<name>
  id_value      TEXT   NOT NULL,
  valid_from    DATE   NOT NULL,
  valid_to      DATE   NOT NULL DEFAULT '9999-12-31',
  PRIMARY KEY (id_type, id_value, valid_from)
);
-- Tickers get reassigned and issuers rebrand/spin (e.g. GE -> GE Aerospace / GE Vernova / GE HealthCare):
-- always resolve vendor identifiers through this table with an as-of date.

CREATE TABLE corporate_action (
  security_id   BIGINT NOT NULL REFERENCES security(security_id),
  action_type   TEXT   NOT NULL,                -- SPLIT, REVERSE_SPLIT, SPINOFF, MERGER
  ex_date       DATE   NOT NULL,
  ratio         NUMERIC NOT NULL,               -- new shares per old share
  known_from    TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (security_id, action_type, ex_date)
);

------------------------------------------------------------------
-- 2. Fundamentals
------------------------------------------------------------------
CREATE TABLE filing (
  filing_id       BIGINT PRIMARY KEY,
  issuer_id       BIGINT NOT NULL REFERENCES issuer(issuer_id),
  source          TEXT   NOT NULL,              -- 'SEC_EDGAR', ...
  source_ref      TEXT   NOT NULL,              -- accession number
  form_type       TEXT   NOT NULL,              -- 10-K, 10-Q, 8-K, 10-K/A, ...
  period_end      DATE,
  fiscal_year     INT,
  fiscal_period   TEXT,                         -- FY, Q1, Q2, Q3
  is_amendment    BOOLEAN NOT NULL DEFAULT FALSE,
  amends_filing_id BIGINT REFERENCES filing(filing_id),
  accepted_at     TIMESTAMPTZ NOT NULL,         -- EDGAR acceptance time, not period_end, not filing date
  batch_id        BIGINT NOT NULL REFERENCES ingest_batch(batch_id),
  UNIQUE (source, source_ref)
);

CREATE TABLE concept (                           -- standardized line items
  concept_id    INT PRIMARY KEY,
  code          TEXT NOT NULL UNIQUE,           -- REVENUE, NET_INCOME, TOTAL_ASSETS, CFO, CAPEX...
  period_type   TEXT NOT NULL CHECK (period_type IN ('DURATION','INSTANT')),
  unit_class    TEXT NOT NULL                   -- CURRENCY, SHARES, PER_SHARE, RATIO
);

CREATE TABLE concept_map (                       -- versioned mapping raw tag -> standardized concept
  source          TEXT NOT NULL,
  source_tag      TEXT NOT NULL,                -- e.g. us-gaap:Revenues
  concept_id      INT  NOT NULL REFERENCES concept(concept_id),
  map_version     INT  NOT NULL,
  valid_from      DATE NOT NULL,
  valid_to        DATE NOT NULL DEFAULT '9999-12-31',
  PRIMARY KEY (source, source_tag, map_version)
);

CREATE TABLE fundamental_fact (
  fact_id         BIGINT PRIMARY KEY,
  issuer_id       BIGINT NOT NULL REFERENCES issuer(issuer_id),
  concept_id      INT    NOT NULL REFERENCES concept(concept_id),
  source_tag      TEXT   NOT NULL,
  map_version     INT    NOT NULL,
  period_start    DATE,                         -- NULL for INSTANT
  period_end      DATE   NOT NULL,
  fiscal_year     INT,
  fiscal_period   TEXT,
  value           NUMERIC NOT NULL,
  currency        CHAR(3),
  filing_id       BIGINT NOT NULL REFERENCES filing(filing_id),
  known_from      TIMESTAMPTZ NOT NULL,         -- = filing.accepted_at (conservative: max with ingested_at for vendor data)
  known_to        TIMESTAMPTZ NOT NULL DEFAULT 'infinity',  -- closed when a restatement/correction supersedes this row
  is_restatement  BOOLEAN NOT NULL DEFAULT FALSE
);
-- Insert-only. A restatement INSERTs a new row and UPDATEs only the old row's known_to.
CREATE UNIQUE INDEX ux_fact_version
  ON fundamental_fact (issuer_id, concept_id, period_start, period_end, known_from);
CREATE INDEX ix_fact_asof
  ON fundamental_fact (issuer_id, concept_id, known_from, known_to);

------------------------------------------------------------------
-- 3. Estimates, ratings, price targets (event-sourced)
------------------------------------------------------------------
CREATE TABLE broker (
  broker_id  INT PRIMARY KEY,
  name       TEXT NOT NULL
);

CREATE TABLE analyst (
  analyst_id  BIGINT PRIMARY KEY,
  broker_id   INT NOT NULL REFERENCES broker(broker_id),
  name        TEXT NOT NULL
);

CREATE TABLE metric (
  metric_id   INT PRIMARY KEY,
  code        TEXT NOT NULL UNIQUE,             -- EPS, REVENUE, EBITDA, FCF, DPS
  unit_class  TEXT NOT NULL
);

CREATE TABLE estimate_event (
  event_id          BIGINT PRIMARY KEY,
  security_id       BIGINT NOT NULL REFERENCES security(security_id),
  broker_id         INT    NOT NULL REFERENCES broker(broker_id),
  analyst_id        BIGINT REFERENCES analyst(analyst_id),   -- NULL if vendor anonymizes
  metric_id         INT    NOT NULL REFERENCES metric(metric_id),
  basis             TEXT   NOT NULL,            -- GAAP, ADJ_VENDOR, ADJ_BROKER (do not mix in a consensus)
  target_fy         INT    NOT NULL,
  target_fp         TEXT   NOT NULL,            -- FY, Q1..Q4
  value             NUMERIC,                    -- NULL with is_withdrawn = TRUE
  currency          CHAR(3),
  share_basis_date  DATE,                       -- date to which per-share values are adjusted; store UNADJUSTED + factors
  is_withdrawn      BOOLEAN NOT NULL DEFAULT FALSE,
  vendor            TEXT   NOT NULL,
  vendor_event_id   TEXT   NOT NULL,
  vendor_ts         TIMESTAMPTZ,                -- vendor's claimed time; often backfilled / date-only
  known_from        TIMESTAMPTZ NOT NULL,       -- GREATEST(vendor_ts, first ingested_at); see notes
  batch_id          BIGINT NOT NULL REFERENCES ingest_batch(batch_id),
  UNIQUE (vendor, vendor_event_id)
);
CREATE INDEX ix_est_asof
  ON estimate_event (security_id, metric_id, basis, target_fy, target_fp, known_from);

CREATE TABLE rating_scale_map (                  -- raw broker rating text -> standard 1..5 (5 = strong buy)
  broker_id    INT,                             -- NULL = default mapping
  rating_raw   TEXT NOT NULL,
  rating_std   SMALLINT NOT NULL CHECK (rating_std BETWEEN 1 AND 5),
  valid_from   DATE NOT NULL,
  valid_to     DATE NOT NULL DEFAULT '9999-12-31'
);

CREATE TABLE rating_event (
  event_id         BIGINT PRIMARY KEY,
  security_id      BIGINT NOT NULL REFERENCES security(security_id),
  broker_id        INT    NOT NULL REFERENCES broker(broker_id),
  analyst_id       BIGINT REFERENCES analyst(analyst_id),
  rating_raw       TEXT   NOT NULL,
  rating_std       SMALLINT,                    -- derived via rating_scale_map; keep raw to allow remapping
  action           TEXT,                        -- INIT, UPGRADE, DOWNGRADE, MAINTAIN, REITERATE, DROP
  price_target     NUMERIC,
  prior_price_target NUMERIC,
  target_ccy       CHAR(3),
  vendor           TEXT   NOT NULL,
  vendor_event_id  TEXT   NOT NULL,
  vendor_ts        TIMESTAMPTZ,
  known_from       TIMESTAMPTZ NOT NULL,
  batch_id         BIGINT NOT NULL REFERENCES ingest_batch(batch_id),
  UNIQUE (vendor, vendor_event_id)
);
CREATE INDEX ix_rating_asof ON rating_event (security_id, broker_id, known_from);

CREATE TABLE actual_result (                     -- reported actuals on the SAME basis as the estimates
  security_id   BIGINT NOT NULL REFERENCES security(security_id),
  metric_id     INT    NOT NULL REFERENCES metric(metric_id),
  basis         TEXT   NOT NULL,
  fiscal_year   INT    NOT NULL,
  fiscal_period TEXT   NOT NULL,
  value         NUMERIC NOT NULL,
  known_from    TIMESTAMPTZ NOT NULL,
  known_to      TIMESTAMPTZ NOT NULL DEFAULT 'infinity',
  PRIMARY KEY (security_id, metric_id, basis, fiscal_year, fiscal_period, known_from)
);

------------------------------------------------------------------
-- 4. Derived (gold): recomputable, versioned, never source of truth
------------------------------------------------------------------
CREATE TABLE consensus_snapshot (
  security_id   BIGINT NOT NULL,
  metric_id     INT    NOT NULL,
  basis         TEXT   NOT NULL,
  target_fy     INT    NOT NULL,
  target_fp     TEXT   NOT NULL,
  as_of         TIMESTAMPTZ NOT NULL,
  window_days   INT    NOT NULL,
  n_est         INT,
  mean_val      NUMERIC,
  median_val    NUMERIC,
  stdev_val     NUMERIC,
  high_val      NUMERIC,
  low_val       NUMERIC,
  n_up_30d      INT,                            -- revision breadth
  n_down_30d    INT,
  method_version INT   NOT NULL,
  PRIMARY KEY (security_id, metric_id, basis, target_fy, target_fp, as_of, window_days, method_version)
);

------------------------------------------------------------------
-- 5. Query patterns
------------------------------------------------------------------
-- 5a. Fundamentals as known at :asof  (embargo = optional extra latency, e.g. INTERVAL '1 day')
--   SELECT f.*
--   FROM fundamental_fact f
--   WHERE f.issuer_id = :issuer
--     AND f.known_from <= :asof - :embargo
--     AND f.known_to   >  :asof - :embargo;

-- 5b. Consensus EPS for a target period as known at :asof, latest event per broker within window
--   WITH ranked AS (
--     SELECT e.*,
--            ROW_NUMBER() OVER (PARTITION BY e.broker_id, e.analyst_id
--                               ORDER BY e.known_from DESC) AS rn
--     FROM estimate_event e
--     WHERE e.security_id = :sid AND e.metric_id = :eps AND e.basis = :basis
--       AND e.target_fy = :fy AND e.target_fp = :fp
--       AND e.known_from <= :asof
--       AND e.known_from >  :asof - INTERVAL '90 days'
--   )
--   SELECT COUNT(*) AS n_est, AVG(value) AS mean_val,
--          PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY value) AS median_val
--   FROM ranked
--   WHERE rn = 1 AND NOT is_withdrawn;   -- withdrawal filter AFTER picking latest event

-- 5c. Rating consensus as known at :asof (latest rating per broker, 90d window)
--   WITH ranked AS (
--     SELECT r.*, ROW_NUMBER() OVER (PARTITION BY r.broker_id ORDER BY r.known_from DESC) AS rn
--     FROM rating_event r
--     WHERE r.security_id = :sid AND r.known_from <= :asof AND r.known_from > :asof - INTERVAL '90 days'
--   )
--   SELECT COUNT(*) AS n, AVG(rating_std) AS mean_score FROM ranked WHERE rn = 1 AND action <> 'DROP';
