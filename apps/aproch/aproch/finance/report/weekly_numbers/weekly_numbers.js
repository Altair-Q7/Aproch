frappe.query_reports['Weekly Numbers'] = {
  filters: [{
    fieldname: 'week', label: __('Any day in the week'), fieldtype: 'Date',
    default: frappe.datetime.get_today(), reqd: 1,
  }],
  formatter(value, row, column, data, default_formatter) {
    value = default_formatter(value, row, column, data);
    if (data?.is_heading && column.fieldname === 'measure') value = `<b>${value}</b>`;
    return value;
  },
};
