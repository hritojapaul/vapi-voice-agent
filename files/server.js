// server.js — REST API the voice agent (Vapi) calls as "tools"
require("dotenv").config();
const express = require("express");
const cors = require("cors");
const bodyParser = require("body-parser");
const db = require("./db");

const app = express();
app.use(cors());
app.use(bodyParser.json());

// Optional shared-secret check so random people can't hit your booking API.
// Set VAPI_TOOL_SECRET in .env and add the same value as a header from Vapi's tool config.
function checkSecret(req, res, next) {
  const required = process.env.VAPI_TOOL_SECRET;
  if (!required) return next(); // no secret configured -> open (fine for local dev only)
  if (req.headers["x-tool-secret"] === required) return next();
  return res.status(401).json({ error: "unauthorized" });
}
app.use(checkSecret);

function findDoctorByName(name) {
  const like = `%${name.trim()}%`;
  return db
    .prepare("SELECT * FROM doctors WHERE name LIKE ? COLLATE NOCASE")
    .get(like);
}

// ---------- 1. List doctors ----------
app.get("/api/doctors", (req, res) => {
  const doctors = db.prepare("SELECT * FROM doctors").all();
  res.json({ doctors });
});

// ---------- 2. Check available slots ----------
// GET /api/slots?doctor=Anita Rao&date=2026-07-22
app.get("/api/slots", (req, res) => {
  const { doctor, date } = req.query;
  if (!doctor) return res.status(400).json({ error: "doctor is required" });

  const doc = findDoctorByName(doctor);
  if (!doc) return res.status(404).json({ error: `No doctor found matching "${doctor}"` });

  let query = "SELECT * FROM slots WHERE doctor_id = ? AND is_booked = 0";
  const params = [doc.id];
  if (date) {
    query += " AND date = ?";
    params.push(date);
  }
  query += " ORDER BY date, start_time";

  const slots = db.prepare(query).all(...params);
  res.json({
    doctor: doc.name,
    specialty: doc.specialty,
    availableSlots: slots.map((s) => ({
      slotId: s.id,
      date: s.date,
      startTime: s.start_time,
      endTime: s.end_time,
    })),
  });
});

// ---------- 3. Book an appointment ----------
// POST /api/appointments { doctor, date, startTime, patientName, patientPhone }
app.post("/api/appointments", (req, res) => {
  const { doctor, date, startTime, patientName, patientPhone } = req.body;
  if (!doctor || !date || !startTime || !patientName) {
    return res.status(400).json({ error: "doctor, date, startTime, and patientName are required" });
  }

  const doc = findDoctorByName(doctor);
  if (!doc) return res.status(404).json({ error: `No doctor found matching "${doctor}"` });

  const slot = db
    .prepare(
      "SELECT * FROM slots WHERE doctor_id = ? AND date = ? AND start_time = ? AND is_booked = 0"
    )
    .get(doc.id, date, startTime);

  if (!slot) {
    return res.status(409).json({
      error: `That slot is not available. Ask the caller to pick another time.`,
    });
  }

  const tx = db.transaction(() => {
    db.prepare("UPDATE slots SET is_booked = 1 WHERE id = ?").run(slot.id);
    const info = db
      .prepare(
        "INSERT INTO appointments (slot_id, patient_name, patient_phone, status) VALUES (?, ?, ?, 'confirmed')"
      )
      .run(slot.id, patientName, patientPhone || null);
    return info.lastInsertRowid;
  });

  const appointmentId = tx();

  res.json({
    success: true,
    appointmentId,
    doctor: doc.name,
    date,
    startTime,
    endTime: slot.end_time,
    patientName,
  });
});

// ---------- 4. Cancel an appointment ----------
// Caller usually won't know the appointment ID, so allow lookup by name + phone (+ optional date).
// DELETE /api/appointments  body: { patientName, patientPhone, date }
app.delete("/api/appointments", (req, res) => {
  const { patientName, patientPhone, date, appointmentId } = req.body;

  let appt;
  if (appointmentId) {
    appt = db
      .prepare("SELECT * FROM appointments WHERE id = ? AND status = 'confirmed'")
      .get(appointmentId);
  } else {
    if (!patientName) return res.status(400).json({ error: "patientName is required" });
    let query = `
      SELECT a.*, s.date as slot_date, s.start_time, s.doctor_id
      FROM appointments a JOIN slots s ON a.slot_id = s.id
      WHERE a.status = 'confirmed' AND a.patient_name LIKE ? COLLATE NOCASE
    `;
    const params = [`%${patientName}%`];
    if (patientPhone) {
      query += " AND a.patient_phone = ?";
      params.push(patientPhone);
    }
    if (date) {
      query += " AND s.date = ?";
      params.push(date);
    }
    appt = db.prepare(query).get(...params);
  }

  if (!appt) {
    return res.status(404).json({ error: "No matching confirmed appointment found." });
  }

  const tx = db.transaction(() => {
    db.prepare("UPDATE appointments SET status = 'cancelled' WHERE id = ?").run(appt.id);
    db.prepare("UPDATE slots SET is_booked = 0 WHERE id = ?").run(appt.slot_id);
  });
  tx();

  res.json({ success: true, cancelledAppointmentId: appt.id });
});

// ---------- 5. Look up a patient's upcoming appointments (handy for confirmation) ----------
app.get("/api/appointments", (req, res) => {
  const { patientName, patientPhone } = req.query;
  if (!patientName) return res.status(400).json({ error: "patientName is required" });

  let query = `
    SELECT a.id as appointmentId, d.name as doctor, s.date, s.start_time, s.end_time
    FROM appointments a
    JOIN slots s ON a.slot_id = s.id
    JOIN doctors d ON s.doctor_id = d.id
    WHERE a.status = 'confirmed' AND a.patient_name LIKE ? COLLATE NOCASE
  `;
  const params = [`%${patientName}%`];
  if (patientPhone) {
    query += " AND a.patient_phone = ?";
    params.push(patientPhone);
  }
  const appts = db.prepare(query).all(...params);
  res.json({ appointments: appts });
});

const PORT = process.env.PORT || 3000;
app.listen(PORT, () => console.log(`Clinic API listening on port ${PORT}`));
