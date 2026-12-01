-- FinComply Seed Data
-- Insert order: users → playbooks → security_master → rag_documents →
--               feedback_files → exceptions → agent_plans → agent_executions →
--               agent_evaluations → wsp_records → error_rate_daily

-- ─── Users ───────────────────────────────────────────────────────────────────
INSERT INTO users (id, username, email, role, desk) VALUES
  ('00000000-0000-0000-0000-000000000001', 'admin',      'admin@fincomply.local',       'admin',         'OPS'),
  ('00000000-0000-0000-0000-000000000002', 'analyst1',   'analyst1@fincomply.local',    'analyst',       'EQUITY'),
  ('00000000-0000-0000-0000-000000000003', 'analyst2',   'analyst2@fincomply.local',    'analyst',       'EQUITY'),
  ('00000000-0000-0000-0000-000000000004', 'senior1',    'senior1@fincomply.local',     'senior_analyst','EQUITY'),
  ('00000000-0000-0000-0000-000000000005', 'supervisor1','supervisor1@fincomply.local', 'supervisor',    'EQUITY'),
  ('00000000-0000-0000-0000-000000000006', 'cco1',       'cco@fincomply.local',         'cco',           NULL),
  ('00000000-0000-0000-0000-000000000007', 'auditor1',   'auditor@fincomply.local',     'auditor',       NULL)
ON CONFLICT (username) DO NOTHING;

