API_URL   ?= http://localhost:8001/api/v1
API_KEY   ?= change-me-to-a-real-api-key
USER_ID   ?= 47af4559-8246-11f0-8d6b-02f82d43eacb
TOKEN     ?= ExponentPushToken[-xHfwyE7F3-2mOtLt6muvs]
PLATFORM  ?= ios
TAGS      ?= env:production
TOKEN_ID  ?=
TYPE      ?= test
TITLE     ?= Test Notification
BODY      ?= Sent from Makefile
DEEPLINK  ?=

DB ?= push_notifications.db

.PHONY: start start-docker migrate \
        register list-tokens update-tags unregister unregister-by-token \
        send send-deep send-tags send-silent list-notifications \
        db-tokens db-notifications db-receipts db-sql \
        health help

start:
	uv run uvicorn app.main:app --reload --port 8001

start-docker:
	docker compose up --build

migrate:
	uv run alembic upgrade head

register:
	@curl -s -X POST "$(API_URL)/push/tokens" \
	  -H "Content-Type: application/json" \
	  -H "X-API-Key: $(API_KEY)" \
	  -d '{"token":"$(TOKEN)","platform":"$(PLATFORM)","user_id":"$(USER_ID)","tags":["$(TAGS)"]}' \
	  | python3 -m json.tool

list-tokens:
	@curl -s "$(API_URL)/push/tokens?user_id=$(USER_ID)" \
	  -H "X-API-Key: $(API_KEY)" \
	  | python3 -m json.tool

update-tags:
	@curl -s -X PATCH "$(API_URL)/push/tokens/$(TOKEN_ID)" \
	  -H "Content-Type: application/json" \
	  -H "X-API-Key: $(API_KEY)" \
	  -d '{"tags":["$(TAGS)"]}' \
	  | python3 -m json.tool

unregister:
	@curl -s -X DELETE "$(API_URL)/push/tokens/$(TOKEN_ID)" \
	  -H "X-API-Key: $(API_KEY)" \
	  -w "\nHTTP %{http_code}\n"

unregister-by-token:
	@curl -s -X POST "$(API_URL)/push/tokens/unregister-by-token?user_id=$(USER_ID)&token=$(TOKEN)" \
	  -H "X-API-Key: $(API_KEY)" \
	  -w "\nHTTP %{http_code}\n"

send:
	@curl -s -X POST "$(API_URL)/notifications/send" \
	  -H "Content-Type: application/json" \
	  -H "X-API-Key: $(API_KEY)" \
	  -d '{"type":"$(TYPE)","title":"$(TITLE)","body":"$(BODY)","recipient_filter":{"user_ids":["$(USER_ID)"]}}' \
	  | python3 -m json.tool

send-deep:
	@curl -s -X POST "$(API_URL)/notifications/send" \
	  -H "Content-Type: application/json" \
	  -H "X-API-Key: $(API_KEY)" \
	  -d '{"type":"$(TYPE)","title":"$(TITLE)","body":"$(BODY)","deeplink":"$(DEEPLINK)","recipient_filter":{"user_ids":["$(USER_ID)"]}}' \
	  | python3 -m json.tool

send-tags:
	@curl -s -X POST "$(API_URL)/notifications/send" \
	  -H "Content-Type: application/json" \
	  -H "X-API-Key: $(API_KEY)" \
	  -d '{"type":"$(TYPE)","title":"$(TITLE)","body":"$(BODY)","recipient_filter":{"tags":["$(TAGS)"]}}' \
	  | python3 -m json.tool

send-silent:
	@curl -s -X POST "$(API_URL)/notifications/send" \
	  -H "Content-Type: application/json" \
	  -H "X-API-Key: $(API_KEY)" \
	  -d '{"type":"$(TYPE)","data":{"resource":"devices","action":"refresh"},"presentation":{"content_available":true,"sound":null},"recipient_filter":{"user_ids":["$(USER_ID)"]}}' \
	  | python3 -m json.tool

list-notifications:
	@curl -s "$(API_URL)/notifications?limit=10" \
	  -H "X-API-Key: $(API_KEY)" \
	  | python3 -m json.tool

db-tokens:
	@sqlite3 -header -column $(DB) "SELECT id, user_id, token, platform, tags, enabled, created_at FROM push_tokens ORDER BY created_at DESC;"

db-notifications:
	@sqlite3 -header -column $(DB) "SELECT id, type, title, status, total_tokens, success_count, failure_count, created_at FROM notification_logs ORDER BY created_at DESC LIMIT 20;"

db-receipts:
	@sqlite3 -header -column $(DB) "SELECT id, ticket_id, push_token_id, status, message, checked, created_at FROM receipt_records ORDER BY created_at DESC LIMIT 20;"

db-sql:
	@sqlite3 -header -column $(DB)

health:
	@curl -s "$(API_URL)/health" | python3 -m json.tool

help:
	@echo ""
	@echo "  Server"
	@echo "    make start                          Start dev server (port 8001)"
	@echo "    make start-docker                   Start via Docker Compose"
	@echo "    make migrate                        Run Alembic migrations"
	@echo ""
	@echo "  Tokens"
	@echo "    make register                       Register token (TOKEN, USER_ID, PLATFORM, TAGS)"
	@echo "    make list-tokens                    List tokens for USER_ID"
	@echo "    make update-tags TOKEN_ID=x TAGS=y  Update tags on a token"
	@echo "    make unregister TOKEN_ID=x          Delete token by ID"
	@echo "    make unregister-by-token            Delete by TOKEN + USER_ID"
	@echo ""
	@echo "  Notifications"
	@echo "    make send                           Send to USER_ID (TYPE, TITLE, BODY)"
	@echo "    make send-deep DEEPLINK=events:x    Send with deep link"
	@echo "    make send-tags TAGS=org:x           Broadcast by tags"
	@echo "    make send-silent TYPE=sync_devices  Silent / data-only"
	@echo "    make list-notifications             List recent sends"
	@echo ""
	@echo "  Database"
	@echo "    make db-tokens                      All registered tokens"
	@echo "    make db-notifications               Recent notification logs"
	@echo "    make db-receipts                    Recent delivery receipts"
	@echo "    make db-sql                         Open SQLite shell"
	@echo ""
	@echo "  Other"
	@echo "    make health                         Health check"
	@echo ""

.DEFAULT_GOAL := help
