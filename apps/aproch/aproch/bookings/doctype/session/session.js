// Session form: explains the status in words and offers the next action.
frappe.ui.form.on('Session', {
  refresh(frm) {
    const call = (method, args = {}) => frappe.call({
      method: 'aproch.api.desk.' + method, args: { session: frm.doc.name, ...args }, freeze: true,
    }).then(() => frm.reload_doc());
    const staff = frappe.user.has_role(['Aproch Admin', 'Founder', 'System Manager']);
    const founder = frappe.user.has_role(['Founder', 'System Manager']);

    const intro = {
      Held: [__('Held until {0} while {1} pays by UPI. If they don\'t pay in time the slot is released by itself.',
        [frappe.datetime.str_to_user(frm.doc.hold_expires_at), frm.doc.client_label]), 'orange'],
      Confirmed: [__('Paid and confirmed. Both sides have their private link, and reminders are scheduled.'), 'green'],
      Completed: [__('Took place. A feedback request went out, and a follow-up offer is scheduled for 48 hours later.'), 'blue'],
      'No-show': [__('{0} did not join. No refund applies under the policy.', [frm.doc.client_label]), 'red'],
      Cancelled: [__('Cancelled. Any refund the policy allowed is recorded on the payment.'), 'gray'],
      Expired: [__('The 30-minute hold ended without payment, so the time was released.'), 'gray'],
    }[frm.doc.status];
    if (intro) frm.set_intro(intro[0], intro[1]);

    if (frm.is_new()) return;
    frm.add_custom_button(__('Messages'), () => frappe.set_route('List', 'Message Log',
      { reference_doctype: 'Session', reference_name: frm.doc.name }));

    if (staff && frm.doc.status === 'Held') {
      frm.add_custom_button(__('Resend payment link'), () => call('resend_payment_link'));
      frm.add_custom_button(__('Client pays (demo)'), () => call('demo_client_pays'), __('Demo'));
      frm.add_custom_button(__('Release hold'), () => cancel(frm, call), __('Actions'));
    }
    if (frm.doc.status === 'Confirmed') {
      frm.add_custom_button(__('Mark completed'), () => call('mark_completed'), __('Actions'));
      frm.add_custom_button(__('Mark as missed'), () => frappe.confirm(
        __('Mark this session as missed? The client is not refunded under the policy.'), () => call('mark_no_show')), __('Actions'));
      if (staff) {
        frm.add_custom_button(__('Client joins (demo)'), () => call('demo_client_joins'), __('Demo'));
        if (founder) frm.add_custom_button(__('Cancel and refund'), () => cancel(frm, call), __('Actions'));
      }
    }
    if (frm.doc.status === 'Confirmed' && !frm.doc.client_joined_at && moment().isAfter(moment(frm.doc.starts_at))) {
      frm.dashboard.set_headline_alert(__('{0} has not joined yet. Message them on WhatsApp.', [frm.doc.client_label]), 'red');
    }
    frm.page.set_indicator(frm.doc.status, { Held: 'orange', Confirmed: 'green', Completed: 'blue',
      'No-show': 'red', Cancelled: 'gray', Expired: 'gray' }[frm.doc.status]);
  },
});

function cancel(frm, call) {
  frappe.call('aproch.api.desk.refund_preview', { session: frm.doc.name }).then(({ message }) => {
    const d = new frappe.ui.Dialog({
      title: __('Cancel {0}', [frm.doc.name]),
      fields: [
        { fieldtype: 'HTML', options: `<p>${frappe.utils.escape_html(message.rule)}</p>` +
          (message.paid ? `<p><b>${__('Refund')}: ${format_currency(message.amount, 'INR')}</b> ${__('of')} ${format_currency(message.paid, 'INR')}</p>` : '') },
        { fieldname: 'reason', fieldtype: 'Small Text', label: __('Reason'), reqd: 1 },
      ],
      primary_action_label: message.amount ? __('Cancel and refund') : __('Cancel session'),
      primary_action: ({ reason }) => { d.hide(); call('cancel_session', { reason }); },
    });
    d.show();
  });
}