-- ─── Playbooks ────────────────────────────────────────────────────────────────
INSERT INTO playbooks (exception_class_id, class_name, rule_citation, authorization_tier, investigation_steps, correction_template, wsp_evidence_template) VALUES
(1,  'Late Report',               'FINRA Rule 6830',       'PLAYBOOK_ELIGIBLE',    '["Verify submission timestamp against T+1 08:00 ET deadline","Check for system outage logs that may justify late submission","Review order lifecycle for completeness","Prepare correction with accurate timestamps"]', '{"field":"submissionTimestamp","action":"UPDATE_TIMESTAMP","requires_justification":true}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED"],"required_fields":["justification","corrected_timestamp"]}'),
(2,  'TIF Mismatch',              'FINRA Rule 6830',       'SUPERVISOR_REQUIRED',  '["Pull OMS/EMS record for the order","Compare timeInForce field","Identify source of discrepancy (fat finger vs system error)","Draft correction with OMS-sourced value"]', '{"field":"timeInForce","action":"REPLACE_VALUE","source":"OMS"}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED","OVERRIDE"],"required_fields":["oms_reference","corrected_value","supervisor_notes"]}'),
(3,  'Price Outside NBBO',        'SEC Rule 611',          'SUPERVISOR_REQUIRED',  '["Retrieve NBBO at time of execution","Confirm execution price vs NBBO bid/ask","Check for valid exception (ISO, odd lot, benchmark order)","Escalate if trade-through cannot be justified"]', '{"field":"price","action":"FLAG_FOR_REVIEW","requires_nbbo_evidence":true}', '{"rule":"SEC Rule 611","disposition_options":["APPROVED","REJECTED","OVERRIDE"],"required_fields":["nbbo_evidence","exception_type","supervisor_notes"]}'),
(4,  'Quantity Mismatch',         'FINRA Rule 6830',       'SUPERVISOR_REQUIRED',  '["Pull OMS record for original order quantity","Compare submitted quantity vs OMS quantity","Check for partial fills that may explain discrepancy","Correct to OMS quantity with evidence"]', '{"field":"quantity","action":"REPLACE_VALUE","source":"OMS"}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED","OVERRIDE"],"required_fields":["oms_reference","corrected_quantity"]}'),
(5,  'Symbol Error',              'FINRA Rule 6830',       'PLAYBOOK_ELIGIBLE',    '["Verify correct symbol via security master","Check for ticker change or corporate action","Identify correct symbol from OMS","Submit correction"]', '{"field":"symbol","action":"REPLACE_VALUE","source":"SecurityMaster"}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED"],"required_fields":["security_master_ref","corrected_symbol"]}'),
(6,  'Side Mismatch',             'FINRA Rule 6830',       'PLAYBOOK_ELIGIBLE',    '["Pull OMS record for order side","Confirm BUY vs SELL","Check for hedge or paired order context","Correct side field"]', '{"field":"side","action":"REPLACE_VALUE","source":"OMS"}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED"],"required_fields":["oms_reference","corrected_side"]}'),
(7,  'Account Type Error',        'FINRA Rule 6830',       'PLAYBOOK_ELIGIBLE',    '["Verify account classification from OMS","Check CUSTOMER vs PROPRIETARY classification rules","Correct account type"]', '{"field":"accountType","action":"REPLACE_VALUE","source":"OMS"}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED"],"required_fields":["oms_reference","corrected_account_type"]}'),
(8,  'Capacity Mismatch',         'FINRA Rule 6830',       'PLAYBOOK_ELIGIBLE',    '["Determine if firm acted as PRINCIPAL or AGENT","Check OMS capacity flag","Correct capacity field"]', '{"field":"capacity","action":"REPLACE_VALUE","source":"OMS"}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED"],"required_fields":["oms_reference","corrected_capacity"]}'),
(9,  'Exchange MIC Error',        'FINRA Rule 6830',       'SUPERVISOR_REQUIRED',  '["Verify execution venue from route records","Confirm correct ISO 10383 MIC code","Check for venue change during routing","Correct to actual execution venue"]', '{"field":"exchangeMic","action":"REPLACE_VALUE","source":"RouteRecord"}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED","OVERRIDE"],"required_fields":["route_record_ref","corrected_mic","supervisor_notes"]}'),
(10, 'Option Leg Missing',        'FINRA Rule 6830',       'PLAYBOOK_ELIGIBLE',    '["Count expected legs from complex order definition","Identify missing leg event_id","Re-submit missing leg CAT event"]', '{"action":"SUBMIT_MISSING_LEG","requires_leg_data":true}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED"],"required_fields":["complex_order_id","missing_leg_sequence"]}'),
(11, 'Multi-Leg Linkage Broken',  'FINRA Rule 6830',       'PLAYBOOK_ELIGIBLE',    '["Trace complexOrderId across all leg events","Identify broken linkage point","Correct complexOrderId on orphaned legs"]', '{"field":"complexOrderId","action":"REPAIR_LINKAGE"}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED"],"required_fields":["complex_order_id","affected_legs"]}'),
(12, 'Trade Through Violation',   'SEC Rule 611',          'SUPERVISOR_REQUIRED',  '["Pull NBBO at exact time of execution","Confirm trade through occurred","Check all valid exceptions (ISO, benchmark, etc.)","If no exception applies, document and escalate"]', '{"action":"FLAG_TRADE_THROUGH","requires_nbbo_evidence":true}', '{"rule":"SEC Rule 611","disposition_options":["APPROVED","REJECTED","OVERRIDE"],"required_fields":["nbbo_at_execution","exception_basis","supervisor_notes"]}'),
(13, 'Short Sale Locate Missing', 'Reg SHO Rule 203(b)',   'SUPERVISOR_REQUIRED',  '["Confirm order was a short sale","Verify locate was required (not exempt)","Check locate records for the security","Document locate failure or exception basis"]', '{"action":"DOCUMENT_LOCATE_FAILURE"}', '{"rule":"Reg SHO Rule 203(b)","disposition_options":["APPROVED","REJECTED","OVERRIDE"],"required_fields":["locate_requirement","exception_basis","supervisor_notes"]}'),
(14, 'Large Trader ID Missing',   'SEC Rule 13h-1',        'PLAYBOOK_ELIGIBLE',    '["Verify order size exceeds large trader threshold (2M shares or $20M)","Check if LTID was assigned","Submit correction with LTID"]', '{"field":"largeTraderID","action":"ADD_VALUE"}', '{"rule":"SEC Rule 13h-1","disposition_options":["APPROVED","REJECTED"],"required_fields":["ltid_value","order_size_evidence"]}'),
(15, 'Duplicate Submission',      'FINRA Rule 6830',       'PLAYBOOK_ELIGIBLE',    '["Identify original submission with same event_id","Confirm the second submission is a duplicate","Cancel/withdraw duplicate"]', '{"action":"CANCEL_DUPLICATE"}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED"],"required_fields":["original_event_id","duplicate_event_id"]}'),
(16, 'Cancel Without Original',   'FINRA Rule 6830',       'PLAYBOOK_ELIGIBLE',    '["Search for original event_id in submission history","Check for timing/sequencing issues","If original exists, confirm linkage; if not, document"]', '{"action":"RESOLVE_CANCEL_LINKAGE"}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED"],"required_fields":["cancel_event_id","original_search_result"]}'),
(17, 'Sequence Gap',              'FINRA Rule 6830',       'PLAYBOOK_ELIGIBLE',    '["Map order lifecycle sequence numbers","Identify gap location","Check for out-of-order arrival vs genuine missing event","Submit missing sequence event if needed"]', '{"action":"FILL_SEQUENCE_GAP"}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED"],"required_fields":["sequence_map","gap_location","resolution"]}'),
(18, 'Routing Mismatch',          'FINRA Rule 6830',       'PLAYBOOK_ELIGIBLE',    '["Compare route event destination vs execution venue","Check for mid-route redirect","Correct routing record to match actual destination"]', '{"field":"routeId","action":"CORRECT_ROUTING"}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED"],"required_fields":["route_record_ref","actual_destination"]}'),
(19, 'Clock Drift Detected',      'FINRA Rule 4590',       'SUPERVISOR_REQUIRED',  '["Pull NIST clock sync record for the device","Confirm drift magnitude (>50ms threshold)","Check if event timestamps are affected","Assess impact on submission timing accuracy"]', '{"action":"DOCUMENT_CLOCK_DRIFT","requires_nist_evidence":true}', '{"rule":"FINRA Rule 4590","disposition_options":["APPROVED","REJECTED","OVERRIDE"],"required_fields":["nist_evidence","drift_ms","affected_device","supervisor_notes"]}'),
(20, 'Missing Required Field',    'FINRA Rule 6830',       'PLAYBOOK_ELIGIBLE',    '["Identify which required CAT field is null/empty","Pull value from OMS source system","Submit correction with complete field"]', '{"action":"ADD_MISSING_FIELD"}', '{"rule":"FINRA Rule 6830","disposition_options":["APPROVED","REJECTED"],"required_fields":["field_name","source_system_ref","corrected_value"]}')
ON CONFLICT (exception_class_id) DO NOTHING;

