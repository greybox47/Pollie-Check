export type Vote = "Yes" | "No" | "Absent" | "Not in Parliament" | "No recorded vote";

export interface PersonVote {
  chamber: "house" | "senate";
  vote: Vote;
  division?: string;
}

export interface PayLine {
  role: string;
  pct: number;
  amount: number;
  clause?: string;
  note?: string;
  items?: { item: string; office: string; pct: number; role: string }[];
  source?: string;
}

export interface Pay {
  base: number;
  ministerial: PayLine | null;
  officeHolder: PayLine | null;
  total: number;
  atLeast: boolean;
  unconfirmedRoles: string[];
  unpaidRoles: string[];
  electorateAllowance: { amount: number | null; basis: string; clause: string; areaSource?: string };
}

export interface Quarter {
  q: string;
  total: number;
  cats: Record<string, number>;
  repaid: number;
}

export interface Person {
  mpid: string;
  slug: string;
  name: string;
  chamber: "house" | "senate";
  party: string;
  partyFull: string;
  electorate: string | null;
  state: string;
  stateFull: string;
  aph: { url: string; checked: string };
  service: string[];
  born: string | null;
  electorateAreaKm2: number | null;
  roles: string[];
  pay: Pay;
  super: SuperInfo;
  votes: Record<string, PersonVote>;
  expenses: { office?: string; quarters: Quarter[]; last12: number | null };
  interests: {
    url: string; updated: string; checked: string; read?: string;
    kind: "senate" | "house" | "house-transcribed" | "house-scanned" | "house-pdf"; file?: string; formChanged?: boolean;
    counts?: [label: string, count: number, one: string, many: string, others: string[]][];
  } | null;
  photo: string | null;
}

export interface InterestEntry {
  t: string;
  who: "self" | "partner" | "children" | null;
  src: "statement" | "added" | "removal";
  date?: string | null;
  removed?: string;
  asWritten?: boolean;
  unsure?: boolean;
  crossed?: boolean;
  hand?: boolean;
  page?: number;
  withStatement?: boolean;
}
export interface Transcription {
  copied: string; pages: number; how: string; checked: string; notes: string[];
  copiedFrom: string; formChanged: boolean; copyFile: string;
}
export interface InterestCat { key: string; label: string; one: string; many: string; count: number; others: string[]; entries: InterestEntry[] }
export interface InterestFile { name: string; source: string; checked: string; read?: string; kind: string; how: string; cats: InterestCat[]; transcription?: Transcription }

export interface SuperInfo {
  scheme: "PCSS" | "PSA2004" | "BOTH" | null;
  firstElected: number | null;
  firstElectedSource: string;
  returned?: number | null;
  text?: string;
  psa?: { ratePct: number; salary: number; amount: number; atLeast: boolean };
  pcss?: {
    superSalary: number; pensionPct: number | null; pension: number | null; yearsAtLeast: number; anyAge: boolean;
    contributionPct: number; contribution: number; holdsPaidOffice: boolean;
    lumpSumNow: { amount: number; factor: number; age: number } | null;
  };
}

type Src = { label: string; url: string };
export interface SuperRules {
  sources: Record<string, Src>;
  psa2004: { rate_pct: number; source: string };
  sg: { rate_pct: number; from: string; source: string };
  public_service: { rate_pct: number; who: string; source: string };
  pcss: {
    closed: string;
    excluded_portion_of_base: { amount: number; clause: string; source: string };
    pension_pct: { max: number; max_at_years: number; para: string; source: string };
    any_age_if_joined_before: { date: string; otherwise_age: number; para: string; source: string };
    lump_sum: { max_share_pct: number; factor_to_65: number; para: string; source: string };
    spouse_share: { fraction: string; para: string; source: string };
    office_pension: { pct_per_year: number; cap_pct: number; para: string; source: string };
    member_contribution_pct: { first_18_years: number; after_18_years: number; para: string; source: string };
    indexed: { para: string; source: string };
  };
}

export interface Division {
  id: string;
  stage: string;
  checked: string;
  url: string;
  debate: string | null;
  hansard: string | null;
  when: string;
  outcome: string;
  question: string | null;
  yes: number;
  no: number;
  absent: number;
  fetched: string;
}

export interface Issue {
  id: string;
  short: string;
  topic: string;
  plain: string;
  bill: string;
  aph: string;
  aphUrl: string;
  house: { divisions: Division[]; note?: string | null };
  senate: { divisions: Division[]; note?: string | null };
}

export interface SiteData {
  meta: {
    built: string;
    membersChecked: string;
    counts: { total: number; house: number; senate: number };
    quarters: Record<string, { file: string; dataset: string; fetched: string; label: string }>;
    ipeaPage: string;
    pay: { base: number; sources: Record<string, { label: string; url: string; pdf?: string }> };
    super: SuperRules;
    sources: { id: string; label: string; url: string }[];
  };
  issues: Issue[];
  pending: { id: string; short: string; bill: string; aph: string; why: string }[];
  people: Person[];
}
