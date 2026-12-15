frappe.ui.form.on('Enquiry', {
  refresh(frm) {
    if (frm.is_new()) return;
    if (frm.doc.safety_flag) {
      frm.dashboard.set_headline_alert(__('This message raised a safety alert. A founder has been told.'), 'red');
    }
    const minutes = moment(frm.doc.acknowledged_at || frappe.datetime.now_datetime()).diff(moment(frm.doc.received_at), 'seconds');
    if (frm.doc.acknowledged_at) {
      frm.set_intro(__('Acknowledged on WhatsApp {0} seconds after it arrived.', [Math.max(minutes, 0)]), 'green');
    }
    if (['New', 'Acknowledged'].includes(frm.doc.status)) {
      frm.add_custom_button(__('Find a slot'), () => {
        frappe.route_options = { enquiry: frm.doc.name };
        frappe.set_route('find-a-slot');
      }).addClass('btn-primary');
      frm.add_custom_button(__('Close'), () => frappe.prompt({
        fieldname: 'reason', fieldtype: 'Select', label: __('Why'), reqd: 1,
        options: ['No reply', 'Not the right fit', 'Duplicate', 'Referred elsewhere'],
      }, ({ reason }) => frappe.db.set_value('Enquiry', frm.doc.name, { status: 'Closed', closed_reason: reason })
        .then(() => frm.reload_doc()), __('Close enquiry')));
    }
    if (frm.doc.session) {
      frm.add_custom_button(__('Open session'), () => frappe.set_route('Form', 'Session', frm.doc.session));
    }
  },
});
