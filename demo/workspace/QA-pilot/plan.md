Test Case ID: TC-PARA-101-01
Business Scenario: Successful registration with all required fields filled correctly.
Requirement and Rule ID: PARA-101, Field-level validation rules added.
Precondition: User is on the registration page.
Sample Data:
- First Name: John
- Last Name: Doe
- Address: 123 Main St
- City: Springfield
- State: IL
- Zip Code: 62704
- Social Security Number: 123-45-6789
- Username: johndoe123
- Password: Password1!
- Password Confirmation: Password1!
- Phone Number: (optional) 555-1234
Steps:
1. Enter all required fields with valid data.
2. Leave phone number blank.
3. Submit the registration form.
Expected Result:
- Registration is successful.
- No validation messages are displayed.
- User is redirected to the welcome or login page as per existing behavior.

Test Case ID: TC-PARA-101-02
Business Scenario: Attempt registration with each required field left empty one at a time.
Requirement and Rule ID: PARA-101, Field-level validation rules added.
Precondition: User is on the registration page.
Sample Data: Use valid data for all fields except the one being tested, which is left blank.
Steps:
For each required field (first name, last name, address, city, state, zip code, social security number, username, password, password confirmation):
1. Leave the field blank.
2. Fill all other required fields with valid data.
3. Submit the registration form.
Expected Result:
- The system displays a "required" message specific to the empty field.
- No other validation messages are shown.
- Registration is not successful.
- User remains on the registration page.

Test Case ID: TC-PARA-101-03
Business Scenario: Phone number field left empty during registration.
Requirement and Rule ID: PARA-101, Phone number optional and no validation required.
Precondition: User is on the registration page.
Sample Data: Valid data for all required fields; phone number left blank.
Steps:
1. Fill all required fields with valid data.
2. Leave phone number blank.
3. Submit the registration form.
Expected Result:
- Registration is successful.
- No validation messages related to phone number.
- User is redirected as per existing behavior.

Test Case ID: TC-PARA-101-04
Business Scenario: Password and password confirmation mismatch.
Requirement and Rule ID: PARA-101, Password confirmation required and must match password.
Precondition: User is on the registration page.
Sample Data:
- Password: Password1!
- Password Confirmation: Password2!
- Other required fields filled with valid data.
Steps:
1. Enter password and a different password confirmation.
2. Fill other required fields with valid data.
3. Submit the registration form.
Expected Result:
- The system displays a validation message indicating password confirmation does not match.
- Registration is not successful.
- User remains on the registration page.

Test Case ID: TC-PARA-101-05
Business Scenario: Boundary testing for zip code field (minimum and maximum length).
Requirement and Rule ID: PARA-101, Zip code required and validated individually.
Precondition: User is on the registration page.
Sample Data:
- Zip Code: Test with 4 digits (too short), 5 digits (valid), 6 digits (too long).
- Other required fields filled with valid data.
Steps:
1. Enter a 4-digit zip code, fill other fields validly, submit.
2. Enter a 5-digit zip code, fill other fields validly, submit.
3. Enter a 6-digit zip code, fill other fields validly, submit.
Expected Result:
- For 4-digit zip code: system displays a validation message indicating invalid zip code length or format.
- For 5-digit zip code: registration successful, no validation messages.
- For 6-digit zip code: system displays a validation message indicating invalid zip code length or format.

Test Case ID: TC-PARA-101-06
Business Scenario: Verify that existing behavior unrelated to field-level validation remains unchanged.
Requirement and Rule ID: PARA-101, No other changes to existing business rules.
Precondition: User is on the registration page.
Sample Data: Valid data for all fields.
Steps:
1. Complete registration successfully.
2. Attempt login with newly created credentials.
Expected Result:
- Registration and login behave as before.
- No regression in functionality.

Please review these test cases and approve or provide further instructions.
