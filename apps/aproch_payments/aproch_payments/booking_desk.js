frappe.ui.form.on('Aproch Booking', {
  refresh(frm) {
    if (frm.is_new() || !frm.doc.aproch_slot_key) return;
    frappe.db.get_value('Aproch UPI Payment', { booking: frm.doc.name }, 'name').then(({ message }) => {
      if (!message?.name) return;
      frm.add_custom_button(__('UPI payment record'), () => {
        frappe.set_route('Form', 'Aproch UPI Payment', message.name);
      });
    });
  },
});
