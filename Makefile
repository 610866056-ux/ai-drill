.PHONY: run install freeze test init-db run-discovery review approved run-offer-forge orders create-order run-fulfillment dashboard notify-test run-improvement run-improvement-auto rollback-prompt promotion-events run-pipeline perf-benchmark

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

dashboard:
	python -m apps.worker.src.operator_cli dashboard

notify-test:
	python -m apps.worker.src.operator_cli notify-test --message "hello from ai-drill"

run-improvement:
	python -m apps.worker.src.operator_cli run-improvement --skip-persist

run-improvement-auto:
	python -m apps.worker.src.operator_cli run-improvement --auto-rollback

rollback-prompt:
	python -m apps.worker.src.operator_cli rollback-prompt --prompt-key delivery_agent.fulfillment_markdown

promotion-events:
	python -m apps.worker.src.operator_cli promotion-events --limit 20

run-pipeline:
	python pipeline/run_mvp_pipeline.py --client-name "Demo Client" --auto-rollback

perf-benchmark:
	python scripts/perf_benchmark.py --runs 10 --client-prefix "Perf" --allow-fallback --auto-rollback

test:
	python -m unittest discover -s tests -v

freeze:
	pip freeze > requirements.txt
