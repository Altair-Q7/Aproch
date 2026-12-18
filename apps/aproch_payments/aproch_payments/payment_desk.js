frappe.ui.form.on('Aproch UPI Payment', {
  refresh(frm) {
    if (frm.is_new() || !frappe.user.has_role(['Aproch Refund Manager', 'System Manager'])) return;
    if (!['Captured', 'Captured - Review'].includes(frm.doc.state)) return;
    if (['Processed', 'Failed'].includes(frm.doc.refund_state)) return;
    const method = 'aproch_payments.api.refund';
    const submit = reason => frappe.call({
      method,
      args: { booking: frm.doc.booking, reason },
      freeze: true,
      callback() { frm.reload_doc(); },
    });
    const amount = format_currency(frm.doc.amount_paise / 100, 'INR');
    if (frm.doc.refund_state) {
      frm.add_custom_button(__('Check or retry refund'), () => submit(frm.doc.refund_reason));
      return;
    }
    frm.add_custom_button(__('Refund full amount'), () => {
      frappe.prompt([{
        fieldname: 'reason', fieldtype: 'Small Text', label: __('Refund reason'), reqd: 1,
        description: __('Confirm the refund policy before issuing a refund.'),
      }], values => {
        frappe.confirm(__('Refund {0} against this payment?', [amount]), () => submit(values.reason));
      }, __('Refund UPI payment'), __('Continue'));
    });
  },
});
