.PHONY: test run build up down logs

test:
	python3 -m unittest discover -s tests -v

run:
	APP_PORT=8000 python3 app.py

build:
	docker compose -f docker-compose.yaml build

up:
	docker compose -f docker-compose.yaml up -d --build

down:
	docker compose -f docker-compose.yaml down

logs:
	docker compose -f docker-compose.yaml logs -f --tail=100
