import type {
  ClientOptions,
  CountryCoverageStats,
  CountryDetail,
  DomainLookupResult,
  Institution,
  InstitutionListPage,
  InstitutionStats,
  ListInstitutionsOptions,
  NearbyCampusHit,
  RegulatoryAuthority,
} from "./types.js";

export class AfricanUniversitiesError extends Error {
  public readonly statusCode: number | undefined;
  public readonly retryAfter: number | undefined;

  constructor(message: string, statusCode?: number, retryAfter?: number) {
    super(message);
    this.name = "AfricanUniversitiesError";
    this.statusCode = statusCode;
    this.retryAfter = retryAfter;
  }
}

export class AfricanUniversitiesClient {
  private readonly baseUrl: string;
  private readonly adminToken: string | undefined;
  private readonly fetchImpl: typeof fetch;

  constructor(options: ClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
    this.adminToken = options.adminToken;
    this.fetchImpl = options.fetchImpl ?? globalThis.fetch;
  }

  private buildHeaders(): Record<string, string> {
    const headers: Record<string, string> = { Accept: "application/json" };
    if (this.adminToken) {
      headers.Authorization = `Bearer ${this.adminToken}`;
    }
    return headers;
  }

  private async requestJson<T>(
    path: string,
    params?: Record<string, string | number | boolean | undefined>
  ): Promise<T> {
    const searchParams = new URLSearchParams();
    if (params) {
      for (const [key, value] of Object.entries(params)) {
        if (value !== undefined && value !== "") {
          searchParams.set(key, String(value));
        }
      }
    }
    const query = searchParams.toString();
    const url = query ? `${this.baseUrl}${path}?${query}` : `${this.baseUrl}${path}`;

    const response = await this.fetchImpl(url, {
      method: "GET",
      headers: this.buildHeaders(),
    });

    if (!response.ok) {
      let message = `HTTP ${response.status}`;
      try {
        const body = (await response.json()) as { message?: string };
        if (body && typeof body.message === "string") {
          message = body.message;
        }
      } catch {
        // Keep generic status text when response body is not JSON
      }
      if (response.status === 401 || response.status === 403) {
        throw new AfricanUniversitiesError(
          `Authentication failed (${response.status}).`,
          response.status
        );
      }
      const retryHeader = response.headers.get("Retry-After");
      const retryAfter =
        retryHeader && /^\d+$/.test(retryHeader) ? Number.parseInt(retryHeader, 10) : undefined;
      throw new AfricanUniversitiesError(message, response.status, retryAfter);
    }

    return (await response.json()) as T;
  }

  async listInstitutions(options: ListInstitutionsOptions = {}): Promise<InstitutionListPage> {
    return this.requestJson<InstitutionListPage>("/api/v1/institutions", {
      country: options.country,
      institution_type: options.institutionType,
      ownership: options.ownership,
      accreditation_status: options.accreditationStatus,
      verification_status: options.verificationStatus,
      city: options.city,
      region: options.region,
      is_active: options.isActive,
      has_verified_domain: options.hasVerifiedDomain,
      search: options.search,
      ordering: options.ordering,
      page: options.page,
      page_size: options.pageSize,
    });
  }

  async searchInstitutions(
    query: string,
    options: { country?: string; page?: number; pageSize?: number } = {}
  ): Promise<InstitutionListPage> {
    return this.requestJson<InstitutionListPage>("/api/v1/institutions/search", {
      q: query,
      country: options.country,
      page: options.page,
      page_size: options.pageSize,
    });
  }

  async getInstitution(identifier: string): Promise<Institution> {
    const payload = await this.requestJson<{ data: Institution }>(
      `/api/v1/institutions/${encodeURIComponent(identifier)}`
    );
    return payload.data;
  }

  async listCountries(options: { subregion?: string; coverageStatus?: string } = {}): Promise<
    CountryDetail[]
  > {
    const payload = await this.requestJson<{ data: CountryDetail[] }>("/api/v1/countries", {
      subregion: options.subregion,
      coverage_status: options.coverageStatus,
    });
    return payload.data;
  }

  async getCountry(code: string): Promise<CountryDetail> {
    const payload = await this.requestJson<{ data: CountryDetail }>(
      `/api/v1/countries/${encodeURIComponent(code.toUpperCase())}`
    );
    return payload.data;
  }

  async lookupDomain(domain: string): Promise<DomainLookupResult> {
    const payload = await this.requestJson<{ data: DomainLookupResult }>("/api/v1/domains/lookup", {
      domain,
    });
    return payload.data;
  }

  async listAuthorities(country?: string): Promise<RegulatoryAuthority[]> {
    const payload = await this.requestJson<{ data: RegulatoryAuthority[] }>(
      "/api/v1/accreditation/authorities",
      { country }
    );
    return payload.data;
  }

  async geoNearby(
    lat: number,
    lng: number,
    options: { radiusKm?: number; limit?: number } = {}
  ): Promise<NearbyCampusHit[]> {
    const payload = await this.requestJson<{ data: NearbyCampusHit[] }>("/api/v1/geo/nearby", {
      lat,
      lng,
      radius_km: options.radiusKm,
      limit: options.limit,
    });
    return payload.data;
  }

  async getCountryCoverageStats(): Promise<CountryCoverageStats> {
    const payload = await this.requestJson<{ data: CountryCoverageStats }>(
      "/api/v1/stats/countries"
    );
    return payload.data;
  }

  async getInstitutionStats(): Promise<InstitutionStats> {
    const payload = await this.requestJson<{ data: InstitutionStats }>(
      "/api/v1/stats/institutions"
    );
    return payload.data;
  }
}
