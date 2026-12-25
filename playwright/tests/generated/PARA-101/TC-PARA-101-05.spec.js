import { test, expect } from '@playwright/test';
import { RegisterPage } from '../../pages/RegisterPage';

function generateUsername() {
  return 'user' + Math.floor(Math.random() * 1000000);
}

const validDataBase = {
  firstName: 'John',
  lastName: 'Doe',
  address: '123 Main St',
  city: 'Springfield',
  state: 'IL',
  ssn: '123-45-6789',
  username: generateUsername(),
  password: 'Password1!',
  passwordConfirmation: 'Password1!',
  phoneNumber: ''
};

test.describe('TC-PARA-101-05: Boundary testing for zip code field (min and max length)', () => {
  // The ticket states no zip code length rule. Tester to confirm.
  test.fixme('4-digit zip code (too short) shows validation message', async ({ page }) => {
    const registerPage = new RegisterPage(page);
    await registerPage.open();
    await registerPage.fillForm({ ...validDataBase, zipCode: '1234' });
    await registerPage.submit();
    await expect(registerPage.zipCodeError).toBeVisible();
  });

  test('5-digit zip code (valid) registers successfully', async ({ page }) => {
    const registerPage = new RegisterPage(page);
    await registerPage.open();

    const data = { ...validDataBase, zipCode: '62704' };

    await registerPage.fillForm(data);
    await registerPage.submit();

    await expect(registerPage.successMessage).toBeVisible();
  });

  // The ticket states no zip code length rule. Tester to confirm.
  test.fixme('6-digit zip code (too long) shows validation message', async ({ page }) => {
    const registerPage = new RegisterPage(page);
    await registerPage.open();
    await registerPage.fillForm({ ...validDataBase, zipCode: '627041' });
    await registerPage.submit();
    await expect(registerPage.zipCodeError).toBeVisible();
  });
});
