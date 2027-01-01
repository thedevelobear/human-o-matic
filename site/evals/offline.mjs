// Loaded into promptfoo before it starts (`node --import`): with its telemetry off it still sends one
// event that says so, with an ID of this computer's, so nothing goes to its own hosts.

const network = globalThis.fetch;
globalThis.fetch = async (url, init) => {
  const { hostname } = new URL(url instanceof Request ? url.url : url);
  if (/(^|\.)promptfoo\.(app|dev)$/.test(hostname)) {
    throw new Error(`nothing is sent to ${hostname}`);
  }
  return network(url, init);
};
