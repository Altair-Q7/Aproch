(() => {
    const desk = "/desk/aproch-payments/";
    const routes = {
        enquiries: desk + "aproch-enquiry",
        bookings: desk + "aproch-booking",
        payments: desk + "aproch-upi-payment",
    };
    const metrics = {
        enquiries: ["Open enquiries", "inbox", "peach", "enquiries"],
        pending: ["Payments pending", "wallet", "amber", "bookings"],
        today: ["Confirmed today", "calendar-days", "mint", "bookings"],
        reviews: ["Payments to review", "circle-alert", "blue", "payments"],
    };

    function element(tag, classes = "", text) {
        const node = document.createElement(tag);
        node.className = classes;
        if (text !== undefined) node.textContent = text;
        return node;
    }

    function icon(name, classes = "") {
        const node = element("span", `aproch-icon ${classes}`);
        node.setAttribute("aria-hidden", "true");
        node.innerHTML = frappe.utils.icon(name, "md");
        return node;
    }

    function link(label, href, classes = "aproch-text-link", symbol = "arrow-up-right") {
        const node = element("a", classes);
        node.href = href;
        node.append(element("span", "", label), icon(symbol));
        return node;
    }

    function button(label, action) {
        const node = element("button", "aproch-outline-button");
        node.type = "button";
        node.append(icon("refresh-cw"), element("span", "", label));
        node.addEventListener("click", action);
        return node;
    }

    function dateLabel(date, format) {
        return new Intl.DateTimeFormat("en-IN", { timeZone: "Asia/Kolkata", ...format })
            .format(new Date(`${date}T12:00:00+05:30`));
    }

    function timeLabel(time) {
        if (!time) return "";
        const [hours, minutes] = time.split(":").map(Number);
        return `${hours % 12 || 12}:${String(minutes).padStart(2, "0")} ${hours < 12 ? "AM" : "PM"}`;
    }

    function relativeDate(value) {
        const date = value?.slice(0, 10);
        return date ? dateLabel(date, { day: "numeric", month: "short" }) : "";
    }

    function listRoute(key, filters) {
        const entries = Object.entries(filters).map(([field, value]) => [
            field, Array.isArray(value) ? JSON.stringify(value) : value,
        ]);
        return `${routes[key]}?${new URLSearchParams(entries)}`;
    }

    function panel(title, accessory) {
        const section = element("section", "aproch-panel");
        const head = element("header", "aproch-panel-heading");
        head.append(element("h2", "", title));
        if (accessory) head.append(accessory);
        section.append(head);
        return section;
    }

    function hero(title, detail, actions, illustrated = false) {
        const section = element("header", "aproch-desk-hero");
        const content = element("div", "aproch-intro");
        content.append(element("h1", "", title), element("p", "", detail));
        if (illustrated) {
            section.classList.add("aproch-desk-hero-illustrated");
            const art = element("span", "aproch-hero-art");
            art.setAttribute("aria-hidden", "true");
            const image = element("img");
            image.src = "/assets/aproch_brand/images/feature-compassionate-care.jpg";
            image.alt = "";
            art.append(image);
            section.append(art);
        }
        section.append(content, actions);
        return section;
    }

    function stat({key, count, filters}) {
        const [label, symbol, tone, route] = metrics[key];
        const card = element("a", `aproch-stat aproch-tone-${tone}`);
        card.href = listRoute(route, filters);
        const top = element("div", "aproch-stat-header");
        top.append(icon(symbol, "aproch-icon-tile"), icon("arrow-up-right", "aproch-stat-arrow"));
        card.append(top, element("strong", "", String(count)), element("span", "", __(label)));
        return card;
    }

    function recordLink(route, row, title, subtitle, badge) {
        const item = element("a", "aproch-record");
        item.href = `${routes[route]}/${encodeURIComponent(row.name)}`;
        const copy = element("span", "aproch-record-copy");
        copy.append(element("strong", "", title), element("span", "", subtitle));
        item.append(copy, badge, icon("chevron-right", "aproch-record-chevron"));
        return item;
    }

    function enquiryRow(row) {
        const time = [relativeDate(row.creation), timeLabel(row.creation?.slice(11))].filter(Boolean).join(" · ");
        return recordLink("enquiries", row, __("Enquiry {0}", [row.name.slice(-8).toUpperCase()]),
            __("Received {0}", [time]), element("span", "aproch-status aproch-tone-peach", __("Open")));
    }

    function bookingRow(row) {
        const styles = {
            "UPI Confirmed": ["Confirmed", "mint"],
            "Aproch Demo Confirmed": ["Demo confirmed", "mint"],
            "Payment Pending": ["Payment pending", "amber"],
            "UPI Refunded": ["Refunded", "blue"],
        };
        const [status, tone] = styles[row.status] || [row.status || "Booking", "neutral"];
        const services = { therapy: "Therapy", nutrition: "Food & Nutrition" };
        const service = services[row.service] || row.service || "Booking";
        const schedule = [relativeDate(row.session_date), timeLabel(row.session_time)].filter(Boolean).join(" · ");
        return recordLink("bookings", row, __(service), schedule,
            element("span", `aproch-status aproch-tone-${tone}`, __(status)));
    }

    function recordPanel(title, route, rows, getRow, empty, note) {
        const section = panel(title, link(__("View all"), route, "aproch-text-link", "chevron-right"));
        section.append(element("p", "aproch-panel-note", note));
        if (rows.length) section.append(...rows.map(getRow));
        else section.append(element("p", "aproch-panel-empty", empty));
        return section;
    }

    function dashboard(data, refresh) {
        const actions = element("div", "aproch-hero-actions");
        if (data.can_open_queue) {
            actions.append(link(__("Open enquiry queue"), listRoute("enquiries", {status: "Open"}),
                "aproch-primary-button", "arrow-right"));
        }
        actions.append(button(__("Refresh"), refresh));

        const screen = element("div", "aproch-screen");
        const date = dateLabel(data.date, { weekday: "long", day: "numeric", month: "long" });
        screen.append(hero(__("Today"), __("{0} · India Standard Time", [date]), actions, true));

        if (data.metrics.length) {
            const cards = element("section", "aproch-metrics");
            cards.setAttribute("aria-label", __("Practice summary"));
            cards.append(...data.metrics.map(stat));
            screen.append(cards);
        }

        const lists = element("div", "aproch-panel-grid");
        if (data.enquiries) lists.append(recordPanel(__("Enquiry queue"), listRoute("enquiries", {status: "Open"}),
            data.enquiries, enquiryRow, __("No open enquiries."), __("Oldest open enquiries first")));
        if (data.bookings) lists.append(recordPanel(__("Upcoming bookings"), routes.bookings, data.bookings,
            bookingRow, __("No upcoming bookings."), __("Next scheduled sessions")));
        if (lists.childElementCount) screen.append(lists);
        return screen;
    }

    function administration(data, refresh) {
        const screen = element("div", "aproch-screen");
        screen.append(hero(__("Administration"), __("Manage staff access and practice settings."),
            button(__("Refresh"), refresh)));

        const tools = panel(__("Workspace settings"));
        const items = element("div", "aproch-settings-grid");
        for (const [key, title, detail, symbol, route] of [
            ["users", "Users", "Staff accounts and access", "users-round", "/desk/user"],
            ["roles", "Roles", "Permission groups", "shield-check", "/desk/role"],
            ["workflow", "Booking workflow", "Payment verification and refunds", "workflow",
                `/desk/workflow/${encodeURIComponent(data.workflow)}`],
            ["settings", "System settings", "Time zone, locale and defaults", "settings", "/desk/system-settings"],
        ]) {
            if (!data.access[key]) continue;
            const item = element("a", "aproch-setting");
            item.href = route;
            const copy = element("span", "aproch-record-copy");
            copy.append(element("strong", "", __(title)), element("span", "", __(detail)));
            item.append(icon(symbol, "aproch-icon-tile aproch-tone-blue"), copy, icon("arrow-up-right"));
            items.append(item);
        }
        tools.append(items);

        const enabled = Object.keys(data.modules).filter(module => data.modules[module]);
        const modules = panel(__("Available modules"),
            element("span", "aproch-status aproch-tone-mint", __("{0} enabled", [enabled.length])));
        modules.append(element("p", "aproch-panel-note", __("Module access is managed in NGS.")));
        const index = Object.entries(frappe.boot.module_sidebars || {});
        const lists = { Maintenance: "Maintenance Schedule", Subcontracting: "Subcontracting Order" };
        const readable = frappe.boot.user.can_read || [];
        const grid = element("div", "aproch-module-grid");
        for (const module of enabled.sort((a, b) => __(a).localeCompare(__(b)))) {
            const shell = index.find(([name, entry]) => entry.module === module || name === module);
            const target = shell?.[0] || (readable.includes(lists[module]) ? lists[module] : null);
            const item = element(target ? "a" : "div", "aproch-module-tile");
            if (target) item.href = "/desk/" + frappe.router.slug(target);
            item.append(icon("layout-grid", "aproch-icon-tile aproch-tone-blue"), element("strong", "", __(module)));
            if (target) item.append(icon("arrow-up-right"));
            grid.append(item);
        }
        modules.append(grid);
        screen.append(tools, modules);
        return screen;
    }

    function mount(wrapper, screen) {
        const isAdmin = screen === "admin";
        const page = frappe.ui.make_app_page({
            parent: wrapper, title: isAdmin ? __("Administration") : __("Today"), single_column: true,
        });
        const root = element("div", "aproch-desk");
        page.main.get(0).append(root);
        let loading = false;
        async function refresh() {
            if (loading) return;
            loading = true;
            root.setAttribute("aria-busy", "true");
            if (!root.childElementCount) {
                const status = element("p", "aproch-page-feedback", __("Loading your workspace…"));
                status.setAttribute("role", "status");
                root.append(status);
            }
            try {
                const method = isAdmin ? "get_administration" : "get_today";
                const {message} = await frappe.call({method: `aproch_payments.desk.${method}`, type: "GET"});
                root.replaceChildren(isAdmin ? administration(message, refresh) : dashboard(message, refresh));
            } catch {
                const status = element("div", "aproch-page-feedback");
                status.setAttribute("role", "alert");
                status.append(element("p", "", __("The workspace could not be loaded.")), button(__("Retry"), refresh));
                root.replaceChildren(status);
            } finally {
                loading = false;
                root.removeAttribute("aria-busy");
            }
        }
        wrapper.aprochPage = { refresh };
        refresh();
    }

    frappe.aproch_desk = { mount };
})();
