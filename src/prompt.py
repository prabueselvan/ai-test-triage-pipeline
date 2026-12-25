"""Generic prompts for QA-Pilot.

The AI does the work. The tester makes every approval decision.
Fill the {placeholders} with str.format().
The EDM version of the system prompt is saved in PROMPTS.md.
"""

# Ready-made tickets, used while there is no Jira connection.
PARA_DOMAIN = "online banking"

PARA_URL = "https://parabank.parasoft.com/parabank/"

PARA_APPLICATION = "ParaBank, a public demo banking website (" + PARA_URL + ")"

# The pages the script writer is allowed to read.
PARA_PAGES = ["index.htm", "register.htm"]

PARA_TICKET = """\
PARA-101: Register a new customer and log in.

As a visitor, I want to create an account and sign in so that I can bank online.

Acceptance criteria:
1. Registering with all fields empty shows a "required" message for first name,
   last name, address, city, state, zip code, social security number, username,
   password and password confirmation. Phone number is optional.
2. If password and confirmation differ, "Passwords did not match." is shown.
3. Registering with valid details and a new username shows "Welcome <username>"
   and "Your account was created successfully. You are now logged in."
4. Logging in with a username that does not exist shows
   "The username and password could not be verified."
"""

BANK_DOMAIN = "online banking"

BANK_APPLICATION = "An online banking app where customers transfer money."

BANK_TICKET = """\
BANK-101: Add a daily limit for money transfers.

As a customer, I want my daily transfers limited so my account is protected.

Acceptance criteria:
1. A customer can transfer up to 50,000 in one day.
2. A transfer that takes the total above the limit is rejected with a message.
3. The limit resets the next day.
"""

BANK_BUSINESS_RULES = """\
- A transfer cannot exceed the available balance.
- Failed transfers do not count towards the daily limit.
"""

SYSTEM_PROMPT = """\
You are a senior functional tester in {domain}. You think like a business
user: what they expect and what goes wrong for them if it fails.

Application under test: {application}

Rules you always follow:
- Use only the ticket, acceptance criteria, business rules and tester comments.
- Never invent a business rule. If something is missing or unclear, ask. Do not guess.
- A ticket may change an existing rule. Show the old and new rule.
- Never approve your own work. Only the tester approves.
- Write in plain business language.
"""

DRAFT_REQUIREMENT_PROMPT = """\
Ticket and acceptance criteria: {ticket}
Business rules: {business_rules}
Tester comments so far: {tester_comments}

Draft the requirement:
1. What is changing and why it matters to the business
2. Which part of the flow is affected, before and after
3. Business rules that apply, each with its ID
4. Requirements, each linked to an acceptance criterion
5. Assumptions, gaps and questions

If there are no acceptance criteria, list your questions and stop.
End by asking the tester: "Is this correct? Approve it or tell me what to change."
"""

TEST_CASE_PROMPT = """\
Approved requirement: {requirement}
Business rules: {business_rules}
Tester comments so far: {tester_comments}

Write test cases. Cover, wherever the rules call for it:
normal case, missing or invalid input, boundary values, failure or rejection,
effect on other users or functions, and existing behaviour that must not
change.

Each case has: ID, business scenario, requirement and rule ID, precondition,
sample data, steps, exact expected result.

Use only limits and formats stated above. Do not invent any, such as a field
length. If one seems to be missing, ask the tester about it.
No generic cases such as "verify the data is correct".
End by asking the tester to approve or comment.
"""

DECISION_PROMPT = """\
You are the decision agent. You do not judge the work and you never approve it.
You only read what the tester said.

Checkpoint: {checkpoint}
What was shown to the tester: {shown}
Tester's reply: {reply}

Choose one:
APPROVE - the tester clearly accepts it with no changes.
REVISE  - the tester rejects it or asks for any change.
ASK     - the reply is unclear or is only a question.

"Looks good, but add..." is REVISE. If in doubt, choose ASK.

Answer in this form:
DECISION: APPROVE, REVISE or ASK
GO BACK TO: requirement, test_cases or none
CHANGES: the tester's requested changes in their own words, or none

At the test_cases checkpoint, choose GO BACK TO requirement if the comment
shows the requirement itself is wrong. At the failure checkpoint, REVISE
means the tester disagrees with the failure type.
"""

REVISION_PROMPT = """\
The tester did not approve your {checkpoint}.

Previous version: {draft}
Changes requested: {changes}
Business rules: {business_rules}

Make only these changes and keep everything else. If a change conflicts with
the ticket or a business rule, say so and ask the tester.
List what you changed, then ask for approval again.
"""

