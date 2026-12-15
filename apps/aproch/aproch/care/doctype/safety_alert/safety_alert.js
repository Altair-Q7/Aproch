frappe.ui.form.on('Safety Alert', {
  refresh(frm) {
    if (frm.doc.status === 'Open') {
      frm.set_intro(__('Call the client now. Check they are safe, share Tele-MANAS (14416) and record what you did below. Then set the status.'), 'red');
    }
    if (frm.doc.source_doctype && frm.doc.source_name) {
      frm.add_custom_button(__('Open {0}', [__(frm.doc.source_doctype)]),
        () => frappe.set_route('Form', frm.doc.source_doctype, frm.doc.source_name));
    }
  },
});
