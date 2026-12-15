const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { createHash, randomUUID } = require('node:crypto');
const { URL } = require('node:url');

const port = Number(process.env.PORT || 4174);
const dist = path.resolve(__dirname, '../aprochhere-com/app/dist');
const frappeUrl = process.env.FRAPPE_URL?.replace(/\/+$/, '');
const deskUrl = process.env.FRAPPE_DESK_URL?.replace(/\/+$/, '') || frappeUrl;
const token = process.env.FRAPPE_TOKEN;
const frappeTimeZone = process.env.FRAPPE_TIME_ZONE || 'Asia/Kolkata';
const holdDuration = 30 * 60 * 1000;
const holds = new Map();

if (Boolean(frappeUrl) !== Boolean(token)) {
  throw new Error('Set both FRAPPE_URL and FRAPPE_TOKEN, or leave both unset for demo mode.');
}
if (frappeUrl) {
  const target = new URL(frappeUrl);
  const local = ['127.0.0.1', 'localhost', '[::1]'].includes(target.hostname);
  if (target.protocol !== 'https:' && !(target.protocol === 'http:' && local)) {
    throw new Error('Use HTTPS for any non-local ERPNext site.');
  }
}
const backend = frappeUrl ? 'erpnext' : 'demo';
const upiEnabled = Boolean(frappeUrl && process.env.APROCH_UPI_ENABLED === '1');

const therapy = [
  { name: 'Safiyath T S', fee: 799, mode: 'Video or audio' },
  { name: 'Swathija Das K V', fee: 999, mode: 'Video or audio' },
  { name: 'Sneha S', fee: 699, mode: 'Video or audio' },
];
const providers = {
  therapy,
  nutrition: [{ name: 'Aproch Dietitian', fee: 400, mode: 'Google Meet' }],
};
const times = [
  ['10:00 AM', '10:00:00'],
  ['12:30 PM', '12:30:00'],
  ['5:30 PM', '17:30:00'],
];

function sendJson(res, status, body) {
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(JSON.stringify(body));
}

async function readBody(req) {
  if (req.headers['content-type']?.split(';')[0] !== 'application/json') {
    throw new Error('Expected a JSON request.');
  }
  let raw = '';
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 8192) throw new Error('Request is too large.');
  }
  const data = JSON.parse(raw);
  if (!data || Array.isArray(data) || typeof data !== 'object') throw new Error('Expected an object.');
  return data;
}

function frappeDateTime(timestamp, timeZone) {
  const formatter = new Intl.DateTimeFormat('en-GB', {
    timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
  });
  const parts = Object.fromEntries(formatter.formatToParts(timestamp).map(p => [p.type, p.value]));
  return parts.year + '-' + parts.month + '-' + parts.day + ' ' +
    parts.hour + ':' + parts.minute + ':' + parts.second;
}

async function frappeRequest(resource, doc) {
  const response = await fetch(frappeUrl + '/api/' + resource, {
    method: doc ? 'POST' : 'GET',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      Authorization: 'token ' + token,
    },
    body: doc ? JSON.stringify(doc) : undefined,
    redirect: 'error',
    signal: AbortSignal.timeout(15000),
  });
  if (!response.ok) {
    const error = new Error('ERPNext returned HTTP ' + response.status);
    error.status = response.status;
    await response.body?.cancel();
    throw error;
  }
  return response.json();
}

async function paymentRpc(method, body) {
  const { message } = await frappeRequest('method/aproch_payments.api.' + method, body);
  return message;
}

function slotKey(date, provider, time) {
  return createHash('sha256').update([date, provider, time].join('|')).digest('hex').slice(0, 40);
}

async function slots(service, date) {
  const now = Date.now();
  for (const [id, expires] of holds) {
    if (expires <= now) holds.delete(id);
  }
  const blocked = upiEnabled ? new Set(await paymentRpc('blocked_slots', { date })) : new Set();
  const istNow = frappeDateTime(now, 'Asia/Kolkata');
  return providers[service].flatMap(person => times.map(([time, clock]) => ({
    id: [date, service, person.name, clock].join('|'),
    time,
    clock,
    psychologist: person.name,
    mode: person.mode,
    fee: person.fee,
  }))).filter(slot => date + ' ' + slot.clock > istNow && (upiEnabled
    ? !blocked.has(slotKey(date, slot.psychologist, slot.clock))
    : !holds.has(slot.id)));
}

