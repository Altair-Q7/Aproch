// A held session shows how long the client has left to pay.
const SESSION_COLOURS = {
	Held: "orange",
	Confirmed: "green",
	Completed: "blue",
	"No-show": "red",
	Cancelled: "gray",
	Expired: "gray",
};

frappe.listview_settings["Session"] = {
	add_fields: ["status", "hold_expires_at"],
	get_indicator(doc) {
		const filter = `status,=,${doc.status}`;
		if (doc.status === "Held" && doc.hold_expires_at) {
			const now = moment(frappe.datetime.now_datetime());
			const left = Math.max(0, moment(doc.hold_expires_at).diff(now, "minutes"));
			return [__("Held · {0} min left", [left]), "orange", filter];
		}
		return [__(doc.status), SESSION_COLOURS[doc.status] || "gray", filter];
	},
};
