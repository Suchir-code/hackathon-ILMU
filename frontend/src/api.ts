import { createClient } from '@supabase/supabase-js';
import {
    type Job,
    type Agreement,
    type Terms,
    type Comparison,
    type FieldChange,
    type VersionHistory,
    type Key,
    type Risk,
    type PaymentRecord,
    type OutstandingPayment,
    type PaymentStatus,
    type UserProfile,
    type RightsResponse,
    type LegalRouting,
    diff,
    keys,
    empty,
    sample,
    updateSample,
    cents,
    money
} from './model';

export const demo = import.meta.env.VITE_DEMO_MODE !== 'false';
const base = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';
const url = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_ANON_KEY;
export const auth = url && key ? createClient(url, key) : null;

async function request<T>(
    path: string,
    method = 'GET',
    body?: unknown
): Promise<T> {
    const token = (
        await auth?.auth.getSession()
    )?.data.session?.access_token;

    const form = body instanceof FormData;

    const response = await fetch(
        base.replace(/\/+$/, '') + path,
        {
            method,
            headers: {
                ...(body !== undefined && !form
                    ? { 'Content-Type': 'application/json' }
                    : {}),
                ...(token
                    ? { Authorization: `Bearer ${token}` }
                    : {})
            },
            body:
                body === undefined
                    ? undefined
                    : form
                        ? body
                        : JSON.stringify(body),
            signal: AbortSignal.timeout(30000)
        }
    );

    if (!response.ok) {
        const error = await response.json().catch(() => null);

        const detail =
            typeof error?.detail === 'string'
                ? error.detail
                : Array.isArray(error?.detail)
                    ? error.detail
                        .map((item: { msg?: string }) =>
                            item.msg || 'Invalid input'
                        )
                        .join('; ')
                    : `Request failed (${response.status}).`;

        throw new Error(detail);
    }

    return response.json() as Promise<T>;
}

type BackendFields = Partial<
    Record<Exclude<Key, 'additional_obligations'>, string | null>
> & {
    additional_terms?: string | null;
    source_quotes?: Record<string, string>;
    uncertain_fields?: string[];
};

type BackendRisk = {
    assessment_status: Risk['assessment_status'];
    indicators: {
        type: string;
        explanation: string;
        evidence?: string | null;
    }[];
};


type BackendJob = {
    job_id: string;
    fields: BackendFields;
    missing_fields: string[];
    risk_assessment: BackendRisk;
    warnings?: string[];
};

type BackendAgreement = {
    agreement_id: string;
    version: number;
    status: Agreement['status'];
    fields: BackendFields;
    missing_fields: string[];
    risk_assessment?: BackendRisk | null;
    confirm_url?: string | null;
    created_at: string;
    confirmed_at?: string | null;
};

type BackendVersion = {
    id: string;
    version_number: number;
    is_locked: boolean;
    created_at: string;
};

type BackendAgreementSummary = {
    id: string;
    job_title?: string | null;
    hiring_party?: string | null;
    status: Agreement['status'];
    updated_at: string;
};

type BackendConfirmationLink = {
    confirm_url: string;
    expires_at: string;
    confirmation_method: 'platform_link';
};

type BackendPublicAgreement = Partial<Record<
    | 'job_title'
    | 'job_description'
    | 'hiring_party'
    | 'work_date'
    | 'start_time'
    | 'end_time'
    | 'work_location'
    | 'responsibilities'
    | 'payment_amount'
    | 'payment_unit'
    | 'payment_method'
    | 'payment_deadline',
    string | null
>> & {
    version_number: number;
};

type BackendConfirmationResult = {
    result: 'confirmed' | 'correction_requested';
};

type BackendComparison = {
    change_id: string | null;
    changes: FieldChange[];
    message: string;
};

type BackendRevision = {
    decision: 'accept' | 'reject';
    review_status: string;
    version?: number;
    status: Agreement['status'];
    message: string;
};