-- ─── Security Master ─────────────────────────────────────────────────────────
INSERT INTO security_master (symbol, cusip, exchange, tick_size, lot_size) VALUES
  ('AAPL',  '037833100', 'XNAS', 0.01, 100),
  ('MSFT',  '594918104', 'XNAS', 0.01, 100),
  ('GOOG',  '02079K305', 'XNAS', 0.01, 100),
  ('AMZN',  '023135106', 'XNAS', 0.01, 100),
  ('NVDA',  '67066G104', 'XNAS', 0.01, 100),
  ('META',  '30303M102', 'XNAS', 0.01, 100),
  ('TSLA',  '88160R101', 'XNAS', 0.01, 100),
  ('BRK.B', '084670702', 'XNYS', 0.01, 100),
  ('JPM',   '46625H100', 'XNYS', 0.01, 100),
  ('JNJ',   '478160104', 'XNYS', 0.01, 100),
  ('V',     '92826C839', 'XNYS', 0.01, 100),
  ('UNH',   '91324P102', 'XNYS', 0.01, 100),
  ('XOM',   '30231G102', 'XNYS', 0.01, 100),
  ('WMT',   '931142103', 'XNYS', 0.01, 100),
  ('MA',    '57636Q104', 'XNYS', 0.01, 100),
  ('PG',    '742718109', 'XNYS', 0.01, 100),
  ('HD',    '437076102', 'XNYS', 0.01, 100),
  ('CVX',   '166764100', 'XNYS', 0.01, 100),
  ('ABBV',  '00287Y109', 'XNYS', 0.01, 100),
  ('KO',    '191216100', 'XNYS', 0.01, 100)
ON CONFLICT (symbol) DO NOTHING;

