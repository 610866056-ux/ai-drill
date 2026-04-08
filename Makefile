.PHONY: run install freeze test init-db run-discovery review

run:
\tuvicorn apps.api.src.main:app --reload

install:
\tpython -m pip install --upgrade pip
\tpip install -r requirements.txt

init-db:
\tpython -m apps.worker.src.operator_cli init-db

run-discovery:
\tpython -m apps.worker.src.operator_cli run-discovery

review:
\tpython -m apps.worker.src.operator_cli review --limit 10

test:
\tpython -m unittest discover -s tests -v

freeze:
\tpip freeze > requirements.txt