const id = () => crypto.randomUUID();

const now = () => new Date().toISOString();
let records: Agreement[] = [];
let demoProfile: UserProfile = {
    display_name: null,
    preferred_language: null,
    is_citizen_pr: null,
    worker_type: null,
    via_platform: null,
    service_category: null,
    work_region: null,
    whatsapp_phone: null
};
let links: Record<string, {
    id: string;
    version: string;
    expires: number;
}> = {};
const get = (i: string) => {
    const a = records.find(a => a.id === i);
    if (!a)
        throw Error('Agreement not found');
    return a;
};
const clone = <T,>(v: T): T => structuredClone(v);
const version = (terms: Terms, n: number) => ({
    id: id(),
    version_number: n,
    terms: clone(terms),
    created_at: now()
});

function demoPayment(i: string): PaymentRecord {
    const a = get(i);

    const v = a.versions.find(
        v => v.id === a.latest_confirmed_version_id
    );

    if (!v) {
        throw Error('Confirm agreement first.');
    }

    if (!v.terms.payment_amount) {
        throw Error('Payment amount has not been specified.');
    }

    const expected = cents(v.terms.payment_amount);
    const received = cents(a.received_amount);
    const outstanding = expected - received;

    const today = new Intl.DateTimeFormat('en-CA', {
        timeZone: 'Asia/Kuala_Lumpur',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit'
    }).format(new Date());

    const deadline = v.terms.payment_deadline;

    let status: PaymentStatus = 'pending';

    if (outstanding <= 0) {
        status = 'paid';
    } else if (
        deadline &&
        /^\d{4}-\d{2}-\d{2}$/.test(deadline) &&
        deadline < today
    ) {
        status = 'overdue';
    } else if (received > 0) {
        status = 'partially_paid';
    }

    return {
        agreement_id: i,
        payment_status: status,
        expected_amount: money(expected),
        received_amount: money(received),
        outstanding_amount: money(outstanding),
        payment_unit: v.terms.payment_unit,
        payment_deadline: deadline,
        last_updated_at: null
    };
}

