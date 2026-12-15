// =====================================================================
// IT7405 - Task 2: MongoDB data modelling and CRUD operations
// Run with:  mongosh --file mongo_scripts/01_crud_operations.js
//
// This script uses a separate demo database (eventhub_demo) that shows the
// *ideal document design* for the EventHub domain, including embedding.
// The Django app itself (via Djongo) uses the database `eventhub`.
// =====================================================================
const demo = db.getSiblingDB("eventhub_demo");
demo.dropDatabase();

// ---------------------------------------------------------------------
// CREATE  (insertOne / insertMany)
// Data types used: ObjectId, String, Int32, Decimal128, Boolean, Date,
// Array, embedded Document, null.
// Modelling:
//   events.venue         -> EMBEDDED one-to-one   (always read with the event)
//   events.tiers[]       -> EMBEDDED one-to-many  (a tier belongs to one event, few per event)
//   events.details       -> flexible sub-document (different fields per category)
//   bookings.eventId     -> REFERENCE many-to-one (bookings grow without limit)
//   bookings.attendeeId  -> REFERENCE many-to-one (an attendee books many times)
// ---------------------------------------------------------------------
print("--- CREATE ---");
const ev = demo.events.insertOne({
  title: "Gulf Comedy Night",
  category: "ARTS",
  status: "PUBLISHED",
  venue: { name: "Bahrain National Theatre", city: "Manama" },        // embedded document
  startsAt: new Date("2026-12-20T19:00:00+03:00"),
  tags: ["comedy", "live"],                                           // array of strings
  details: { performers: ["Layla Haddad", "Sam Ortiz"], ageLimit: NumberInt(12) },  // flexible fields
  tiers: [                                                            // embedded array of documents
    { code: "GA",  name: "General admission", price: NumberDecimal("8.000"),  capacity: NumberInt(300), sold: NumberInt(0) },
    { code: "VIP", name: "VIP",               price: NumberDecimal("25.000"), capacity: NumberInt(40),  sold: NumberInt(0) }
  ],
  createdAt: new Date()
});

demo.events.insertMany([
  { title: "Bahrain Tech Summit", category: "TECH", status: "PUBLISHED",
    venue: { name: "Exhibition World Bahrain", city: "Manama" },
    startsAt: new Date("2027-01-10T09:00:00+03:00"), tags: ["ai", "startups"],
    details: { speakers: ["Dr. Noor Ali", "Omar Saleh"], sessions: NumberInt(12), wifi: true },
    tiers: [ { code: "STD", name: "Standard pass", price: NumberDecimal("15.000"), capacity: NumberInt(500), sold: NumberInt(120) } ],
    createdAt: new Date() },
  { title: "Sakhir Community Fun Run", category: "SPORT", status: "DRAFT",
    venue: { name: "Bahrain International Circuit", city: "Sakhir" },
    startsAt: new Date("2026-12-05T06:30:00+03:00"), tags: ["running"],
    details: { distanceKm: 5, teamBased: false },
    tiers: [ { code: "5K", name: "5 km", price: NumberDecimal("0.000"), capacity: NumberInt(200), sold: NumberInt(0) } ],
    createdAt: new Date() }
]);

const alice = demo.attendees.insertOne({
  fullName: "Fatima Hasan", email: "fatima@example.com", phone: "+97336002002",
  marketingOptIn: true, createdAt: new Date()
});
demo.attendees.insertMany([
  { fullName: "Ahmed Al-Khalifa", email: "ahmed@example.com", phone: null,        // null = unknown
    marketingOptIn: false, createdAt: new Date() },
  { fullName: "Sara Ebrahim", email: "sara@example.com", phone: "+97336004004",
    marketingOptIn: true, createdAt: new Date() }
]);

demo.bookings.insertOne({
  reference: "EVT-1A2B3C4D", eventId: ev.insertedId, attendeeId: alice.insertedId,   // references
  tierCode: "GA", quantity: NumberInt(2), unitPrice: NumberDecimal("8.000"),
  status: "CONFIRMED", bookedAt: new Date(), checkedInAt: null
});
demo.bookings.insertOne({
  reference: "EVT-9Z8Y7X6W", eventId: ev.insertedId, attendeeId: alice.insertedId,
  tierCode: "VIP", quantity: NumberInt(1), unitPrice: NumberDecimal("25.000"),
  status: "CANCELLED", bookedAt: new Date(), checkedInAt: null
});
print("events:", demo.events.countDocuments(), " attendees:", demo.attendees.countDocuments(),
      " bookings:", demo.bookings.countDocuments());

