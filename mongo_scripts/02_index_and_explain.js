// =====================================================================
// IT7405 - Task 2: index demonstration and query diagnosis
// Run AFTER seeding the Django database with extra data:
//     python manage.py migrate
//     python manage.py seed_demo --bulk 3000
// then:
//     mongosh --file mongo_scripts/02_index_and_explain.js
//
// These queries run against the REAL collections that Djongo created for the
// Django app (booking_event, booking_booking) in database `eventhub`.
// =====================================================================
const app = db.getSiblingDB("eventhub");
const events = app.booking_event;
const bookings = app.booking_booking;

function summary(label, plan) {
  const s = plan.executionStats;
  const stages = JSON.stringify(plan.queryPlanner.winningPlan, (k, v) => (k === "indexBounds" ? undefined : v));
  print("\n=== " + label + " ===");
  print("winning plan      : " + stages);
  print("nReturned         : " + s.nReturned);
  print("totalKeysExamined : " + s.totalKeysExamined);
  print("totalDocsExamined : " + s.totalDocsExamined);
  print("executionTimeMs   : " + s.executionTimeMillis);
}

print("Documents - booking_event: " + events.countDocuments() + ", booking_booking: " + bookings.countDocuments());

// Start from a clean state: drop our demo indexes if they already exist.
["status_1_starts_at_1"].forEach(n => { try { events.dropIndex(n); } catch (e) { /* not present */ } });
["status_1_booked_at_-1"].forEach(n => { try { bookings.dropIndex(n); } catch (e) { /* not present */ } });

// ---------------------------------------------------------------------
// QUERY 1 - the "upcoming published events" list (dashboard + Events page)
// ---------------------------------------------------------------------
const now = new Date();
const q1 = () => events.find({ status: "PUBLISHED", starts_at: { $gte: now } }).sort({ starts_at: 1 });

// 1a. WITHOUT a supporting index -> expect COLLSCAN + in-memory SORT
summary("Query 1 BEFORE index", q1().explain("executionStats"));

// INDEX 1 - compound index: equality field first (status), then the range/sort field (starts_at)
print("\nCreating index: " + events.createIndex({ status: 1, starts_at: 1 }));
printjson(events.getIndexes());

// 1b. WITH the index -> expect IXSCAN, no SORT stage, far fewer documents examined
summary("Query 1 AFTER index", q1().explain("executionStats"));

// ---------------------------------------------------------------------
// QUERY 2 - the Bookings page: checked-in bookings, newest first, first 200
// (the view shows at most 200 rows)
// ---------------------------------------------------------------------
const q2 = () => bookings.find({ status: "CHECKED_IN" }).sort({ booked_at: -1 }).limit(200);

summary("Query 2 BEFORE index", q2().explain("executionStats"));

// INDEX 2 - equality field first, then the sort field in the same direction as the query
print("\nCreating index: " + bookings.createIndex({ status: 1, booked_at: -1 }));
printjson(bookings.getIndexes());

summary("Query 2 AFTER index", q2().explain("executionStats"));

// ---------------------------------------------------------------------
// BONUS - booking reference lookup. Django's `unique=True` on Booking.reference
// already created a unique index, so this should be an IXSCAN examining 1 document.
// ---------------------------------------------------------------------
const sample = bookings.findOne({}, { reference: 1 });
if (sample) {
  summary("Bonus: lookup by unique reference",
          bookings.find({ reference: sample.reference }).explain("executionStats"));
}

print("\nCopy the output of these summaries (and the raw explain JSON if you want it) into the report.");
