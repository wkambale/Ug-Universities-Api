const baseUrl = (process.env.AUA_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");
const countryCode = (process.argv[2] || "UG").toUpperCase();
const applicantEmail = process.argv[3] || "";

async function run() {
  const params = new URLSearchParams({
    country: countryCode,
    is_active: "true",
    page_size: "15",
  });
  const listRes = await fetch(`${baseUrl}/api/v1/institutions?${params.toString()}`);
  if (!listRes.ok) {
    throw new Error(`Failed to fetch institutions: HTTP ${listRes.status}`);
  }
  const { data, pagination } = await listRes.json();
  console.log(`Eligible active institutions in ${countryCode}: ${pagination.total}`);
  for (const inst of data) {
    console.log(`- [${inst.id}] ${inst.name} (${inst.ownership}, ${inst.verification_status})`);
  }

  if (applicantEmail.includes("@")) {
    const domain = applicantEmail.split("@").pop();
    const lookupRes = await fetch(
      `${baseUrl}/api/v1/domains/lookup?${new URLSearchParams({ domain }).toString()}`
    );
    if (!lookupRes.ok) {
      throw new Error(`Domain lookup failed: HTTP ${lookupRes.status}`);
    }
    const { data: lookup } = await lookupRes.json();
    console.log("\nApplicant email domain lookup:");
    console.log(`Matched: ${lookup.matched} (${lookup.match_type})`);
    console.log(`Disclaimer: ${lookup.disclaimer}`);
  }
}

run().catch((err) => {
  console.error(err.message);
  process.exit(1);
});
