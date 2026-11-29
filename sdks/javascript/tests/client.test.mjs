import assert from "node:assert/strict";
import test from "node:test";
import { AfricanUniversitiesClient, AfricanUniversitiesError } from "../dist/index.js";

function createMockFetch() {
  return async (url) => {
    const parsed = new URL(String(url));
    if (parsed.pathname === "/api/v1/institutions") {
      return new Response(
        JSON.stringify({
          status: "success",
          data: [
            {
              id: "AUA-UG-000028",
              slug: "makerere-university-ug",
              name: "Makerere University",
              country: { code: "UG", name: "Uganda" },
              institution_type: "university",
              ownership: "public",
              status: "active",
              verification_status: "partially_verified",
            },
          ],
          pagination: { page: 1, page_size: 10, total: 1, total_pages: 1 },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }
    if (parsed.pathname === "/api/v1/domains/lookup") {
      return new Response(
        JSON.stringify({
          status: "success",
          data: {
            query_domain: parsed.searchParams.get("domain"),
            matched: true,
            match_type: "parent_domain",
            matched_domain: "uonbi.ac.ke",
            verification_status: "unverified",
            disclaimer: "Does not verify individual student affiliation.",
          },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }
    if (parsed.pathname === "/api/v1/stats/countries") {
      return new Response(
        JSON.stringify({
          status: "success",
          data: {
            countries_in_scope: 54,
            countries_with_published_data: 7,
            by_coverage_status: { published: 1, partial: 6, source_mapped: 33, not_started: 14 },
            by_subregion: { "Eastern Africa": 73 },
          },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }
    if (parsed.pathname === "/api/v1/institutions/ratelimited") {
      return new Response(
        JSON.stringify({ status: "error", code: 429, message: "Rate limit exceeded" }),
        { status: 429, headers: { "Content-Type": "application/json", "Retry-After": "15" } }
      );
    }
    return new Response(
      JSON.stringify({ status: "error", code: 404, message: "Institution not found." }),
      { status: 404, headers: { "Content-Type": "application/json" } }
    );
  };
}

test("listInstitutions, lookupDomain, and getCountryCoverageStats parse typed responses", async () => {
  const client = new AfricanUniversitiesClient({
    baseUrl: "https://api.example.org",
    fetchImpl: createMockFetch(),
  });

  const page = await client.listInstitutions({ country: "UG", ownership: "public", pageSize: 10 });
  assert.equal(page.data.length, 1);
  assert.equal(page.data[0].id, "AUA-UG-000028");

  const lookup = await client.lookupDomain("students.uonbi.ac.ke");
  assert.equal(lookup.matched, true);
  assert.equal(lookup.match_type, "parent_domain");

  const stats = await client.getCountryCoverageStats();
  assert.equal(stats.countries_in_scope, 54);
  assert.equal(stats.countries_with_published_data, 7);
});

test("maps 404 and 429 responses to AfricanUniversitiesError with retryAfter", async () => {
  const client = new AfricanUniversitiesClient({
    baseUrl: "https://api.example.org",
    fetchImpl: createMockFetch(),
  });

  await assert.rejects(
    () => client.getInstitution("missing"),
    (err) => err instanceof AfricanUniversitiesError && err.statusCode === 404
  );

  await assert.rejects(
    () => client.getInstitution("ratelimited"),
    (err) =>
      err instanceof AfricanUniversitiesError && err.statusCode === 429 && err.retryAfter === 15
  );
});