// ---------------------------------------------------------------------
// READ  (find with equality match, projection, operators, sort, limit)
// ---------------------------------------------------------------------
print("--- READ ---");
printjson(demo.events.find({ category: "TECH" }).toArray());                                   // equality match
printjson(demo.events.find({ status: "PUBLISHED" }, { title: 1, startsAt: 1, _id: 0 }).toArray()); // projection
printjson(demo.events.find({ "venue.city": "Manama" }, { title: 1, _id: 0 }).toArray());       // dot notation (embedded)
printjson(demo.events.find({ category: { $in: ["TECH", "SPORT"] } }, { title: 1, _id: 0 }).toArray()); // $in
printjson(demo.events.find({ startsAt: { $gte: new Date("2026-12-15T00:00:00+03:00") } },
                           { title: 1, _id: 0 }).sort({ startsAt: 1 }).limit(2).toArray());   // range + sort + limit
printjson(demo.events.find({ tiers: { $elemMatch: { code: "VIP", capacity: { $lt: 100 } } } },
                           { title: 1, _id: 0 }).toArray());                                  // $elemMatch on array
printjson(demo.events.find({ "details.performers": "Sam Ortiz" }, { title: 1, _id: 0 }).toArray()); // value inside array
printjson(demo.attendees.find({ phone: null }, { fullName: 1, _id: 0 }).toArray());            // matches null

// ---------------------------------------------------------------------
// UPDATE  (updateOne, updateMany, replaceOne)
// ---------------------------------------------------------------------
print("--- UPDATE ---");
// single document: publish the draft event
printjson(demo.events.updateOne({ title: "Sakhir Community Fun Run" }, { $set: { status: "PUBLISHED" } }));
// single document: reserve 2 seats in ONE embedded tier. $inc is atomic on one document.
printjson(demo.events.updateOne({ _id: ev.insertedId }, { $inc: { "tiers.$[t].sold": 2 } },
                                { arrayFilters: [{ "t.code": "GA" }] }));
// multiple documents: add a tag to every published event
printjson(demo.events.updateMany({ status: "PUBLISHED" }, { $addToSet: { tags: "bahrain" } }));
// push a new embedded tier onto an array
printjson(demo.events.updateOne({ _id: ev.insertedId }, { $push: { tiers:
  { code: "BAL", name: "Balcony", price: NumberDecimal("12.000"), capacity: NumberInt(80), sold: NumberInt(0) } } }));
// check a booking in
printjson(demo.bookings.updateOne({ reference: "EVT-1A2B3C4D" },
  { $set: { status: "CHECKED_IN", checkedInAt: new Date() } }));
// replace the whole document (everything except _id is replaced)
printjson(demo.attendees.replaceOne({ email: "ahmed@example.com" }, {
  fullName: "Ahmed Al-Khalifa", email: "ahmed@example.com", phone: "+97336001001",
  marketingOptIn: true, createdAt: new Date() }));

// ---------------------------------------------------------------------
// DELETE  (deleteOne, deleteMany)
// ---------------------------------------------------------------------
print("--- DELETE ---");
printjson(demo.attendees.deleteOne({ email: "sara@example.com" }));
printjson(demo.bookings.deleteMany({ status: "CANCELLED" }));
print("attendees now:", demo.attendees.countDocuments(), " bookings now:", demo.bookings.countDocuments());

// ---------------------------------------------------------------------
// BONUS - aggregation: tickets and revenue per event (shows referencing in use)
// ---------------------------------------------------------------------
print("--- BONUS: aggregation ---");
printjson(demo.bookings.aggregate([
  { $match: { status: { $ne: "CANCELLED" } } },
  { $group: { _id: "$eventId", tickets: { $sum: "$quantity" },
              revenue: { $sum: { $multiply: ["$quantity", "$unitPrice"] } } } }
]).toArray());
