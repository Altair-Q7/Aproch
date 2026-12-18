# Aproch demo. Requires Docker with the compose plugin.
SITE := aproch.localhost
COMPOSE := docker compose
EXEC := $(COMPOSE) exec -T backend

.PHONY: demo up build bootstrap reset restart test logs shell down passwords

## make demo: build, start and seed everything, then print the logins.
demo: .env build up bootstrap passwords

.env:
	@python3 -c "import secrets; t=secrets.token_urlsafe; print(f'DB_ROOT_PASSWORD={t(24)}\nADMIN_PASSWORD=admin\nDEMO_PASSWORD=admin\nAPROCH_PORT=8080\nAPROCH_PAYMENT_MODE=simulator')" > .env
	@chmod 600 .env
	@echo "Created local demo configuration."

build: .env
	$(COMPOSE) build

up: .env
	$(COMPOSE) up -d --renew-anon-volumes --remove-orphans
	@until $(EXEC) true 2>/dev/null; do sleep 1; done

bootstrap:
	@set -a; . ./.env; set +a; \
	$(COMPOSE) exec -T -e DB_ROOT_PASSWORD -e ADMIN_PASSWORD -e DEMO_PASSWORD -e APROCH_PORT -e SEED \
	  backend bash -s < docker/bootstrap.sh
	$(COMPOSE) restart backend worker scheduler >/dev/null

## make reset: drop the demo site and rebuild it with fresh demo data.
reset: .env
	@set -a; . ./.env; set +a; \
	$(EXEC) bench drop-site $(SITE) --db-root-password "$$DB_ROOT_PASSWORD" --force --no-backup
	$(MAKE) bootstrap passwords

## make restart: pick up Python changes in apps/aproch.
restart:
	$(COMPOSE) restart backend worker scheduler
	$(EXEC) bench --site $(SITE) clear-cache

## make test: run the app's unit tests on a throwaway test site.
test:
	@set -a; . ./.env; set +a; \
	$(COMPOSE) exec -T -e DB_ROOT_PASSWORD -e ADMIN_PASSWORD backend bash -c '\
	  [ -f sites/test.localhost/site_config.json ] || bench new-site test.localhost \
	    --db-root-password "$$DB_ROOT_PASSWORD" --admin-password "$$ADMIN_PASSWORD" \
	    --mariadb-user-host-login-scope=% --install-app aproch; \
	  bench --site test.localhost set-config allow_tests true; \
	  bench --site test.localhost migrate >/dev/null; \
	  bench --site test.localhost run-tests --app aproch'

logs:
	$(COMPOSE) logs -f --tail=100 backend worker scheduler

shell:
	$(COMPOSE) exec backend bash

down:
	$(COMPOSE) down

passwords:
	@. ./.env; echo ""; \
	echo "Aproch demo is ready."; \
	echo "  Website:  http://127.0.0.1:$$APROCH_PORT/"; \
	echo "  Desk:     http://127.0.0.1:$$APROCH_PORT/desk/aproch-operations"; \
	echo "  Logins (password: $$DEMO_PASSWORD)"; \
	echo "    Administrator          Frappe system owner"; \
	echo "    founder@aproch.demo    Founder: everything, full client names, refunds, payouts"; \
	echo "    admin@demo.in          Admin: daily queues, masked client names, no exports"; \
	echo "    safiyath@aproch.demo   Practitioner: own sessions and availability only"
