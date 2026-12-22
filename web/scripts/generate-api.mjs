import { writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import openapiTS, { astToString } from "openapi-typescript";

const backendUrl = process.env.BACKEND_OPENAPI_URL ?? "http://localhost:8000/openapi.json";
const currentDir = path.dirname(fileURLToPath(import.meta.url));
const outPath = path.resolve(currentDir, "../src/lib/api-types.ts");

const response = await fetch(backendUrl);
if (!response.ok) {
  throw new Error(`Failed to fetch OpenAPI schema: ${response.status}`);
}
const schema = await response.json();
const ast = await openapiTS(schema, { commentHeader: "" });
const output = astToString(ast).replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "").trim() + "\n";
writeFileSync(outPath, output, "utf8");
console.log(`Generated ${outPath}`);
