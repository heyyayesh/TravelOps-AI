const flights = require("../mockData/flights.json");

const CAUSES = ["WEATHER", "MECHANICAL", "CREW", "ATC", "OVERBOOKING"];
const WEATHER_CONDITIONS = ["THUNDERSTORM", "FOG", "HIGH_WINDS", "HEAVY_RAIN"];

let eventSeq = 1;
function nextEventId() {
  return `evt_${(eventSeq++).toString(36)}_${Date.now().toString(36).slice(-4)}`;
}

function randInt(min, max) {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}
function pick(arr) {
  return arr[Math.floor(Math.random() * arr.length)];
}

/**
 * Builds one FlightEvent for a given flight. If `forceDisruption` is set,
 * the flight is guaranteed to be delayed/cancelled (used for demo triggers
 * and storm mode). Otherwise the flight's baseOtp decides the odds, so the
 * stream feels statistically realistic rather than random noise.
 */
function buildEvent(flight, { forceDisruption = false, forcedCause = null, minSeverity = 1 } = {}) {
  const onTimeRoll = Math.random();
  const isDisrupted = forceDisruption || onTimeRoll > flight.baseOtp;

  const passengerCount = Math.round(flight.passengerCapacity * (0.72 + Math.random() * 0.25));
  const fareClassBreakdown = {
    economy: Math.round(passengerCount * flight.fareClassSplit.economy),
    premium: Math.round(passengerCount * flight.fareClassSplit.premium),
    business: Math.round(passengerCount * flight.fareClassSplit.business),
  };

  if (!isDisrupted) {
    return {
      eventId: nextEventId(),
      flightId: flight.flightId,
      carrier: flight.carrier,
      route: flight.route,
      status: "ON_TIME",
      delayMinutes: 0,
      cause: null,
      passengerCount,
      fareClassBreakdown,
      connectingPassengers: Math.round(passengerCount * 0.15),
      weatherContext: null,
      timestamp: new Date().toISOString(),
    };
  }

  const cause = forcedCause || pick(CAUSES);
  const cancelled = Math.random() < 0.12 && cause !== "OVERBOOKING";
  const severity = Math.max(minSeverity, randInt(1, 4));
  const delayMinutes = cancelled ? 0 : Math.min(600, severity * randInt(35, 95));

  return {
    eventId: nextEventId(),
    flightId: flight.flightId,
    carrier: flight.carrier,
    route: flight.route,
    status: cancelled ? "CANCELLED" : "DELAYED",
    delayMinutes,
    cause,
    passengerCount,
    fareClassBreakdown,
    connectingPassengers: Math.round(passengerCount * 0.15),
    weatherContext:
      cause === "WEATHER" ? { condition: pick(WEATHER_CONDITIONS), severity } : null,
    timestamp: new Date().toISOString(),
  };
}

function randomEvent() {
  return buildEvent(pick(flights));
}

function simulateSingleDisruption(flightId, cause) {
  const flight = flights.find((f) => f.flightId === flightId) || pick(flights);
  return buildEvent(flight, { forceDisruption: true, forcedCause: cause || null, minSeverity: 2 });
}

/**
 * "Storm Day" mode: picks a cluster of flights sharing a route/hub and forces
 * weather disruptions across them in quick succession — this is the Day 4 demo
 * centerpiece, wired here from Day 1 so the endpoint exists early.
 */
function simulateStorm(count = 30) {
  const hubCodes = ["DEL", "BOM", "BLR", "DXB"];
  const targetHub = pick(hubCodes);
  const affected = flights.filter(
    (f) => f.route.origin === targetHub || f.route.destination === targetHub
  );
  const pool = affected.length ? affected : flights;

  const events = [];
  for (let i = 0; i < count; i++) {
    const flight = pool[i % pool.length];
    events.push(buildEvent(flight, { forceDisruption: true, forcedCause: "WEATHER", minSeverity: 3 }));
  }
  return { hub: targetHub, events };
}

module.exports = { randomEvent, simulateSingleDisruption, simulateStorm, buildEvent };
