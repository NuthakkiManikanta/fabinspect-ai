export type Role = 'ADMIN' | 'OPERATOR' | 'VIEWER'
export type Verdict = 'PASS' | 'REJECT' | 'HOLD'
export type Counts = Record<Verdict, number>
export interface User { id:string; username:string; role:Role; active:boolean; created:string }
export interface Model {
  id:string; name:string; category:'classifier'|'anomaly'; model_version:string; available:boolean
  default:boolean; artifact_sha256:string|null; threshold:number|null; localisation:boolean
  calibrated:boolean; score_type:string; validation:Record<string, unknown>|null; evidence_set:string; limitations:string
}
export interface Inspection {
  mode?:'complete'|'individual'
  detection_model?:string|null; detection_seconds?:number|null
  defect_type?:string|null; classification_status?:'NOT_RUN'|'NOT_APPLICABLE'|'CLASSIFIED'|'UNKNOWN'|'UNAVAILABLE'|null
  classification_model?:string|null; classification_model_version?:string|null; classification_message?:string|null
  classification_score?:number|null; classification_score_type?:string|null; classification_threshold?:number|null
  classification_seconds?:number|null; experimental_classification?:boolean; annotation_provenance?:string|null
  localisation_model?:string|null; localisation_model_version?:string|null
  localisation_status?:'NOT_RUN'|'NOT_REQUIRED'|'AVAILABLE'|'UNAVAILABLE'|null; localisation_seconds?:number|null
  manual_review_required?:boolean|null; recommended_action?:string|null; secondary_errors?:string[]
  id:string; request_id:string; timestamp:string; filename:string; operator?:string|null; model:string
  model_version:string|null; predicted_class:'normal'|'defective'|null; decision:Verdict
  score:number|null; score_type:string|null; threshold:number|null; defective_probability:number|null
  calibrated_defective_probability:number|null; localisation_available:boolean
  original:string|null; heatmap:string|null; overlay:string|null; raw_map:string|null
  regions:{xyxy:number[];pixels:number}[]; inference_seconds:number|null; processing_seconds:number
  error_code:string|null; error_message:string|null
}
export interface Batch { id:string; status:string; total:number; successful:number; counts:Counts; seconds:number|null; items:Inspection[]; unknown_types?:number; manual_review?:number; defect_types?:Record<string,number> }
export interface Limits { upload_bytes:number; request_bytes:number; batch_limit:number; retain_original:boolean }
export interface Summary {
  defect_types?:Record<string,number>; manual_review?:number; unknown_types?:number; average_processing_seconds?:number|null
  total:number; decisions:Counts; rejection_rate:number|null; today_inspections:number
  recent:Inspection[]; utc_day_counts:Record<string,number>; utc_day_mean_inference_seconds:Record<string,number>
}
export interface Latency { sample_count:number; mean_seconds:number|null; median_seconds:number|null; p95_seconds:number|null }
export interface System {
  database:string; uptime_seconds:number; device:string; python:string; cpu_percent:number
  memory_percent:number; working_set_bytes:number; inspection_counts:Counts; warnings_last_hour:number; models:Model[]
}
interface ResearchModel {
  metrics:Record<string,number>; auroc_interval:[number,number]; model_p95_ms:number; http_p95_ms:number
  artifact_bytes:number; duration_seconds:number; duration_type:string; tiny:{count:number;detected:number}
}
export interface Research {
  samples:number; labels:Record<string,number>; partitions:Record<string,{total:number;labels:Record<string,number>}>
  textures:Record<string,number>; provenance:string; provenance_url:string; models:Record<string,ResearchModel>
  selected_variant:string; ablations:Record<string,number>; border:Record<string,{count:number;fp_border:number;tn_border:number}>
  kpis:{KPI:string; Status:string; Evidence:string}[]; development_count:number
}

