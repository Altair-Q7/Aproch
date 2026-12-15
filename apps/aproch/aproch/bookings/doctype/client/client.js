frappe.ui.form.on('Client', {
  refresh(frm) {
    frm.set_intro(__('Shared screens show "{0}" only. Contact details are visible to admins and founders; the last name to founders.',
      [frm.doc.display_name || __('first name and initial')]));
    if (!frm.is_new()) {
      frm.add_custom_button(__('Sessions'), () => frappe.set_route('List', 'Session', { client: frm.doc.name }));
    }
  },
});
