// Made by `npm run types` from the backend's OpenAPI schema: don't edit.
export interface Components {
  schemas: {
    /** AddOn */
    AddOn: {
      /** Add On */
      add_on: string;
      /** Name */
      name: string;
      /** Effect */
      effect: string;
      /** Electronics Per Item Limit */
      electronics_per_item_limit: number | null;
    };
    /** Claim */
    Claim: {
      /** Claim Id */
      claim_id: string;
      /** Customer Name */
      customer_name: string;
      /** Claim Type */
      claim_type: string;
      /** Summary */
      summary: string;
      /** Amount Claimed */
      amount_claimed: number;
      /** Submitted On */
      submitted_on: string;
      status: Components["schemas"]["Status"];
      /** Failures */
      failures: number;
      decision: Components["schemas"]["Decision"] | null;
      payment: Components["schemas"]["Payment"] | null;
      /** Policy Id */
      policy_id: string;
      /** Customer Id */
      customer_id: string;
      /** Incident Date */
      incident_date: string;
      /** Incident Location */
      incident_location: string;
      /** Story */
      story: string;
      /** Items */
      items: Components["schemas"]["Item"][];
      /** Documents */
      documents: Components["schemas"]["Document"][];
      sign_off: Components["schemas"]["SignOff"] | null;
    };
    /** ClaimHistory */
    ClaimHistory: {
      /** Customer Id */
      customer_id: string;
      /** Name */
      name: string;
      /** Customer Since */
      customer_since: string;
      /** Previous Claims */
      previous_claims: Components["schemas"]["PreviousClaim"][];
      /** Claims In Queue */
      claims_in_queue: Components["schemas"]["QueueClaim"][];
    };
    /** ClaimSummary */
    ClaimSummary: {
      /** Claim Id */
      claim_id: string;
      /** Customer Name */
      customer_name: string;
      /** Claim Type */
      claim_type: string;
      /** Summary */
      summary: string;
      /** Amount Claimed */
      amount_claimed: number;
      /** Submitted On */
      submitted_on: string;
      status: Components["schemas"]["Status"];
      /** Failures */
      failures: number;
      decision: Components["schemas"]["Decision"] | null;
      payment: Components["schemas"]["Payment"] | null;
    };
    /** Contents */
    Contents: {
      document_id: Components["schemas"]["DocumentId"];
      /** Title */
      title: string;
      /** Version */
      version: string;
      /** Introduction */
      introduction: string;
      /** Sections */
      sections: Components["schemas"]["SectionTitle"][];
    };
    /** Decision */
    Decision: {
      decision: Components["schemas"]["DecisionKind"];
      /** Payout */
      payout: number;
      /** Reason */
      reason: string;
      /** Policy Section */
      policy_section: string;
      /** Decided At */
      decided_at: string;
    };
    /**
     * DecisionKind
     * @enum {string}
     */
    DecisionKind: "approve" | "decline" | "refer";
    /** Document */
    Document: {
      /** Name */
      name: string;
      /** Type */
      type: string;
      /** Content */
      content: string;
    };
    /**
     * DocumentId
     * @enum {string}
     */
    DocumentId: "policy_wording" | "claims_manual";
    /** HTTPValidationError */
    HTTPValidationError: {
      /** Detail */
      detail?: Components["schemas"]["ValidationError"][];
    };
    /** Handler */
    Handler: {
      /** Handler Id */
      handler_id: string;
      /** Name */
      name: string;
      /** Role */
      role: string;
      /** Can Approve Over Limit */
      can_approve_over_limit: boolean;
    };
    /** Instructions */
    Instructions: {
      /** Queue */
      queue: string;
      /** Claim */
      claim: string;
    };
    /** Item */
    Item: {
      /** Description */
      description: string;
      /** Category */
      category: string;
      /** Amount */
      amount: number;
    };
    /** NewDecision */
    NewDecision: {
      decision: Components["schemas"]["DecisionKind"];
      /** Payout */
      payout: number;
      /** Reason */
      reason: string;
      /** Policy Section */
      policy_section: string;
    };
    /** NewFailure */
    NewFailure: {
      /** Thread Id */
      thread_id: string;
      /** Reason */
      reason: string;
    };
    /** NewPayment */
    NewPayment: {
      /** Amount */
      amount: number;
    };
    /** NewRun */
    NewRun: {
      /** Cap */
      cap: number | null;
    };
    /** NewSignOff */
    NewSignOff: {
      /** Handler Id */
      handler_id: string;
    };
    /** NewStep */
    NewStep: {
      /** Thread Id */
      thread_id: string;
      kind: Components["schemas"]["StepKind"];
      /** Text */
      text: string;
    };
    /** NewSummary */
    NewSummary: {
      /** Summary */
      summary: string;
    };
    /** NewTodos */
    NewTodos: {
      /** Todos */
      todos: Components["schemas"]["Todo"][];
    };
    /** Payment */
    Payment: {
      /** Amount */
      amount: number;
      /** Paid At */
      paid_at: string;
    };
    /** Plan */
    Plan: {
      /** Plan */
      plan: string;
      /** Name */
      name: string;
      /** Trip Cancellation Max */
      trip_cancellation_max: number;
      /** Trip Delay Waiting Hours */
      trip_delay_waiting_hours: number;
      /** Trip Delay Max */
      trip_delay_max: number;
      /** Baggage Delay Waiting Hours */
      baggage_delay_waiting_hours: number;
      /** Baggage Delay Max */
      baggage_delay_max: number;
      /** Baggage Max */
      baggage_max: number;
      /** Per Item Limit */
      per_item_limit: number;
      /** Passport Max */
      passport_max: number;
      /** Emergency Medical Max */
      emergency_medical_max: number;
      /** Deductible */
      deductible: number;
    };
    /** Policy */
    Policy: {
      /** Policy Id */
      policy_id: string;
      /** Customer Id */
      customer_id: string;
      plan: Components["schemas"]["Plan"];
      /** Add Ons */
      add_ons: Components["schemas"]["AddOn"][];
      /** Purchased On */
      purchased_on: string;
      /** Sold Through */
      sold_through: string;
      trip: Components["schemas"]["Trip"];
      /** Travelers */
      travelers: string[];
      /** Status */
      status: string;
    };
    /** PreviousClaim */
    PreviousClaim: {
      /** Claim Id */
      claim_id: string;
      /** Filed On */
      filed_on: string;
      /** Incident Date */
      incident_date: string;
      /** Claim Type */
      claim_type: string;
      /** Summary */
      summary: string;
      /** Outcome */
      outcome: string;
      /** Amount Paid */
      amount_paid: number;
    };
    /** QueueClaim */
    QueueClaim: {
      /** Claim Id */
      claim_id: string;
      /** Submitted On */
      submitted_on: string;
      /** Incident Date */
      incident_date: string;
      /** Claim Type */
      claim_type: string;
      /** Summary */
      summary: string;
      status: Components["schemas"]["Status"];
    };
    /** Run */
    Run: {
      /** Run Id */
      run_id: number;
      /** Cap */
      cap: number | null;
      /** Started At */
      started_at: string;
      /** Finished At */
      finished_at: string | null;
      /** Summary */
      summary: string | null;
      /** Todos */
      todos: Components["schemas"]["Todo"][];
    };
    /** Section */
    Section: {
      document_id: Components["schemas"]["DocumentId"];
      /** Number */
      number: number;
      /** Title */
      title: string;
      /** Markdown */
      markdown: string;
    };
    /** SectionTitle */
    SectionTitle: {
      document_id: Components["schemas"]["DocumentId"];
      /** Number */
      number: number;
      /** Title */
      title: string;
    };
    /** SignOff */
    SignOff: {
      /** Handler Id */
      handler_id: string;
      /** Handler Name */
      handler_name: string;
      /** Signed Off At */
      signed_off_at: string;
    };
    /**
     * Status
     * @enum {string}
     */
    Status:
      | "waiting"
      | "in_progress"
      | "waiting_for_sign_off"
      | "decided"
      | "left_for_handler";
    /** Step */
    Step: {
      /** Thread Id */
      thread_id: string;
      kind: Components["schemas"]["StepKind"];
      /** Text */
      text: string;
      /** Step Id */
      step_id: number;
      /** Claim Id */
      claim_id: string;
      /** Created At */
      created_at: string;
    };
    /**
     * StepKind
     * @enum {string}
     */
    StepKind: "tool_call" | "tool_result" | "message" | "read" | "failed";
    /** Todo */
    Todo: {
      /** Text */
      text: string;
      status: Components["schemas"]["TodoStatus"];
    };
    /**
     * TodoStatus
     * @enum {string}
     */
    TodoStatus: "to_do" | "in_progress" | "done" | "left_for_handler";
    /** Trip */
    Trip: {
      /** Destination */
      destination: string;
      /** Departs On */
      departs_on: string;
      /** Returns On */
      returns_on: string;
      /** Trip Cost */
      trip_cost: number;
    };
    /** ValidationError */
    ValidationError: {
      /** Location */
      loc: (string | number)[];
      /** Message */
      msg: string;
      /** Error Type */
      type: string;
      /** Input */
      input?: unknown;
      /** Context */
      ctx?: Record<string, never>;
    };
  };
  responses: never;
  parameters: never;
  requestBodies: never;
  headers: never;
  pathItems: never;
}
