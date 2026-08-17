// Run once with `node build-seed-data.js` to (re)generate flights.json, vendors.json,
// passengers.json. Deterministic (seeded) so the dataset is stable across the team.
const fs = require("fs");
const path = require("path");

const airports = require("./airports.json");
const carriers = require("./carriers.json");

// tiny seeded PRNG so everyone on the team gets identical mock data
function mulberry32(seed) {
  return function () {
    seed |= 0; seed = (seed + 0x6D2B79F5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rand = mulberry32(42);
const pick = (arr) => arr[Math.floor(rand() * arr.length)];
const randInt = (min, max) => Math.floor(rand() * (max - min + 1)) + min;

const hubs = airports.filter((a) => a.hub);
const nonHubs = airports;

const flights = [];
let flightNum = 100;
for (let i = 0; i < 24; i++) {
  const carrier = pick(carriers);
  let origin = pick(nonHubs);
  let destination = pick(nonHubs);
  while (destination.code === origin.code) destination = pick(nonHubs);

  const hour = randInt(5, 22);
  const minute = pick([0, 15, 30, 45]);
  const durationMin = randInt(70, 480);

  flights.push({
    flightId: `${carrier.code}${flightNum++}`,
    carrier: carrier.name,
    carrierCode: carrier.code,
    baseOtp: carrier.baseOtp,
    route: { origin: origin.code, destination: destination.code },
    scheduledDepartureLocal: `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`,
    durationMinutes: durationMin,
    passengerCapacity: pick([144, 168, 180, 220]),
    fareClassSplit: { economy: 0.82, premium: 0.13, business: 0.05 },
  });
}
fs.writeFileSync(path.join(__dirname, "flights.json"), JSON.stringify(flights, null, 2));

const vendorNamesHotel = ["Grand Court", "Skyline Inn", "Transit Suites", "Airport Plaza", "Comfort Junction"];
const vendorNamesTransport = ["QuickCab", "MetroLink Shuttle", "CityHop Transit", "RideConnect"];
const vendors = [];
let vId = 1;
for (const a of airports) {
  for (let i = 0; i < 2; i++) {
    vendors.push({
      vendorId: `ven_h_${a.code.toLowerCase()}_${i + 1}`,
      type: "HOTEL",
      name: `${pick(vendorNamesHotel)} ${a.city}`,
      city: a.code,
      rating: (3.4 + rand() * 1.5).toFixed(1) * 1,
      availableRooms: randInt(8, 60),
      pricePerNight: randInt(2800, 9500),
    });
  }
  vendors.push({
    vendorId: `ven_t_${a.code.toLowerCase()}_${vId++}`,
    type: "GROUND_TRANSPORT",
    name: `${pick(vendorNamesTransport)} ${a.city}`,
    city: a.code,
    rating: (3.4 + rand() * 1.5).toFixed(1) * 1,
    availableSeats: randInt(10, 80),
    pricePerSeat: randInt(300, 1200),
  });
}
fs.writeFileSync(path.join(__dirname, "vendors.json"), JSON.stringify(vendors, null, 2));

const firstNames = ["Aarav", "Diya", "Kabir", "Meera", "Rohan", "Ishaan", "Anaya", "Vivaan", "Sara", "Aditi"];
const lastNames = ["Sharma", "Verma", "Iyer", "Nair", "Gupta", "Khan", "Reddy", "Bose", "Menon", "Rao"];
const tiers = ["BASE", "BASE", "SILVER", "SILVER", "GOLD", "PLATINUM"];
const passengers = [];
let pCount = 0;
for (const f of flights.slice(0, 10)) {
  const n = randInt(3, 6);
  for (let i = 0; i < n; i++) {
    pCount++;
    passengers.push({
      pnr: `P${(100000 + pCount).toString(36).toUpperCase()}`,
      flightId: f.flightId,
      name: `${pick(firstNames)} ${pick(lastNames)}`,
      fareClass: pick(["ECONOMY", "ECONOMY", "ECONOMY", "PREMIUM", "BUSINESS"]),
      tier: pick(tiers),
      contact: { email: `passenger${pCount}@example.com`, phone: `+91${randInt(7000000000, 9999999999)}` },
    });
  }
}
fs.writeFileSync(path.join(__dirname, "passengers.json"), JSON.stringify(passengers, null, 2));

console.log(`Generated ${flights.length} flights, ${vendors.length} vendors, ${passengers.length} passengers.`);
