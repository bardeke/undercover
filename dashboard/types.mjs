// Writes the dashboard's types from the backend's OpenAPI schema, read from
// stdin, or with --check, fails if dashboard/src/schema.d.ts is out of date.
import { readFileSync, writeFileSync } from "node:fs";
import process from "node:process";
import openapiTS, { astToString } from "openapi-typescript";
import prettier from "prettier";
import ts from "typescript";

const OUTPUT = "dashboard/src/schema.d.ts";
const HEADER =
  "// Made by `npm run types` from the backend's OpenAPI schema: don't edit.\n";

// The dashboard needs the backend's models, so only `components` is written,
// named in PascalCase as the dashboard names its types.
const components = (await openapiTS(process.stdin)).filter(
  (node) => ts.isInterfaceDeclaration(node) && node.name.text === "components",
);
const nodes = ts.transform(components, [
  (context) => (root) => {
    /** @type {(node: ts.Node) => ts.Node} */
    const rename = (node) =>
      ts.isIdentifier(node) && node.text === "components"
        ? ts.factory.createIdentifier("Components")
        : ts.visitEachChild(node, rename, context);
    return ts.visitNode(root, rename);
  },
]).transformed;
const types = await prettier.format(HEADER + astToString(nodes), {
  ...(await prettier.resolveConfig(OUTPUT)),
  filepath: OUTPUT,
});

if (!process.argv.includes("--check")) {
  writeFileSync(OUTPUT, types);
} else if (readFileSync(OUTPUT, "utf8") !== types) {
  process.stderr.write(`${OUTPUT} is out of date: run npm run types\n`);
  process.exit(1);
}
