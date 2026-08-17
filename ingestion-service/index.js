const express = require("express");
const cors = require("cors");
const apiRoutes = require("./routes/api");
const { randomEvent } = require("./generators/eventGenerator");
const { pushEvent } = require("./stream");

const app = express();
app.use(cors());
app.use(express.json());
app.use("/api", apiRoutes);

const PORT = process.env.PORT || 4001;

// Ambient background stream: emits a small trickle of realistic events even
// with nobody clicking anything, so the dashboard never looks empty during
// a demo lull. Rate is intentionally low — "storm mode" is what floods it.
const AMBIENT_INTERVAL_MS = parseInt(process.env.AMBIENT_INTERVAL_MS, 10) || 8000;
let ambientTimer = null;
function startAmbientStream() {
  if (ambientTimer) return;
  ambientTimer = setInterval(() => {
    pushEvent(randomEvent());
  }, AMBIENT_INTERVAL_MS);
  console.log(`[ingestion-service] ambient event stream running every ${AMBIENT_INTERVAL_MS}ms`);
}
function stopAmbientStream() {
  clearInterval(ambientTimer);
  ambientTimer = null;
}

app.post("/api/stream/pause", (req, res) => {
  stopAmbientStream();
  res.json({ streaming: false });
});
app.post("/api/stream/resume", (req, res) => {
  startAmbientStream();
  res.json({ streaming: true });
});

app.listen(PORT, () => {
  console.log(`[ingestion-service] listening on http://localhost:${PORT}`);
  startAmbientStream();
});