-- ─── RAG Documents ────────────────────────────────────────────────────────────
INSERT INTO rag_documents (source, title, content, metadata) VALUES
  ('FINRA', 'Rule 6830 — Reporting Requirements', 'FINRA Rule 6830 requires members to report order events to the CAT NMS Plan central repository. Events must be submitted by 8:00 a.m. ET on T+1. Required fields include: event_id, symbol, side, quantity, price, timeInForce, orderType, capacity, exchangeMic, submissionTimestamp, executionTimestamp, accountType, and firmDesignatedID. Corrections to previously submitted reports must be made promptly.', '{"rule_number":"6830","category":"reporting"}'),
  ('FINRA', 'Rule 6820 — Clock Synchronization', 'FINRA Rule 6820 requires members to synchronize their business clocks to within 50 milliseconds of the NIST atomic clock. Real-time checks must identify drift exceeding 500ms immediately. T+1 batch analysis must identify drift exceeding 50ms. Members must maintain clock synchronization evidence for examination. (Replaces retired OATS Rule 4590 for CAT-reporting purposes.)', '{"rule_number":"6820","category":"clock_sync"}'),
  ('SEC',   'Rule 611 — Order Protection Rule', 'SEC Rule 611 (Order Protection Rule) prohibits trade-throughs of protected quotations. A trade-through occurs when an order is executed at a price inferior to a protected quote displayed by another trading center. Valid exceptions include: intermarket sweep orders (ISO), benchmark orders, stopped orders, and flickering quotes. All trade-through exemptions must be documented.', '{"rule_number":"611","category":"order_protection"}'),
  ('SEC',   'Reg SHO Rule 203(b) — Locate Requirement', 'Reg SHO Rule 203(b) requires broker-dealers to locate securities before executing short sales. A broker-dealer must have reasonable grounds to believe that the security can be borrowed before effecting a short sale. Locate evidence must be documented. Exceptions apply to bona fide market making and certain arbitrage transactions.', '{"rule_number":"203b","category":"short_sale"}'),
  ('SEC',   'Rule 13h-1 — Large Trader Reporting', 'SEC Rule 13h-1 requires large traders to identify themselves to the SEC and assign a Large Trader Identification (LTID). A large trader is any person that exercises investment discretion over transactions in exchange-listed securities of 2 million shares or $20 million in fair market value during any calendar day, or 20 million shares or $200 million during any calendar month. Broker-dealers must include the LTID in CAT reporting.', '{"rule_number":"13h-1","category":"large_trader"}'),
  ('FINRA', 'Rule 6622 — OTC Equity Trade Reporting', 'FINRA Rule 6622 requires members to report OTC equity transactions to a FINRA Trade Reporting Facility (TRF). Transactions must be reported within 10 seconds of execution during market hours. Late reports require a reason code. The reporting party is responsible for accuracy of all fields.', '{"rule_number":"6622","category":"otc_reporting"}'),
  ('FINRA', 'Rule 6470 — Compliance with FINRA Trade Reporting Rules', 'FINRA Rule 6470 establishes the obligation of members to comply with all applicable trade reporting requirements. Members must establish, maintain, and enforce written supervisory procedures (WSPs) reasonably designed to ensure compliance. Violations may result in disciplinary action under FINRA Rule 8000 series.', '{"rule_number":"6470","category":"compliance"}'),
  ('CAT',   'CAT NMS Plan — Required Fields', 'The CAT NMS Plan specifies the complete list of required data elements for order event reporting. Key fields: linkageType, eventTimestamp, orderID, symbol, side, quantity, price, timeInForce, displayIndicator, handlingInstructions, tradingSession, accountHolderType, orderType, capacity, firmDesignatedID, routedOrderID, destinationMIC, complexOrderID, legSequence.', '{"source":"CAT_NMS_PLAN","category":"data_elements"}')
ON CONFLICT DO NOTHING;

-- ─── Feedback File ────────────────────────────────────────────────────────────
INSERT INTO feedback_files (id, filename, file_hash_sha256, event_count, status) VALUES
  ('f0000000-0000-0000-0000-000000000001', 'cat_feedback_20260418.json', 'abc123def456abc123def456abc123def456abc123def456abc123def456abcd', 20, 'processed'),
  ('f0000000-0000-0000-0000-000000000002', 'cat_feedback_20260419.json', 'def456abc123def456abc123def456abc123def456abc123def456abc123deff', 18, 'processed'),
  ('f0000000-0000-0000-0000-000000000003', 'cat_feedback_20260420.json', 'fed987cba654fed987cba654fed987cba654fed987cba654fed987cba654fedc', 17, 'processed')
ON CONFLICT (file_hash_sha256) DO NOTHING;