export const api = {

    async getProfile(): Promise<UserProfile> {
        if (demo) {
            return clone(demoProfile);
        }

        return request<UserProfile>('/me');
    },

    async updateProfile(
        profile: UserProfile
    ): Promise<UserProfile> {
        if (
            profile.display_name &&
            profile.display_name.length > 100
        ) {
            throw Error(
                'Display name must not exceed 100 characters.'
            );
        }

        if (!demo) {
            return request<UserProfile>(
                '/me',
                'PATCH',
                profile
            );
        }

        demoProfile = {
            ...demoProfile,
            ...profile
        };

        return clone(demoProfile);
    },

    async getRights(
        useProfile = true
    ): Promise<RightsResponse> {
        if (!demo) {
            return request<RightsResponse>('/rights');
        }

        const p = useProfile ? demoProfile : {};

        let routing: LegalRouting = 'general';

        if (
            p.worker_type === 'part_time_employee' &&
            p.work_region === 'peninsular_labuan'
        ) {
            routing = 'employment_act';
        } else if (
            p.worker_type === 'per_job' &&
            p.is_citizen_pr === true &&
            (
                p.via_platform === true ||
                (
                    p.service_category != null &&
                    p.service_category !== 'other'
                )
            )
        ) {
            routing = 'gig_workers_act';
        }

        return {
            routing,
            reason:
                'Demo routing based on sample profile information.',
            rights: [],
            disclaimer:
                'General information, not legal advice.'
        };
    },

    async analyse(text: string, file: File | null): Promise<Job> {
        if (!demo) {
            if (file) {
                const form = new FormData();
                form.append('file', file);

                const result = await request<BackendJob>(
                    '/jobs/upload',
                    'POST',
                    form
                );

                return toFrontendJob(result);
            }

            const result = await request<BackendJob>(
                '/jobs/analyse',
                'POST',
                {
                    text,
                    source_type: 'text'
                }
            );

            return toFrontendJob(result, text);
        }

        if (file || text !== sample)
            throw Error('Demo only supports the supplied example. Live extraction requires the backend.');
        return {
            id: id(),
            normalised_text: text,
            terms: {
                ...empty,
                job_title: 'Event setup',
                responsibilities: 'Setup event',
                payment_amount: '150',
                currency: 'MYR'
            },
            missing_fields: [
                'hiring_party',
                'work_date',
                'working_duration',
                'payment_deadline',
                'payment_method'
            ],
            ambiguous_fields: [
                'work_date',
                'payment_deadline'
            ],
            source_references: {
                payment_amount: 'Upah RM150',
                job_title: 'setup event',
                responsibilities: 'setup event',
                work_date: 'Sabtu ni',
                payment_deadline: 'nanti bayar'
            },
            risk: {
                assessment_status: 'more_information_required',
                risk_indicators: [
                    {
                        label: 'Hiring party unknown',
                        explanation: 'The message does not identify the hiring party.'
                    }
                ],
                explanation: 'Sample assessment only; no live scam analysis.'
            }
        };
    },

    async clarify(j: Job, language: string, mode: string, instructions: string): Promise<{
        message: string;
    }> {
        if (!demo) {
            if (mode === 'negotiation') {
                return {
                    message: language === 'ms'
                        ? `Salam, boleh kita bincang semula terma kerja berikut? ${instructions} Terima kasih.`
                        : `Hello, could we discuss the following job terms? ${instructions} Thank you.`
                };
            }

            return request<{ message: string }>(
                `/jobs/${j.id}/clarification`,
                'POST',
                {
                    language: language === 'ms' ? 'ms' : 'en'
                }
            );
        }

        return {
            message: mode === 'negotiation' ? (language === 'ms' ? `Baik bos, boleh kita bincang semula? ${instructions} Terima kasih.` : `Could we discuss these terms? ${instructions} Thank you.`) : (language === 'ms' ? 'Baik bos, boleh sahkan waktu kerja dan tarikh bayaran? Terima kasih.' : 'Could you confirm the working hours and payment date? Thank you.')
        };
    },

    async list(): Promise<Agreement[]> {
        if (demo) {
            return clone(records);
        }

        const summaries = await request<BackendAgreementSummary[]>(
            '/agreements'
        );

        return Promise.all(
            summaries.map(item => this.detail(item.id))
        );
    },


    async detail(i: string): Promise<Agreement> {
        if (demo) {
            return clone(get(i));
        }

        const [card, versions] = await Promise.all([
            request<BackendAgreement>(`/agreements/${i}`),
            request<BackendVersion[]>(`/agreements/${i}/versions`)
        ]);

        const current = versions.find(
            v => v.version_number === card.version
        );

        if (!current) {
            throw new Error('Current agreement version not found.');
        }

        const confirmed = [...versions]
            .filter(v => v.is_locked)
            .sort((a, b) =>
                b.version_number - a.version_number
            )[0];

        return {
            id: card.agreement_id,
            status: card.status,
            versions: [
                {
                    id: current.id,
                    version_number: current.version_number,
                    terms: toFrontendTerms(card.fields),
                    created_at: current.created_at
                }
            ],
            latest_confirmed_version_id: confirmed?.id ?? null,
            received_amount: '0.00'
        };
    },

    async create(j: Job): Promise<Agreement> {
        if (!demo) {
            const fields = toBackendFields(j);

            if (fields.payment_amount) {
                fields.payment_amount = money(
                    cents(fields.payment_amount)
                );
            }

            const result = await request<BackendAgreement>(
                '/agreements',
                'POST',
                {
                    job_id: j.id,
                    fields
                }
            );

            return this.detail(result.agreement_id);
        }

        const a: Agreement = {
            id: id(),
            status: 'draft',
            versions: [
                version(j.terms, 1)
            ],
            latest_confirmed_version_id: null,
            received_amount: '0.00'
        };

        records.push(a);
        return clone(a);
    },

    async link(i: string): Promise<{
        token: string;
        confirm_url?: string;
        expires_at?: string;
    }> {
        if (!demo) {
            const result = await request<BackendConfirmationLink>(
                `/agreements/${i}/confirmation`,
                'POST'
            );

            const url = new URL(result.confirm_url);
            const token = url.pathname.split('/').filter(Boolean).at(-1);

            if (!token) {
                throw new Error('Invalid confirmation link.');
            }

            return {
                token,
                confirm_url: result.confirm_url,
                expires_at: result.expires_at
            };
        }

        const a = get(i);

        if (![
            'draft',
            'revision_pending'
        ].includes(a.status)) {
            throw Error('This agreement cannot be confirmed again.');
        }

        const token = id();

        links[token] = {
            id: i,
            version: a.versions.at(-1)!.id,
            expires: Date.now() + 7 * 24 * 60 * 60 * 1000
        };

        a.status = 'awaiting_confirmation';

        return {
            token
        };
    },

    async publicGet(token: string): Promise<{
        version: Agreement['versions'][number];
    }> {
        if (!demo) {
            const result = await request<BackendPublicAgreement>(
                `/confirm/${encodeURIComponent(token)}`
            );

            const {
                version_number,
                ...fields
            } = result;

            return {
                version: {
                    id: '',
                    version_number,
                    terms: toFrontendTerms(fields),
                    created_at: ''
                }
            };
        }

        const l = links[token];

        if (!l || l.expires < Date.now()) {
            throw Error('Invalid or expired demo link.');
        }

        const a = get(l.id);

        if (a.versions.at(-1)!.id !== l.version) {
            throw Error('Outdated link');
        }

        return {
            version: clone(a.versions.at(-1)!)
        };
    },

    async confirm(
        token: string,
        decision: string,
        comment: string
    ) {
        if (
            decision !== 'acknowledge' &&
            decision !== 'request_correction'
        ) {
            throw new Error('Invalid confirmation action.');
        }

        if (comment.length > 1000) {
            throw new Error('Note must not exceed 1000 characters.');
        }

        if (!demo) {
            return request<BackendConfirmationResult>(
                `/confirm/${encodeURIComponent(token)}`,
                'POST',
                {
                    action: decision,
                    note: comment.trim() || undefined
                }
            );
        }

        await this.publicGet(token);

        const l = links[token];
        const a = get(l.id);

        a.status = decision === 'acknowledge'
            ? 'confirmation_recorded'
            : 'revision_pending';

        if (decision === 'acknowledge') {
            a.latest_confirmed_version_id = l.version;

            a.confirmation = {
                method: 'demo platform',
                confirmed_at: now(),
                version_id: l.version
            };
        }

        delete links[token];

        return {
            result: decision === 'acknowledge'
                ? 'confirmed'
                : 'correction_requested'
        };
    },

    async compare(
        i: string,
        text: string
    ): Promise<Comparison> {
        if (!text.trim() || text.length > 10000) {
            throw Error(
                'Enter a message between 1 and 10,000 characters.'
            );
        }

        if (!demo) {
            const result = await request<BackendComparison>(
                `/agreements/${i}/changes/analyse`,
                'POST',
                { text }
            );

            const proposed: Terms = { ...empty };

            for (const change of result.changes) {
                const key = toFrontendKey(change.field);

                if (key) {
                    proposed[key] = change.new ?? null;
                }
            }

            return {
                original_version_id: '',
                proposed_terms: proposed,
                explanation: result.message,
                change_id: result.change_id,
                changes: result.changes
            };
        }

        const a = get(i);

        const v = a.versions.find(
            v => v.id === a.latest_confirmed_version_id
        );

        if (!v) {
            throw Error('Confirm an agreement first.');
        }

        if (text !== updateSample) {
            throw Error(
                'Demo supports the supplied change example only.'
            );
        }

        if (
            Number(v.terms.payment_amount) !== 150 ||
            v.terms.working_duration !== '6'
        ) {
            throw Error('Demo requires RM150 and 6 hours.');
        }

        const proposed: Terms = {
            ...v.terms,
            payment_amount: '120.00',
            working_duration: '9',
            responsibilities: 'Setup and cleaning',
            payment_deadline: null
        };

        const changes: FieldChange[] = diff(
            v.terms,
            proposed
        ).map(key => ({
            field: key,
            type: key === 'payment_amount'
                ? 'payment_decrease'
                : key === 'working_duration'
                    ? 'working_hours_change'
                    : 'other_change',
            old: v.terms[key],
            new: proposed[key],
            explanation_bm:
                `${v.terms[key] ?? '—'} → ${proposed[key] ?? '—'}`,
            explanation_en:
                `${v.terms[key] ?? '—'} → ${proposed[key] ?? '—'}`
        }));

        a.status = 'revision_pending';

        return {
            original_version_id: v.id,
            proposed_terms: proposed,
            explanation:
                'Sample: payment decreases by RM30 and duration increases by 3 hours.',
            change_id: id(),
            changes
        };
    },

    async revise(
        i: string,
        c: Comparison,
        decision: 'accept' | 'reject' = 'accept'
    ): Promise<void> {
        if (!c.change_id || !c.changes.length) {
            throw Error('No changes available for review.');
        }

        if (!demo) {
            await request<BackendRevision>(
                `/agreements/${i}/revisions`,
                'POST',
                {
                    change_id: c.change_id,
                    decision
                }
            );

            return;
        }

        const a = get(i);

        if (
            a.latest_confirmed_version_id !==
            c.original_version_id
        ) {
            throw Error('Confirmed version changed.');
        }

        if (a.status !== 'revision_pending') {
            throw Error('No pending revision to review.');
        }

        if (decision === 'reject') {
            a.status = 'confirmation_recorded';
            return;
        }

        a.versions.push(
            version(
                c.proposed_terms,
                a.versions.length + 1
            )
        );

        a.status = 'revision_pending';
    },

    async history(i: string): Promise<VersionHistory[]> {
        if (demo) {
            const a = get(i);

            const confirmedNumber = a.versions.find(
                v => v.id === a.latest_confirmed_version_id
            )?.version_number ?? 0;

            return clone(a.versions).map(v => ({
                ...v,
                is_locked:
                    v.version_number <= confirmedNumber
            }));
        }

        const [versions, card] = await Promise.all([
            request<BackendVersion[]>(
                `/agreements/${i}/versions`
            ),
            request<BackendAgreement>(
                `/agreements/${i}`
            )
        ]);

        return versions.map(v => ({
            ...v,
            terms: v.version_number === card.version
                ? toFrontendTerms(card.fields)
                : undefined
        }));
    },

    async getPayment(i: string): Promise<PaymentRecord> {
        if (demo) {
            return demoPayment(i);
        }

        return request<PaymentRecord>(
            `/agreements/${i}/payments`
        );
    },

    async payment(
        i: string,
        amount: string,
        note?: string
    ): Promise<PaymentRecord> {
        const n = cents(amount.trim());

        if (n <= 0) {
            throw Error(
                'Payment amount must be greater than zero.'
            );
        }

        if (note && note.length > 500) {
            throw Error(
                'Payment note must not exceed 500 characters.'
            );
        }

        if (!demo) {
            return request<PaymentRecord>(
                `/agreements/${i}/payments`,
                'POST',
                {
                    amount_received: money(n),
                    note: note?.trim() || null
                }
            );
        }

        const a = get(i);
        const current = demoPayment(i);

        const expected = cents(
            current.expected_amount || '0'
        );

        const received = cents(
            current.received_amount || '0'
        );

        if (n > expected * 10) {
            throw Error(
                'Payment amount is unusually large. Check the amount.'
            );
        }

        a.received_amount = money(received + n);

        return {
            ...demoPayment(i),
            last_updated_at: now()
        };
    },

    async outstandingPayments(): Promise<OutstandingPayment[]> {
        if (!demo) {
            return request<OutstandingPayment[]>(
                '/payments/outstanding'
            );
        }

        const result: OutstandingPayment[] = [];

        for (const a of records) {
            if (
                !a.latest_confirmed_version_id ||
                a.status === 'cancelled'
            ) {
                continue;
            }

            const v = a.versions.find(
                v => v.id === a.latest_confirmed_version_id
            );

            if (!v?.terms.payment_amount) {
                continue;
            }

            const p = demoPayment(a.id);

            if (p.payment_status !== 'paid') {
                result.push({
                    agreement_id: a.id,
                    job_title: v.terms.job_title,
                    payment_status: p.payment_status,
                    expected_amount: p.expected_amount,
                    received_amount: p.received_amount,
                    outstanding_amount: p.outstanding_amount,
                    payment_deadline: p.payment_deadline
                });
            }
        }

        return result.sort(
            (a, b) =>
                Number(b.payment_status === 'overdue') -
                Number(a.payment_status === 'overdue')
        );
    }
};

