const express = require("express");
const router = express.Router();

const flights = require("../mockData/flights.json");
const vendors = require("../mockData/vendors.json");
const passengers = require("../mockData/passengers.json");
const { randomEvent, simulateSingleDisruption, simulateStorm } = require("../generators/eventGenerator");
const { pushEvent, getRecentEvents, subscribeSSE } = require("../stream");

router.get("/health", (req, res) => res.json({ ok: true, service: "ingestion-service" }));

router.get("/flights", (req, res) => res.json(flights));
router.get("/vendors", (req, res) => res.json(vendors));
router.get("/passengers", (req, res) => res.json(passengers));

// pull the last N events (useful before WebSocket/SSE wiring is done on the frontend)
router.get("/events/recent", (req, res) => {
  const limit = parseInt(req.query.limit, 10) || 50;
  res.json(getRecentEvents(limit));
});

// live stream via Server-Sent Events — simplest thing that works cross-service
// without needing Redis pub/sub wired up yet (that's a Day 2+ upgrade).
router.get("/events/stream", (req, res) => {
  res.set({
    "Content-Type": "text/event-stream",
    "Cache-Control": "no-cache",
    Connection: "keep-alive",
  });
  res.flushHeaders();
  const unsubscribe = subscribeSSE(res);
  req.on("close", unsubscribe);
});

// manually fire one random background event (handy for testing without waiting)
router.post("/simulate/tick", (req, res) => {
  const evt = randomEvent();
  pushEvent(evt);
  res.status(201).json(evt);
});

// demo trigger: force one specific flight to disrupt right now
router.post("/simulate/disruption", (req, res) => {
  const { flightId, cause } = req.body || {};
  const evt = simulateSingleDisruption(flightId, cause);
  pushEvent(evt);
  res.status(201).json(evt);
});

// "Storm Day" — floods the stream with correlated disruptions around one hub
router.post("/simulate/storm", (req, res) => {
  const count = parseInt(req.body?.count, 10) || 30;
  const { hub, events } = simulateStorm(count);
  events.forEach((e, i) => setTimeout(() => pushEvent(e), i * 150));
  res.status(202).json({ message: `Storm simulation started around ${hub}`, hub, eventCount: events.length });
});

module.exports = router;
