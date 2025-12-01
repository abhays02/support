export type Category = 
  | "Billing" 
  | "Login" 
  | "Performance" 
  | "Bug" 
  | "Question" 
  | "Feature" 
  | "Other";

export type Severity = "Low" | "Medium" | "High" | "Critical";

export type IssueType = "known_issue" | "new_issue";

export interface RelatedIssue {
  id: string;
  title: string;
  score: number;
  suggested_steps: string;
  resolution_time: string;
}

export interface TriageResponse {
  ticket_id: string;
  summary: string;
  category: Category;
  severity: Severity;
  related_issues: RelatedIssue[];
  issue_type: IssueType;
  next_step: string;
  suggested_steps?: string;
}

export interface KBMatch {
  title: string;
  score: number;
  suggested_steps: string;
  resolution_time: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: Date;
  attachment?: {
    name: string;
    type: string;
  };
  metadata?: {
    suggested_action?: string;
    is_off_topic?: boolean;
    ready_to_triage?: boolean;
    issue_type?: "known_issue" | "new_issue";
    kb_matches?: KBMatch[];
  };
}

export interface ChatResponse {
  conversation_id: string;
  message: string;
  needs_more_info: boolean;
  suggested_action?: string;
  detected_category?: string;
  detected_severity?: string;
  is_off_topic: boolean;
  ready_to_triage: boolean;
  issue_type?: "known_issue" | "new_issue";
  kb_matches?: KBMatch[];
}