function validDate(value) {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(value);
  return Number.isFinite(date.valueOf()) && date.toISOString().slice(0, 10) === value;
}

function text(value, limit) {
  return typeof value === 'string' && value.trim().length <= limit ? value.trim() : '';
}

function validEmail(value) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

async function createBooking(data, res) {
  const name = text(data.first_name, 80);
  const phone = text(data.phone, 25);
  const email = text(data.email, 140);
  if (!name || !/^\+?[\d\s()-]{7,24}$/.test(phone) || !validEmail(email) || data.consent !== 'on' ||
      !Object.hasOwn(providers, data.service) || !validDate(data.date)) {
    return sendJson(res, 400, { error: 'Please complete the required booking details.' });
  }
  const selected = (await slots(data.service, data.date)).find(slot =>
    slot.time === data.slot && slot.psychologist === data.psychologist
  );
  if (!selected) return sendJson(res, 409, { error: 'That slot is unavailable. Choose another time.' });

  if (upiEnabled) {
    try {
      const reservation = await paymentRpc('hold_booking', { details: {
        customer_name: name, phone, email, service: data.service, topic: text(data.topic, 80),
        psychologist: selected.psychologist, session_date: data.date,
        session_time: selected.clock, fee: selected.fee,
      } });
      return sendJson(res, 201, { booking: {
        ...reservation, mode: backend,
        desk_url: new URL('/desk/aproch-booking/' + encodeURIComponent(reservation.id), deskUrl).href,
      } });
    } catch (error) {
      if (error.status === 409) {
        return sendJson(res, 409, { error: 'That slot is unavailable. Choose another time.' });
      }
      return sendJson(res, 502, { error: 'The slot could not be held in ERPNext.' });
    }
  }

  const id = 'APR-' + randomUUID().slice(0, 12).replace('-', '').toUpperCase();
  const expires = Date.now() + holdDuration;
  holds.set(selected.id, expires);
  const booking = { id, expires_at: new Date(expires).toISOString(), mode: backend };
  if (frappeUrl) {
    try {
      const { data: saved } = await frappeRequest('resource/Aproch%20Booking', {
        booking_reference: id,
        customer_name: name,
        phone,
        email,
        service: data.service,
        topic: text(data.topic, 80),
        psychologist: selected.psychologist,
        session_date: data.date,
        session_time: selected.clock,
        fee: selected.fee,
        status: 'Payment Pending',
        hold_expires_at: frappeDateTime(expires, frappeTimeZone),
        consent: 1,
        source: 'Website Demo',
      });
      if (saved?.name !== id) throw new Error('ERPNext did not return the booking reference');
      booking.desk_url = new URL('/desk/aproch-booking/' + encodeURIComponent(id), deskUrl).href;
    } catch (error) {
      holds.delete(selected.id);
      console.error('Booking write failed:', error.message);
      return sendJson(res, 502, { error: 'The booking could not be verified in ERPNext.' });
    }
  }
  return sendJson(res, 201, { booking });
}

async function createEnquiry(data, res) {
  const fullName = text(data.name, 140);
  const email = text(data.email, 140);
  const message = text(data.message, 2000);
  if (!fullName || !validEmail(email) || !message) {
    return sendJson(res, 400, { error: 'Please complete all contact fields.' });
  }
  if (!frappeUrl) return sendJson(res, 201, { ok: true, mode: backend });
  try {
    const { data: saved } = await frappeRequest('resource/Aproch%20Enquiry', {
      full_name: fullName, email, message, status: 'Open', source: 'Website Demo',
    });
    if (!saved?.name) throw new Error('ERPNext did not return the enquiry reference');
    return sendJson(res, 201, { ok: true, mode: backend, reference: saved.name });
  } catch (error) {
    console.error('Enquiry write failed:', error.message);
    return sendJson(res, 502, { error: 'The enquiry could not be verified in ERPNext.' });
  }
}

