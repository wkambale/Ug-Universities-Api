export interface ApiMeta {
  api_version: string;
  dataset_version: string;
}

export interface PaginationMeta {
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
  next?: string | null;
  previous?: string | null;
}

export interface CountrySummary {
  code: string;
  name: string;
  subregion?: string | null;
}

export interface RegulatoryAuthority {
  id?: number;
  name: string;
  abbreviation?: string | null;
  website?: string | null;
  authority_type?: string | null;
}

export interface CountryDetail {
  code: string;
  alpha3: string;
  numeric_code: string;
  name: string;
  official_name: string;
  region: string;
  subregion: string;
  coverage_status: string;
  institution_count: number;
  verified_institution_count: number;
  authorities?: RegulatoryAuthority[];
}

export interface Campus {
  id?: number;
  name: string;
  campus_type: string;
  address?: string | null;
  city: string;
  region?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  is_main_campus: boolean;
  status: string;
}

export interface DomainRecord {
  domain: string;
  domain_type: string;
  verification_status: string;
  is_primary: boolean;
  last_verified_at?: string | null;
}

export interface Institution {
  id: string;
  slug: string;
  name: string;
  official_name?: string | null;
  abbreviation?: string | null;
  country: CountrySummary;
  institution_type: string;
  ownership: string;
  status: string;
  verification_status: string;
  primary_website?: string | null;
  established_year?: number | null;
  campuses?: Campus[];
  domains?: DomainRecord[];
}

export interface InstitutionListPage {
  status: "success";
  data: Institution[];
  pagination?: PaginationMeta;
  meta?: ApiMeta;
}

export interface DomainLookupResult {
  query_domain: string;
  matched: boolean;
  match_type: string;
  matched_domain?: string | null;
  domain_type?: string | null;
  verification_status?: string | null;
  institution?: Institution | null;
  disclaimer: string;
}

export interface NearbyCampusHit {
  institution_id: string;
  institution_name: string;
  campus_name: string;
  city: string;
  country: string;
  latitude: number;
  longitude: number;
  distance_km: number;
}

export interface CountryCoverageStats {
  countries_in_scope: number;
  countries_with_published_data: number;
  by_coverage_status: Record<string, number>;
  by_subregion: Record<string, number>;
}

export interface InstitutionStats {
  total_institutions: number;
  active_institutions: number;
  by_institution_type: Record<string, number>;
  by_ownership: Record<string, number>;
  by_verification_status: Record<string, number>;
  verified_domains: number;
  total_campuses: number;
  records_awaiting_review: number;
  last_updated?: string | null;
}

export interface ListInstitutionsOptions {
  country?: string;
  institutionType?: string;
  ownership?: string;
  accreditationStatus?: string;
  verificationStatus?: string;
  city?: string;
  region?: string;
  isActive?: boolean;
  hasVerifiedDomain?: boolean;
  search?: string;
  ordering?: string;
  page?: number;
  pageSize?: number;
}

export interface ClientOptions {
  baseUrl?: string;
  adminToken?: string;
  fetchImpl?: typeof fetch;
}