-- ─── Exceptions (pre-seeded for demo) ────────────────────────────────────────
INSERT INTO exceptions (id, exception_class_id, class_name, rule_citation, authorization_tier, severity, state, event_id, parent_order_id, symbol, field_name, expected_value, actual_value, raw_event, feedback_file_id, created_at) VALUES
  ('e0000001-0000-0000-0000-000000000001','1','Late Report',             'FINRA Rule 6830',     'PLAYBOOK_ELIGIBLE', 'HIGH',     'ANALYST_QUEUE',   'EVT-001','ORD-001','AAPL', 'submissionTimestamp','2026-04-19T08:00:00Z','2026-04-19T14:23:00Z','{"symbol":"AAPL","side":"BUY","quantity":100,"price":185.50}','f0000000-0000-0000-0000-000000000001','2026-04-18T14:23:00Z'),
  ('e0000002-0000-0000-0000-000000000002','2','TIF Mismatch',            'FINRA Rule 6830',     'SUPERVISOR_REQUIRED','CRITICAL','SUPERVISOR_QUEUE', 'EVT-002','ORD-002','MSFT','timeInForce',        'DAY',                'IOC',                 '{"symbol":"MSFT","side":"SELL","quantity":500,"price":420.00}','f0000000-0000-0000-0000-000000000001','2026-04-18T15:01:00Z'),
  ('e0000003-0000-0000-0000-000000000003','3','Price Outside NBBO',      'SEC Rule 611',        'SUPERVISOR_REQUIRED','CRITICAL','SUPERVISOR_QUEUE', 'EVT-003','ORD-003','NVDA','price',              '136.20-136.30',       '142.50',              '{"symbol":"NVDA","side":"BUY","quantity":200,"price":142.50}','f0000000-0000-0000-0000-000000000001','2026-04-18T15:45:00Z'),
  ('e0000004-0000-0000-0000-000000000004','4','Quantity Mismatch',       'FINRA Rule 6830',     'SUPERVISOR_REQUIRED','HIGH',     'APPROVED',        'EVT-004','ORD-004','TSLA','quantity',           '1000',                '100',                 '{"symbol":"TSLA","side":"BUY","quantity":100,"price":175.20}','f0000000-0000-0000-0000-000000000001','2026-04-18T16:00:00Z'),
  ('e0000005-0000-0000-0000-000000000005','5','Symbol Error',            'FINRA Rule 6830',     'PLAYBOOK_ELIGIBLE', 'MEDIUM',   'APPROVED',        'EVT-005','ORD-005','GOOG','symbol',             'GOOG',                'GOGL',                '{"symbol":"GOGL","side":"SELL","quantity":50,"price":175.80}','f0000000-0000-0000-0000-000000000001','2026-04-18T16:15:00Z'),
  ('e0000006-0000-0000-0000-000000000006','6','Side Mismatch',           'FINRA Rule 6830',     'PLAYBOOK_ELIGIBLE', 'HIGH',     'ANALYST_QUEUE',   'EVT-006','ORD-006','AMZN','side',               'BUY',                 'SELL',                '{"symbol":"AMZN","side":"SELL","quantity":75,"price":225.10}','f0000000-0000-0000-0000-000000000002','2026-04-19T09:30:00Z'),
  ('e0000007-0000-0000-0000-000000000007','7','Account Type Error',      'FINRA Rule 6830',     'PLAYBOOK_ELIGIBLE', 'MEDIUM',   'ANALYST_QUEUE',   'EVT-007','ORD-007','JPM', 'accountType',         'CUSTOMER',            'PROPRIETARY',         '{"symbol":"JPM","side":"BUY","quantity":300,"price":235.00}','f0000000-0000-0000-0000-000000000002','2026-04-19T09:45:00Z'),
  ('e0000008-0000-0000-0000-000000000008','8','Capacity Mismatch',       'FINRA Rule 6830',     'PLAYBOOK_ELIGIBLE', 'MEDIUM',   'CLOSED',          'EVT-008','ORD-008','XOM', 'capacity',            'AGENCY',              'PRINCIPAL',           '{"symbol":"XOM","side":"SELL","quantity":400,"price":115.30}','f0000000-0000-0000-0000-000000000002','2026-04-19T10:00:00Z'),
  ('e0000009-0000-0000-0000-000000000009','9','Exchange MIC Error',      'FINRA Rule 6830',     'SUPERVISOR_REQUIRED','HIGH',    'SUPERVISOR_QUEUE', 'EVT-009','ORD-009','WMT', 'exchangeMic',         'XNYS',                'BATS',                '{"symbol":"WMT","side":"BUY","quantity":200,"price":85.40}', 'f0000000-0000-0000-0000-000000000002','2026-04-19T10:15:00Z'),
  ('e0000010-0000-0000-0000-000000000010','10','Option Leg Missing',     'FINRA Rule 6830',     'PLAYBOOK_ELIGIBLE', 'HIGH',     'ANALYST_QUEUE',   'EVT-010','ORD-010','AAPL','legSequence',         '1,2,3',               '1,3',                 '{"symbol":"AAPL","side":"BUY","quantity":10,"price":2.50,"complexOrderId":"CX-010"}','f0000000-0000-0000-0000-000000000002','2026-04-19T10:30:00Z'),
  ('e0000011-0000-0000-0000-000000000011','11','Multi-Leg Linkage Broken','FINRA Rule 6830',    'PLAYBOOK_ELIGIBLE', 'MEDIUM',   'ANALYST_QUEUE',   'EVT-011','ORD-011','MSFT','complexOrderId',      'CX-011',              'CX-999',              '{"symbol":"MSFT","side":"SELL","quantity":5,"price":8.20,"complexOrderId":"CX-999"}','f0000000-0000-0000-0000-000000000002','2026-04-19T10:45:00Z'),
  ('e0000012-0000-0000-0000-000000000012','12','Trade Through Violation', 'SEC Rule 611',       'SUPERVISOR_REQUIRED','CRITICAL','SUPERVISOR_QUEUE', 'EVT-012','ORD-012','NVDA','price',              '136.20-136.30',       '138.00',              '{"symbol":"NVDA","side":"BUY","quantity":100,"price":138.00}','f0000000-0000-0000-0000-000000000003','2026-04-20T09:00:00Z'),
  ('e0000013-0000-0000-0000-000000000013','13','Short Sale Locate Missing','Reg SHO Rule 203(b)','SUPERVISOR_REQUIRED','CRITICAL','SUPERVISOR_QUEUE', 'EVT-013','ORD-013','TSLA','locateReference',    'REQUIRED',            'NULL',                '{"symbol":"TSLA","side":"SELL","quantity":500,"price":174.50,"shortSale":true}','f0000000-0000-0000-0000-000000000003','2026-04-20T09:15:00Z'),
  ('e0000014-0000-0000-0000-000000000014','14','Large Trader ID Missing', 'SEC Rule 13h-1',     'PLAYBOOK_ELIGIBLE', 'HIGH',     'ANALYST_QUEUE',   'EVT-014','ORD-014','AAPL','largeTraderID',      'REQUIRED (>$20M)',    'NULL',                '{"symbol":"AAPL","side":"BUY","quantity":2500000,"price":185.50}','f0000000-0000-0000-0000-000000000003','2026-04-20T09:30:00Z'),
  ('e0000015-0000-0000-0000-000000000015','15','Duplicate Submission',   'FINRA Rule 6830',     'PLAYBOOK_ELIGIBLE', 'MEDIUM',   'APPROVED',        'EVT-001','ORD-001','AAPL','event_id',            'UNIQUE',              'DUPLICATE',           '{"symbol":"AAPL","side":"BUY","quantity":100,"price":185.50}','f0000000-0000-0000-0000-000000000003','2026-04-20T09:45:00Z'),
  ('e0000016-0000-0000-0000-000000000016','16','Cancel Without Original', 'FINRA Rule 6830',    'PLAYBOOK_ELIGIBLE', 'MEDIUM',   'ANALYST_QUEUE',   'EVT-016','ORD-016','GOOG','parent_event_id',    'EVT-016-ORIG',        'NOT_FOUND',           '{"symbol":"GOOG","side":"BUY","quantity":30,"cancelType":"USER"}','f0000000-0000-0000-0000-000000000003','2026-04-20T10:00:00Z'),
  ('e0000017-0000-0000-0000-000000000017','17','Sequence Gap',           'FINRA Rule 6830',     'PLAYBOOK_ELIGIBLE', 'LOW',      'ANALYST_QUEUE',   'EVT-017','ORD-017','AMZN','sequence',            '1,2,3,4',             '1,2,4',               '{"symbol":"AMZN","side":"SELL","quantity":150,"price":224.80}','f0000000-0000-0000-0000-000000000003','2026-04-20T10:15:00Z'),
  ('e0000018-0000-0000-0000-000000000018','18','Routing Mismatch',       'FINRA Rule 6830',     'PLAYBOOK_ELIGIBLE', 'MEDIUM',   'CLOSED',          'EVT-018','ORD-018','META','routeId',             'XNYS',                'ARCA',                '{"symbol":"META","side":"BUY","quantity":80,"price":595.20}','f0000000-0000-0000-0000-000000000003','2026-04-20T10:30:00Z'),
  ('e0000019-0000-0000-0000-000000000019','19','Clock Drift Detected',   'FINRA Rule 6820',     'SUPERVISOR_REQUIRED','HIGH',    'SUPERVISOR_QUEUE', 'EVT-019','ORD-019','V',   'timestamp_drift',     '<50ms',               '127ms',               '{"symbol":"V","side":"BUY","quantity":200,"price":320.10,"drift_ms":127}','f0000000-0000-0000-0000-000000000003','2026-04-20T10:45:00Z'),
  ('e0000020-0000-0000-0000-000000000020','20','Missing Required Field',  'FINRA Rule 6830',    'PLAYBOOK_ELIGIBLE', 'MEDIUM',   'ANALYST_QUEUE',   'EVT-020','ORD-020','KO',  'tradingSession',       'REQUIRED',            'NULL',                '{"symbol":"KO","side":"SELL","quantity":500,"price":68.90}','f0000000-0000-0000-0000-000000000003','2026-04-20T11:00:00Z')
