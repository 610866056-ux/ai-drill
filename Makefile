.PHONY: run install freeze test init-db run-discovery review approved run-offer-forge orders create-order run-fulfillment

run:
	uvicorn apps.api.src.main:app --reload

install:
	python -m pip install --upgrade pip
	pip install -r requirements.txt

init-db:
	python -m apps.worker.src.operator_cli init-db

run-discovery:
	python -m apps.worker.src.operator_cli run-discovery

review:
	python -m apps.worker.src.operator_cli review --limit 10

approved:
	python -m apps.worker.src.operator_cli approved --limit 10

run-offer-forge:
	python -m apps.worker.src.operator_cli run-offer-forge --skip-persist

orders:
	python -m apps.worker.src.operator_cli orders --limit 10

create-order:
	python -m apps.worker.src.operator_cli create-order --offer-id 1 --client-name "Demo Client"

run-fulfillment:
	python -m apps.worker.src.operator_cli run-fulfillment --skip-persist

test:
	python -m unittest discover -s tests -v

freeze:
	pip freeze > requirements.txt
