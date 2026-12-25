import { test, expect } from '@playwright/test';
import { RegisterPage } from '../../pages/RegisterPage';
import { LoginPage } from '../../pages/LoginPage';

function generateUsername() {
  return 'user' + Math.floor(Math.random() * 1000000);
}

test('TC-PARA-101-06: Verify existing behavior unrelated to field-level validation remains unchanged', async ({ page }) => {
  const registerPage = new RegisterPage(page);
  await registerPage.open();

  const username = generateUsername();
  const password = 'Password1!';

  await registerPage.fillForm({
    firstName: 'John',
    lastName: 'Doe',
    address: '123 Main St',
    city: 'Springfield',
    state: 'IL',
    zipCode: '62704',
    ssn: '123-45-6789',
    username: username,
    password: password,
    passwordConfirmation: password,
    phoneNumber: ''
  });

  await registerPage.submit();

  await expect(registerPage.successMessage).toBeVisible();
  await registerPage.logOut();

  // Log in with the new account
  const loginPage = new LoginPage(page);
  await loginPage.open();
  await loginPage.logIn(username, password);

  await expect(loginPage.accountsHeading).toBeVisible();
});
