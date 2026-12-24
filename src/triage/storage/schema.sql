PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS emergency_cases (
    case_id TEXT PRIMARY KEY CHECK (length(trim(case_id)) > 0),
    input_type TEXT NOT NULL CHECK (input_type IN ('text', 'audio')),
    status TEXT NOT NULL CHECK (status IN (
        'received',
        'processing',
        'pending_review',
        'approved',
        'rejected',
        'failed'
    )),
    raw_text TEXT,
    audio_ref TEXT,
    transcript TEXT,
    transcript_edited TEXT,
    asr_metadata_json TEXT,
    created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0),
    updated_at TEXT NOT NULL CHECK (length(trim(updated_at)) > 0)
);

CREATE INDEX IF NOT EXISTS idx_cases_status_created
    ON emergency_cases (status, created_at);

CREATE INDEX IF NOT EXISTS idx_cases_created
    ON emergency_cases (created_at);

CREATE TABLE IF NOT EXISTS road_nodes (
    node_id TEXT PRIMARY KEY CHECK (length(trim(node_id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    area TEXT NOT NULL CHECK (length(trim(area)) > 0),
    latitude REAL NOT NULL CHECK (latitude BETWEEN -90.0 AND 90.0),
    longitude REAL NOT NULL CHECK (longitude BETWEEN -180.0 AND 180.0)
);

CREATE TABLE IF NOT EXISTS road_edges (
    edge_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_node_id TEXT NOT NULL,
    target_node_id TEXT NOT NULL,
    distance_km REAL NOT NULL CHECK (distance_km > 0),
    travel_time_min REAL NOT NULL CHECK (travel_time_min > 0),
    bidirectional INTEGER NOT NULL CHECK (bidirectional IN (0, 1)),
    street_name TEXT,
    CHECK (source_node_id != target_node_id),
    FOREIGN KEY (source_node_id) REFERENCES road_nodes (node_id),
    FOREIGN KEY (target_node_id) REFERENCES road_nodes (node_id),
    UNIQUE (source_node_id, target_node_id)
);

CREATE INDEX IF NOT EXISTS idx_edges_source
    ON road_edges (source_node_id);

CREATE TABLE IF NOT EXISTS patient_information (
    case_id TEXT PRIMARY KEY,
    location_text TEXT,
    location_node_id TEXT,
    symptoms_json TEXT NOT NULL,
    age_years INTEGER CHECK (
        age_years IS NULL OR (age_years >= 0 AND age_years <= 120)
    ),
    consciousness TEXT NOT NULL CHECK (
        consciousness IN ('conscious', 'unconscious', 'unknown')
    ),
    breathing TEXT NOT NULL CHECK (
        breathing IN ('normal', 'difficult', 'absent', 'unknown')
    ),
    missing_fields_json TEXT NOT NULL,
    extraction_method TEXT NOT NULL CHECK (
        extraction_method IN ('regex', 'llm', 'hybrid', 'operator')
    ),
    confidence REAL CHECK (
        confidence IS NULL OR (confidence >= 0.0 AND confidence <= 1.0)
    ),
    updated_at TEXT NOT NULL CHECK (length(trim(updated_at)) > 0),
    FOREIGN KEY (case_id) REFERENCES emergency_cases (case_id) ON DELETE CASCADE,
    FOREIGN KEY (location_node_id) REFERENCES road_nodes (node_id)
);

CREATE TABLE IF NOT EXISTS ambulances (
    ambulance_id TEXT PRIMARY KEY CHECK (length(trim(ambulance_id)) > 0),
    call_sign TEXT NOT NULL UNIQUE CHECK (length(trim(call_sign)) > 0),
    status TEXT NOT NULL CHECK (
        status IN ('available', 'busy', 'offline', 'maintenance')
    ),
    node_id TEXT NOT NULL,
    vehicle_type TEXT NOT NULL CHECK (
        vehicle_type IN ('basic', 'advanced', 'cardiac')
    ),
    crew_count INTEGER NOT NULL CHECK (crew_count >= 0),
    speed_kmph REAL NOT NULL CHECK (speed_kmph > 0),
    equipment_json TEXT NOT NULL DEFAULT '[]',
    fuel_pct INTEGER NOT NULL CHECK (fuel_pct >= 0 AND fuel_pct <= 100),
    FOREIGN KEY (node_id) REFERENCES road_nodes (node_id)
);

CREATE INDEX IF NOT EXISTS idx_ambulances_status
    ON ambulances (status);

CREATE TABLE IF NOT EXISTS hospitals (
    hospital_id TEXT PRIMARY KEY CHECK (length(trim(hospital_id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    node_id TEXT NOT NULL UNIQUE,
    ed_active INTEGER NOT NULL CHECK (ed_active IN (0, 1)),
    capacity INTEGER NOT NULL CHECK (capacity >= 0),
    ed_beds_free INTEGER NOT NULL CHECK (
        ed_beds_free >= 0 AND ed_beds_free <= capacity
    ),
    status TEXT NOT NULL CHECK (status IN ('open', 'diversion', 'closed')),
    latitude REAL CHECK (
        latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)
    ),
    longitude REAL CHECK (
        longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)
    ),
    notes TEXT,
    FOREIGN KEY (node_id) REFERENCES road_nodes (node_id)
);

CREATE TABLE IF NOT EXISTS hospital_facilities (
    hospital_id TEXT NOT NULL,
    facility_name TEXT NOT NULL CHECK (length(trim(facility_name)) > 0),
    available INTEGER NOT NULL CHECK (available IN (0, 1)),
    PRIMARY KEY (hospital_id, facility_name),
    FOREIGN KEY (hospital_id) REFERENCES hospitals (hospital_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS protocol_documents (
    doc_id TEXT PRIMARY KEY CHECK (length(trim(doc_id)) > 0),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    source_name TEXT NOT NULL CHECK (length(trim(source_name)) > 0),
    source_url TEXT,
    approval_status TEXT NOT NULL CHECK (
        approval_status IN ('approved', 'draft', 'rejected')
    ),
    checksum TEXT NOT NULL CHECK (length(trim(checksum)) > 0),
    added_at TEXT NOT NULL CHECK (length(trim(added_at)) > 0),
    notes TEXT
);

CREATE TABLE IF NOT EXISTS protocol_chunks (
    chunk_id TEXT PRIMARY KEY CHECK (length(trim(chunk_id)) > 0),
    doc_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    text TEXT NOT NULL,
    token_count INTEGER NOT NULL CHECK (token_count >= 0),
    metadata_json TEXT NOT NULL DEFAULT '{}',
    UNIQUE (doc_id, chunk_index),
    FOREIGN KEY (doc_id) REFERENCES protocol_documents (doc_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS routes (
    route_id TEXT PRIMARY KEY CHECK (length(trim(route_id)) > 0),
    case_id TEXT NOT NULL,
    algorithm TEXT NOT NULL CHECK (algorithm IN ('astar', 'dijkstra')),
    origin_node_id TEXT NOT NULL,
    destination_node_id TEXT NOT NULL,
    path_nodes_json TEXT NOT NULL,
    cost_min REAL CHECK (cost_min IS NULL OR cost_min >= 0),
    distance_km REAL CHECK (distance_km IS NULL OR distance_km >= 0),
    explored_nodes INTEGER NOT NULL CHECK (explored_nodes >= 0),
    runtime_ms REAL NOT NULL CHECK (runtime_ms >= 0),
    ambulance_id TEXT,
    found INTEGER NOT NULL CHECK (found IN (0, 1)),
    CHECK (
        (found = 0 AND cost_min IS NULL AND distance_km IS NULL)
        OR (found = 1 AND cost_min IS NOT NULL)
    ),
    FOREIGN KEY (case_id) REFERENCES emergency_cases (case_id),
    FOREIGN KEY (origin_node_id) REFERENCES road_nodes (node_id),
    FOREIGN KEY (destination_node_id) REFERENCES road_nodes (node_id),
    FOREIGN KEY (ambulance_id) REFERENCES ambulances (ambulance_id)
);

CREATE TABLE IF NOT EXISTS recommendations (
    recommendation_id TEXT PRIMARY KEY CHECK (
        length(trim(recommendation_id)) > 0
    ),
    case_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('draft', 'pending_review', 'approved', 'rejected')
    ),
    summary TEXT NOT NULL,
    selected_ambulance_id TEXT,
    selected_hospital_id TEXT,
    reasons_json TEXT NOT NULL,
    flags_json TEXT NOT NULL,
    model_info_json TEXT,
    created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0),
    updated_at TEXT NOT NULL CHECK (length(trim(updated_at)) > 0),
    FOREIGN KEY (case_id) REFERENCES emergency_cases (case_id),
    FOREIGN KEY (selected_ambulance_id) REFERENCES ambulances (ambulance_id),
    FOREIGN KEY (selected_hospital_id) REFERENCES hospitals (hospital_id)
);

CREATE TABLE IF NOT EXISTS recommendation_hospitals (
    recommendation_id TEXT NOT NULL,
    hospital_id TEXT NOT NULL,
    rank INTEGER NOT NULL CHECK (rank >= 1),
    estimated_cost_min REAL CHECK (
        estimated_cost_min IS NULL OR estimated_cost_min >= 0
    ),
    eligible INTEGER NOT NULL CHECK (eligible IN (0, 1)),
    reason TEXT CHECK (reason IS NULL OR length(trim(reason)) > 0),
    PRIMARY KEY (recommendation_id, hospital_id),
    CHECK (
        eligible = 1 OR (reason IS NOT NULL AND length(trim(reason)) > 0)
    ),
    FOREIGN KEY (recommendation_id) REFERENCES recommendations (recommendation_id)
        ON DELETE CASCADE,
    FOREIGN KEY (hospital_id) REFERENCES hospitals (hospital_id)
);

CREATE TABLE IF NOT EXISTS recommendation_sources (
    recommendation_id TEXT NOT NULL,
    chunk_id TEXT NOT NULL,
    similarity_score REAL NOT NULL,
    rank INTEGER NOT NULL CHECK (rank >= 1),
    cited_text TEXT,
    PRIMARY KEY (recommendation_id, chunk_id),
    FOREIGN KEY (recommendation_id) REFERENCES recommendations (recommendation_id)
        ON DELETE CASCADE,
    FOREIGN KEY (chunk_id) REFERENCES protocol_chunks (chunk_id)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    audit_id TEXT PRIMARY KEY CHECK (length(trim(audit_id)) > 0),
    case_id TEXT,
    seq INTEGER NOT NULL CHECK (seq >= 1),
    event_type TEXT NOT NULL CHECK (length(trim(event_type)) > 0),
    actor TEXT NOT NULL CHECK (length(trim(actor)) > 0),
    payload_json TEXT NOT NULL DEFAULT '{}',
    correlation_id TEXT,
    created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0),
    UNIQUE (case_id, seq),
    FOREIGN KEY (case_id) REFERENCES emergency_cases (case_id)
);

CREATE INDEX IF NOT EXISTS idx_audit_case_seq
    ON audit_logs (case_id, seq);

CREATE TABLE IF NOT EXISTS human_reviews (
    review_id TEXT PRIMARY KEY CHECK (length(trim(review_id)) > 0),
    case_id TEXT NOT NULL UNIQUE,
    decision TEXT NOT NULL CHECK (decision IN ('approved', 'rejected')),
    reviewer TEXT NOT NULL CHECK (length(trim(reviewer)) > 0),
    notes TEXT,
    decided_at TEXT NOT NULL CHECK (length(trim(decided_at)) > 0),
    FOREIGN KEY (case_id) REFERENCES emergency_cases (case_id)
);

INSERT OR IGNORE INTO schema_version (version, applied_at)
VALUES (1, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