const paymentRoutes = {
  '/api/payments/checkout': 'checkout',
  '/api/payments/verify': 'verify_checkout',
  '/api/payments/simulate': 'simulate_capture',
  '/api/payments/status': 'payment_status',
};

async function handlePayment(pathname, data, res) {
  if (!upiEnabled) return sendJson(res, 404, { error: 'UPI checkout is unavailable.' });
  const input = { booking: data.booking, checkout_token: data.checkout_token };
  if (pathname === '/api/payments/verify') {
    Object.assign(input, { order_id: data.order_id, payment_id: data.payment_id, signature: data.signature });
  }
  try {
    return sendJson(res, 200, await paymentRpc(paymentRoutes[pathname], input));
  } catch (error) {
    const messages = {
      403: 'This payment could not be verified.',
      404: 'This checkout is invalid or unavailable.',
      409: 'This payment or slot is no longer eligible. Check the payment status before retrying.',
    };
    const status = Object.hasOwn(messages, error.status) ? error.status : 502;
    return sendJson(res, status, { error: messages[status] || 'The payment service is unavailable. Check the payment status before retrying.' });
  }
}

const contentTypes = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.webp': 'image/webp', '.ico': 'image/x-icon', '.woff2': 'font/woff2',
};

async function serveStatic(req, res, pathname) {
  const relative = decodeURIComponent(pathname).replace(/^\/+/, '');
  let target = path.resolve(dist, relative);
  if (target !== dist && !target.startsWith(dist + path.sep)) {
    return sendJson(res, 404, { error: 'Not found.' });
  }
  try {
    if ((await fs.promises.stat(target)).isDirectory()) {
      if (!pathname.endsWith('/')) {
        res.writeHead(308, { Location: pathname + '/' + new URL(req.url, 'http://localhost').search });
        return res.end();
      }
      target = path.join(target, 'index.html');
    }
    const data = await fs.promises.readFile(target);
    res.writeHead(200, {
      'Content-Type': contentTypes[path.extname(target)] || 'application/octet-stream',
      'X-Content-Type-Options': 'nosniff',
    });
    return res.end(req.method === 'HEAD' ? undefined : data);
  } catch {
    return sendJson(res, 404, { error: 'Not found.' });
  }
}

async function route(req, res) {
  const url = new URL(req.url, 'http://localhost');
  if (req.method === 'GET' && url.pathname === '/api/health') {
    if (frappeUrl) {
      try {
        await frappeRequest('method/frappe.auth.get_logged_user');
      } catch {
        return sendJson(res, 502, { ok: false, backend });
      }
    }
    return sendJson(res, 200, { ok: true, backend, upi_enabled: upiEnabled });
  }
  if (req.method === 'GET' && url.pathname === '/api/availability') {
    const service = url.searchParams.get('service') || 'therapy';
    const date = url.searchParams.get('date') || frappeDateTime(Date.now(), 'Asia/Kolkata').slice(0, 10);
    if (!Object.hasOwn(providers, service) || !validDate(date)) {
      return sendJson(res, 400, { error: 'Choose a valid service and date.' });
    }
    return sendJson(res, 200, { date, service, slots: await slots(service, date) });
  }
  if (req.method === 'POST' && (['/api/bookings/hold', '/api/contact'].includes(url.pathname) ||
      Object.hasOwn(paymentRoutes, url.pathname))) {
    let data;
    try {
      data = await readBody(req);
    } catch {
      return sendJson(res, 400, { error: 'Invalid request body.' });
    }
    if (Object.hasOwn(paymentRoutes, url.pathname)) return handlePayment(url.pathname, data, res);
    return url.pathname === '/api/contact' ? createEnquiry(data, res) : createBooking(data, res);
  }
  if (req.method === 'GET' || req.method === 'HEAD') return serveStatic(req, res, url.pathname);
  return sendJson(res, 404, { error: 'Not found.' });
}

http.createServer((req, res) => {
  route(req, res).catch(() => sendJson(res, 500, { error: 'Unexpected server error.' }));
}).listen(port, '127.0.0.1', () => {
  console.log('Aproch ' + backend + ' demo at http://127.0.0.1:' + port);
});
