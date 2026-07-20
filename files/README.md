# Clinic Voice Agent — Setup Guide

This gives you a voice agent that works **on the phone and on your website**,
backed by a database you own. Two parts:

1. **Your backend** (`server.js` + SQLite) — stores doctors, slots, and
   appointments. This is the "source of truth."
2. **Vapi** (voice AI platform) — handles speech-to-text, text-to-speech,
   and the phone number / web widget. It calls your backend's API as
   "tools" whenever it needs to check availability, book, or cancel.

You don't have to use Vapi specifically — Retell AI and Bland AI work the
same way (assistant + function-calling tools pointed at your API) — but
Vapi is the most straightforward for combined phone + web.

## Part 1 — Run the backend

```bash
cd voice-agent-clinic
npm install
npm run seed      # populates 3 sample doctors + a week of open slots
npm start          # starts the API on http://localhost:3000
```

Test it:
```bash
curl "http://localhost:3000/api/doctors"
curl "http://localhost:3000/api/slots?doctor=Anita%20Rao"
```

Replace the sample doctors/slots in `seed.js` with your real ones, or
build a small admin script/UI later to manage the schedule — the API
(`GET/POST/DELETE /api/appointments`, `GET /api/slots`) is already there
for that.

### Deploy it somewhere reachable
Vapi needs to reach your API over the internet, so deploy `server.js`
(Render, Railway, Fly.io, a VPS, etc.) rather than only running it on
localhost. Set an environment variable `VAPI_TOOL_SECRET` to a random
string — this locks the API down so only your voice agent can call it.

## Part 2 — Create the voice agent in Vapi

1. Sign up at vapi.ai and create an API key.
2. Open `vapi-assistant-config.json` and replace:
   - `YOUR_BACKEND_URL` → your deployed backend URL (4 places)
   - `voiceId` → a voice you like from Vapi's voice library
3. Create the assistant (via Vapi dashboard, paste the JSON, or via API):
   ```bash
   curl -X POST https://api.vapi.ai/assistant \
     -H "Authorization: Bearer YOUR_VAPI_API_KEY" \
     -H "Content-Type: application/json" \
     -d @vapi-assistant-config.json
   ```
4. In the tool config, add a custom header so Vapi authenticates to your
   backend: `x-tool-secret: <the VAPI_TOOL_SECRET you set>`.

## Part 3 — Phone number

In the Vapi dashboard: **Phone Numbers → Buy/Import a number → attach it
to "Clinic Front Desk Agent"**. Callers can now dial in and talk to it
directly — no Twilio setup needed on your end (Vapi manages that layer).

## Part 4 — Web widget

Add this to your clinic's website (replace the placeholders):

```html
<script src="https://cdn.vapi.ai/web/vapi.js"></script>
<script>
  const vapi = new Vapi("YOUR_VAPI_PUBLIC_KEY");
  document.getElementById("talk-to-clinic-btn").onclick = () => {
    vapi.start("YOUR_ASSISTANT_ID");
  };
</script>
<button id="talk-to-clinic-btn">🎙️ Talk to the clinic</button>
```

That's the same assistant, same tools, same database — just a different
entry point.

## How a call actually flows

1. Caller: "Is Dr. Rao free tomorrow afternoon?"
2. Vapi's model resolves "tomorrow" to a real date and calls your
   `GET /api/slots?doctor=Anita Rao&date=2026-07-21`.
3. Your API returns open slots; the agent reads them out.
4. Caller: "Book me 2:30 with her, I'm Rahul Mehta, 98765xxxxx."
5. Agent calls `POST /api/appointments` with those details → confirms.
6. Later, caller says "cancel my appointment" → agent calls
   `DELETE /api/appointments` with name (+phone/date to disambiguate).

## Notes / next steps
- Add SMS/email confirmations by calling a notification API right after
  a successful booking in `server.js`.
- Add a simple admin page (or reuse the API) so clinic staff can view/
  edit the schedule outside of calls.
- For multiple clinic locations, add a `location` column to `doctors`
  and `slots`, and let the agent ask which branch.
- Keep `VAPI_TOOL_SECRET` set in production so the booking API can't be
  hit by anyone who finds the URL.