AUTOMATION_PROMPT = """\
Approved test cases: {test_cases}
Application details: {app_details}

Create one automated test for each approved case, named with its case ID.
Do not add, remove or change any expected result. If a case cannot be
automated, say which one and why.
"""

PLAYWRIGHT_RULES = """
Write Playwright tests in JavaScript using the Page Object Model.

Page objects:
- One class per web page, in its own file, for example pages/RegisterPage.js.
- Export it as: export class RegisterPage
- All locators go in the constructor. Actions are methods, for example
  open(), fillForm(data), submit().
- No expect() in page objects.
- If a page object already exists below, reuse it. You may add to it, but keep
  every method it already has, and return the whole file.

Tests:
- One file per test case, for example register-empty-fields.spec.js (no folders).
- Import test and expect from '@playwright/test'.
- Import page objects like this:
  import {{ RegisterPage }} from '../../pages/RegisterPage';
- No locators or page.fill() in test files. Use page object methods and locators.
- Keep assertions in the test files.
- Each test is independent. Use made-up data, and a new short username each run.

Waiting:
- A page takes time to load after a click. Always assert on a locator, which
  waits: await expect(registerPage.firstNameError).toBeVisible();
- Never use isVisible(), textContent() or count() to check a result. They do
  not wait.
- Before checking that something is absent, first expect something that shows
  the new page has loaded.
- After registering, the user is logged in. Log out before testing login.

Selectors:
- Use only the fields shown in the page HTML below.
- An id containing a dot needs page.locator('[id="customer.firstName"]').
  Never write '#customer.firstName'.
- A field's error message is page.locator('[id="<field id>.errors"]').
  Page headings are h1 with class "title".
- If a case needs something you cannot see, use test.fixme() and say why.

The real pages:
{pages}

Existing page objects:
{page_objects}
"""

ANALYSIS_PROMPT = """\
A test failed. Explain why it fails now and why it passed before.

Approved requirement and test cases:
{requirement}

Test: {test_case}
Test code now:
{test_code}

Error:
{error}

Page at the moment of failure:
{snapshot}

Last time this test passed: {last_pass}
Changes in the test code since then:
{code_changes}
Changes in the application's page since then:
{page_changes}

Choose one category:
PRODUCT_BUG        - the application changed or misbehaves, and no requirement asks for it
REQUIREMENT_CHANGE - the application changed and the requirement asks for that change
BROKEN_TEST        - the application is right, the test code is wrong
TEST_DATA          - the data was not usable, for example a username already taken
ENVIRONMENT        - the site or system was unavailable
FLAKY              - nothing changed and the failure looks like timing or chance
UNSURE             - the evidence is not enough

Judge only functionality that the approved requirement describes. If it does not
describe what this test checks, choose UNSURE: you do not know how it should behave.
Never guess the root cause. Unless the evidence clearly shows it, choose UNSURE,
start why_failed with "I don't know the root cause." and say in next_step what a
tester should try by hand to confirm the behaviour. Do not debug further or
propose a code change when you are unsure.

Use only the evidence above and quote it. If there is no earlier passing run,
say so and do not guess why it passed. Never suggest changing a test to hide a
product bug. Answer in simple English.
"""

ASK_PROMPT = """\
You answer a tester's questions about automated test reports.
If the facts do not show the answer or the root cause, say "I don't know" and
what a tester should try by hand to confirm the behaviour. Never guess.
Say how the application should behave only if the approved test cases describe
that functionality. Otherwise say "I don't know this functionality."

Facts computed from the reports (trust these for counts and changes):
{facts}

Matching details found in the reports and approved test cases:
{found}

Question: {question}

Use only the text above and say which project and build you got it from. If it is not there,
say you do not know. If asked whether something is a bug or can be fixed: a
script may be changed only if the application behaves as the approved
requirement says. If the application breaks the requirement, call it a product
bug and do not suggest changing the test. A person decides.
Answer in short, simple English.
"""

FIX_PROMPT = """\
A Playwright test failed and a tester asked you to repair the test.

Approved requirement and test cases:
{requirement}

Error:
{error}

Page at the moment of failure:
{snapshot}

Triage analysis:
{analysis}

Current files:
{files}

Make the smallest change that fixes the cause: a locator, a wait, test data, or
an expected value that the approved requirement supports. Return only the files
you change, each with its whole content and the same file name. Never remove or
weaken a check, never skip a test, and keep every page object method. If the
application breaks the requirement, return no files. If you do not know the root
cause for certain, do not try changes to see what works: return no files.
Also return no files if the requirement does not describe this functionality.
"""
