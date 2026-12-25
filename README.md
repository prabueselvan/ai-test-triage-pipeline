# AI Test Triage Pipeline

An AI-driven QA pipeline built with LangGraph and Playwright. The AI does the
work; a tester makes every approval decision.

## What works today

1. A ticket goes in and the AI drafts a requirement. The tester approves or comments.
2. The AI writes test cases. The tester approves or comments.
3. The AI writes Playwright tests using the Page Object Model.
4. The tests run in Chrome. Each failure is compared with that test's last pass
   (test code and page fields).
5. The AI suggests why each test failed, and the results go into `triage-report.html`.
6. A web dashboard runs the ticket flow and answers questions about the reports
   using RAG.
7. From the dashboard you can push approved scripts, and let the AI propose a
   fix for a broken test. You read the change before it is pushed; product bugs
   are never "fixed".
8. After each build Jenkins publishes the results to the `reports` branch, which
   the hosted dashboard reads.

The application under test is the public ParaBank demo site. Tickets are
ready-made examples; there is no Jira connection.

## In progress

- Running the pipeline in Jenkins
- Grouping similar failures
- Bug reports for product bugs

## Run it

Put `OPENAI_API_KEY` in a `.env` file, then:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cd playwright && npm ci && cd ..
.venv/bin/python -m src.run_ticket        # ticket to test scripts
.venv/bin/python -m src.triage PARA-101   # run, compare, report
.venv/bin/python -m src.ask               # ask questions: localhost:8501
```
