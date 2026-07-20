// seed.js — populates sample doctors and a week of slots.
// Run: npm run seed
const db = require("./db");

const doctors = [
  { name: "Dr. Anita Rao", specialty: "General Physician" },
  { name: "Dr. Vikram Sen", specialty: "Dermatologist" },
  { name: "Dr. Priya Nair", specialty: "Pediatrician" },
];

// Clear existing sample data (safe to re-run)
db.exec("DELETE FROM appointments; DELETE FROM slots; DELETE FROM doctors;");

const insertDoctor = db.prepare("INSERT INTO doctors (name, specialty) VALUES (?, ?)");
const doctorIds = doctors.map((d) => insertDoctor.run(d.name, d.specialty).lastInsertRowid);

const insertSlot = db.prepare(
  "INSERT INTO slots (doctor_id, date, start_time, end_time, is_booked) VALUES (?, ?, ?, ?, 0)"
);

function addDays(base, n) {
  const d = new Date(base);
  d.setDate(d.getDate() + n);
  return d.toISOString().slice(0, 10);
}

const today = new Date();
const times = ["09:00", "09:30", "10:00", "10:30", "11:00", "14:00", "14:30", "15:00", "15:30"];

for (const doctorId of doctorIds) {
  for (let dayOffset = 0; dayOffset < 7; dayOffset++) {
    // Skip Sundays for variety
    const dateStr = addDays(today, dayOffset);
    const dayOfWeek = new Date(dateStr).getDay();
    if (dayOfWeek === 0) continue;

    for (const t of times) {
      const [h, m] = t.split(":").map(Number);
      const endH = m === 30 ? h + 1 : h;
      const endM = m === 30 ? 0 : 30;
      const end = `${String(endH).padStart(2, "0")}:${String(endM).padStart(2, "0")}`;
      insertSlot.run(doctorId, dateStr, t, end);
    }
  }
}

console.log(`Seeded ${doctors.length} doctors with a week of slots each.`);
