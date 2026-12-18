frappe.pages["aproch-today"].on_page_load = function (wrapper) {
    frappe.aproch_desk.mount(wrapper, "today");
};

frappe.pages["aproch-today"].on_page_show = function (wrapper) {
    wrapper.aprochPage.refresh();
};
