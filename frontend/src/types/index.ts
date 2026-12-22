export type UserRole = 'purchase_officer' | 'store_keeper' | 'principal' | 'admin';

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role_id: number;
  role: UserRole;
  role_display_name: string;
  assigned_school_id: number | null;
  assigned_school_name: string | null;
  assigned_school_code: string | null;
  is_active: boolean;
  last_login_at: string | null;
}

export interface School {
  id: number;
  school_code: string;
  name: string;
  address?: string;
  city?: string;
  contact_email?: string;
  contact_phone?: string;
  student_count: number;
  is_active: boolean;
}

export interface Category {
  id: number;
  code: string;
  name: string;
  description?: string;
}

export interface SchoolItemSetting {
  id: number;
  school_id: number;
  school_code: string;
  school_name: string;
  item_id: number;
  safety_stock: number;
  minimum_level: number;
  opening_balance: number;
}

export interface Item {
  id: number;
  item_code: string;
  name: string;
  description?: string;
  category_id: number;
  category_name: string;
  category_code: string;
  base_unit: string;
  pack_unit: string;
  pack_size: number;
  moq: number;
  standard_gst_rate: number;
  reference_unit_cost: number;
  is_active: boolean;
  school_settings?: SchoolItemSetting[];
  suppliers?: SupplierItem[];
}

export interface SupplierPerformance {
  supplier_id: number;
  total_completed_orders: number;
  on_time_orders: number;
  late_orders: number;
  on_time_rate: number | null;
  avg_delay_days: number;
  price_competitiveness_score?: number | null;
  overall_score?: number | null;
  is_provisional: boolean;
}

export interface Supplier {
  id: number;
  supplier_code: string;
  name: string;
  gstin?: string;
  contact_person?: string;
  email?: string;
  phone?: string;
  address?: string;
  payment_terms?: string;
  is_active: boolean;
  item_count?: number;
  performance?: SupplierPerformance;
  items?: SupplierItem[];
  purchase_history?: PurchaseOrder[];
}

export interface SupplierItem {
  id: number;
  supplier_id: number;
  supplier_name: string;
  supplier_code: string;
  item_id: number;
  item_code: string;
  item_name: string;
  lead_time_days: number;
  supplier_pack_size: number;
  supplier_moq: number;
  base_price_excl_gst: number;
  gst_rate: number;
  price_incl_gst: number;
  is_preferred: boolean;
}

export interface InventoryRow {
  school_id: number;
  school_code: string;
  school_name: string;
  item_id: number;
  item_code: string;
  item_name: string;
  category_id: number;
  category_name: string;
  base_unit: string;
  pack_size: number;
  opening_balance: number;
  current_stock: number;
  safety_stock: number;
  minimum_level: number;
  below_safety_stock: boolean;
  unit_cost: number;
  stock_value: number;
}

export interface InventoryMovement {
  id: number;
  school_id: number;
  school_code: string;
  school_name: string;
  item_id: number;
  item_code: string;
  item_name: string;
  base_unit: string;
  movement_type: 'received' | 'issued' | 'adjusted';
  signed_quantity: number;
  abs_quantity: number;
  unit_cost: number | null;
  reference_type: string | null;
  reference_code: string | null;
  reason: string | null;
  performed_by_name: string | null;
  movement_date: string;
}

export interface ValidationFlag {
  flag_type: string;
  severity: 'high' | 'warning' | 'info';
  item: string | null;
  detected_value: string;
  expected_value: string;
  explanation: string;
}

export interface QuotationItem {
  id: number;
  quotation_id: number;
  line_number: number;
  raw_description: string;
  matched_item_id: number | null;
  matched_item_code: string | null;
  matched_item_name: string | null;
  base_unit: string | null;
  pack_size: number;
  match_confidence: number | null;
  unit: string | null;
  quantity: number;
  unit_price: number;
  gst_rate: number;
  gst_inclusive: boolean;
  discount_amount: number;
  freight_charge: number;
  line_total: number;
  effective_base_unit_price_incl_gst: number | null;
  field_confidences: Record<string, number>;
  is_verified: boolean;
  manually_corrected: boolean;
  validation_flags: ValidationFlag[];
}

