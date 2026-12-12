const { readFileSync } = require("node:fs");
const { parseEnv } = require("node:util");
const providers = ["Gemini", "OpenAI"];
module.exports = function keyStore(path) {
  const session = new Map();
  function configured() {
    try {
      const env = parseEnv(readFileSync(path, "utf8"));
      return new Set(
        providers.filter((p) => env[p.toUpperCase() + "_API_KEY"]?.trim()),
      );
    } catch (error) {
      if (error.code === "ENOENT") return new Set();
      throw new Error("Cannot read key settings");
    }
  }
  return function status(provider, value) {
    const locked = configured();
    for (const p of locked) session.delete(p);
    if (provider !== undefined) {
      if (
        !providers.includes(provider) ||
        locked.has(provider) ||
        typeof value !== "string"
      )
        throw new Error("Field unavailable");
      const key = value.trim();
      if (key) session.set(provider, key);
      else session.delete(provider);
    }
    return Object.fromEntries(
      providers.map((p) => [
        p,
        locked.has(p) ? "env" : session.has(p) ? "session" : "empty",
      ]),
    );
  };
};
