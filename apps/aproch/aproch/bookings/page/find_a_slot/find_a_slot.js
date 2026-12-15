// Find a slot: the admin's main screen.
// Left: enquiries waiting, oldest first. Right: who is free over the next three days.
frappe.pages['find-a-slot'].on_page_load = function (wrapper) {
  const page = frappe.ui.make_app_page({ parent: wrapper, title: __('Find a slot'), single_column: true });
  new FindASlot(page);
};

frappe.pages['find-a-slot'].on_page_show = function (wrapper) {
  const enquiry = frappe.route_options?.enquiry;
  if (enquiry && wrapper.find_a_slot) wrapper.find_a_slot.choose(enquiry);
  frappe.route_options = null;
};

class FindASlot {
  constructor(page) {
    this.page = page;
    page.wrapper[0].find_a_slot = this;
    const esc = frappe.utils.escape_html;
    this.esc = esc;
    this.$body = $(`
      <div class="aproch-finder">
        <aside class="aproch-queue">
          <div class="aproch-queue-head">
            <strong>${__('Waiting, oldest first')}</strong>
            <span class="text-muted small">${__('Everyone below has had an instant reply.')}</span>
          </div>
          <div class="aproch-queue-list"></div>
        </aside>
        <section class="aproch-results">
          <div class="aproch-enquiry-card"></div>
          <div class="aproch-filters"></div>
          <div class="aproch-days"></div>
        </section>
      </div>`).appendTo(page.body);

    const filters = this.$body.find('.aproch-filters');
    const make = (df) => {
      const field = frappe.ui.form.make_control({ df: { ...df, change: () => this.refresh() }, parent: filters, render_input: true });
      field.$wrapper.addClass('aproch-filter');
      return field;
    };
    this.fields = {
      service: make({ fieldname: 'service', label: __('Service'), fieldtype: 'Select',
        options: ['Therapy', 'Nutrition consultation'], default: 'Therapy' }),
      date: make({ fieldname: 'date', label: __('From'), fieldtype: 'Date', default: frappe.datetime.get_today() }),
      language: make({ fieldname: 'language', label: __('Language'), fieldtype: 'Link', options: 'Spoken Language' }),
      topic: make({ fieldname: 'topic', label: __('Topic'), fieldtype: 'Link', options: 'Support Topic' }),
      practitioner: make({ fieldname: 'practitioner', label: __('Practitioner'), fieldtype: 'Link', options: 'Practitioner' }),
    };
    this.fields.service.set_value('Therapy');
    this.fields.date.set_value(frappe.datetime.get_today());

    page.set_secondary_action(__('Refresh'), () => { this.loadQueue(); this.refresh(); }, 'refresh');
    if (frappe.user.has_role(['Founder', 'System Manager'])) {
      page.add_inner_button(__('Demo: simulate a post burst'), () => this.burst());
    }
    this.enquiry = null;
    this.loadQueue();
    this.refresh();
    frappe.realtime.on('list_update', (data) => {
      if (data?.doctype === 'Enquiry') this.loadQueue();
    });
  }

  async loadQueue() {
    const rows = await frappe.db.get_list('Enquiry', {
      filters: { status: ['in', ['New', 'Acknowledged']] },
      fields: ['name', 'contact_name', 'client_label', 'channel', 'received_at', 'interest', 'language', 'safety_flag'],
      order_by: 'received_at asc', limit: 50,
    });
    const list = this.$body.find('.aproch-queue-list').empty();
    if (!rows.length) {
      list.append(`<p class="text-muted small p-3">${__('No one is waiting. Nice.')}</p>`);
      return;
    }
    for (const row of rows) {
      const waited = moment(frappe.datetime.now_datetime()).diff(moment(row.received_at), 'minutes');
      const late = waited > 15 ? 'is-late' : '';
      const name = this.esc(row.client_label || row.contact_name);
      $(`<button class="aproch-queue-item ${row.name === this.enquiry?.name ? 'is-active' : ''}">
          <span class="aproch-wait ${late}">${waited < 120 ? waited + ' min' : moment(row.received_at).fromNow(true)}</span>
          <strong>${name}${row.safety_flag ? ' <span class="indicator-pill red">' + __('Safety') + '</span>' : ''}</strong>
          <small>${this.esc(row.channel)} · ${this.esc(row.interest || '')}${row.language ? ' · ' + this.esc(row.language) : ''}</small>
        </button>`).on('click', () => this.choose(row.name)).appendTo(list);
    }
  }

