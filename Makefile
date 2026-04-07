.PHONY: run install freeze

run:
\tuvicorn apps.api.src.main:app --reload

install:
\tpython -m pip install --upgrade pip
\tpip install fastapi uvicorn pydantic python-dotenv

freeze:
\tpip freeze > requirements.txt