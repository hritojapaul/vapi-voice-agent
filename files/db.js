// db.js — SQLite database setup for the clinic voice agent
const path = require("path");
const Database = require("better-sqlite3");

const db = new Database(path.join(__dirname, "data", "clinic.db"));
db.pragma("journal_mode = WAL");

db.exec(`
CREATE TABLE IF NOT EXISTS doctors (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  specialty TEXT
);

CREATE TABLE IF NOT EXISTS slots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  doctor_id INTEGER NOT NULL,
  date TEXT NOT NULL,        -- 'YYYY-MM-DD'
  start_time TEXT NOT NULL,  -- 'HH:MM' 24h
  end_time TEXT NOT NULL,    -- 'HH:MM' 24h
  is_booked INTEGER NOT NULL DEFAULT 0,
  FOREIGN KEY (doctor_id) REFERENCES doctors(id)
);

CREATE TABLE IF NOT EXISTS appointments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slot_id INTEGER NOT NULL,
  patient_name TEXT NOT NULL,
  patient_phone TEXT,
  status TEXT NOT NULL DEFAULT 'confirmed', -- confirmed | cancelled
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (slot_id) REFERENCES slots(id)
);
`);

module.exports = db;
