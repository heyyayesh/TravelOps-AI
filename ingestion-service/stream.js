const OPS_BACKEND_URL = process.env.OPS_BACKEND_URL || null; // e.g. http://localhost:8080/api/events

const recentEvents = [];
const MAX_RECENT = 200;
const sseClients = new Set();

function pushEvent(evt) {
  recentEvents.push(evt);
  if (recentEvents.length > MAX_RECENT) recentEvents.shift();

  const payload = `data: ${JSON.stringify(evt)}\n\n`;
  for (const res of sseClients) {
    res.write(payload);
  }

  if (OPS_BACKEND_URL) {
    fetch(OPS_BACKEND_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(evt),
    }).catch((err) => {
      console.warn(`[stream] failed to forward event to ops-backend: ${err.message}`);
    });
  }

  return evt;
}

function getRecentEvents(limit = 50) {
  return recentEvents.slice(-limit);
}

function subscribeSSE(res) {
  sseClients.add(res);
  return () => sseClients.delete(res);
}

module.exports = { pushEvent, getRecentEvents, subscribeSSE };
