export const fields = {
    job_title: 'Job title',
    job_description: 'Job description',
    hiring_party: 'Hiring party',
    worker_name: 'Worker name',
    work_date: 'Work date',
    start_time: 'Start time',
    end_time: 'End time',
    working_duration: 'Working duration',
    work_location: 'Work location',
    responsibilities: 'Responsibilities',
    payment_amount: 'Payment amount',
    payment_unit: 'Payment unit',
    currency: 'Currency',
    payment_method: 'Payment method',
    payment_deadline: 'Payment deadline',
    additional_obligations: 'Additional obligations',
    benefits: 'Benefits'
};

export type Key = keyof typeof fields;

export const keys = Object.keys(fields) as Key[];

export type Terms = Record<Key, string | null>;

export const empty = Object.fromEntries(keys.map(k => [k, null])) as Terms;

export type Status = 'draft' | 'awaiting_confirmation' | 'confirmation_recorded' | 'acknowledgement_submitted' | 'revision_pending' | 'cancelled';

export type Risk = {
    assessment_status:
        | 'warning_signs_detected'
        | 'more_information_required'
        | 'no_warning_signs_identified';

    risk_indicators: {
        label: string;
        explanation: string;
        evidence?: string | null;
    }[];

    explanation: string;
};

export type Job = {
    id: string;
    normalised_text: string;
    terms: Terms;
    missing_fields: Key[];
    ambiguous_fields: Key[];
    source_references: Partial<Record<Key, string>>;
    risk: Risk;
    warnings?: string[];
};

export type Version = {
    id: string;
    version_number: number;
    terms: Terms;
    created_at: string;
};

export type VersionHistory = {
    id: string;
    version_number: number;
    created_at: string;
    is_locked: boolean;
    terms?: Terms;
};

export type Agreement = {
    id: string;
    status: Status;
    versions: Version[];
    latest_confirmed_version_id: string | null;
    confirmation?: {
        method: string;
        confirmed_at: string;
        version_id: string;
    };
    received_amount: string;
};

export type PaymentStatus =
    | 'paid'
    | 'partially_paid'
    | 'overdue'
    | 'pending';

export type PaymentRecord = {
    agreement_id: string;
    payment_status: PaymentStatus;
    expected_amount?: string | null;
    payment_unit?: string | null;
    received_amount?: string | null;
    outstanding_amount?: string | null;
    payment_deadline?: string | null;
    last_updated_at?: string | null;
};

export type OutstandingPayment = {
    agreement_id: string;
    job_title?: string | null;
    payment_status: PaymentStatus;
    expected_amount?: string | null;
    received_amount?: string | null;
    outstanding_amount?: string | null;
    payment_deadline?: string | null;
};

export type FieldChange = {
    field: string;
    type: string;
    old?: string | null;
    new: string | null;
    explanation_bm: string;
    explanation_en: string;
    hours_delta?: number | null;
};

export type Comparison = {
    original_version_id: string;
    proposed_terms: Terms;
    explanation: string;
    change_id: string | null;
    changes: FieldChange[];
};

export type WorkerType =
    | 'per_job'
    | 'part_time_employee';

export type WorkRegion =
    | 'peninsular_labuan'
    | 'sabah'
    | 'sarawak';

export type ServiceCategory =
    | 'acting'
    | 'film_production'
    | 'music'
    | 'aesthetic'
    | 'translation'
    | 'journalism'
    | 'prenatal_postnatal_care'
    | 'elderly_palliative_rehab_care'
    | 'photography_videography'
    | 'other';

export type UserProfile = {
    display_name?: string | null;
    preferred_language?: 'ms' | 'en' | null;
    is_citizen_pr?: boolean | null;
    worker_type?: WorkerType | null;
    via_platform?: boolean | null;
    service_category?: ServiceCategory | null;
    work_region?: WorkRegion | null;
    whatsapp_phone?: string | null;
};

export type LegalRouting =
    | 'gig_workers_act'
    | 'employment_act'
    | 'general';

export type LegalRight = {
    law: string;
    title: string;
    summary: string;
    source_name: string;
    source_url: string;
    verified: boolean;
};

export type RightsResponse = {
    routing: LegalRouting;
    reason: string;
    rights: LegalRight[];
    disclaimer: string;
};

export const sample = 'Sabtu ni boleh tolong setup event? Upah RM150, nanti bayar.';

export const updateSample = 'Actually boleh stay lagi 3 jam untuk kemas sekali? Upah RM120 je ya, bayar bulan depan.';

export const diff = (a: Terms, b: Terms) => keys.filter(k => a[k] !== b[k]);

export const cents = (s: string) => { if (!/^\d+(\.\d{1,2})?$/.test(s))
    throw Error('Enter a valid amount with up to two decimal places.'); const [a, b = ''] = s.split('.'); const n = Number(a) * 100 + Number(b.padEnd(2, '0')); if (!Number.isSafeInteger(n))
    throw Error('Amount too large'); return n; };

export const money = (n: number) => (n / 100).toFixed(2);