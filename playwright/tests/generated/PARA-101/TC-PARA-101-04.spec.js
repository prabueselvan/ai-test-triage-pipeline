import { test, expect } from '@playwright/test';
import { RegisterPage } from '../../pages/RegisterPage';

function generateUsername() {
  return 'user' + Math.floor(Math.random() * 1000000);
}

test('TC-PARA-101-04: Password and password confirmation mismatch', async ({ page }) => {
  const registerPage = new RegisterPage(page);
  await registerPage.open();

  const username = generateUsername();

  await registerPage.fillForm({
    firstName: 'John',
    lastName: 'Doe',
    address: '123 Main St',
    city: 'Springfield',
    state: 'IL',
    zipCode: '62704',
    ssn: '123-45-6789',
    username: username,
    password: 'Password1!',
    passwordConfirmation: 'Password2!'
  });

  await registerPage.submit();

  // Expected Result:
  // - The system displays a validation message indicating password confirmation does not match.
  // - Registration is not successful.
  // - User remains on the registration page.

  await expect(registerPage.passwordConfirmationError).toHaveText('Passwords did not match.');
  await expect(registerPage.title).toHaveText('Signing up is easy!');
});