  async choose(name) {
    const enq = await frappe.db.get_doc('Enquiry', name);
    this.enquiry = enq;
    const nutrition = (enq.interest || '').startsWith('Nutrition');
    this.fields.service.set_value(nutrition ? 'Nutrition consultation' : 'Therapy');
    this.fields.language.set_value(enq.language || '');
    this.fields.topic.set_value(enq.topic || '');
    const card = this.$body.find('.aproch-enquiry-card').empty().addClass('is-set');
    $(`<div>
        <div class="text-muted small">${__('Finding a time for')} <a href="/desk/enquiry/${encodeURIComponent(enq.name)}">${enq.name}</a> · ${this.esc(enq.channel)}</div>
        <h4>${this.esc(enq.client_label || enq.contact_name)}</h4>
        <p>${this.esc(enq.message || '')}</p>
      </div>`).appendTo(card);
    $(`<button class="btn btn-xs btn-default">${__('Clear')}</button>`).on('click', () => {
      this.enquiry = null; card.empty().removeClass('is-set'); this.loadQueue();
    }).appendTo(card);
    this.loadQueue();
  }

  async refresh() {
    const v = Object.fromEntries(Object.entries(this.fields).map(([k, f]) => [k, f.get_value()]));
    if (!v.date) return;
    const days = this.$body.find('.aproch-days').html(`<p class="text-muted">${__('Checking availability…')}</p>`);
    const { message } = await frappe.call('aproch.api.desk.find_slots', v);
    days.empty();
    for (const day of message) {
      const col = $(`<div class="aproch-day"><h5>${this.esc(day.label)}</h5></div>`).appendTo(days);
      if (!day.slots.length) { col.append(`<p class="text-muted small">${__('No one free')}</p>`); continue; }
      const byPerson = {};
      for (const slot of day.slots) (byPerson[slot.practitioner] ||= []).push(slot);
      for (const [person, slots] of Object.entries(byPerson)) {
        const first = slots[0];
        const row = $(`<div class="aproch-person">
            <div class="aproch-person-head">
              ${first.photo ? `<img src="${encodeURI(first.photo)}" alt="">` : ''}
              <div><strong>${this.esc(person)}</strong>
              <small>${this.esc(first.languages.join(', '))} · ${format_currency(first.fee, 'INR', 0)}</small></div>
            </div>
            <div class="aproch-times"></div>
          </div>`).appendTo(col);
        for (const slot of slots) {
          $(`<button class="btn btn-sm btn-default">${this.esc(slot.label)}</button>`)
            .on('click', () => this.hold(slot)).appendTo(row.find('.aproch-times'));
        }
      }
    }
  }

  hold(slot) {
    if (!this.enquiry) {
      frappe.msgprint(__('Pick the enquiry you are booking for from the queue on the left first.'));
      return;
    }
    const who = this.esc(this.enquiry.client_label || this.enquiry.contact_name);
    const when = moment(slot.starts_at).format('ddd D MMM, h:mm A');
    frappe.confirm(
      __('Hold {0} with {1} for {2}? The slot is held for 30 minutes and the payment link goes out on WhatsApp.',
        [`<b>${when}</b>`, `<b>${this.esc(slot.practitioner)}</b>`, `<b>${who}</b>`]),
      async () => {
        try {
          const { message: session } = await frappe.call('aproch.api.desk.hold_for_enquiry', {
            enquiry: this.enquiry.name, practitioner: slot.practitioner, starts_at: slot.starts_at,
            service: this.fields.service.get_value(),
            package: this.enquiry.interest === 'Nutrition package' ? 1 : 0,
          });
          frappe.show_alert({ message: __('Held {0}. Payment link sent.', [session]), indicator: 'green' });
          frappe.set_route('Form', 'Session', session);
        } catch (e) {
          this.refresh();
        }
      });
  }

  burst() {
    frappe.confirm(__('Create the ten enquiries that arrive in ten minutes after an Instagram post? Each one is acknowledged at once.'),
      async () => {
        const { message } = await frappe.call('aproch.api.desk.simulate_burst');
        frappe.show_alert({ message: __('{0} enquiries arrived and were acknowledged.', [message.length]), indicator: 'blue' });
        this.loadQueue();
      });
  }
}
