// Desk helpers are added below.

// "client_label" (e.g. "Aditi M.") is what lists show. On a form the Client link already
// displays the same name, so the copy would only repeat it.
["Enquiry", "Session", "Follow Up", "Safety Alert", "Session Feedback", "Food Log", "Nutrition Plan", "Payment"]
	.forEach((doctype) => {
		frappe.ui.form.on(doctype, {
			refresh(frm) {
				frm.toggle_display("client_label", false);
			},
		});
	});

// Safety: the server sends this only to founders, the moment a self-harm phrase is found.
$(document).on("app_ready", () => {
	frappe.realtime.on("aproch_safety_alert", (data) => {
		const esc = frappe.utils.escape_html;
		const dialog = new frappe.ui.Dialog({
			title: __("Safety alert: {0} needs a call now", [esc(data.client)]),
			indicator: "red",
			fields: [{
				fieldtype: "HTML",
				options: `<div class="aproch-safety-popup">
					<p>${__("A self-harm phrase was found in {0}.", [`<b>${esc(data.source)}</b>`])}</p>
					<p class="text-muted">${__("Matched")}: ${esc(data.phrases)}</p>
					<p>${__("Call the client now. Share Tele-MANAS 14416 if needed, then record what you did on the alert.")}</p>
				</div>`,
			}],
			primary_action_label: __("Open the alert"),
			primary_action() {
				dialog.hide();
				frappe.set_route("Form", "Safety Alert", data.alert);
			},
		});
		dialog.show();
		// Browsers refuse sound until the page has been clicked; the pop-up is what matters.
		const sound = document.getElementById("sound-alert");
		if (sound && !frappe.boot.user.mute_sounds) sound.play()?.catch(() => {});
	});
});