ON CONFLICT (id) DO NOTHING;

-- ─── Agent Plans (pre-seeded for approved exceptions) ────────────────────────
INSERT INTO agent_plans (id, exception_id, loop_iteration, model, plan_json, input_tokens, output_tokens, cache_read_tokens, latency_ms) VALUES
  ('a0000001-0000-0000-0000-000000000001','e0000004-0000-0000-0000-000000000004',1,'claude-opus-4-5-20251101','{"steps":["Retrieve OMS record for ORD-004","Compare submitted quantity 100 vs OMS quantity 1000","Confirm this is a decimal point error","Prepare correction to 1000 shares"],"tools_to_call":["get_oms_snapshot","validate_correction"],"estimated_confidence":0.95,"rule_citations":["FINRA Rule 6830 Section (c)(1)"]}',850,420,3200,4200),
  ('a0000002-0000-0000-0000-000000000002','e0000005-0000-0000-0000-000000000005',1,'claude-opus-4-5-20251101','{"steps":["Query security master for GOGL","Confirm correct ticker is GOOG","Verify OMS order used GOOG","Prepare symbol correction"],"tools_to_call":["lookup_security_master","get_oms_snapshot"],"estimated_confidence":0.98,"rule_citations":["FINRA Rule 6830"]}',720,380,2900,3800)
