frappe.pages["aproch-admin"].on_page_load = function (wrapper) {
    frappe.aproch_desk.mount(wrapper, "admin");
};

frappe.pages["aproch-admin"].on_page_show = function (wrapper) {
    wrapper.aprochPage.refresh();
};
