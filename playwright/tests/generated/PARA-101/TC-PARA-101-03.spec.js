import { test, expect } from '@playwright/test';
import { RegisterPage } from '../../pages/RegisterPage';

function generateUsername() {
  return 'user' + Math.floor(Math.random() * 1000000);
}

test('TC-PARA-101-03: Phone number field left empty during registration', async ({ page }) => {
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
    passwordConfirmation: 'Password1!',
    phoneNumber: '' // left blank
  });

  await registerPage.submit();

  // Expected Result:
  // - Registration is successful.
  // - No validation messages related to phone number.
  // - User is redirected as per existing behavior.

  // Registration succeeded
  await expect(registerPage.successMessage).toBeVisible();
});
