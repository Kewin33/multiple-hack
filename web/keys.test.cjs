const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const create = require("./keys.cjs");
test("Provider status, locked values and session lifetime", (t) => {
  const dir = fs.mkdtempSync(path.join(require("node:os").tmpdir(), "marble-"));
  t.after(() => fs.rmSync(dir, { recursive: true }));
  const file = path.join(dir, ".env");
  const keys = create(file);
  assert.deepEqual(keys(), { Gemini: "empty", OpenAI: "empty" });
  fs.writeFileSync(
    file,
    'GEMINI_API_KEY="example"\nOPENAI_API_KEY=  # empty\n',
  );
  assert.throws(() => keys("Gemini", "replace"));
  assert.deepEqual(keys("OpenAI", "example2"), {
    Gemini: "env",
    OpenAI: "session",
  });
  assert.equal(keys().OpenAI, "session");
  assert.equal(create(file)().OpenAI, "empty");
  assert.equal(keys("OpenAI", "").OpenAI, "empty");
  fs.appendFileSync(file, "OPENAI_API_KEY=example3\n");
  assert.deepEqual(keys(), { Gemini: "env", OpenAI: "env" });
});
