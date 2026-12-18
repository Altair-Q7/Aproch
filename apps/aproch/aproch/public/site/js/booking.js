// Booking, payment, joining and feedback on the public site.
// Every call goes to aproch.api.public.*, which checks the private token in the link.
(() => {
  const API = '/api/method/aproch.api.public.';
  const rupees = value => new Intl.NumberFormat('en-IN', {
    style: 'currency', currency: 'INR', maximumFractionDigits: 0,
  }).format(value || 0);

  async function call(method, params = {}, post = false) {
    const url = API + method + (post ? '' : '?' + new URLSearchParams(params));
    // The public flow uses the booking link for access. A Desk session in the same browser is separate.
    const options = { credentials: 'omit', headers: { Accept: 'application/json' } };
    if (post) {
      options.method = 'POST';
      options.headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(params);
    }
    const response = await fetch(url, options);
    let data = {};
    try { data = (await response.json()).message || {}; } catch { /* not JSON */ }
    if (!response.ok || data.error) {
      if (response.status === 429) throw new Error('Too many tries in a minute. Please wait a moment.');
      throw new Error(data.error || 'Something went wrong. Please try again.');
    }
    return data;
  }

  // Build elements without innerHTML, so nothing from the server is ever parsed as markup.
  function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (value === null || value === undefined || value === false) continue;
      if (key === 'class') node.className = value;
      else if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? '' : value);
    }
    for (const child of children.flat()) {
      if (child !== null && child !== undefined && child !== false) {
        node.append(child instanceof Node ? child : String(child));
      }
    }
    return node;
  }

  const params = new URLSearchParams(window.location.search);
  const link = { session: params.get('s'), token: params.get('t') };

  // ------------------------------------------------------------ Book
  function bookPage() {
    const form = document.getElementById('bookingForm');
    if (!form) return;
    const steps = [...form.querySelectorAll('.booking-step')];
    const progress = [...form.querySelectorAll('.booking-progress span')];
    const grid = document.getElementById('availability');
    const dayPicker = document.getElementById('dayPicker');
    const summary = document.getElementById('bookingSummary');
    const result = document.getElementById('bookingResult');
    const chosen = document.getElementById('chosenPractitioner');
    const date = form.elements.date;
    const toDetails = steps[1].querySelector('.booking-next');
    const submit = steps[2].querySelector('button[type="submit"]');
    const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(Date.now());
    date.min = today;

    let options = { topics: [], practitioners: [] };
    let preferred = params.get('psychologist') || params.get('nutritionist') || '';
    let selected = null;
    let request = 0;

    if (params.get('nutritionist') || params.get('service') === 'nutrition') {
      form.elements.service.value = 'nutrition';
    }
    if (params.get('service') === 'package') form.elements.service.value = 'package';

    const service = () => form.elements.service.value;
    const practitionerType = () => (service() === 'therapy' ? 'Psychologist' : 'Dietitian');

    function go(step) {
      steps.forEach((s, i) => s.classList.toggle('is-hidden', i !== step - 1));
      progress.forEach((p, i) => p.classList.toggle('is-current', i <= step - 1));
      form.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    function renderChosen() {
      const person = options.practitioners.find(p => p.slug === preferred);
      if (!person || person.practitioner_type !== practitionerType()) {
        chosen.classList.add('is-hidden');
        return;
      }
      chosen.replaceChildren(
        person.photo ? el('img', { src: person.photo, alt: '' }) : '',
        el('span', {}, 'Booking with ', el('strong', {}, person.name)),
        el('button', { type: 'button', class: 'booking-link', onclick: () => { preferred = ''; renderChosen(); } },
          'Show everyone'),
      );
      chosen.classList.remove('is-hidden');
    }

    function renderTopics() {
      const wanted = service() === 'therapy' ? 'Therapy' : 'Nutrition';
      const current = form.elements.topic.value;
      form.elements.topic.replaceChildren(el('option', { value: '' }, 'Not sure yet'),
        ...options.topics.filter(t => t.service === wanted).map(t => el('option', { value: t.name }, t.name)));
      if ([...form.elements.topic.options].some(o => o.value === current)) form.elements.topic.value = current;
    }

    function renderDays() {
      const start = new Date(today + 'T00:00:00');
      const fmt = new Intl.DateTimeFormat('en-IN', { weekday: 'short', day: 'numeric', month: 'short' });
      const iso = d => new Intl.DateTimeFormat('en-CA').format(d);
      dayPicker.replaceChildren(...Array.from({ length: 7 }, (_, i) => {
        const d = new Date(start); d.setDate(d.getDate() + i);
        const value = iso(d);
        const [weekday, ...rest] = fmt.format(d).split(' ');
        return el('button', {
          type: 'button', class: 'day-chip' + (value === date.value ? ' is-selected' : ''), 'data-date': value,
          'aria-pressed': String(value === date.value),
          onclick: () => { date.value = value; loadSlots(); },
        }, el('small', {}, i === 0 ? 'Today' : weekday.replace(',', '')), el('strong', {}, rest.join(' ')));
      }));
    }

    async function loadSlots() {
      const mine = ++request;
      selected = null;
      toDetails.disabled = true;
      result.className = 'booking-result is-hidden';
      renderDays();
      grid.replaceChildren(el('p', { class: 'booking-loading' }, 'Finding free times…'));
      try {
        const data = await call('slots', {
          date: date.value, service: service(), language: form.elements.language.value,
          topic: form.elements.topic.value, practitioner: preferred,
        });
        if (mine !== request) return;
        if (!data.slots.length) {
          grid.replaceChildren(el('p', { class: 'booking-loading' },
            preferred ? 'No free times with this practitioner on this day. Try another day, or show everyone.'
              : 'No free times on this day. Try another day or language.'));
          return;
        }
        const cards = data.slots.map(slot => el('button', {
          type: 'button', class: 'slot-card', 'aria-pressed': 'false',
          onclick: event => {
            for (const card of cards) {
              card.classList.toggle('is-selected', card === event.currentTarget);
              card.setAttribute('aria-pressed', String(card === event.currentTarget));
            }
            selected = slot;
            toDetails.disabled = false;
          },
        },
        el('strong', {}, slot.label),
        el('span', {}, slot.practitioner),
        el('small', {}, slot.languages.join(', ') + ' · ' + rupees(slot.fee))));
        grid.replaceChildren(...cards);
      } catch (error) {
        if (mine === request) grid.replaceChildren(el('p', { class: 'booking-error' }, error.message));
      }
    }

    function showSummary() {
      const label = { therapy: 'Therapy session', nutrition: 'Nutrition consultation',
        package: '1-month nutrition package · starts with the consultation' }[service()];
      const day = new Intl.DateTimeFormat('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })
        .format(new Date(date.value + 'T00:00:00'));
      summary.replaceChildren(
        el('strong', {}, selected.practitioner),
        el('span', {}, `${day} · ${selected.label} IST · ${selected.minutes} minutes`),
        el('span', {}, `${label} · ${rupees(selected.fee)}`),
      );
    }

    form.addEventListener('change', event => {
      if (event.target.name !== 'service') return;
      for (const option of form.querySelectorAll('.booking-option')) {
        option.classList.toggle('is-selected', option.querySelector('input').checked);
      }
      renderTopics();
      renderChosen();
    });
    steps[0].querySelector('.booking-next').addEventListener('click', () => { go(2); loadSlots(); });
    date.addEventListener('change', loadSlots);
    toDetails.addEventListener('click', () => { showSummary(); go(3); });
    steps[1].querySelector('.booking-back').addEventListener('click', () => go(1));
    steps[2].querySelector('.booking-back').addEventListener('click', () => { go(2); loadSlots(); });

    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (!selected || submit.disabled) return;
      if (!form.reportValidity()) return;
      submit.disabled = true;
      submit.textContent = 'Holding your slot…';
      result.className = 'booking-result is-hidden';
      try {
        const values = Object.fromEntries(new FormData(form));
        const data = await call('hold', {
          service: service(), practitioner: selected.practitioner, starts_at: selected.starts_at,
          first_name: values.first_name, phone: values.phone, email: values.email,
          consent: values.consent, language: values.language, topic: values.topic,
        }, true);
        window.location.assign(data.pay_url);
      } catch (error) {
        result.className = 'booking-result booking-error';
        result.textContent = error.message;
        submit.disabled = false;
        submit.textContent = 'Hold this slot';
      }
    });

    // Fill the form from the live settings and practitioner list.
    const tomorrow = new Date(today + 'T00:00:00'); tomorrow.setDate(tomorrow.getDate() + 1);
    date.value = new Intl.DateTimeFormat('en-CA').format(tomorrow);
    call('booking_options').then(data => {
      options = data;
      document.querySelectorAll('[data-hold-minutes]').forEach(n => { n.textContent = data.hold_minutes; });
      document.querySelectorAll('[data-fee]').forEach(n => { n.textContent = rupees(data.fees[n.dataset.fee]); });
      form.elements.language.append(...data.languages.map(l => el('option', { value: l }, l)));
      const person = data.practitioners.find(p => p.slug === preferred);
      if (person) form.elements.service.value = person.practitioner_type === 'Psychologist' ? 'therapy'
        : (service() === 'package' ? 'package' : 'nutrition');
      form.querySelector('input[name="service"]:checked').dispatchEvent(new Event('change', { bubbles: true }));
    }).catch(() => {
      result.className = 'booking-result booking-error';
      result.textContent = 'Booking is unavailable right now. Please message us on WhatsApp.';
    });
  }

  // ------------------------------------------------------------ Pay and confirmation
  function payPage() {
    const card = document.getElementById('payPage');
    if (!card) return;
    let timer = null;

    function practitionerHeader(d) {
      return el('div', { class: 'pay-who' },
        d.practitioner_photo ? el('img', { src: d.practitioner_photo, alt: '' }) : '',
        el('div', {}, el('strong', {}, d.practitioner), el('span', {}, d.practitioner_title || d.service)));
    }

    function details(d) {
      return el('dl', { class: 'pay-details' },
        el('dt', {}, 'When'), el('dd', {}, `${d.when} IST · ${d.minutes} minutes`),
        el('dt', {}, 'For'), el('dd', {}, d.package ? '1-month nutrition package' : d.service),
        el('dt', {}, 'Amount'), el('dd', {}, rupees(d.fee)));
    }

    function countdown(expires, node, onEnd) {
      clearInterval(timer);
      const end = new Date(expires.slice(0, 19).replace(' ', 'T') + '+05:30').getTime();
      const tick = () => {
        const left = Math.max(0, end - Date.now());
        const m = Math.floor(left / 60000), s = Math.floor(left / 1000) % 60;
        node.textContent = `${m}:${String(s).padStart(2, '0')}`;
        if (!left) { clearInterval(timer); onEnd(); }
      };
      tick();
      timer = setInterval(tick, 1000);
    }

    function renderHeld(d) {
      const left = el('strong', { class: 'hold-timer' }, '');
      const message = el('p', { class: 'pay-message' });
      const actions = el('div', { class: 'booking-payment-actions' });
      const payButton = el('button', { type: 'button', class: 'btn-coral', onclick: start },
        `Pay ${rupees(d.fee)} with UPI`);
      actions.append(payButton);
      card.replaceChildren(practitionerHeader(d), details(d),
        el('p', { class: 'hold-note' }, 'Held for you for another ', left, '.'),
        actions, message,
        el('p', { class: 'booking-demo-note' }, 'Demo payment: no money moves.'));
      countdown(d.hold_expires_at, left, () => load());

      async function start() {
        payButton.disabled = true;
        message.textContent = '';
        try {
          const order = await call('pay', link, true);
          if (order.session_status === 'Confirmed') return load();
          if (order.provider === 'simulator') return simulatedUpi(order);
          await razorpay(order);
        } catch (error) {
          message.textContent = error.message;
          payButton.disabled = false;
        }
      }

      function simulatedUpi(order) {
        const approve = el('button', { type: 'button', class: 'btn-coral', onclick: async () => {
          approve.disabled = true;
          approve.textContent = 'Approving…';
          try {
            await call('simulate_payment', link, true);
            load();
          } catch (error) {
            message.textContent = error.message;
            approve.disabled = false;
            approve.textContent = 'Approve payment';
          }
        } }, 'Approve payment');
        actions.replaceChildren(el('div', { class: 'upi-sheet', role: 'dialog', 'aria-label': 'UPI payment' },
          el('small', {}, 'Simulated UPI app'),
          el('strong', {}, rupees(order.amount)),
          el('span', {}, 'To Aproch Health · ' + order.order_id),
          approve,
          el('button', { type: 'button', class: 'booking-back', onclick: () => renderHeld(d) }, 'Cancel')));
      }

      async function razorpay(order) {
        await new Promise((resolve, reject) => {
          if (window.Razorpay) return resolve();
          const script = el('script', { src: 'https://checkout.razorpay.com/v1/checkout.js' });
          script.onload = resolve;
          script.onerror = () => reject(new Error('The payment window could not load. Please try again.'));
          document.head.append(script);
        });
        new window.Razorpay({
          key: order.key_id, order_id: order.order_id, amount: order.amount_paise, currency: 'INR',
          name: 'Aproch', description: 'Session booking (test mode)',
          config: { display: { blocks: { upi: { name: 'UPI', instruments: [{ method: 'upi' }] } },
            sequence: ['block.upi'], preferences: { show_default_blocks: false } } },
          handler: async response => {
            try {
              await call('verify_payment', { ...link, order_id: response.razorpay_order_id,
                payment_id: response.razorpay_payment_id, signature: response.razorpay_signature }, true);
            } finally { load(); }
          },
          modal: { ondismiss: () => { payButton.disabled = false; } },
        }).open();
      }
    }

    function renderConfirmed(d) {
      document.querySelector('[data-pay-title]').textContent = `You're booked, ${d.first_name}.`;
      document.querySelector('[data-pay-lead]').textContent =
        "We've sent this to you on WhatsApp too. Keep your link private: it's only for you.";
      const joinUrl = `/join?s=${encodeURIComponent(link.session)}&t=${encodeURIComponent(link.token)}`;
      card.replaceChildren(
        el('p', { class: 'pay-status is-good' }, 'Payment received · ', d.payment_reference || ''),
        practitionerHeader(d), details(d),
        el('a', { class: 'btn-coral', href: joinUrl }, 'Your private session link'),
        d.reminders.length ? el('div', { class: 'pay-list' }, el('h3', {}, "We'll remind you on WhatsApp"),
          el('ul', {}, d.reminders.map(r => el('li', {}, el('strong', {}, r.label), ' · ', r.at)))) : '',
        d.plan.length ? el('div', { class: 'pay-list' }, el('h3', {}, 'Your 30-day plan'),
          el('ol', { class: 'plan-steps' }, d.plan.map(m => el('li', {}, el('strong', {}, `Day ${m.day}`), ' ', m.step)))) : '',
        el('p', { class: 'booking-demo-note' }, 'Need to change something? Reply to our WhatsApp message.'));
    }

    function renderOther(d) {
      const text = {
        Expired: ['This hold has ended', "Payment wasn't completed within the hold time, so the slot was released."],
        Cancelled: ['This booking was cancelled', d.refund_amount ? `${rupees(d.refund_amount)} was refunded to your UPI account.` : ''],
        Completed: ['This session has finished', 'Thank you for coming. We hope it helped.'],
        'No-show': ['This session was missed', 'Message us on WhatsApp and we can find a new time.'],
      }[d.session_status] || ['Your booking', ''];
      if (d.payment_state === 'Captured - Review') {
        text[0] = 'Payment received, being checked';
        text[1] = 'Your payment arrived after the hold ended. Our team will contact you shortly with a new time or a full refund.';
      }
      card.replaceChildren(practitionerHeader(d), el('p', { class: 'pay-status' }, text[0]),
        el('p', {}, text[1]), el('a', { class: 'btn-coral', href: '/book' }, 'Book a new time'));
    }

    async function load() {
      if (!link.session || !link.token) {
        card.replaceChildren(el('p', { class: 'booking-error' }, 'This link is incomplete. Please use the link we sent you.'));
        return;
      }
      try {
        const d = await call('session_details', link);
        if (d.session_status === 'Held' && d.payment_state === 'Pending') renderHeld(d);
        else if (['Confirmed'].includes(d.session_status) && d.payment_state === 'Captured') renderConfirmed(d);
        else renderOther(d);
      } catch (error) {
        card.replaceChildren(el('p', { class: 'booking-error' }, error.message));
      }
    }
    load();
  }

  // ------------------------------------------------------------ Join
  function joinPage() {
    const card = document.getElementById('joinPage');
    if (!card) return;
    call('join', link, true).then(d => {
      if (d.early) {
        card.replaceChildren(el('p', { class: 'pay-status' }, 'Not open yet'),
          el('p', {}, `Your session with ${d.with} is on ${d.when} IST. This page opens 15 minutes before the start.`),
          el('p', { class: 'booking-demo-note' }, 'Keep this link: it is unique to you.'));
        return;
      }
      card.replaceChildren(
        el('p', { class: 'pay-status is-good' }, "You're checked in"),
        el('p', {}, `Session with ${d.with} · ${d.when} IST`),
        el('div', { class: 'meet-room' }, el('small', {}, 'Google Meet room'), el('strong', {}, d.meet_code)),
        el('button', { type: 'button', class: 'btn-coral', disabled: true }, 'Open Google Meet'),
        el('p', { class: 'booking-demo-note' },
          'Demo: in the live system this button opens Google Meet. Here, Aproch records that you joined, ' +
          'so the admin is not alerted.'));
    }).catch(error => card.replaceChildren(el('p', { class: 'booking-error' }, error.message)));
  }

  // ------------------------------------------------------------ Feedback
  function feedbackPage() {
    const form = document.getElementById('feedbackPage');
    if (!form) return;
    const thanks = text => form.replaceChildren(el('p', { class: 'pay-status is-good' }, 'Thank you'),
      el('p', {}, text),
      el('p', { class: 'booking-demo-note' }, 'If you are struggling right now, please call Tele-MANAS on 14416 (free, 24x7) or see '),
      el('a', { href: '/crisis-help' }, 'crisis help'));

    call('session_details', link).then(d => {
      if (d.feedback_given) return thanks('We already have your feedback for this session.');
      if (d.session_status !== 'Completed') {
        form.replaceChildren(el('p', {}, 'Feedback opens after your session.'));
        return;
      }
      const labels = ['Not helpful', 'Not great', 'Okay', 'Good', 'Really helpful'];
      const rating = el('div', { class: 'rating-row', role: 'radiogroup', 'aria-label': 'Rating' },
        labels.map((label, i) => el('label', { class: 'rating-option' },
          el('input', { type: 'radio', name: 'rating', value: String(i + 1), required: true }),
          el('strong', {}, String(i + 1)), el('small', {}, label))));
      const error = el('p', { class: 'booking-error is-hidden' });
      const submit = el('button', { class: 'btn-coral', type: 'submit' }, 'Send feedback');
      form.replaceChildren(
        el('p', {}, `Your session with ${d.practitioner}, ${d.when}.`),
        el('h2', {}, 'How helpful was it?'), rating,
        el('label', { class: 'booking-field' }, el('span', {}, 'Anything you want to tell us? (optional)'),
          el('textarea', { name: 'comment', rows: '4', maxlength: '2000' })),
        el('label', { class: 'booking-check' }, el('input', { type: 'checkbox', name: 'nutrition_interest' }),
          el('span', {}, "I'd like to hear about Aproch's nutrition support")),
        error, submit);
      form.addEventListener('submit', async event => {
        event.preventDefault();
        const values = Object.fromEntries(new FormData(form));
        if (!values.rating) { error.textContent = 'Choose a rating from 1 to 5.'; error.classList.remove('is-hidden'); return; }
        submit.disabled = true;
        try {
          await call('feedback', { ...link, ...values }, true);
          thanks(Number(values.rating) <= 2
            ? "We're sorry it wasn't right. Someone from our team will call you within a day."
            : 'Your feedback helps us look after everyone better.');
        } catch (err) {
          error.textContent = err.message; error.classList.remove('is-hidden'); submit.disabled = false;
        }
      });
    }).catch(err => form.replaceChildren(el('p', { class: 'booking-error' }, err.message)));
  }

  bookPage();
  payPage();
  joinPage();
  feedbackPage();
})();
