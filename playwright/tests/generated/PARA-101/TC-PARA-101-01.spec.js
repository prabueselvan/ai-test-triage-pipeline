import { test, expect } from '@playwright/test';
import { RegisterPage } from '../../pages/RegisterPage';

function generateUsername() {
  return 'user' + Math.floor(Math.random() * 1000000);
}

test('TC-PARA-101-01: Successful registration with all required fields filled correctly', async ({ page }) => {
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
    phoneNumber: '' // optional left blank
  });

  await registerPage.submit();

  // Expected Result:
  // - Registration is successful.
  // - No validation messages are displayed.
  // - User is redirected to the welcome or login page as per existing behavior.

  // Registration succeeded
  await expect(registerPage.successMessage).toBeVisible();
});
