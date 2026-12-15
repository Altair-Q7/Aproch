(() => {
  const form = document.getElementById('bookingForm');
  if (!form) return;

  const steps = [...form.querySelectorAll('.booking-step')];
  const progress = [...form.querySelectorAll('.booking-progress span')];
  const availability = document.getElementById('availability');
  const result = document.getElementById('bookingResult');
  const summary = document.getElementById('bookingSummary');
  const date = form.elements.date;
  const continueButton = steps[1].querySelector('.booking-next');
  const submit = steps[2].querySelector('button[type="submit"]');
  const formatDate = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata', dateStyle: 'short' });
  const now = Date.now();
  date.min = formatDate.format(now);
  date.value = formatDate.format(now + 86400000);
  if (new URLSearchParams(window.location.search).get('service') === 'nutrition') {
    form.elements.service.value = 'nutrition';
    form.elements.topic.value = 'nutrition';
  }

  let selectedSlot = null;
  let request = null;

  function go(step) {
    steps.forEach((el, i) => el.classList.toggle('is-hidden', i !== step - 1));
    progress.forEach((el, i) => el.classList.toggle('is-current', i <= step - 1));
  }

  function showText(container, pieces) {
    container.replaceChildren(...pieces.map(([tag, content]) => {
      const el = document.createElement(tag);
      el.textContent = content;
      return el;
    }));
  }

  function action(label, onClick) {
    const button = document.createElement('button');
    button.className = 'btn-coral';
    button.type = 'button';
    button.textContent = label;
    button.addEventListener('click', onClick);
    return button;
  }

  async function paymentRequest(booking, method, details = {}) {
    const response = await fetch('/api/payments/' + method, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ booking: booking.id, checkout_token: booking.checkout_token, ...details }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'The payment service is unavailable.');
    return data;
  }

  function deskLink(booking) {
    const link = document.createElement('a');
    link.className = 'btn-coral';
    link.href = booking.desk_url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = 'View in ERPNext Desk';
    return link;
  }

  function paymentMessage(data) {
    if (data.refund_state === 'Processed') return 'Payment refunded';
    if (data.refund_state === 'Failed') return 'Refund needs staff review';
    if (data.refund_state) return 'Refund in progress';
    if (data.booking_status === 'UPI Confirmed') return 'Payment confirmed in ERPNext';
    if (data.payment_state === 'Captured - Review') return 'Payment received after the hold expired. Staff review is required.';
    return 'Waiting for payment confirmation';
  }

  let razorpayScript;
  function loadRazorpay() {
    razorpayScript ||= new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = 'https://checkout.razorpay.com/v1/checkout.js';
      script.onload = resolve;
      script.onerror = () => {
        script.remove();
        razorpayScript = undefined;
        reject(new Error('Razorpay Checkout could not load. Please try again.'));
      };
      document.head.append(script);
    });
    return razorpayScript;
  }

  function mountCheckout(booking, fee) {
    const message = document.createElement('p');
    const actions = document.createElement('div');
    actions.className = 'booking-payment-actions';
    render({ booking_status: 'Payment Pending', payment_state: 'Pending' });

    async function run(method, details) {
      for (const button of actions.querySelectorAll('button')) button.disabled = true;
      try {
        const data = await paymentRequest(booking, method, details);
        render(data);
        return data;
      } catch (error) {
        message.textContent = error.message;
        return null;
      } finally {
        for (const button of actions.querySelectorAll('button')) button.disabled = false;
      }
    }

    async function start() {
      const data = await run('checkout');
      if (!data?.order_id) return;
      if (data.provider === 'simulator') {
        message.textContent = 'Local UPI simulator. This test does not move money.';
        actions.prepend(action('Simulate successful UPI payment', () => run('simulate')));
        actions.querySelector('[data-pay]')?.remove();
        return;
      }
      message.textContent = 'Opening Razorpay Test Mode…';
      try {
        await loadRazorpay();
        new window.Razorpay({
          key: data.key_id,
          order_id: data.order_id,
          amount: data.amount_paise,
          currency: 'INR',
          name: 'Aproch',
          description: 'Session booking (test)',
          config: { display: {
            blocks: { upi_only: { name: 'UPI', instruments: [{ method: 'upi' }] } },
            sequence: ['block.upi_only'],
            preferences: { show_default_blocks: false },
          } },
          handler(response) {
            run('verify', {
              order_id: response.razorpay_order_id,
              payment_id: response.razorpay_payment_id,
              signature: response.razorpay_signature,
            });
          },
          modal: { ondismiss() { message.textContent = 'Checkout closed. You can check its status or reopen it.'; } },
        }).open();
      } catch (error) {
        message.textContent = error.message || 'Checkout could not open.';
      }
    }

    function render(data) {
      showText(result, [
        ['strong', paymentMessage(data)],
        ['span', 'Booking ' + booking.id + ' · ' + fee + ' · Test mode'],
      ]);
      message.textContent = data.refund_reference ? 'Refund reference ' + data.refund_reference
        : data.payment_reference ? 'Payment reference ' + data.payment_reference : '';
      actions.replaceChildren();
      if (data.payment_state === 'Pending') {
        const pay = action('Pay with UPI', start);
        pay.dataset.pay = 'true';
        actions.append(pay);
      }
      actions.append(action('Check payment status', () => run('status')), deskLink(booking));
      result.append(message, actions);
    }
  }

  async function loadSlots() {
    request?.abort();
    const current = new AbortController();
    request = current;
    selectedSlot = null;
    continueButton.disabled = true;
    availability.textContent = 'Checking demo availability…';
    const service = form.elements.service.value;
    steps[1].querySelector('h2').textContent = service === 'nutrition'
      ? 'Choose a dietitian and time' : 'Choose a psychologist and time';

    try {
      const params = new URLSearchParams({ service, date: date.value });
      const response = await fetch('/api/availability?' + params, { signal: current.signal });
      if (!response.ok) throw new Error('Choose a valid date to see available times.');
      const data = await response.json();
      if (current.signal.aborted) return;
      if (!data.slots.length) {
        availability.textContent = 'No demo slots for this date. Try another day.';
        return;
      }
      const cards = data.slots.map(slot => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'slot-card';
        button.setAttribute('aria-pressed', 'false');
        const details = slot.mode + ' · ₹' + slot.fee;
        showText(button, [['strong', slot.time], ['span', slot.psychologist], ['small', details]]);
        button.addEventListener('click', () => {
          for (const card of cards) {
            card.classList.toggle('is-selected', card === button);
            card.setAttribute('aria-pressed', String(card === button));
          }
          selectedSlot = slot;
          continueButton.disabled = false;
          showText(summary, [['strong', slot.psychologist], ['span', date.value + ' · ' + slot.time + ' IST · ' + details]]);
        });
        return button;
      });
      availability.replaceChildren(...cards);
    } catch (error) {
      if (!current.signal.aborted) {
        availability.textContent = 'Availability could not be loaded. Check your date and try again.';
      }
    }
  }

  function updateServiceSelection() {
    for (const option of form.querySelectorAll('.booking-option')) {
      option.classList.toggle('is-selected', option.querySelector('input').checked);
    }
  }
  updateServiceSelection();
  form.addEventListener('change', event => {
    if (event.target.name !== 'service') return;
    form.elements.topic.value = form.elements.service.value === 'nutrition' ? 'nutrition' : 'general';
    updateServiceSelection();
  });
  steps[0].querySelector('.booking-next').addEventListener('click', () => { go(2); loadSlots(); });
  date.addEventListener('change', loadSlots);
  continueButton.addEventListener('click', () => go(3));
  steps[1].querySelector('.booking-back').addEventListener('click', () => go(1));
  steps[2].querySelector('.booking-back').addEventListener('click', () => {
    result.classList.add('is-hidden');
    go(2);
    loadSlots();
  });

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (!selectedSlot || submit.disabled) return;
    const payload = Object.fromEntries(new FormData(form));
    payload.slot = selectedSlot.time;
    payload.psychologist = selectedSlot.psychologist;
    submit.disabled = true;
    submit.textContent = 'Holding your slot…';
    result.className = 'booking-result is-hidden';
    try {
      const response = await fetch('/api/bookings/hold', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Unable to hold the slot.');
      const booking = data.booking;
      result.className = 'booking-result';
      const fee = new Intl.NumberFormat('en-IN', {
        style: 'currency', currency: 'INR', maximumFractionDigits: 0,
      }).format(selectedSlot.fee);
      if (booking.checkout_token) {
        mountCheckout(booking, fee);
      } else {
        showText(result, [
        ['strong', 'Slot held for 30 minutes'],
        ['span', 'Reference ' + booking.id + (booking.mode === 'erpnext'
          ? ' · Payment Pending in ERPNext'
          : ' · Local demo · Payment Pending')],
        ['span', 'Amount due in this demo ' + fee + '. No money will be collected.'],
        ]);
        if (booking.desk_url) {
          const instructions = document.createElement('p');
          instructions.textContent = 'In Desk, save ' + fee + ' and reference DEMO-' + booking.id +
            ', then choose Verify Demo Payment.';
          result.append(instructions, deskLink(booking));
        }
      }
      form.reset();
      for (const step of steps) step.classList.add('is-hidden');
      form.querySelector('.booking-progress').classList.add('is-hidden');
      result.tabIndex = -1;
      result.focus();
    } catch (error) {
      result.className = 'booking-result booking-error';
      result.textContent = error.message || 'Unable to hold the slot.';
      submit.disabled = false;
      submit.textContent = 'Hold slot';
    }
  });
})();
