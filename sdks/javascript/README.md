# African Universities API JavaScript and TypeScript SDK

Zero-dependency typed client library for Node 18+ and modern browsers using the standard `fetch` API.

## Usage

```javascript
import { AfricanUniversitiesClient } from "./dist/index.js";

const client = new AfricanUniversitiesClient({
  baseUrl: "http://127.0.0.1:8000",
});

const page = await client.listInstitutions({ country: "UG", ownership: "public", pageSize: 5 });
console.log(page.data.map((item) => item.name));

const lookup = await client.lookupDomain("students.uonbi.ac.ke");
console.log(lookup.matched, lookup.match_type, lookup.disclaimer);
```

## Build and test

```bash
cd sdks/javascript
npm install
npm run typecheck
npm test
```
