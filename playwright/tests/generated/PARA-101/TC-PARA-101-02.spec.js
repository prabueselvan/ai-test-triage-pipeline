import { test, expect } from '@playwright/test';
import { RegisterPage } from '../../pages/RegisterPage';

const requiredFields = [
  'firstName',
  'lastName',
  'address',
  'city',
  'state',
  'zipCode',
  'ssn',
  'username',
  'password',
  'passwordConfirmation',
];

function generateUsername() {
  return 'user' + Math.floor(Math.random() * 1000000);
}

const validData = {
  firstName: 'John',
  lastName: 'Doe',
  address: '123 Main St',
  city: 'Springfield',
  state: 'IL',
  zipCode: '62704',
  ssn: '123-45-6789',
  username: generateUsername(),
  password: 'Password1!',
  passwordConfirmation: 'Password1!',
  phoneNumber: ''
};

test.describe('TC-PARA-101-02: Attempt registration with each required field left empty one at a time', () => {
  for (const field of requiredFields) {
    test(`Field ${field} left empty shows required message`, async ({ page }) => {
      const registerPage = new RegisterPage(page);
      await registerPage.open();

      await registerPage.fillForm({ ...validData, [field]: '' });
      await registerPage.submit();

      // Waits for the message to appear
      await expect(registerPage[`${field}Error`]).toContainText(/required/i);

      // No other validation messages are shown
      for (const other of requiredFields) {
        if (other !== field) {
          await expect(registerPage[`${other}Error`]).toBeHidden();
        }
      }

      await expect(registerPage.title).toHaveText('Signing up is easy!');
    });
  }
});
