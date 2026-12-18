import { getPsychologistBySlug } from "@/lib/psychologists";
import { parseTimeSlot } from "@/lib/sessions";

const limit = 4096;
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function reject(message: string, status: number) {
  return Response.json({ error: message }, { status });
}

export async function POST(request: Request) {
  const publicOrigin = process.env.APROCH_WEB_ORIGIN || new URL(request.url).origin;
  if (request.headers.get("origin") !== publicOrigin) {
    return reject("Submit the request from the Aproch website.", 403);
  }
  if (!request.headers.get("content-type")?.startsWith("application/json")) {
    return reject("Expected a booking request.", 415);
  }
  if (Number(request.headers.get("content-length")) > limit) {
    return reject("The booking request is too large.", 413);
  }

  let body: Record<string, unknown>;
  try {
    const text = await request.text();
    if (text.length > limit) return reject("The booking request is too large.", 413);
    body = JSON.parse(text);
    if (!body || typeof body !== "object" || Array.isArray(body)) throw new Error("Invalid request");
  } catch {
    return reject("Invalid booking request.", 400);
  }

  const { requestId, service, date, timeSlot, mode, name, email, phone, psychologistSlug, consent } = body;
  const practitioner = typeof psychologistSlug === "string" && getPsychologistBySlug(psychologistSlug);
  if (
    service !== "therapy" || consent !== true || !practitioner ||
    typeof requestId !== "string" || !uuid.test(requestId) ||
    typeof date !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(date) ||
    typeof timeSlot !== "string" || !/^(?:[1-9]|1[0-2]):[0-5]\d (?:AM|PM)$/.test(timeSlot) ||
    (mode !== "audio" && mode !== "video") ||
    typeof name !== "string" || name.trim().length < 2 || name.length > 100 ||
    typeof email !== "string" || email.length > 140 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ||
    typeof phone !== "string" || !/^\+[0-9]{8,15}$/.test(phone)
  ) {
    return reject("Check your booking details and consent.", 400);
  }

  const erp = process.env.APROCH_ERP_URL;
  const token = process.env.APROCH_ERP_API_TOKEN;
  if (!erp || !token) return reject("Booking requests are temporarily unavailable.", 503);

  const { hours, minutes } = parseTimeSlot(timeSlot);
  const time = [hours, minutes].map((value) => String(value).padStart(2, "0")).join(":");
  try {
    const response = await fetch(new URL("/api/method/aproch_payments.website.submit_booking_request", erp), {
      method: "POST",
      headers: { Authorization: `token ${token}`, "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({
        request_id: requestId, service, full_name: name, email, phone, practitioner: practitioner.name,
        date, time, mode, consent,
      }),
      redirect: "error",
      signal: AbortSignal.timeout(9000),
    });
    if (response.status === 409) return reject("Check your requested time or retry with the same details.", 409);
    if (response.status === 429) return reject("Please wait a moment before trying again.", 429);
    if (!response.ok) return reject("Aproch could not save the request. Please try again.", 502);
    const { message } = await response.json();
    if (!/^WEB-[0-9A-F]{32}$/.test(message?.reference)) {
      return reject("Aproch did not confirm the request. Please try again.", 502);
    }
    return Response.json({ reference: message.reference });
  } catch {
    return reject("Aproch could not save the request. Please try again.", 502);
  }
}