ON CONFLICT (id) DO NOTHING;

-- ─── Agent Executions (pre-seeded) ───────────────────────────────────────────
INSERT INTO agent_executions (id, exception_id, plan_id, loop_iteration, model, tool_calls, evidence_bundle, input_tokens, output_tokens, latency_ms) VALUES
  ('x0000001-0000-0000-0000-000000000001','e0000004-0000-0000-0000-000000000004','a0000001-0000-0000-0000-000000000001',1,'claude-haiku-4-5-20251001','[{"tool":"get_oms_snapshot","input":{"event_id":"EVT-004"},"output":{"quantity":1000,"price":175.20,"side":"BUY","symbol":"TSLA"},"latency_ms":120},{"tool":"validate_correction","input":{"correction":{"field":"quantity","value":1000}},"output":{"valid":true,"schema_check":"passed"},"latency_ms":45}]','{"proposed_correction":{"field":"quantity","original":100,"corrected":1000,"source":"OMS","confidence":0.97},"evidence_summary":"OMS record ORD-004 confirms original order for 1000 shares of TSLA. Submitted quantity of 100 is a factor-of-10 error. Correction to 1000 validated against CAT schema."}',1200,560,8500),
  ('x0000002-0000-0000-0000-000000000002','e0000005-0000-0000-0000-000000000005','a0000002-0000-0000-0000-000000000002',1,'claude-haiku-4-5-20251001','[{"tool":"lookup_security_master","input":{"symbol":"GOGL"},"output":{"found":false,"suggestion":"GOOG"},"latency_ms":95},{"tool":"get_oms_snapshot","input":{"event_id":"EVT-005"},"output":{"symbol":"GOOG","side":"SELL","quantity":50},"latency_ms":88}]','{"proposed_correction":{"field":"symbol","original":"GOGL","corrected":"GOOG","source":"SecurityMaster+OMS","confidence":0.99},"evidence_summary":"GOGL is not a valid symbol in security master. OMS record confirms correct symbol is GOOG (Alphabet Inc). Likely keyboard transposition error."}',980,490,6200)
ON CONFLICT (id) DO NOTHING;

