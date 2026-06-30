import assert from "node:assert/strict";
import test from "node:test";

import { formatTitle } from "../src/index.ts";

test("formatTitle trims repeated whitespace", () => {
  assert.equal(formatTitle("  Agent   Doctor  "), "Agent Doctor");
});