function toFrontendKey(field: string): Key | undefined {
    const mapped =
        field === 'additional_terms'
            ? 'additional_obligations'
            : field;

    return keys.find(key => key === mapped);
}

function toFrontendKeys(fields: string[]): Key[] {
    return fields
        .map(toFrontendKey)
        .filter((key): key is Key => key !== undefined);
}

function toFrontendTerms(fields: BackendFields): Terms {
    const terms: Terms = { ...empty };

    for (const key of keys) {
        terms[key] =
            key === 'additional_obligations'
                ? fields.additional_terms ?? null
                : fields[key] ?? null;
    }

    return terms;
}

function toBackendFields(job: Job): BackendFields {
    const {
        additional_obligations,
        ...remainingTerms
    } = job.terms;

    const sourceQuotes: Record<string, string> = {};

    for (const [key, value] of Object.entries(job.source_references)) {
        if (typeof value === 'string') {
            const backendKey =
                key === 'additional_obligations'
                    ? 'additional_terms'
                    : key;

            sourceQuotes[backendKey] = value;
        }
    }

    return {
        ...remainingTerms,
        additional_terms: additional_obligations,
        currency: remainingTerms.currency || 'MYR',
        source_quotes: sourceQuotes,
        uncertain_fields: job.ambiguous_fields.map(key =>
            key === 'additional_obligations'
                ? 'additional_terms'
                : key
        )
    };
}

function toFrontendRisk(risk: BackendRisk): Risk {
    return {
        assessment_status: risk.assessment_status,
        risk_indicators: risk.indicators.map(indicator => ({
            label: indicator.type.replace(/_/g, ' '),
            explanation: indicator.explanation,
            evidence: indicator.evidence
        })),
        explanation: ''
    };
}

function toFrontendJob(
    data: BackendJob,
    originalText = ''
): Job {
    const sourceReferences: Partial<Record<Key, string>> = {};

    for (const [field, quote] of Object.entries(
        data.fields.source_quotes ?? {}
    )) {
        const key = toFrontendKey(field);

        if (key) {
            sourceReferences[key] = quote;
        }
    }

    return {
        id: data.job_id,
        normalised_text: originalText,
        terms: toFrontendTerms(data.fields),
        missing_fields: toFrontendKeys(data.missing_fields),
        ambiguous_fields: toFrontendKeys(
            data.fields.uncertain_fields ?? []
        ),
        source_references: sourceReferences,
        risk: toFrontendRisk(data.risk_assessment),
        warnings: data.warnings ?? []
    };
}