-- ─── Agent Evaluations (pre-seeded) ──────────────────────────────────────────
INSERT INTO agent_evaluations (id, exception_id, execution_id, loop_iteration, model, verdict, confidence_score, evaluation_json, input_tokens, output_tokens, latency_ms) VALUES
  ('v0000001-0000-0000-0000-000000000001','e0000004-0000-0000-0000-000000000004','x0000001-0000-0000-0000-000000000001',1,'claude-sonnet-4-5-20251001','READY_FOR_HUMAN',0.9700,'{"rule_citation_accurate":true,"evidence_sufficient":true,"numeric_hard_block_passed":true,"schema_valid":true,"confidence_breakdown":{"oms_match":0.99,"schema_validation":0.99,"rule_coverage":0.95,"overall":0.97},"recommendation":"Approve. OMS evidence is unambiguous. Correction is well-supported."}',1650,320,5100),
  ('v0000002-0000-0000-0000-000000000002','e0000005-0000-0000-0000-000000000005','x0000002-0000-0000-0000-000000000002',1,'claude-sonnet-4-5-20251001','READY_FOR_HUMAN',0.9900,'{"rule_citation_accurate":true,"evidence_sufficient":true,"numeric_hard_block_passed":true,"schema_valid":true,"confidence_breakdown":{"security_master_match":1.0,"oms_match":0.99,"rule_coverage":0.98,"overall":0.99},"recommendation":"Approve. Symbol correction from GOGL to GOOG is unambiguous. Both security master and OMS confirm."}',1420,290,4800)
ON CONFLICT (id) DO NOTHING;

-- ─── WSP Records (pre-seeded for approved exceptions) ────────────────────────
INSERT INTO wsp_records (id, exception_id, rule_cited, reviewer_id, reviewer_role, review_timestamp, disposition, agent_trace_hash, dse_trace_hash, hash_chain_prev, record_hash, wsp_json) VALUES
  ('w0000001-0000-0000-0000-000000000001','e0000004-0000-0000-0000-000000000004','FINRA Rule 6830','00000000-0000-0000-0000-000000000005','supervisor','2026-04-19T11:30:00Z','APPROVED','a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2','d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5','0000000000000000000000000000000000000000000000000000000000000000','1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d5e6f1a2b','{"exception_id":"e0000004","disposition":"APPROVED","reviewer":"supervisor1","notes":"OMS evidence confirms 1000 share order. Correction approved.","corpus_version":"1.0.0"}'),
  ('w0000002-0000-0000-0000-000000000002','e0000005-0000-0000-0000-000000000005','FINRA Rule 6830','00000000-0000-0000-0000-000000000004','senior_analyst','2026-04-19T12:15:00Z','APPROVED','b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3','e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6','1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d5e6f1a2b','2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c4d5e6f1a2b3c','{"exception_id":"e0000005","disposition":"APPROVED","reviewer":"senior1","notes":"Symbol correction from GOGL to GOOG confirmed via security master lookup.","corpus_version":"1.0.0"}')
ON CONFLICT (id) DO NOTHING;

-- ─── Error Rate Daily (30 days of history) ───────────────────────────────────
INSERT INTO error_rate_daily (date, total_events, error_count, error_rate, threshold_hit) VALUES
  ('2026-03-22', 4820, 48, 0.009959, false),
  ('2026-03-23', 5100, 41, 0.008039, false),
  ('2026-03-24', 4990, 55, 0.011022, false),
  ('2026-03-25', 5230, 62, 0.011854, false),
  ('2026-03-26', 4870, 38, 0.007803, false),
  ('2026-03-27', 5050, 44, 0.008713, false),
  ('2026-03-28', 4760, 52, 0.010924, false),
  ('2026-03-29', 4510, 33, 0.007317, false),
  ('2026-03-30', 5380, 70, 0.013011, false),
  ('2026-03-31', 5220, 59, 0.011303, false),
  ('2026-04-01', 5640, 89, 0.015780, false),
  ('2026-04-02', 5480, 76, 0.013869, false),
  ('2026-04-03', 4920, 43, 0.008740, false),
  ('2026-04-04', 4750, 35, 0.007368, false),
  ('2026-04-05', 4690, 29, 0.006184, false),
  ('2026-04-06', 5010, 48, 0.009581, false),
  ('2026-04-07', 6230, 187, 0.030016, false),
  ('2026-04-08', 5880, 156, 0.026531, false),
  ('2026-04-09', 5340, 62, 0.011610, false),
  ('2026-04-10', 5190, 47, 0.009056, false),
  ('2026-04-11', 4980, 41, 0.008233, false),
  ('2026-04-12', 4820, 38, 0.007884, false),
  ('2026-04-13', 4700, 33, 0.007021, false),
  ('2026-04-14', 5120, 52, 0.010156, false),
  ('2026-04-15', 5350, 58, 0.010841, false),
  ('2026-04-16', 5680, 241, 0.042430, false),
  ('2026-04-17', 5510, 98, 0.017786, false),
  ('2026-04-18', 5290, 55, 0.010398, false),
  ('2026-04-19', 5180, 48, 0.009266, false),
  ('2026-04-20', 5340, 52, 0.009738, false)
ON CONFLICT (date) DO NOTHING;