export interface Quotation {
  id: number;
  quotation_number: string;
  purchase_request_id: number | null;
  pr_number: string | null;
  supplier_id: number | null;
  supplier_name: string | null;
  supplier_name_extracted: string | null;
  original_filename: string;
  file_type: string;
  file_size_bytes: number;
  is_scanned: boolean;
  quotation_date: string | null;
  validity_date: string | null;
  delivery_terms: string | null;
  extraction_status: string;
  extraction_confidence: number | null;
  extraction_notes: string | null;
  verified_by_name: string | null;
  verified_at: string | null;
  has_flags: boolean;
  flags: ValidationFlag[];
  line_count: number;
  items?: QuotationItem[];
}

export interface PurchaseOrderItem {
  id: number;
  purchase_order_id: number;
  item_id: number;
  item_code: string;
  item_name: string;
  base_unit: string;
  pack_size: number;
  ordered_qty: number;
  received_qty: number;
  rejected_qty: number;
  cancelled_qty: number;
  remaining_qty: number;
  unit_price: number;
  gst_rate: number;
  line_subtotal: number;
  line_gst: number;
  line_total: number;
}

export interface PurchaseOrderApproval {
  id: number;
  approver_name: string;
  approver_role: string;
  decision: 'approved' | 'rejected' | 'invalidated';
  comments: string;
  decided_at: string;
}

export interface PurchaseOrder {
  id: number;
  po_number: string;
  school_id: number;
  school_code: string;
  school_name: string;
  supplier_id: number;
  supplier_code: string;
  supplier_name: string;
  status: 'draft' | 'approved' | 'sent' | 'partly_received' | 'received' | 'closed' | 'cancelled';
  order_date: string;
  promised_delivery_date: string | null;
  actual_completion_date: string | null;
  subtotal: number;
  gst_total: number;
  other_charges: number;
  grand_total: number;
  requires_principal_approval: boolean;
  is_principal_approved: boolean;
  notes?: string;
  cancel_reason?: string;
  created_by_name?: string;
  line_count: number;
  items?: PurchaseOrderItem[];
  approvals?: PurchaseOrderApproval[];
  receipts?: GoodsReceipt[];
}

export interface GoodsReceiptItem {
  id: number;
  purchase_order_item_id: number;
  item_id: number;
  item_code: string;
  item_name: string;
  base_unit: string;
  accepted_qty: number;
  rejected_qty: number;
  rejection_reason?: string;
}

export interface GoodsReceipt {
  id: number;
  grn_number: string;
  purchase_order_id: number;
  po_number: string;
  school_id: number;
  school_name: string;
  receipt_date: string;
  delivery_note_ref?: string;
  notes?: string;
  received_by_name: string;
  items?: GoodsReceiptItem[];
}

export interface Forecast {
  id: number;
  school_id: number;
  school_code: string;
  school_name: string;
  item_id: number;
  item_code: string;
  item_name: string;
  category_name: string;
  base_unit: string;
  model_version: string;
  target_month: string;
  predicted_qty: number;
  lower_bound: number;
  upper_bound: number;
  baseline_qty: number;
  calendar_adjustment_note: string;
  explanation: string;
}

export interface ForecastEvaluation {
  id: number;
  category_id: number | null;
  category_name: string;
  sample_count: number;
  train_window: string;
  holdout_window: string;
  model_mae: number;
  baseline_mae: number;
  improvement_pct: number | null;
  winner: 'ml_model' | 'baseline';
  interval_coverage_pct: number | null;
}

export interface ReorderRecommendation {
  id: number;
  school_id: number;
  school_code: string;
  school_name: string;
  item_id: number;
  item_code: string;
  item_name: string;
  category_name: string;
  base_unit: string;
  pack_unit: string;
  recommended_supplier_id: number | null;
  recommended_supplier_name: string | null;
  current_stock: number;
  on_order_qty: number;
  safety_stock: number;
  forecast_need_until_delivery: number;
  predicted_shortage_date: string | null;
  lead_time_days: number;
  raw_shortfall_qty: number;
  suggested_qty: number;
  final_qty: number;
  pack_size: number;
  moq: number;
  urgency: 'critical' | 'high' | 'warning';
  status: 'pending' | 'accepted' | 'edited' | 'dismissed';
  explanation: string;
  dismissal_reason: string | null;
  reviewed_by_name: string | null;
  created_po_id: number | null;
}
