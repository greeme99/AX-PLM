export type PartState = 'InWork' | 'Review' | 'Released' | 'Superseded' | 'Obsolete';

export interface Part {
  id: string;
  part_number: string;
  name: string;
  classification: string;
  site_id: string | null;
  project_id: string | null;
  version: number;
}

export interface PartPage {
  items: Part[];
  next_cursor: string | null;
}

export interface ApiError {
  code: string;
  message: string;
  correlation_id: string;
}

export interface Revision {
  id: string;
  part_master_id: string;
  revision: string;
  state: PartState;
  description: string | null;
  attributes: Record<string, unknown>;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface BomNode {
  line_id: string;
  parent_revision_id: string;
  child_revision_id: string;
  display_revision_id: string;
  find_number: string;
  depth: number;
  path: string[];
  quantity: string;
  cumulative_quantity: string;
  unit: string;
  effective_from?: string | null;
  effective_to?: string | null;
  alternate_group?: string | null;
  alternate_priority?: number;
  part_number: string;
  revision: string;
  part_name: string;
  state: PartState;
}

export interface Change {
  id: string;
  change_number: string;
  change_type: 'ECR' | 'ECO' | 'ECN';
  title: string;
  reason: string;
  state: string;
  affected_revision_ids: string[];
  version: number;
  updated_at: string;
  updated_by: string;
}

export interface ChangePage {
  items: Change[];
}

export interface ChangeImpactItem {
  revision_id: string;
  part_id: string;
  part_number: string;
  revision: string;
  relation: 'affected' | 'upstream' | 'downstream';
  depth: number;
  source_revision_id: string;
}

export interface ChangeImpact {
  change_id: string;
  change_number: string;
  items: ChangeImpactItem[];
  counts: Record<string, number>;
  warnings: string[];
}

export interface ApprovalInboxItem {
  id: string;
  change_id: string;
  stage: string;
  status: string;
  assignee_role: string;
  assignee_id: string | null;
  version: number;
  decision_reason: string | null;
  created_at: string;
  decided_at: string | null;
  decided_by: string | null;
  change_number: string;
  change_type: string;
  change_title: string;
  change_state: string;
}

export interface RelatedDocument {
  relation_id: string;
  relation_type: string;
  document_id: string;
  document_number: string;
  title: string;
  document_revision_id: string;
  revision: string;
  state: string;
}

export interface DocumentFileVersion {
  id: string;
  document_revision_id: string;
  upload_session_id: string | null;
  version: number;
  file_name: string;
  object_key: string;
  sha256: string;
  size_bytes: number;
  content_type: string;
  scan_status: 'CLEAN' | 'INFECTED' | 'ERROR';
  created_at: string;
  created_by: string;
}

export interface FileUploadSession {
  id: string;
  file_name: string;
  status: 'AWAITING_UPLOAD' | 'CLEAN' | 'INFECTED' | 'ERROR' | 'EXPIRED';
  error: string | null;
  expires_at: string;
  created_at?: string;
}

export interface DocumentCheckout {
  revision_id: string;
  state: string;
  checked_out_by: string | null;
  checked_out_at: string | null;
  expires_at: string | null;
  held_by_me: boolean;
  can_force_release: boolean;
}

export interface AuditEvent {
  id: string;
  actor: string;
  action: string;
  entity_type: string;
  entity_id: string;
  reason: string | null;
  created_at: string;
}

export interface DigitalThread {
  revision_id: string;
  documents: RelatedDocument[];
  changes: Change[];
  audit_events: AuditEvent[];
}

export interface SearchItem {
  object_type: 'PartMaster' | 'Document';
  id: string;
  number: string;
  title: string;
  classification: string;
  site_id: string | null;
  project_id: string | null;
}

export interface SearchResult {
  items: SearchItem[];
  mode: 'opensearch' | 'database' | 'degraded-database';
}

export interface SavedSearch {
  id: string;
  owner_id: string;
  name: string;
  query: string;
  filters: SearchFilters;
  created_at: string;
}

export interface SearchFilters {
  object_type?: 'PartMaster' | 'Document' | '';
  classification?: string;
  state?: string;
  site_id?: string;
  project_id?: string;
  updated_from?: string;
  updated_to?: string;
}

export interface SuggestItem {
  object_type: 'PartMaster' | 'Document';
  id: string;
  number: string;
  title: string;
}

export interface BomRedlineLine {
  child_revision_id: string;
  part_number: string;
  revision: string;
  quantity: string;
  unit: string;
  alternate_group: string | null;
  alternate_priority: number;
  reference_designators?: string | null;
  effective_from?: string | null;
  effective_to?: string | null;
}

export interface BomRedlineItem {
  find_number: string;
  previous_find_number?: string | null;
  change: 'added' | 'removed' | 'modified' | 'moved';
  changed_fields: string[];
  before: BomRedlineLine | null;
  after: BomRedlineLine | null;
}

export interface BomRedline {
  baseline_id?: string | null;
  comparison_baseline_id?: string | null;
  revision_id?: string | null;
  comparison_revision_id?: string | null;
  items: BomRedlineItem[];
  counts: Record<'added' | 'removed' | 'modified', number> & { moved?: number };
}

export interface BomBaseline {
  id: string;
  revision_id: string;
  eco_id: string;
  checksum: string;
  created_at: string;
}

export interface IntegrationReconciliationItem {
  event_id: string;
  event_type: string;
  payload_hash: string | null;
  targets: Partial<Record<IntegrationTarget, string>>;
  target_details?: Partial<Record<IntegrationTarget, { attempts: number; last_error: string | null; updated_at: string }>>;
  /** 대상별 필드 불일치. null은 0012 이전 기록이라 업무 필드를 대사하지 못한 상태. */
  mismatches?: Partial<Record<IntegrationTarget, IntegrationMismatch[] | null>>;
  received_at: string;
  reconciled: boolean;
}

export type IntegrationTarget = 'ERP' | 'MES';

export interface IntegrationMismatch {
  path: string;
  expected: unknown;
  actual: unknown;
}

export interface IntegrationReconciliation {
  delivery_count: number;
  event_count: number;
  reconciled_count: number;
  pending_count: number;
  failed_count?: number;
  mismatch_count?: number;
  items: IntegrationReconciliationItem[];
}

export interface DocumentRecord {
  id: string;
  document_number: string;
  title: string;
  classification: string;
  site_id: string | null;
  project_id: string | null;
  version: number;
}

export interface DocumentPage {
  items: DocumentRecord[];
  next_cursor: string | null;
}

export interface DocumentRevisionRecord {
  id: string;
  document_id: string;
  revision: string;
  state: PartState;
  description: string | null;
  version: number;
}

export interface SiteRecord {
  id: string;
  code: string;
  name: string;
}

export interface AiCitation {
  object_type: 'PartMaster' | 'Document' | string;
  id: string;
  number: string;
  title: string;
  classification?: string;
}

export interface AiAnswer {
  answer: string;
  status: 'answered' | 'withheld' | 'disabled' | string;
  confidence: number;
  model_version: string;
  citations: AiCitation[];
  correlation_id: string;
}
