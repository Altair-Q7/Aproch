frappe.ui.form.on('Payout Run', {
  refresh(frm) {
    if (frm.doc.docstatus === 0 && !frm.is_new()) {
      frm.set_intro(__('Check the lines, then a founder approves the sheet by pressing Submit. Sessions are then marked as paid out.'), 'orange');
      frm.add_custom_button(__('Recalculate'), () => frm.save());
    } else if (frm.doc.docstatus === 1) {
      frm.set_intro(__('Approved by {0} on {1}.', [frm.doc.approved_by, frappe.datetime.str_to_user(frm.doc.approved_at)]), 'green');
    } else if (frm.is_new()) {
      frm.set_intro(__('Pick any day in the week. The sheet covers Monday to Sunday and fills itself in when you save.'));
    }
  },
});
